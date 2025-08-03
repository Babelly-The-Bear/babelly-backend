"""
Model deployment script for Babelly Backend
Helps set up the trained PyTorch model for production use
"""

import os
import shutil
from pathlib import Path

def setup_model_directory():
    """Create models directory if it doesn't exist"""
    models_dir = Path("models")
    models_dir.mkdir(exist_ok=True)
    print(f"✓ Models directory ready: {models_dir.absolute()}")
    return models_dir

def check_model_file(models_dir: Path):
    """Check if the trained model file exists"""
    model_path = models_dir / "deep-infant.pth"
    
    if model_path.exists():
        print(f"✓ Model file found: {model_path}")
        
        # Check file size
        size_mb = model_path.stat().st_size / (1024 * 1024)
        print(f"  Model size: {size_mb:.2f} MB")
        
        return True
    else:
        print(f"❌ Model file not found: {model_path}")
        print("\nTo deploy your model:")
        print(f"1. Copy your trained 'deep-infant.pth' file to: {model_path}")
        print("2. Or update the MODEL_PATH in your .env file")
        return False

def copy_model_from_training(training_dir: str = None):
    """Copy model from training directory to models directory"""
    models_dir = setup_model_directory()
    
    if training_dir:
        source_model = Path(training_dir) / "deep-infant.pth"
        if source_model.exists():
            target_model = models_dir / "deep-infant.pth"
            shutil.copy2(source_model, target_model)
            print(f"✓ Model copied from {source_model} to {target_model}")
            return True
        else:
            print(f"❌ Model not found at {source_model}")
            return False
    else:
        print("No training directory specified")
        return False

def validate_model_compatibility():
    """Validate that the model can be loaded with the current setup"""
    try:
        # Try importing PyTorch
        import torch
        print("✓ PyTorch available")
        
        # Check if model file exists
        models_dir = Path("models")
        model_path = models_dir / "deep-infant.pth"
        
        if not model_path.exists():
            print("❌ Model file not found for validation")
            return False
        
        # Try to load the model architecture
        from ml.predictor import DeepInfantModel
        
        model = DeepInfantModel(num_classes=7)
        print("✓ Model architecture loaded")
        
        # Try to load the state dict
        device = torch.device('cpu')  # Use CPU for validation
        state_dict = torch.load(model_path, map_location=device)
        model.load_state_dict(state_dict)
        print("✓ Model weights loaded successfully")
        
        # Quick forward pass test
        model.eval()
        with torch.no_grad():
            # Create dummy input matching expected dimensions
            # (batch_size=1, channels=1, freq_bins=80, time_steps=~437)
            dummy_input = torch.randn(1, 1, 80, 437)
            output = model(dummy_input)
            print(f"✓ Model forward pass successful, output shape: {output.shape}")
            
            if output.shape[1] == 7:
                print("✓ Model output dimension matches expected 7 classes")
            else:
                print(f"⚠ Model output dimension {output.shape[1]} doesn't match expected 7 classes")
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Model validation error: {e}")
        return False

def main():
    """Main deployment function"""
    print("🍼 Babelly Model Deployment")
    print("=" * 40)
    
    # Setup directory
    models_dir = setup_model_directory()
    
    # Check if model exists
    model_exists = check_model_file(models_dir)
    
    if not model_exists:
        # Ask user if they want to copy from training directory
        training_dir = input("\nEnter path to your training directory (or press Enter to skip): ").strip()
        if training_dir:
            copy_model_from_training(training_dir)
            model_exists = check_model_file(models_dir)
    
    if model_exists:
        print("\n" + "=" * 40)
        print("Validating model compatibility...")
        if validate_model_compatibility():
            print("\n🎉 Model deployment successful!")
            print("\nYour model is ready to use with the backend API.")
            print("\nNext steps:")
            print("1. Make sure your .env file has the correct MODEL_PATH")
            print("2. Start the backend API: python start.py")
            print("3. Test with audio files through the API endpoints")
        else:
            print("\n❌ Model validation failed")
            print("Please check the model file and dependencies")
    else:
        print("\n❌ Model deployment incomplete")
        print("Please copy your trained model file to the models directory")

if __name__ == "__main__":
    main()
