from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlmodel import Session, select
from typing import List, Optional
from datetime import datetime, timedelta
from passlib.context import CryptContext
import jwt
import os
from dotenv import load_dotenv
import shutil
import json
from pathlib import Path
import tempfile
import logging

# Import your models
from db.models import (
    User, Child, RecordingSession, SoundAnalysis, AutismAssessment, UserActivity,
    SoundCategory, Gender, create_db_and_tables, get_session
)

# Import Firebase integration
from firebase_integration import get_firebase_manager, calculate_audio_duration

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

# Security setup
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-here")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 10080  # 1 week (7 days * 24 hours * 60 minutes)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

app = FastAPI(
    title="Babelly Backend API",
    version="1.0.0",
    description="Backend API for baby sound analysis and autism assessment"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create upload directory
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# Utility functions
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: Session = Depends(get_session)
):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials"
        )
    
    try:
        user = session.get(User, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials"
            )
        return user
    except Exception as e:
        logger.error(f"Database error in get_current_user: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection error. Please try again."
        )

# Pydantic models for requests/responses
from pydantic import BaseModel, EmailStr

class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str
    full_name: Optional[str] = None
    phone_number: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    full_name: Optional[str]
    phone_number: Optional[str]
    is_active: bool
    created_at: datetime

class ChildCreate(BaseModel):
    name: str
    date_of_birth: datetime
    gender: Gender
    weight_at_birth: Optional[float] = None
    height_at_birth: Optional[float] = None
    notes: Optional[str] = None

class ChildResponse(BaseModel):
    id: str
    name: str
    date_of_birth: datetime
    gender: Gender
    weight_at_birth: Optional[float]
    height_at_birth: Optional[float]
    notes: Optional[str]
    created_at: datetime

class RecordingSessionCreate(BaseModel):
    child_id: str
    session_name: Optional[str] = None
    notes: Optional[str] = None

class RecordingSessionResponse(BaseModel):
    id: str
    child_id: str
    session_name: Optional[str]
    duration: float
    recorded_at: datetime
    is_analyzed: bool
    notes: Optional[str]

class SoundAnalysisResponse(BaseModel):
    id: str
    timestamp_start: float
    timestamp_end: float
    predicted_category: SoundCategory
    confidence_score: float
    analyzed_at: datetime

class AutismAssessmentResponse(BaseModel):
    id: str
    child_id: str
    assessment_date: datetime
    autism_probability: float
    total_recordings_analyzed: int
    dominant_sound_categories: str
    behavioral_patterns: Optional[str]
    confidence_level: float
    notes: Optional[str]
    recommended_actions: Optional[str]

# Initialize database
@app.on_event("startup")
def on_startup():
    """Initialize database with proper error handling"""
    try:
        logger.info("Initializing database...")
        create_db_and_tables()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        logger.warning("API will start but database operations may fail")

# Authentication endpoints
@app.post("/auth/register", response_model=UserResponse)
async def register_user(user_data: UserCreate, session: Session = Depends(get_session)):
    # Check if user already exists
    existing_user = session.exec(
        select(User).where(
            (User.email == user_data.email) | (User.username == user_data.username)
        )
    ).first()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email or username already registered"
        )
    
    # Create new user
    hashed_password = hash_password(user_data.password)
    new_user = User(
        email=user_data.email,
        username=user_data.username,
        hashed_password=hashed_password,
        full_name=user_data.full_name,
        phone_number=user_data.phone_number
    )
    
    session.add(new_user)
    session.commit()
    session.refresh(new_user)
    
    return new_user

@app.post("/auth/login")
async def login_user(user_data: UserLogin, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == user_data.email)).first()
    
    if not user or not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.id}, expires_delta=access_token_expires
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

# User endpoints
@app.get("/users/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    return current_user

@app.post("/children", response_model=ChildResponse)
async def create_child(
    child_data: ChildCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    if not current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user session"
        )
    
    new_child = Child(
        name=child_data.name,
        date_of_birth=child_data.date_of_birth,
        gender=child_data.gender,
        weight_at_birth=child_data.weight_at_birth,
        height_at_birth=child_data.height_at_birth,
        notes=child_data.notes,
        parent_id=current_user.id
    )
    
    session.add(new_child)
    session.commit()
    session.refresh(new_child)
    
    return new_child

@app.get("/children", response_model=List[ChildResponse])
async def get_user_children(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    children = session.exec(
        select(Child).where(Child.parent_id == current_user.id)
    ).all()
    return children

@app.get("/children/{child_id}", response_model=ChildResponse)
async def get_child(
    child_id: str,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    child = session.exec(
        select(Child).where(
            (Child.id == child_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child not found"
        )
    
    return child

# Recording Session endpoints
@app.post("/recordings", response_model=RecordingSessionResponse)
async def create_recording_session(
    session_data: RecordingSessionCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Verify child belongs to current user
    child = session.exec(
        select(Child).where(
            (Child.id == session_data.child_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child not found"
        )
    
    new_session = RecordingSession(
        child_id=session_data.child_id,
        session_name=session_data.session_name,
        notes=session_data.notes,
        audio_file_path="",  # Will be updated when file is uploaded
        duration=0.0  # Will be updated when file is uploaded
    )
    
    session.add(new_session)
    session.commit()
    session.refresh(new_session)
    
    return new_session

@app.get("/recordings/{session_id}/firebase-upload-url")
async def get_firebase_upload_url(
    session_id: str,
    file_extension: str = "wav",
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    """
    Get a signed URL for direct upload to Firebase Storage from mobile app.
    This allows the mobile app to upload directly to Firebase without going through the backend.
    """
    # Verify recording session belongs to current user
    recording_session = session.exec(
        select(RecordingSession).join(Child).where(
            (RecordingSession.id == session_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not recording_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recording session not found"
        )
    
    # Get child information for Firebase organization
    child = session.exec(select(Child).where(Child.id == recording_session.child_id)).first()
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child not found"
        )
    
    firebase_manager = get_firebase_manager()
    if not firebase_manager.initialized or not firebase_manager.storage_bucket:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Storage not available. Please use direct upload endpoint."
        )
    
    try:
        # Create Firebase Storage path
        firebase_path = f"audio_recordings/{current_user.id}/{child.id}/{session_id}.{file_extension}"
        
        # Generate signed upload URL (valid for 1 hour)
        blob = firebase_manager.storage_bucket.blob(firebase_path)
        upload_url = blob.generate_signed_url(
            version="v4",
            expiration=timedelta(hours=1),
            method="PUT",
            content_type=f"audio/{file_extension}"
        )
        
        return {
            "upload_url": upload_url,
            "firebase_path": firebase_path,
            "method": "PUT",
            "headers": {
                "Content-Type": f"audio/{file_extension}"
            },
            "expires_in": 3600,  # 1 hour
            "session_id": session_id,
            "instructions": [
                "Use PUT method to upload the file to the upload_url",
                "Set Content-Type header as specified",
                "After successful upload, the analysis will be triggered automatically",
                "Monitor the recording session status for analysis completion"
            ]
        }
        
    except Exception as e:
        logger.error(f"Failed to generate Firebase upload URL: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate upload URL: {str(e)}"
        )

@app.post("/recordings/{session_id}/upload")
async def upload_audio_file(
    session_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Verify recording session belongs to current user
    recording_session = session.exec(
        select(RecordingSession).join(Child).where(
            (RecordingSession.id == session_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not recording_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recording session not found"
        )
    
    # Get child information for Firebase organization
    child = session.exec(select(Child).where(Child.id == recording_session.child_id)).first()
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child not found"
        )
    
    # Validate file type
    allowed_extensions = {'.wav', '.mp3', '.m4a', '.aac'}
    file_extension = Path(file.filename).suffix.lower() if file.filename else '.wav'
    
    if file_extension not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type. Allowed: {', '.join(allowed_extensions)}"
        )
    
    try:
        # Create temporary file to save upload
        with tempfile.NamedTemporaryFile(delete=False, suffix=file_extension) as temp_file:
            # Save uploaded file to temporary location
            shutil.copyfileobj(file.file, temp_file)
            temp_file_path = temp_file.name
        
        # Calculate audio duration
        duration = calculate_audio_duration(temp_file_path)
        
        # Upload to Firebase Storage
        firebase_manager = get_firebase_manager()
        if not firebase_manager.initialized:
            # Fallback to local storage if Firebase is not available
            logger.warning("Firebase not available, using local storage")
            local_path = UPLOAD_DIR / f"{session_id}{file_extension}"
            shutil.move(temp_file_path, local_path)
            
            recording_session.audio_file_path = str(local_path)
            recording_session.duration = duration
            session.add(recording_session)
            session.commit()
            
            return {
                "message": "File uploaded successfully (local storage)",
                "file_path": str(local_path),
                "duration": duration,
                "session_id": session_id
            }
        
        # Upload to Firebase
        upload_result = firebase_manager.upload_audio_file(
            file_path=temp_file_path,
            session_id=session_id,
            user_id=current_user.id or "",
            child_id=child.id or ""
        )
        
        # Clean up temporary file
        os.unlink(temp_file_path)
        
        if not upload_result:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to upload file to Firebase Storage"
            )
        
        # Update recording session with Firebase information
        recording_session.audio_file_path = upload_result['firebase_path']
        recording_session.duration = duration
        
        # Store additional Firebase metadata in notes or create new field
        firebase_metadata = {
            'firebase_path': upload_result['firebase_path'],
            'download_url': upload_result['download_url'],
            'firebase_metadata': upload_result['metadata']
        }
        
        # You might want to add a new field to store Firebase metadata
        # For now, we'll store it in the existing audio_file_path field
        session.add(recording_session)
        session.commit()
        
        logger.info(f"Successfully uploaded audio file for session {session_id} to Firebase")
        
        return {
            "message": "File uploaded successfully to Firebase Storage",
            "firebase_path": upload_result['firebase_path'],
            "download_url": upload_result['download_url'],
            "duration": duration,
            "session_id": session_id,
            "file_size": upload_result['size']
        }
        
    except Exception as e:
        # Clean up temporary file if it exists
        if 'temp_file_path' in locals() and os.path.exists(temp_file_path):
            os.unlink(temp_file_path)
        
        logger.error(f"Failed to upload audio file: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"File upload failed: {str(e)}"
        )

@app.get("/recordings", response_model=List[RecordingSessionResponse])
async def get_user_recordings(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    recordings = session.exec(
        select(RecordingSession).join(Child).where(Child.parent_id == current_user.id)
    ).all()
    return recordings

@app.get("/children/{child_id}/recordings", response_model=List[RecordingSessionResponse])
async def get_child_recordings(
    child_id: str,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Verify child belongs to current user
    child = session.exec(
        select(Child).where(
            (Child.id == child_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child not found"
        )
    
    recordings = session.exec(
        select(RecordingSession).where(RecordingSession.child_id == child_id)
    ).all()
    return recordings

# Analysis endpoints
@app.post("/recordings/{session_id}/analyze")
async def analyze_recording(
    session_id: str,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Verify recording session belongs to current user
    recording_session = session.exec(
        select(RecordingSession).join(Child).where(
            (RecordingSession.id == session_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not recording_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recording session not found"
        )
    
    if not recording_session.audio_file_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No audio file found for this session"
        )
    
    try:
        firebase_manager = get_firebase_manager()
        local_file_path = None
        
        # Check if file is in Firebase Storage or local storage
        if firebase_manager.initialized and not recording_session.audio_file_path.startswith(('/', 'C:', 'uploads')):
            # File is in Firebase Storage, download it
            local_file_path = firebase_manager.download_audio_file(recording_session.audio_file_path)
            
            if not local_file_path:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Failed to download audio file from Firebase Storage"
                )
        else:
            # File is stored locally
            local_file_path = recording_session.audio_file_path
            if not Path(local_file_path).exists():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Audio file not found on local storage"
                )
        
        # Import and use your ML prediction functions
        from ml.predictor import analyze_audio_file
        
        # Analyze the audio file
        analysis_results = analyze_audio_file(local_file_path)
        
        # Save analysis results to database
        for result in analysis_results:
            analysis = SoundAnalysis(
                recording_session_id=session_id,
                timestamp_start=result['timestamp_start'],
                timestamp_end=result['timestamp_end'],
                predicted_category=result['predicted_category'],
                confidence_score=result['confidence_score'],
                audio_features=result.get('audio_features')
            )
            session.add(analysis)
        
        # Mark recording as analyzed
        recording_session.is_analyzed = True
        session.add(recording_session)
        session.commit()
        
        # Clean up temporary file if it was downloaded from Firebase
        if (firebase_manager.initialized and 
            not recording_session.audio_file_path.startswith(('/', 'C:', 'uploads')) and
            local_file_path and os.path.exists(local_file_path)):
            os.unlink(local_file_path)
        
        logger.info(f"Successfully analyzed recording {session_id}")
        
        return {
            "message": "Analysis completed successfully", 
            "analyses_count": len(analysis_results),
            "session_id": session_id
        }
        
    except Exception as e:
        # Clean up temporary file on error
        if (local_file_path and 
            firebase_manager.initialized and
            not recording_session.audio_file_path.startswith(('/', 'C:', 'uploads')) and
            os.path.exists(local_file_path)):
            os.unlink(local_file_path)
        
        logger.error(f"Analysis failed for session {session_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Analysis failed: {str(e)}"
        )

@app.get("/recordings/{session_id}/analysis", response_model=List[SoundAnalysisResponse])
async def get_recording_analysis(
    session_id: str,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Verify recording session belongs to current user
    recording_session = session.exec(
        select(RecordingSession).join(Child).where(
            (RecordingSession.id == session_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not recording_session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recording session not found"
        )
    
    analyses = session.exec(
        select(SoundAnalysis).where(SoundAnalysis.recording_session_id == session_id)
    ).all()
    
    return analyses

# Autism assessment endpoints
@app.post("/children/{child_id}/autism-assessment", response_model=AutismAssessmentResponse)
async def create_autism_assessment(
    child_id: str,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Verify child belongs to current user
    child = session.exec(
        select(Child).where(
            (Child.id == child_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child not found"
        )
    
    # Get all analyzed recordings for this child
    analyzed_recordings = session.exec(
        select(RecordingSession).where(
            (RecordingSession.child_id == child_id) & (RecordingSession.is_analyzed == True)
        )
    ).all()
    
    if not analyzed_recordings:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No analyzed recordings found for this child"
        )
    
    try:
        # Get all sound analyses for these recordings
        all_analyses = []
        for recording in analyzed_recordings:
            analyses = session.exec(
                select(SoundAnalysis).where(SoundAnalysis.recording_session_id == recording.id)
            ).all()
            for analysis in analyses:
                all_analyses.append({
                    'predicted_category': analysis.predicted_category,
                    'confidence_score': analysis.confidence_score,
                    'timestamp_start': analysis.timestamp_start,
                    'timestamp_end': analysis.timestamp_end
                })
        
        if not all_analyses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No sound analyses found for this child's recordings"
            )
        
        # Calculate child's age in months
        child_age_months = int((datetime.now(child.date_of_birth.tzinfo) - child.date_of_birth).days / 30.44)
        
        # Import and use autism assessment function
        from ml.predictor import assess_autism_risk
        
        # Perform autism risk assessment
        assessment_result = assess_autism_risk(all_analyses, child_age_months)
        
        # Create assessment record
        assessment = AutismAssessment(
            child_id=child_id,
            autism_probability=assessment_result['autism_probability'],
            total_recordings_analyzed=len(analyzed_recordings),
            dominant_sound_categories=json.dumps(assessment_result['behavioral_patterns']['category_frequencies']),
            behavioral_patterns=json.dumps(assessment_result['detailed_analysis']),
            assessment_period_start=min(r.recorded_at for r in analyzed_recordings),
            assessment_period_end=max(r.recorded_at for r in analyzed_recordings),
            confidence_level=assessment_result['confidence_level'],
            recommended_actions=json.dumps(assessment_result['detailed_analysis']['recommendations'])
        )
        
        session.add(assessment)
        session.commit()
        session.refresh(assessment)
        
        return assessment
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Assessment failed: {str(e)}"
        )

@app.get("/children/{child_id}/autism-assessments", response_model=List[AutismAssessmentResponse])
async def get_child_autism_assessments(
    child_id: str,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session)
):
    # Verify child belongs to current user
    child = session.exec(
        select(Child).where(
            (Child.id == child_id) & (Child.parent_id == current_user.id)
        )
    ).first()
    
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Child not found"
        )
    
    assessments = session.exec(
        select(AutismAssessment).where(AutismAssessment.child_id == child_id)
    ).all()
    
    return assessments

@app.get("/")
async def test_root():
    return {"message": "Welcome to Babelly Backend API"}

# Firebase webhook endpoints
@app.post("/webhooks/firebase-upload")
async def firebase_upload_webhook(request: Request, session: Session = Depends(get_session)):
    """
    Webhook endpoint to handle Firebase Storage upload events.
    This endpoint should be configured in Firebase Cloud Functions or Google Cloud Pub/Sub.
    """
    try:
        # Parse the webhook payload
        payload = await request.json()
        
        # Extract relevant information from the webhook
        # The exact structure depends on how you configure the Firebase trigger
        file_path = payload.get('name', '')  # Firebase Storage file path
        bucket_name = payload.get('bucket', '')
        session_id = None
        
        # Extract session ID from file path (assuming path structure: audio_recordings/{user_id}/{child_id}/{session_id}.ext)
        path_parts = file_path.split('/')
        if len(path_parts) >= 4 and path_parts[0] == 'audio_recordings':
            filename = path_parts[-1]
            session_id = filename.split('.')[0]  # Remove file extension
        
        if not session_id:
            logger.warning(f"Could not extract session ID from file path: {file_path}")
            return {"status": "ignored", "reason": "Could not extract session ID"}
        
        # Find the recording session
        recording_session = session.exec(
            select(RecordingSession).where(RecordingSession.id == session_id)
        ).first()
        
        if not recording_session:
            logger.warning(f"Recording session not found: {session_id}")
            return {"status": "ignored", "reason": "Recording session not found"}
        
        # Update the recording session with Firebase information
        firebase_manager = get_firebase_manager()
        if firebase_manager.initialized:
            # Get file metadata from Firebase
            file_metadata = firebase_manager.get_file_metadata(file_path)
            
            if file_metadata:
                recording_session.audio_file_path = file_path
                recording_session.duration = file_metadata.get('duration', 0.0)
                
                # Mark as ready for analysis
                session.add(recording_session)
                session.commit()
                
                # Create webhook tracking document
                firebase_manager.create_webhook_document(session_id, payload)
                
                logger.info(f"Updated recording session {session_id} from Firebase webhook")
                
                return {
                    "status": "success",
                    "session_id": session_id,
                    "message": "Recording session updated from Firebase upload"
                }
        
        return {"status": "error", "reason": "Firebase not properly configured"}
        
    except Exception as e:
        logger.error(f"Firebase webhook error: {e}")
        return {"status": "error", "reason": str(e)}

@app.post("/webhooks/firebase-analysis-trigger")
async def firebase_analysis_trigger(request: Request, session: Session = Depends(get_session)):
    """
    Webhook to trigger automatic analysis when a file is uploaded to Firebase.
    This can be called from Firebase Cloud Functions after file upload.
    """
    try:
        payload = await request.json()
        session_id = payload.get('session_id')
        
        if not session_id:
            return {"status": "error", "reason": "session_id required"}
        
        # Find the recording session
        recording_session = session.exec(
            select(RecordingSession).where(RecordingSession.id == session_id)
        ).first()
        
        if not recording_session:
            return {"status": "error", "reason": "Recording session not found"}
        
        if recording_session.is_analyzed:
            return {"status": "ignored", "reason": "Already analyzed"}
        
        # Download file from Firebase and analyze
        firebase_manager = get_firebase_manager()
        if not firebase_manager.initialized:
            return {"status": "error", "reason": "Firebase not configured"}
        
        # Download file to temporary location
        temp_file_path = firebase_manager.download_audio_file(recording_session.audio_file_path)
        
        if not temp_file_path:
            return {"status": "error", "reason": "Failed to download file from Firebase"}
        
        try:
            # Import and use ML prediction functions
            from ml.predictor import analyze_audio_file
            
            # Analyze the audio file
            analysis_results = analyze_audio_file(temp_file_path)
            
            # Save analysis results to database
            for result in analysis_results:
                analysis = SoundAnalysis(
                    recording_session_id=session_id,
                    timestamp_start=result['timestamp_start'],
                    timestamp_end=result['timestamp_end'],
                    predicted_category=result['predicted_category'],
                    confidence_score=result['confidence_score'],
                    audio_features=result.get('audio_features')
                )
                session.add(analysis)
            
            # Mark recording as analyzed
            recording_session.is_analyzed = True
            session.add(recording_session)
            session.commit()
            
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
            
            # Mark webhook as processed in Firebase
            firebase_manager.mark_webhook_processed(session_id)
            
            logger.info(f"Successfully analyzed recording {session_id} from Firebase webhook")
            
            return {
                "status": "success",
                "session_id": session_id,
                "analyses_count": len(analysis_results),
                "message": "Analysis completed successfully"
            }
            
        except Exception as e:
            # Clean up temporary file on error
            if temp_file_path and os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
            raise e
            
    except Exception as e:
        logger.error(f"Firebase analysis trigger error: {e}")
        return {"status": "error", "reason": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080, reload=True)