"""
Sample test file for Babelly Backend API
Run with: python test_api.py
"""

import requests
import json
from datetime import datetime
import time

BASE_URL = "http://localhost:8080"

def test_user_registration_and_login():
    """Test user registration and login flow."""
    print("Testing user registration and login...")
    
    # Register a new user
    user_data = {
        "email": "test@example.com",
        "username": "testuser",
        "password": "testpassword123",
        "full_name": "Test User"
    }
    
    response = requests.post(f"{BASE_URL}/auth/register", json=user_data)
    if response.status_code == 201 or response.status_code == 200:
        print("✓ User registration successful")
    else:
        print(f"✗ User registration failed: {response.text}")
        return None
    
    # Login
    login_data = {
        "email": "test@example.com",
        "password": "testpassword123"
    }
    
    response = requests.post(f"{BASE_URL}/auth/login", json=login_data)
    if response.status_code == 200:
        token = response.json()["access_token"]
        print("✓ Login successful")
        return token
    else:
        print(f"✗ Login failed: {response.text}")
        return None

def test_child_management(token):
    """Test child creation and retrieval."""
    print("Testing child management...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create a child
    child_data = {
        "name": "Test Baby",
        "date_of_birth": "2023-01-01T00:00:00",
        "gender": "male",
        "weight_at_birth": 3.5,
        "height_at_birth": 50.0,
        "notes": "Test baby for API testing"
    }
    
    response = requests.post(f"{BASE_URL}/children", json=child_data, headers=headers)
    if response.status_code == 200:
        child = response.json()
        print("✓ Child creation successful")
        return child["id"]
    else:
        print(f"✗ Child creation failed: {response.text}")
        return None

def test_recording_session(token, child_id):
    """Test recording session creation."""
    print("Testing recording session creation...")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create recording session
    session_data = {
        "child_id": child_id,
        "session_name": "Test Recording Session",
        "notes": "Test session for API testing"
    }
    
    response = requests.post(f"{BASE_URL}/recordings", json=session_data, headers=headers)
    if response.status_code == 200:
        session = response.json()
        print("✓ Recording session creation successful")
        return session["id"]
    else:
        print(f"✗ Recording session creation failed: {response.text}")
        return None

def test_full_workflow():
    """Test the complete API workflow."""
    print("🍼 Testing Babelly Backend API")
    print("=" * 50)
    
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/")
        if response.status_code != 200:
            print("❌ Server not responding. Make sure the API is running on localhost:8080")
            return
        print("✓ Server is running")
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to server. Make sure the API is running on localhost:8080")
        return
    
    # Test user flow
    token = test_user_registration_and_login()
    if not token:
        return
    
    # Test child management
    child_id = test_child_management(token)
    if not child_id:
        return
    
    # Test recording session
    session_id = test_recording_session(token, child_id)
    if not session_id:
        return
    
    print("=" * 50)
    print("🎉 All basic tests passed!")
    print("\nNext steps:")
    print("1. Upload an audio file to test the analysis")
    print("2. Run analysis on the uploaded file")
    print("3. Generate autism assessment")
    print("\nAPI Documentation: http://localhost:8080/docs")

if __name__ == "__main__":
    test_full_workflow()
