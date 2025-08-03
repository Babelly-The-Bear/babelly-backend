#!/usr/bin/env python3
"""
Startup script for Babelly Backend API
"""

import os
import sys
import subprocess
from pathlib import Path

def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 or higher is required")
        return False
    print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor} detected")
    return True

def check_virtual_environment():
    """Check if running in virtual environment"""
    if hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("✓ Virtual environment detected")
        return True
    else:
        print("⚠ Not running in virtual environment (recommended)")
        return False

def check_requirements():
    """Check if all required packages are installed."""
    required_packages = [
        ('fastapi', 'fastapi'),
        ('sqlmodel', 'sqlmodel'),
        ('uvicorn', 'uvicorn'),
        ('passlib', 'passlib'),
        ('jose', 'python-jose'),
        ('librosa', 'librosa'),
        ('numpy', 'numpy'),
        ('torch', 'torch'),
        ('firebase_admin', 'firebase-admin'),
        ('psycopg2', 'psycopg2-binary'),  # PostgreSQL adapter
        ('dotenv', 'python-dotenv'),  # Environment variables
        ('tzdata', 'tzdata')  # Windows timezone data
    ]
    
    missing_packages = []
    
    for import_name, package_name in required_packages:
        try:
            if import_name == 'tzdata':
                # tzdata is a special case - we just need to check if it's installed
                import tzdata
            else:
                __import__(import_name)
            print(f"✓ {package_name}")
        except ImportError:
            print(f"❌ {package_name}")
            missing_packages.append(package_name)
    
    if missing_packages:
        print(f"\nMissing packages: {', '.join(missing_packages)}")
        response = input("Install missing packages? (y/n): ").lower()
        if response == 'y':
            return install_dependencies(missing_packages)
        else:
            print("❌ Cannot start without required dependencies")
            return False
    
    return True

def install_dependencies(missing_packages):
    """Install missing dependencies"""
    print(f"Installing {len(missing_packages)} missing packages...")
    
    # Special handling for PyTorch
    if 'torch' in missing_packages:
        print("Installing PyTorch (CPU version)...")
        try:
            subprocess.run([
                sys.executable, '-m', 'pip', 'install', 
                'torch', 'torchvision', 'torchaudio', '--index-url', 'https://download.pytorch.org/whl/cpu'
            ], check=True)
            missing_packages.remove('torch')
            print("✓ PyTorch installed")
        except subprocess.CalledProcessError:
            print("❌ Failed to install PyTorch")
            return False
    
    # Install other packages
    if missing_packages:
        try:
            subprocess.run([
                sys.executable, '-m', 'pip', 'install'
            ] + missing_packages, check=True)
            print("✓ Dependencies installed")
            return True
        except subprocess.CalledProcessError:
            print("❌ Failed to install dependencies")
            return False
    
    return True

def check_environment():
    """Check environment configuration."""
    env_file = Path(".env")
    if not env_file.exists():
        print("❌ .env file not found")
        print("Creating .env from template...")
        
        # Copy from .env.example if it exists
        env_example = Path('.env.example')
        if env_example.exists():
            with open(env_example, 'r') as src, open(env_file, 'w') as dst:
                dst.write(src.read())
            print("✓ .env file created from template")
        else:
            # Create basic .env file
            with open(env_file, 'w') as f:
                f.write("""# Babelly Backend Configuration
DATABASE_URL=sqlite:///./babelly.db
SECRET_KEY=your-secret-key-here-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080

# Firebase Configuration (optional)
FIREBASE_CREDENTIALS_PATH=firebase-credentials.json
FIREBASE_STORAGE_BUCKET=your-project.appspot.com

# ML Model Configuration
MODEL_PATH=models/deep-infant.pth
""")
            print("✓ Basic .env file created")
        
        print("⚠ Please update the .env file with your actual configuration")
        return False
    else:
        print("✓ Environment file found")
        
        # Check if DATABASE_URL is configured
        try:
            from dotenv import load_dotenv
            load_dotenv()
            db_url = os.getenv('DATABASE_URL')
            if db_url and 'postgresql://' in db_url:
                print("✓ PostgreSQL database configured")
            elif db_url and 'sqlite://' in db_url:
                print("✓ SQLite database configured")
            else:
                print("⚠ Database URL not properly configured")
        except ImportError:
            # dotenv not available, skip this check
            pass
        
        return True

def check_model_file():
    """Check if ML model file exists"""
    # Read MODEL_PATH from .env if available
    model_path = "models/deep-infant.pth"  # default
    
    env_file = Path('.env')
    if env_file.exists():
        with open(env_file, 'r') as f:
            for line in f:
                if line.startswith('MODEL_PATH='):
                    model_path = line.split('=', 1)[1].strip()
                    break
    
    model_file = Path(model_path)
    if model_file.exists():
        print(f"✓ Model file found: {model_file}")
        return True
    else:
        print(f"❌ Model file not found: {model_file}")
        print("Run 'python deploy_model.py' to set up your trained model")
        return False

def create_directories():
    """Create necessary directories."""
    directories = ["uploads", "models"]
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✓ Directory created/verified: {directory}")

def main():
    """Main startup function."""
    print("🍼 Starting Babelly Backend API...")
    print("=" * 50)
    
    # Check requirements
    if not check_requirements():
        sys.exit(1)
    
    # Check environment
    check_environment()
    
    # Create directories
    create_directories()
    
    print("=" * 50)
    print("🚀 Starting server...")
    
    # Import and run the app
    try:
        import uvicorn
        uvicorn.run(
            "app:app", 
            host="0.0.0.0", 
            port=8080, 
            reload=True,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n👋 Server stopped by user")
    except Exception as e:
        print(f"❌ Server error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
