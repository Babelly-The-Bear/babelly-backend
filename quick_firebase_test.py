"""
Quick Firebase Upload Test
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

print("Environment variables:")
print(f"FIREBASE_PROJECT_ID: {os.getenv('FIREBASE_PROJECT_ID')}")
print(f"FIREBASE_STORAGE_BUCKET: {os.getenv('FIREBASE_STORAGE_BUCKET')}")
print(f"FIREBASE_SERVICE_ACCOUNT_PATH: {os.getenv('FIREBASE_SERVICE_ACCOUNT_PATH')}")

service_account_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH")
print(f"Service account file exists: {os.path.exists(service_account_path) if service_account_path else False}")

# Test Firebase manager
try:
    from firebase_integration import FirebaseManager
    
    print("\nInitializing Firebase...")
    firebase_manager = FirebaseManager()
    
    print(f"Firebase initialized: {firebase_manager.initialized}")
    print(f"Storage bucket available: {firebase_manager.storage_bucket is not None}")
    
    if firebase_manager.initialized:
        # Test upload
        if os.path.exists('autism.wav'):
            print("\nTesting upload...")
            result = firebase_manager.upload_audio_file(
                'autism.wav', 
                'test_session_789', 
                'test_user_456', 
                'test_child_123'
            )
            
            if result:
                print("✅ Upload successful!")
                print(f"Firebase path: {result['firebase_path']}")
                print(f"File size: {result['size']} bytes")
            else:
                print("❌ Upload failed")
        else:
            print("No test file found (autism.wav)")
    else:
        print("❌ Firebase not initialized")
        
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
