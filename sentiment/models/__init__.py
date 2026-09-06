"""
sentiment/models/__init__.py
----------------------------
HuggingFace Transformer model wrappers for polarity, emotion, sarcasm, and stance.
"""

from sentiment.models.polarity_model import PolarityClassifier, polarity_classifier
from sentiment.models.emotion_model import EmotionClassifier, emotion_classifier
from sentiment.models.sarcasm_model import SarcasmDetector, sarcasm_detector
from sentiment.models.stance_model import StanceClassifier, stance_classifier

__all__ = [
    "PolarityClassifier",
    "polarity_classifier",
    "EmotionClassifier",
    "emotion_classifier",
    "SarcasmDetector",
    "sarcasm_detector",
    "StanceClassifier",
    "stance_classifier",
]
