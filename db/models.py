import os
from sqlmodel import Field, SQLModel, create_engine, Session, Relationship
from enum import Enum
from typing import Optional, List
from datetime import datetime, timezone
from dotenv import load_dotenv
import uuid
import time

load_dotenv()

# Helper function for UTC datetime
def utc_now():
    """Get current UTC datetime"""
    return datetime.now(timezone.utc)

# Enums for categorization
class SoundCategory(str, Enum):
    BELLY_PAIN = "belly_pain"
    BURPING = "burping"
    COLD_HOT = "cold_hot"
    DISCOMFORT = "discomfort"
    HUNGRY = "hungry"
    LONELY = "lonely"
    SCARED = "scared"
    TIRED = "tired"
    UNKNOWN = "unknown"

class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"

# Base Models
class User(SQLModel, table=True):
    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    email: str = Field(unique=True, index=True)
    username: str = Field(unique=True, index=True)
    hashed_password: str
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: Optional[datetime] = None
    
    # Relationships
    children: List["Child"] = Relationship(back_populates="parent")

class Child(SQLModel, table=True):
    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    name: str
    date_of_birth: datetime
    gender: Gender
    weight_at_birth: Optional[float] = None  # in kg
    height_at_birth: Optional[float] = None  # in cm
    parent_id: str = Field(foreign_key="user.id")
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: Optional[datetime] = None
    
    # Relationships
    parent: User = Relationship(back_populates="children")
    recording_sessions: List["RecordingSession"] = Relationship(back_populates="child")
    autism_assessments: List["AutismAssessment"] = Relationship(back_populates="child")

class RecordingSession(SQLModel, table=True):
    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    child_id: str = Field(foreign_key="child.id")
    session_name: Optional[str] = None
    audio_file_path: str  # Path to the uploaded audio file
    duration: float  # Duration in seconds
    recorded_at: datetime = Field(default_factory=utc_now)
    is_analyzed: bool = Field(default=False)
    notes: Optional[str] = None
    
    # Relationships
    child: Child = Relationship(back_populates="recording_sessions")
    sound_analyses: List["SoundAnalysis"] = Relationship(back_populates="recording_session")

class SoundAnalysis(SQLModel, table=True):
    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    recording_session_id: str = Field(foreign_key="recordingsession.id")
    timestamp_start: float  # Start time in seconds from beginning of recording
    timestamp_end: float    # End time in seconds from beginning of recording
    predicted_category: SoundCategory
    confidence_score: float = Field(ge=0.0, le=1.0)  # Between 0 and 1
    analyzed_at: datetime = Field(default_factory=utc_now)
    
    # Additional metadata from ML model
    audio_features: Optional[str] = None  # JSON string of audio features extracted
    
    # Relationships
    recording_session: RecordingSession = Relationship(back_populates="sound_analyses")

class AutismAssessment(SQLModel, table=True):
    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    child_id: str = Field(foreign_key="child.id")
    assessment_date: datetime = Field(default_factory=utc_now)
    autism_probability: float = Field(ge=0.0, le=100.0)  # Percentage 0-100
    
    # Analysis metrics
    total_recordings_analyzed: int
    dominant_sound_categories: str  # JSON string of category frequencies
    behavioral_patterns: Optional[str] = None  # JSON string of identified patterns
    
    # Assessment details
    assessment_period_start: datetime
    assessment_period_end: datetime
    confidence_level: float = Field(ge=0.0, le=1.0)
    
    # Clinical notes
    notes: Optional[str] = None
    recommended_actions: Optional[str] = None
    
    # Relationships
    child: Child = Relationship(back_populates="autism_assessments")

# Statistics and Aggregation Models
class UserActivity(SQLModel, table=True):
    id: Optional[str] = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="user.id")
    date: datetime
    recordings_count: int = 0
    analysis_count: int = 0
    total_recording_duration: float = 0.0  # in seconds
    
    class Config:
        indexes = [("user_id", "date")]

# Database setup
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./babelly.db")

# Configure engine with proper connection pooling for cloud databases
if "postgresql://" in DATABASE_URL:
    # PostgreSQL configuration with connection pooling and SSL handling
    engine = create_engine(
        DATABASE_URL,
        echo=True,
        pool_size=5,                 # Number of connections to maintain
        max_overflow=10,             # Additional connections when pool is full
        pool_pre_ping=True,          # Validate connections before use
        pool_recycle=300,            # Recycle connections every 5 minutes
        connect_args={
            "connect_timeout": 30,   # Connection timeout
            "keepalives_idle": 600,  # TCP keepalive settings
            "keepalives_interval": 30,
            "keepalives_count": 3,
        }
    )
else:
    # SQLite configuration (for local development)
    engine = create_engine(DATABASE_URL, echo=True)

def create_db_and_tables():
    """Create database tables with retry logic"""
    from sqlalchemy.exc import OperationalError
    import time
    
    max_retries = 3
    retry_delay = 2
    
    for attempt in range(max_retries):
        try:
            SQLModel.metadata.create_all(engine)
            print("✓ Database tables created successfully")
            return
        except OperationalError as e:
            if attempt < max_retries - 1:
                print(f"⚠ Database connection failed (attempt {attempt + 1}/{max_retries}), retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            else:
                print(f"❌ Failed to create database tables after {max_retries} attempts")
                raise e

def get_session():
    """Get database session with retry logic for connection issues"""
    from sqlalchemy.exc import OperationalError, DisconnectionError
    import time
    
    max_retries = 3
    retry_delay = 1
    
    for attempt in range(max_retries):
        try:
            with Session(engine) as session:
                yield session
                return
        except (OperationalError, DisconnectionError) as e:
            if attempt < max_retries - 1:
                print(f"⚠ Database connection lost (attempt {attempt + 1}/{max_retries}), retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                retry_delay *= 2  # Exponential backoff
            else:
                print(f"❌ Database connection failed after {max_retries} attempts")
                raise e

