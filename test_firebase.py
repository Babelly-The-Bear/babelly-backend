"""
Firebase Configuration Test Script
Tests your Firebase setup and shows you how to manually add files
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_firebase_configuration():
    """Test Firebase configuration and connectivity"""
    print("🔥 Firebase Configuration Test")
    print("=" * 50)
    
    # Check environment variables
    print("1. Checking environment variables...")
    project_id = os.getenv("FIREBASE_PROJECT_ID")
    storage_bucket = os.getenv("FIREBASE_STORAGE_BUCKET")
    service_account_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH")
    
    print(f"   Project ID: {project_id}")
    print(f"   Storage Bucket: {storage_bucket}")
    print(f"   Service Account Path: {service_account_path}")
    
    if not project_id:
        print("   ❌ FIREBASE_PROJECT_ID not set")
        return False
    
    if not storage_bucket:
        print("   ❌ FIREBASE_STORAGE_BUCKET not set")
        return False
    
    if not service_account_path:
        print("   ❌ FIREBASE_SERVICE_ACCOUNT_PATH not set")
        return False
    
    print("   ✅ Environment variables configured")
    
    # Check service account file
    print("\n2. Checking service account file...")
    service_account_file = Path(service_account_path)
    
    if not service_account_file.exists():
        print(f"   ❌ Service account file not found: {service_account_path}")
        return False
    
    try:
        import json
        with open(service_account_file, 'r') as f:
            service_account_data = json.load(f)
        
        print(f"   ✅ Service account file found")
        print(f"   Project ID in file: {service_account_data.get('project_id', 'N/A')}")
        print(f"   Client email: {service_account_data.get('client_email', 'N/A')}")
        
        if service_account_data.get('project_id') != project_id:
            print(f"   ⚠️  Warning: Project ID mismatch!")
            print(f"      .env: {project_id}")
            print(f"      Service account: {service_account_data.get('project_id')}")
    
    except json.JSONDecodeError:
        print("   ❌ Invalid JSON in service account file")
        return False
    
    # Test Firebase initialization
    print("\n3. Testing Firebase initialization...")
    try:
        from firebase_integration import FirebaseManager
        
        firebase_manager = FirebaseManager()
        
        if firebase_manager.initialized:
            print("   ✅ Firebase initialized successfully")
            
            if firebase_manager.storage_bucket:
                print("   ✅ Storage bucket connected")
                
                # Test bucket access
                try:
                    # List a few files (if any)
                    blobs = list(firebase_manager.storage_bucket.list_blobs(max_results=5))
                    print(f"   ✅ Can access bucket (found {len(blobs)} files)")
                    
                    if blobs:
                        print("   📁 Sample files in bucket:")
                        for blob in blobs[:3]:
                            print(f"      - {blob.name}")
                except Exception as e:
                    print(f"   ⚠️  Bucket accessible but can't list files: {e}")
            else:
                print("   ❌ Storage bucket not connected")
                return False
        else:
            print("   ❌ Firebase initialization failed")
            return False
    
    except ImportError as e:
        print(f"   ❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"   ❌ Firebase error: {e}")
        return False
    
    print("\n🎉 Firebase is properly configured!")
    return True

def test_file_upload():
    """Test uploading a file to Firebase"""
    print("\n" + "=" * 50)
    print("4. Testing file upload...")
    
    try:
        from firebase_integration import FirebaseManager
        
        firebase_manager = FirebaseManager()
        
        if not firebase_manager.initialized:
            print("   ❌ Firebase not initialized")
            return False
        
        # Find a test audio file
        test_files = ["autism.wav", "burping.wav", "tired.wav"]
        test_file = None
        
        for filename in test_files:
            if Path(filename).exists():
                test_file = filename
                break
        
        if not test_file:
            print("   ⚠️  No test audio files found")
            print("   Create a small test file to upload:")
            print("   1. Record a short audio file")
            print("   2. Save it as 'test.wav' in the project directory")
            return False
        
        print(f"   📁 Using test file: {test_file}")
        
        # Upload test file
        upload_result = firebase_manager.upload_audio_file(
            file_path=test_file,
            session_id="test_session_123",
            user_id="test_user",
            child_id="test_child"
        )
        
        if upload_result:
            print("   ✅ File uploaded successfully!")
            print(f"   Firebase path: {upload_result['firebase_path']}")
            print(f"   File size: {upload_result['size']} bytes")
            print(f"   Download URL: {upload_result['download_url'][:80]}...")
            
            # Test download
            print("\n5. Testing file download...")
            downloaded_path = firebase_manager.download_audio_file(upload_result['firebase_path'])
            
            if downloaded_path and Path(downloaded_path).exists():
                print("   ✅ File downloaded successfully!")
                print(f"   Downloaded to: {downloaded_path}")
                
                # Clean up
                Path(downloaded_path).unlink()
                print("   🗑️  Temporary file cleaned up")
            else:
                print("   ❌ File download failed")
        else:
            print("   ❌ File upload failed")
            return False
    
    except Exception as e:
        print(f"   ❌ Upload test failed: {e}")
        return False
    
    return True

def show_manual_upload_instructions():
    """Show instructions for manually adding files to Firebase"""
    print("\n" + "=" * 50)
    print("📋 Manual File Upload Instructions")
    print("=" * 50)
    
    project_id = os.getenv("FIREBASE_PROJECT_ID")
    storage_bucket = os.getenv("FIREBASE_STORAGE_BUCKET")
    
    print(f"""
To manually add files to your Firebase Storage:

🌐 Method 1: Firebase Console (Web)
1. Go to: https://console.firebase.google.com/project/{project_id}/storage
2. Click on your storage bucket: {storage_bucket}
3. Click "Upload file" or "Upload folder"
4. Select your audio files
5. Files will be uploaded to the root directory

📁 Recommended folder structure:
   audio_recordings/
   ├── [user_id]/
   │   ├── [child_id]/
   │   │   ├── [session_id].wav
   │   │   └── [session_id].mp3
   
💻 Method 2: Firebase CLI
1. Install Firebase CLI: npm install -g firebase-tools
2. Login: firebase login
3. Deploy files: firebase storage:upload local-file.wav gs://{storage_bucket}/path/file.wav

🔧 Method 3: Google Cloud Console
1. Go to: https://console.cloud.google.com/storage/browser
2. Select project: {project_id}
3. Browse to your bucket: {storage_bucket}
4. Upload files directly

⚡ Method 4: Use the API endpoints
Your backend provides these endpoints for file upload:
- POST /recordings/{{session_id}}/upload (direct backend upload)
- GET /recordings/{{session_id}}/firebase-upload-url (get signed URL for direct Firebase upload)

🔐 Permissions:
Your service account should have these roles:
- Storage Object Admin (or Storage Object Creator + Storage Object Viewer)
- Firebase Admin SDK Administrator Service Agent
""")

def main():
    """Main test function"""
    print("🍼 Babelly Firebase Configuration Test")
    print("Testing your Firebase setup...\n")
    
    # Test configuration
    config_ok = test_firebase_configuration()
    
    if config_ok:
        # Test file operations
        upload_ok = test_file_upload()
        
        if upload_ok:
            print("\n🎉 All tests passed! Your Firebase is ready to use.")
        else:
            print("\n⚠️  Configuration OK, but file operations failed.")
            print("Check your Firebase Storage permissions.")
    else:
        print("\n❌ Firebase configuration issues found.")
        print("Please fix the configuration before proceeding.")
    
    # Show manual upload instructions
    show_manual_upload_instructions()
    
    print("\n" + "=" * 50)
    print("✨ Test completed!")

if __name__ == "__main__":
    main()
