# Firebase Integration Setup Guide

This guide will help you set up Firebase Storage integration for the Babelly Backend API.

## Prerequisites

1. A Firebase project (create one at [Firebase Console](https://console.firebase.google.com/))
2. Firebase CLI installed (`npm install -g firebase-tools`)
3. Google Cloud SDK (optional, for advanced configurations)

## Step 1: Firebase Project Setup

### 1.1 Create Firebase Project
1. Go to [Firebase Console](https://console.firebase.google.com/)
2. Click "Add project"
3. Enter project name (e.g., "babelly-app")
4. Enable Google Analytics (optional)
5. Create project

### 1.2 Enable Firebase Storage
1. In your Firebase project, go to "Storage"
2. Click "Get started"
3. Choose "Start in test mode" (we'll configure security rules later)
4. Choose a location for your storage bucket
5. Done

### 1.3 Generate Service Account Key
1. Go to Project Settings (gear icon) → Service accounts
2. Click "Generate new private key"
3. Download the JSON file
4. Save it as `firebase-service-account.json` in your project root
5. **Important**: Add this file to `.gitignore` to keep it secure

## Step 2: Backend Configuration

### 2.1 Environment Variables
Copy `.env.example` to `.env` and update:

```env
# Firebase Configuration
FIREBASE_PROJECT_ID=your-project-id
FIREBASE_STORAGE_BUCKET=your-project-id.appspot.com
FIREBASE_SERVICE_ACCOUNT_PATH=./firebase-service-account.json
```

### 2.2 Firebase Storage Security Rules
In Firebase Console → Storage → Rules, update the rules:

```javascript
rules_version = '2';
service firebase.storage {
  match /b/{bucket}/o {
    // Allow authenticated users to upload to their own folders
    match /audio_recordings/{userId}/{childId}/{fileName} {
      allow read, write: if request.auth != null && request.auth.uid == userId;
    }
    
    // Allow service account (your backend) to access all files
    match /{allPaths=**} {
      allow read, write: if request.auth.token.admin == true;
    }
  }
}
```

## Step 3: Cloud Functions Setup (Automatic Analysis)

### 3.1 Initialize Firebase Functions
```bash
cd firebase_functions
npm install
firebase login
firebase init functions
```

### 3.2 Update Environment Variables for Functions
```bash
firebase functions:config:set backend.api_url="https://your-backend-domain.com"
# For local development:
firebase functions:config:set backend.api_url="http://localhost:8080"
```

### 3.3 Update the Cloud Function
Edit `firebase_functions/index.js` and replace:
- `your-project-id.appspot.com` with your actual bucket name
- Update `BACKEND_API_URL` if needed

### 3.4 Deploy Cloud Functions
```bash
firebase deploy --only functions
```

## Step 4: File Upload Flow

### 4.1 Client-Side Upload (Android App)
Your Android app can upload files directly to Firebase Storage:

```javascript
// JavaScript example (adapt for Android)
const storage = firebase.storage();
const storageRef = storage.ref();

// Create file path: audio_recordings/{userId}/{childId}/{sessionId}.wav
const filePath = `audio_recordings/${userId}/${childId}/${sessionId}.wav`;
const fileRef = storageRef.child(filePath);

// Upload file
const uploadTask = fileRef.put(audioFile);

uploadTask.on('state_changed', 
  (snapshot) => {
    // Progress monitoring
    const progress = (snapshot.bytesTransferred / snapshot.totalBytes) * 100;
    console.log('Upload is ' + progress + '% done');
  }, 
  (error) => {
    // Handle upload error
    console.error('Upload failed:', error);
  }, 
  () => {
    // Upload completed successfully
    console.log('Upload successful');
    // The Cloud Function will automatically trigger analysis
  }
);
```

### 4.2 Backend Upload (Alternative)
Your Android app can also upload through the backend API:

```bash
POST /recordings/{session_id}/upload
Content-Type: multipart/form-data

file: [audio file]
```

## Step 5: Automatic Analysis Flow

When a file is uploaded to Firebase Storage:

1. **Cloud Function Triggered**: `onAudioUpload` function detects the upload
2. **Webhook Called**: Function calls `/webhooks/firebase-upload` on your backend
3. **Database Updated**: Backend updates the recording session with Firebase path
4. **Analysis Triggered**: Function calls `/webhooks/firebase-analysis-trigger`
5. **ML Processing**: Backend downloads file, runs analysis, saves results
6. **Cleanup**: Temporary files are cleaned up

## Step 6: Testing the Integration

### 6.1 Test File Upload
```bash
# Test direct upload to backend
curl -X POST "http://localhost:8080/recordings/{session_id}/upload" \
  -H "Authorization: Bearer {your_token}" \
  -F "file=@test_audio.wav"
```

### 6.2 Test Webhook Endpoints
```bash
# Test Firebase webhook
curl -X POST "http://localhost:8080/webhooks/firebase-upload" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "audio_recordings/user123/child456/session789.wav",
    "bucket": "your-project.appspot.com",
    "contentType": "audio/wav"
  }'

# Test analysis trigger
curl -X POST "http://localhost:8080/webhooks/firebase-analysis-trigger" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "session789"
  }'
```

## Step 7: Monitoring and Debugging

### 7.1 Firebase Console
- Monitor file uploads in Storage tab
- Check Cloud Function logs in Functions tab

### 7.2 Backend Logs
Your backend will log:
- File upload success/failure
- Firebase integration status
- Analysis results

### 7.3 Cloud Function Logs
```bash
firebase functions:log
```

## Step 8: Production Considerations

### 8.1 Security
- Use proper Firebase Security Rules
- Store service account key securely
- Use environment variables for all secrets

### 8.2 Performance
- Consider file size limits
- Implement proper error handling
- Monitor Cloud Function timeouts

### 8.3 Costs
- Monitor Firebase Storage usage
- Monitor Cloud Function invocations
- Consider cleanup policies for old files

## Troubleshooting

### Common Issues

1. **Firebase not initialized**
   - Check service account key path
   - Verify environment variables
   - Check Firebase project ID

2. **Upload fails**
   - Check file size limits
   - Verify storage bucket name
   - Check Firebase Security Rules

3. **Cloud Function not triggering**
   - Verify function deployment
   - Check function logs
   - Test webhook endpoints manually

4. **Analysis not working**
   - Check ML model integration
   - Verify file download from Firebase
   - Check temporary file cleanup

### Support
- Firebase Documentation: https://firebase.google.com/docs
- Cloud Functions: https://firebase.google.com/docs/functions
- Storage: https://firebase.google.com/docs/storage
