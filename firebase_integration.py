"""
Firebase integration module for Babelly Backend API
Handles Firebase Storage for audio files and Cloud Functions integration
"""

import os
import json
import tempfile
from typing import Optional, Dict, Any
from pathlib import Path
import firebase_admin
from firebase_admin import credentials, storage, firestore
from google.cloud import storage as gcs
from google.cloud.exceptions import NotFound
import requests
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class FirebaseManager:
    """
    Manages Firebase Storage integration for audio files
    """
    
    def __init__(self):
        self.app = None
        self.storage_bucket = None
        self.firestore_client = None
        self.initialized = False
        self.bucket_name = os.getenv("FIREBASE_STORAGE_BUCKET")
        self.project_id = os.getenv("FIREBASE_PROJECT_ID")
        
        # Initialize Firebase
        self.initialize_firebase()
    
    def initialize_firebase(self):
        """Initialize Firebase Admin SDK"""
        try:
            # Check if Firebase is already initialized
            if firebase_admin._DEFAULT_APP_NAME in firebase_admin._apps:
                self.app = firebase_admin.get_app()
                logger.info("Using existing Firebase app")
            else:
                # Initialize with service account key
                service_account_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH")
                if service_account_path and os.path.exists(service_account_path):
                    cred = credentials.Certificate(service_account_path)
                    self.app = firebase_admin.initialize_app(cred, {
                        'storageBucket': self.bucket_name,
                        'projectId': self.project_id
                    })
                    logger.info("Firebase initialized with service account")
                else:
                    # Try to initialize with default credentials (for Google Cloud deployment)
                    self.app = firebase_admin.initialize_app()
                    logger.info("Firebase initialized with default credentials")
            
            # Get storage bucket and Firestore client
            if self.bucket_name:
                self.storage_bucket = storage.bucket(self.bucket_name)
                logger.info(f"Connected to Firebase Storage bucket: {self.bucket_name}")
            
            self.firestore_client = firestore.client()
            self.initialized = True
            
        except Exception as e:
            logger.error(f"Failed to initialize Firebase: {e}")
            self.initialized = False
    
    def upload_audio_file(self, file_path: str, session_id: str, user_id: str, child_id: str) -> Optional[Dict[str, Any]]:
        """
        Upload audio file to Firebase Storage
        
        Args:
            file_path: Local path to the audio file
            session_id: Recording session ID
            user_id: User ID for organizing files
            child_id: Child ID for organizing files
            
        Returns:
            Dict containing file metadata or None if failed
        """
        if not self.initialized or not self.storage_bucket:
            logger.error("Firebase not initialized or storage bucket not available")
            return None
        
        try:
            # Create organized path in Firebase Storage
            file_extension = Path(file_path).suffix
            firebase_path = f"audio_recordings/{user_id}/{child_id}/{session_id}{file_extension}"
            
            # Upload file to Firebase Storage
            blob = self.storage_bucket.blob(firebase_path)
            
            # Set metadata
            metadata = {
                'session_id': session_id,
                'user_id': user_id,
                'child_id': child_id,
                'uploaded_at': datetime.utcnow().isoformat(),
                'content_type': 'audio/wav'  # Adjust based on file type
            }
            blob.metadata = metadata
            
            # Upload the file
            with open(file_path, 'rb') as file_obj:
                blob.upload_from_file(file_obj, content_type='audio/wav')
            
            # Make the file publicly accessible with signed URL (optional)
            # You can also make it private and generate signed URLs when needed
            
            # Get download URL (this will be a signed URL valid for a certain time)
            download_url = blob.generate_signed_url(
                version="v4",
                expiration=timedelta(days=7),  # 7 days maximum (Firebase limit)
                method="GET"
            )
            
            file_info = {
                'firebase_path': firebase_path,
                'download_url': download_url,
                'size': blob.size,
                'metadata': metadata,
                'uploaded_at': metadata['uploaded_at']
            }
            
            logger.info(f"Successfully uploaded file to Firebase: {firebase_path}")
            return file_info
            
        except Exception as e:
            logger.error(f"Failed to upload file to Firebase: {e}")
            return None
    
    def download_audio_file(self, firebase_path: str, local_path: Optional[str] = None) -> Optional[str]:
        """
        Download audio file from Firebase Storage
        
        Args:
            firebase_path: Path to file in Firebase Storage
            local_path: Local path to save file (optional, will create temp file if not provided)
            
        Returns:
            Local file path or None if failed
        """
        if not self.initialized or not self.storage_bucket:
            logger.error("Firebase not initialized or storage bucket not available")
            return None
        
        try:
            blob = self.storage_bucket.blob(firebase_path)
            
            if not blob.exists():
                logger.error(f"File not found in Firebase Storage: {firebase_path}")
                return None
            
            # Create local path if not provided
            if not local_path:
                suffix = Path(firebase_path).suffix
                temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                local_path = temp_file.name
                temp_file.close()
            
            # Download the file
            blob.download_to_filename(local_path)
            
            logger.info(f"Successfully downloaded file from Firebase: {firebase_path} -> {local_path}")
            return local_path
            
        except Exception as e:
            logger.error(f"Failed to download file from Firebase: {e}")
            return None
    
    def delete_audio_file(self, firebase_path: str) -> bool:
        """
        Delete audio file from Firebase Storage
        
        Args:
            firebase_path: Path to file in Firebase Storage
            
        Returns:
            True if successful, False otherwise
        """
        if not self.initialized or not self.storage_bucket:
            logger.error("Firebase not initialized or storage bucket not available")
            return False
        
        try:
            blob = self.storage_bucket.blob(firebase_path)
            blob.delete()
            
            logger.info(f"Successfully deleted file from Firebase: {firebase_path}")
            return True
            
        except NotFound:
            logger.warning(f"File not found for deletion: {firebase_path}")
            return True  # Consider it successful if file doesn't exist
        except Exception as e:
            logger.error(f"Failed to delete file from Firebase: {e}")
            return False
    
    def get_file_metadata(self, firebase_path: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for a file in Firebase Storage
        
        Args:
            firebase_path: Path to file in Firebase Storage
            
        Returns:
            File metadata dict or None if failed
        """
        if not self.initialized or not self.storage_bucket:
            return None
        
        try:
            blob = self.storage_bucket.blob(firebase_path)
            
            if not blob.exists():
                return None
            
            # Reload to get latest metadata
            blob.reload()
            
            return {
                'name': blob.name,
                'size': blob.size,
                'content_type': blob.content_type,
                'created': blob.time_created.isoformat() if blob.time_created else None,
                'updated': blob.updated.isoformat() if blob.updated else None,
                'metadata': blob.metadata or {}
            }
            
        except Exception as e:
            logger.error(f"Failed to get file metadata: {e}")
            return None
    
    def create_webhook_document(self, session_id: str, webhook_data: Dict[str, Any]) -> bool:
        """
        Create a document in Firestore to track webhook events
        
        Args:
            session_id: Recording session ID
            webhook_data: Data from the webhook
            
        Returns:
            True if successful, False otherwise
        """
        if not self.initialized or not self.firestore_client:
            return False
        
        try:
            doc_ref = self.firestore_client.collection('upload_events').document(session_id)
            doc_ref.set({
                'session_id': session_id,
                'event_data': webhook_data,
                'processed': False,
                'created_at': firestore.SERVER_TIMESTAMP, # type: ignore
                'processed_at': None
            })
            
            logger.info(f"Created webhook document for session: {session_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create webhook document: {e}")
            return False
    
    def mark_webhook_processed(self, session_id: str) -> bool:
        """
        Mark a webhook event as processed
        
        Args:
            session_id: Recording session ID
            
        Returns:
            True if successful, False otherwise
        """
        if not self.initialized or not self.firestore_client:
            return False
        
        try:
            doc_ref = self.firestore_client.collection('upload_events').document(session_id)
            doc_ref.update({
                'processed': True,
                'processed_at': firestore.SERVER_TIMESTAMP # type: ignore
            })
            
            logger.info(f"Marked webhook as processed for session: {session_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to mark webhook as processed: {e}")
            return False

# Global Firebase manager instance
firebase_manager = FirebaseManager()

def get_firebase_manager() -> FirebaseManager:
    """Get the global Firebase manager instance"""
    return firebase_manager

def calculate_audio_duration(file_path: str) -> float:
    """
    Calculate audio file duration using librosa
    
    Args:
        file_path: Path to audio file
        
    Returns:
        Duration in seconds
    """
    try:
        import librosa
        y, sr = librosa.load(file_path, sr=None)
        duration = len(y) / sr
        return float(duration)
    except Exception as e:
        logger.error(f"Failed to calculate audio duration: {e}")
        return 0.0
