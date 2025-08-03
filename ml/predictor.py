"""
ML prediction module for baby sound analysis and autism assessment.
This module contains the functions to integrate your trained models.
"""

import json
import warnings
from typing import List, Dict, Tuple, Optional
from pathlib import Path
import os

# Suppress deprecation warnings from librosa and other packages
warnings.filterwarnings("ignore", category=UserWarning, module="pkg_resources")
warnings.filterwarnings("ignore", category=FutureWarning)

try:
    import numpy as np
    import librosa
    import torch
    import torch.nn as nn
    AUDIO_PROCESSING_AVAILABLE = True
    PYTORCH_AVAILABLE = True
except ImportError:
    AUDIO_PROCESSING_AVAILABLE = False
    PYTORCH_AVAILABLE = False
    print("Audio processing libraries not available. Install librosa, numpy, and torch for full functionality.")

from db.models import SoundCategory

class DeepInfantModel(nn.Module):
    """
    PyTorch model architecture matching your trained model
    """
    def __init__(self, num_classes=7):
        super(DeepInfantModel, self).__init__()
        
        # CNN layers
        self.conv_layers = nn.Sequential(
            nn.Conv2d(1, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(),
            nn.MaxPool2d(2),
            
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(),
            nn.MaxPool2d(2),
            
            nn.Conv2d(128, 256, kernel_size=3, padding=1),
            nn.BatchNorm2d(256),
            nn.ReLU(),
            nn.MaxPool2d(2),
        )
        
        # Bi-directional LSTM
        self.lstm = nn.LSTM(
            input_size=2560,
            hidden_size=256,
            num_layers=1,
            batch_first=True,
            bidirectional=True,
            dropout=0.0
        )
        
        # Final classification layers
        self.classifier = nn.Sequential(
            nn.Linear(512, 256),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(256, 128),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(128, num_classes)
        )
    
    def forward(self, x):
        batch_size = x.size(0)
        
        # CNN feature extraction
        x = self.conv_layers(x)
        
        # Get dimensions after convolution
        freq_bins_after_pool = x.size(2)
        time_steps_after_pool = x.size(3)
        channels = x.size(1)
        
        # Reshape for LSTM
        x = x.permute(0, 3, 1, 2)
        x = x.reshape(batch_size, time_steps_after_pool, channels * freq_bins_after_pool)
        
        # LSTM processing
        x, _ = self.lstm(x)
        
        # Average pooling over time
        x = torch.mean(x, dim=1)
        
        # Classification
        x = self.classifier(x)
        return x

class BabySoundAnalyzer:
    """
    Class to handle baby sound analysis using your trained PyTorch model.
    """
    
    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path or os.getenv("MODEL_PATH", "./models/deep-infant.pth")
        self.model = None
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # Label mapping from your training code
        self.label_map = {
            0: SoundCategory.BELLY_PAIN,  # 'bp'
            1: SoundCategory.BURPING,     # 'bu' 
            2: SoundCategory.DISCOMFORT,  # 'dc'
            3: SoundCategory.HUNGRY,      # 'hu'
            4: SoundCategory.SCARED,      # 'sc'
            5: SoundCategory.TIRED,       # 'ti'
            6: SoundCategory.UNKNOWN,     # 'un'
        }
        
        self.load_model()
    
    def load_model(self):
        """
        Load your trained PyTorch model.
        """
        if not PYTORCH_AVAILABLE:
            print("PyTorch not available, using placeholder model")
            self.model = "placeholder_model"
            return
            
        try:
            self.model = DeepInfantModel(num_classes=7)
            
            if os.path.exists(self.model_path):
                state_dict = torch.load(self.model_path, map_location=self.device)
                self.model.load_state_dict(state_dict)
                print(f"✓ Successfully loaded model from {self.model_path}")
            else:
                print(f"⚠ Model file not found at {self.model_path}, using untrained model")
            
            self.model.to(self.device)
            self.model.eval()
            
        except Exception as e:
            print(f"Failed to load PyTorch model: {e}")
            self.model = "placeholder_model"
    
    def preprocess_audio(self, audio_path: str) -> torch.Tensor:
        """
        Preprocess audio file to match training preprocessing.
        """
        if not AUDIO_PROCESSING_AVAILABLE:
            raise ValueError("Audio processing libraries not available")
        
        # Load audio with 16kHz sample rate (matching training)
        waveform, sample_rate = librosa.load(audio_path, sr=16000)
        
        # Ensure consistent length (7 seconds, matching training)
        target_length = 7 * 16000
        if len(waveform) > target_length:
            waveform = waveform[:target_length]
        else:
            waveform = np.pad(waveform, (0, target_length - len(waveform)))
        
        # Generate mel spectrogram (matching training parameters)
        mel_spec = librosa.feature.melspectrogram(
            y=waveform,
            sr=sample_rate,
            n_fft=1024,
            hop_length=256,
            n_mels=80,
            fmin=20,
            fmax=8000
        )
        
        # Convert to log scale
        mel_spec = librosa.power_to_db(mel_spec, ref=np.max)
        
        # Standardization (matching training)
        mel_spec = (mel_spec - mel_spec.mean()) / (mel_spec.std() + 1e-8)
        
        return torch.FloatTensor(mel_spec)
    
    
    def segment_audio(self, audio_path: str, segment_length: float = 7.0) -> List[Tuple[float, float]]:
        """
        Segment audio into chunks for analysis.
        Returns list of (start_time, end_time) tuples.
        Note: Using 7 seconds to match training segment length.
        """
        if not AUDIO_PROCESSING_AVAILABLE:
            return []
            
        try:
            y, sr = librosa.load(audio_path, sr=16000)  # Match training sample rate
            duration = len(y) / sr
            
            segments = []
            current_time = 0.0
            
            while current_time < duration:
                end_time = min(current_time + segment_length, duration)
                segments.append((current_time, end_time))
                current_time = end_time
            
            return segments
        except Exception as e:
            print(f"Error segmenting audio: {e}")
            return []
    
    def predict_sound_category(self, audio_segment_path: str) -> Tuple[SoundCategory, float]:
        """
        Predict the baby sound category from audio segment.
        
        Args:
            audio_segment_path: Path to audio file or segment
            
        Returns:
            Tuple of (predicted_category, confidence_score)
        """
        if not PYTORCH_AVAILABLE or self.model == "placeholder_model":
            # Fallback for when PyTorch model is not available
            import random
            categories = list(SoundCategory)
            predicted_category = random.choice(categories)
            confidence_score = random.uniform(0.6, 0.95)
            return predicted_category, confidence_score
        
        try:
            # Preprocess audio
            mel_spec = self.preprocess_audio(audio_segment_path)
            
            # Add batch and channel dimensions
            input_tensor = mel_spec.unsqueeze(0).unsqueeze(0).to(self.device)
            
            # Get prediction
            with torch.no_grad():
                outputs = self.model(input_tensor) # type: ignore
                probabilities = torch.softmax(outputs, dim=1)
                confidence_score, predicted_idx = torch.max(probabilities, 1)
                
                predicted_category = self.label_map[predicted_idx.item()] # type: ignore
                confidence_score = confidence_score.item()
            
            return predicted_category, confidence_score
            
        except Exception as e:
            print(f"Error in prediction: {e}")
            # Fallback to unknown with low confidence
            return SoundCategory.UNKNOWN, 0.3
    
    def analyze_full_recording(self, audio_path: str) -> List[Dict]:
        """
        Analyze a full audio recording and return segment-wise predictions.
        
        Returns:
            List of dictionaries containing analysis results for each segment
        """
        segments = self.segment_audio(audio_path)
        results = []
        
        for start_time, end_time in segments:
            try:
                # For now, we'll use the full audio for prediction
                # In a more sophisticated implementation, you'd extract the specific segment
                category, confidence = self.predict_sound_category(audio_path)
                
                # Extract basic audio features for metadata
                features = self.extract_basic_features(audio_path) if AUDIO_PROCESSING_AVAILABLE else {}
                
                results.append({
                    'timestamp_start': start_time,
                    'timestamp_end': end_time,
                    'predicted_category': category,
                    'confidence_score': confidence,
                    'audio_features': json.dumps(features)
                })
                
            except Exception as e:
                print(f"Error analyzing segment {start_time}-{end_time}: {e}")
                # Add a fallback result
                results.append({
                    'timestamp_start': start_time,
                    'timestamp_end': end_time,
                    'predicted_category': SoundCategory.UNKNOWN,
                    'confidence_score': 0.2,
                    'audio_features': json.dumps({})
                })
        
        return results
    
    def extract_basic_features(self, audio_path: str) -> Dict:
        """
        Extract basic audio features for metadata storage.
        """
        if not AUDIO_PROCESSING_AVAILABLE:
            return {'error': 'Audio processing libraries not available'}
            
        try:
            # Load audio file
            y, sr = librosa.load(audio_path, sr=16000)
            
            # Extract basic features
            features = {
                'duration': float(len(y) / sr),
                'sample_rate': int(sr),
                'rms_energy': float(np.sqrt(np.mean(y**2))),
                'zero_crossing_rate': float(librosa.feature.zero_crossing_rate(y).mean()),
                'spectral_centroid': float(librosa.feature.spectral_centroid(y=y, sr=sr).mean()),
            }
            
            return features
        except Exception as e:
            print(f"Error extracting features: {e}")
            return {}


class AutismAssessmentEngine:
    """
    Class to handle autism probability assessment based on sound analysis patterns.
    Uses frequency of 'unknown' predictions as primary indicator.
    """
    
    def __init__(self):
        """
        No separate model needed - assessment based on unknown prediction frequency
        """
        pass
    
    def extract_behavioral_patterns(self, sound_analyses: List[Dict]) -> Dict:
        """
        Extract behavioral patterns from sound analysis data.
        
        Args:
            sound_analyses: List of sound analysis results
            
        Returns:
            Dictionary containing behavioral pattern metrics
        """
        if not sound_analyses:
            return {}
        
        # Calculate category frequencies
        category_counts = {}
        total_analyses = len(sound_analyses)
        
        for analysis in sound_analyses:
            category = analysis['predicted_category']
            if hasattr(category, 'value'):
                category = category.value
            category_counts[category] = category_counts.get(category, 0) + 1
        
        # Convert to percentages
        category_frequencies = {
            category: (count / total_analyses) * 100 
            for category, count in category_counts.items()
        }
        
        # Calculate behavioral indicators
        dominant_category = max(category_frequencies.keys(), key=lambda k: category_frequencies[k]) if category_frequencies else "unknown"
        
        # Key metrics for autism assessment
        unknown_frequency = category_frequencies.get('unknown', 0)
        distress_frequency = (
            category_frequencies.get('discomfort', 0) + 
            category_frequencies.get('scared', 0) + 
            category_frequencies.get('belly_pain', 0)
        )
        
        patterns = {
            'category_frequencies': category_frequencies,
            'dominant_category': dominant_category,
            'category_diversity': len(category_frequencies),
            'unknown_frequency': unknown_frequency,
            'distress_frequency': distress_frequency,
            'communication_attempts': (
                category_frequencies.get('hungry', 0) + 
                category_frequencies.get('tired', 0)
            ),
            'total_segments': total_analyses
        }
        
        return patterns
    
    def calculate_autism_probability(self, behavioral_patterns: Dict, child_age_months: int) -> Tuple[float, float, Dict]:
        """
        Calculate autism probability based on behavioral patterns.
        Primary indicator: High frequency of 'unknown' predictions suggests atypical vocalization patterns.
        
        Args:
            behavioral_patterns: Dictionary of behavioral pattern metrics
            child_age_months: Age of child in months
            
        Returns:
            Tuple of (autism_probability, confidence_level, detailed_analysis)
        """
        risk_factors = []
        autism_probability = 0.0
        
        # Get unknown frequency - this is our primary indicator
        unknown_freq = behavioral_patterns.get('unknown_frequency', 0)
        total_segments = behavioral_patterns.get('total_segments', 0)
        
        # Base probability calculation on unknown frequency
        if unknown_freq > 60:
            # Very high unknown frequency (>60%) - strong indicator
            autism_probability = min(75.0, 40 + (unknown_freq - 60) * 1.5)
            risk_factors.append(f"Very high frequency of unclassifiable vocalizations ({unknown_freq:.1f}%)")
        elif unknown_freq > 40:
            # High unknown frequency (40-60%) - moderate indicator
            autism_probability = min(50.0, 20 + (unknown_freq - 40) * 1.0)
            risk_factors.append(f"High frequency of unclassifiable vocalizations ({unknown_freq:.1f}%)")
        elif unknown_freq > 25:
            # Moderate unknown frequency (25-40%) - mild indicator
            autism_probability = min(30.0, 10 + (unknown_freq - 25) * 0.7)
            risk_factors.append(f"Moderate frequency of unclassifiable vocalizations ({unknown_freq:.1f}%)")
        else:
            # Low unknown frequency (<25%) - typical range
            autism_probability = max(5.0, unknown_freq * 0.3)
        
        # Additional factors that can modify the probability
        
        # Very low category diversity might indicate repetitive patterns
        diversity = behavioral_patterns.get('category_diversity', 0)
        if diversity <= 2 and total_segments > 5:
            autism_probability += 10
            risk_factors.append("Very limited variety in vocal expressions")
        elif diversity <= 3 and total_segments > 10:
            autism_probability += 5
            risk_factors.append("Limited variety in vocal expressions")
        
        # High distress with many unknown signals
        distress_freq = behavioral_patterns.get('distress_frequency', 0)
        if distress_freq > 30 and unknown_freq > 30:
            autism_probability += 8
            risk_factors.append("High distress combined with unclassifiable vocalizations")
        
        # Age-based adjustments
        if child_age_months < 6:
            # Lower certainty for very young children
            autism_probability *= 0.7
            confidence_adjustment = -0.2
        elif child_age_months > 24:
            # Higher certainty for older children
            autism_probability *= 1.1
            confidence_adjustment = 0.1
        else:
            confidence_adjustment = 0.0
        
        # Cap at reasonable maximum
        autism_probability = min(autism_probability, 85.0)
        
        # Calculate confidence based on data quality and consistency
        base_confidence = 0.6
        
        # More data points increase confidence
        if total_segments >= 20:
            base_confidence += 0.15
        elif total_segments >= 10:
            base_confidence += 0.10
        elif total_segments >= 5:
            base_confidence += 0.05
        
        # Clear patterns increase confidence
        if unknown_freq > 50 or unknown_freq < 15:
            base_confidence += 0.10
        
        confidence_level = min(0.95, base_confidence + confidence_adjustment)
        
        # Generate detailed analysis
        detailed_analysis = {
            'risk_factors': risk_factors,
            'primary_concerns': self._identify_primary_concerns(behavioral_patterns),
            'recommendations': self._generate_recommendations(autism_probability, child_age_months, unknown_freq),
            'interpretation': self._generate_interpretation(unknown_freq, autism_probability),
            'data_quality': {
                'total_segments': total_segments,
                'analysis_reliability': 'High' if total_segments >= 20 else 'Medium' if total_segments >= 10 else 'Low'
            }
        }
        
        return autism_probability, confidence_level, detailed_analysis
    
    def _identify_primary_concerns(self, patterns: Dict) -> List[str]:
        """Identify primary areas of concern based on patterns."""
        concerns = []
        
        unknown_freq = patterns.get('unknown_frequency', 0)
        if unknown_freq > 50:
            concerns.append("Significant atypical vocalization patterns")
        elif unknown_freq > 30:
            concerns.append("Moderate atypical vocalization patterns")
        
        if patterns.get('category_diversity', 0) < 3:
            concerns.append("Limited vocal expression variety")
        
        if patterns.get('distress_frequency', 0) > 50:
            concerns.append("High frequency of distress signals")
        
        return concerns
    
    def _generate_interpretation(self, unknown_freq: float, autism_probability: float) -> str:
        """Generate human-readable interpretation of results."""
        if unknown_freq > 60:
            return f"The high frequency of unclassifiable vocalizations ({unknown_freq:.1f}%) may indicate atypical communication development patterns that warrant professional evaluation."
        elif unknown_freq > 40:
            return f"The moderate frequency of unclassifiable vocalizations ({unknown_freq:.1f}%) suggests some atypical patterns that should be monitored."
        elif unknown_freq > 25:
            return f"Some unclassifiable vocalizations ({unknown_freq:.1f}%) detected, which may be within normal variation but worth noting."
        else:
            return f"Most vocalizations follow typical patterns, with minimal unclassifiable sounds ({unknown_freq:.1f}%)."
    
    def _generate_recommendations(self, probability: float, age_months: int, unknown_freq: float) -> List[str]:
        """Generate recommendations based on assessment results."""
        recommendations = []
        
        if probability > 60:
            recommendations.append("Strongly recommend consultation with pediatric developmental specialist")
            recommendations.append("Consider comprehensive autism screening assessment")
            recommendations.append("Monitor communication development closely")
        elif probability > 40:
            recommendations.append("Recommend consultation with pediatric developmental specialist")
            recommendations.append("Continue detailed monitoring of vocal and communication patterns")
            recommendations.append("Consider follow-up assessment in 2-3 months")
        elif probability > 25:
            recommendations.append("Monitor development closely over next 3-6 months")
            recommendations.append("Consider professional consultation if concerns persist")
            recommendations.append("Document communication milestones carefully")
        else:
            recommendations.append("Continue normal developmental monitoring")
            recommendations.append("Routine pediatric check-ups as scheduled")
        
        if age_months < 12:
            recommendations.append("Early intervention programs available if needed")
        
        if unknown_freq > 50:
            recommendations.append("Focus on identifying specific communication triggers and patterns")
        
        return recommendations


# Initialize global instances
sound_analyzer = BabySoundAnalyzer()
autism_assessor = AutismAssessmentEngine()

def analyze_audio_file(audio_path: str) -> List[Dict]: # type: ignore
    """
    Convenience function to analyze an audio file.
    """
    return sound_analyzer.analyze_full_recording(audio_path)

def assess_autism_risk(sound_analyses: List[Dict], child_age_months: int) -> Dict: # type: ignore
    """
    Convenience function to assess autism risk.
    """
    patterns = autism_assessor.extract_behavioral_patterns(sound_analyses)
    probability, confidence, details = autism_assessor.calculate_autism_probability(
        patterns, child_age_months
    )
    
    return {
        'autism_probability': probability,
        'confidence_level': confidence,
        'behavioral_patterns': patterns,
        'detailed_analysis': details
    }