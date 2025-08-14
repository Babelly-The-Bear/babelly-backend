# Babelly Backend API

A comprehensive backend API for baby sound analysis and autism risk assessment with Firebase Storage integration.

## Features

- **User Authentication**: Secure user registration and login with JWT tokens
- **Child Management**: Register and manage multiple children per user
- **Audio Recording Sessions**: Upload and manage baby sound recordings
- **Firebase Storage Integration**: Scalable cloud storage for audio files with automatic processing
- **AI-Powered Sound Analysis**: Categorize baby sounds into 9 categories:
  - Belly pain
  - Burping
  - Cold/Hot
  - Discomfort
  - Hungry
  - Lonely
  - Scared
  - Tired
  - Unknown

- **Autism Risk Assessment**: Generate probability assessments based on sound patterns
- **Automatic Processing**: Cloud Functions trigger analysis when files are uploaded to Firebase

## Firebase Integration

This backend integrates with Firebase Storage for scalable audio file management:

- **Direct Upload**: Mobile apps can upload directly to Firebase Storage
- **Automatic Triggers**: Cloud Functions automatically process uploaded files
- **Secure Storage**: Organized file structure with proper security rules
- **Event-Driven**: Webhook-based processing for real-time analysis

### Upload Methods

1. **Direct Firebase Upload** (Recommended for mobile apps):
   - Get signed upload URL: `GET /recordings/{session_id}/firebase-upload-url`
   - Upload directly to Firebase Storage
   - Automatic analysis triggered by Cloud Functions

2. **Backend Upload** (Alternative):
   - Upload through API: `POST /recordings/{session_id}/upload`
   - Backend handles Firebase Storage upload

## API Endpoints

### Authentication
- `POST /auth/register` - Register a new user
- `POST /auth/login` - Login and get access token
- `GET /users/me` - Get current user information

### Children Management
- `POST /children` - Add a new child
- `GET /children` - Get all children for current user
- `GET /children/{child_id}` - Get specific child information

### Recording Sessions
- `POST /recordings` - Create a new recording session
- `GET /recordings/{session_id}/firebase-upload-url` - Get Firebase upload URL (NEW)
- `POST /recordings/{session_id}/upload` - Upload audio file through backend
- `GET /recordings` - Get all user recordings
- `GET /children/{child_id}/recordings` - Get recordings for specific child

### Analysis
- `POST /recordings/{session_id}/analyze` - Analyze uploaded audio
- `GET /recordings/{session_id}/analysis` - Get analysis results

### Autism Assessment
- `POST /children/{child_id}/autism-assessment` - Generate autism risk assessment
- `GET /children/{child_id}/autism-assessments` - Get all assessments for child

### Firebase Webhooks (Internal)
- `POST /webhooks/firebase-upload` - Handle Firebase Storage upload events
- `POST /webhooks/firebase-analysis-trigger` - Trigger automatic analysis

## Setup Instructions

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Firebase Setup

**Important**: Firebase integration requires additional setup. See [FIREBASE_SETUP.md](FIREBASE_SETUP.md) for detailed instructions.

Quick setup:
1. Create a Firebase project
2. Enable Firebase Storage
3. Generate service account key
4. Configure environment variables

### 3. Environment Configuration

Copy `.env.example` to `.env` and update the values:

```bash
cp .env.example .env
```

Edit `.env` with your configuration:
- The `.env` file is excluded from version control. Each developer should create their own and never commit secrets.
- Set a secure `SECRET_KEY`
- Configure your database URL
- **Add Firebase configuration**:
  ```env
  FIREBASE_PROJECT_ID=your-project-id
  FIREBASE_STORAGE_BUCKET=your-project-id.appspot.com
  FIREBASE_SERVICE_ACCOUNT_PATH=./firebase-service-account.json
  ```

### 4. Deploy Firebase Cloud Functions (Optional but Recommended)

For automatic analysis triggering:

```bash
cd firebase_functions
npm install
firebase login
firebase init functions
firebase deploy --only functions
```

### 5. Run the Application

```bash
python start.py
```

The API will be available at `http://localhost:8080`

### 6. API Documentation

Once running, visit:
- Swagger UI: `http://localhost:8080/docs`
- ReDoc: `http://localhost:8080/redoc`

## Database Models

### User
- User authentication and profile information
- One-to-many relationship with children

### Child
- Child profile information (name, DOB, gender, etc.)
- Belongs to a user (parent)
- One-to-many relationship with recording sessions

### Recording Session
- Audio recording metadata
- Links to uploaded audio files
- Analysis status tracking

### Sound Analysis
- Individual sound segment analysis results
- Timestamp-based categorization
- Confidence scores for predictions

### Autism Assessment
- Risk assessment results
- Behavioral pattern analysis
- Recommendations and confidence levels

## Integrating Your ML Models

### Sound Classification Model

Replace the placeholder code in `ml/predictor.py`:

1. Update the `load_model()` method in `BabySoundAnalyzer` class
2. Implement your feature extraction in `extract_audio_features()`
3. Add your prediction logic in `predict_sound_category()`

### Autism Assessment Model

Update the `AutismAssessmentEngine` class:

1. Replace `load_model()` with your autism assessment model loading
2. Customize `calculate_autism_probability()` with your algorithm
3. Adjust behavioral pattern analysis as needed

**ML Model Weights:**
- The file `models/deep-infant.pth` (and any other `.pth` weights) is excluded from version control. You must obtain it from the maintainer or download from the appropriate source and place it in the `models/` directory manually.

## Audio File Support

The API supports common audio formats:
- WAV
- MP3
- M4A
- AAC

Audio files are stored in the `uploads/` directory with UUID-based filenames.

The `uploads/` directory and all audio files are excluded from version control via `.gitignore`. Do not commit any user data or recordings.

## Security Features

- JWT-based authentication
- Password hashing with bcrypt
- User-specific data isolation
- Input validation and sanitization

## Development

### Running Tests

```bash
# Add your test commands here
pytest
```

### Code Structure

```
babelly-backend/
├── app.py              # Main FastAPI application
├── db/
│   ├── models.py       # Database models
│   └── __init__.py
├── ml/
│   ├── predictor.py    # ML prediction functions
│   └── __init__.py
├── models/
│   ├── deep-infant.pth # ML model weights (not tracked in git, add manually)
├── uploads/            # Audio file storage
├── requirements.txt    # Python dependencies
├── .env.example        # Environment template
└── README.md           # This file
```

## Deployment

For production deployment:

1. Use a production WSGI server (gunicorn)
2. Set up a proper database (PostgreSQL recommended)
3. Configure file storage (AWS S3, etc.)
4. Set up proper logging and monitoring
5. Use environment variables for all secrets

## Version Control & .gitignore

This repository uses a comprehensive `.gitignore` to keep sensitive, temporary, and large files out of version control. Key exclusions include:

- Python cache and build artifacts: `__pycache__/`, `*.pyc`, `build/`, `dist/`, etc.
- Environment and secrets: `.env`, `.venv/`, `env/`, `firebase-service-account.json`
- Database files: `*.db`, `*.sqlite`, `*.sqlite3`
- Audio and uploads: `uploads/`, `audio_files/`, `recordings/`, `*.wav`
- IDE and OS files: `.vscode/`, `.idea/`, `.DS_Store`, `Thumbs.db`
- Logs and test artifacts: `*.log`, `logs/`, `.pytest_cache/`, `.coverage`, `.tox/`
- Documentation and notebooks: `docs/_build/`, `.ipynb_checkpoints`
- Node modules: `node_modules/`
- Temporary files: `*.tmp`, `*.temp`, `temp/`

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

[Add your license information here]
