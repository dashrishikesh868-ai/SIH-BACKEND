"""
sentiment/models/emotion_model.py
------------------------------------
Detects specific emotions in text.
Goes beyond positive/negative to find HOW people feel.

Model used:
  SamLowe/roberta-base-go_emotions
  → Trained on Google's GoEmotions dataset
  → 28 emotion categories (we simplify to 8 key ones)

Raw GoEmotions labels → Our simplified categories:
  excitement  ← [excitement, joy, enthusiasm, amusement]
  anxiety     ← [nervousness, fear, apprehension, worry]
  anger       ← [anger, annoyance, disgust, contempt]
  sadness     ← [sadness, grief, disappointment, remorse]
  supportive  ← [admiration, approval, caring, love]
  surprise    ← [surprise, realization, confusion]
  neutral     ← [neutral]
  other       ← everything else
"""

import os
from typing import Dict, List, Any, Optional
from loguru import logger

try:
    from transformers import pipeline
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    logger.warning("Transformers not installed.")


class EmotionClassifier:
    """
    Detects emotions in text using GoEmotions model.

    Usage:
        classifier = EmotionClassifier()
        result = classifier.predict("I am so worried about this!")
        # Returns: {
        #   "primary_emotion": "anxiety",
        #   "emotion_scores": {"anxiety": 0.72, "sadness": 0.15, ...}
        # }
    """

    MODEL_NAME: str = "SamLowe/roberta-base-go_emotions"

    # Maps raw model labels → our simplified 8 categories
    EMOTION_MAPPING: Dict[str, str] = {
        # excitement group
        "excitement":      "excitement",
        "joy":             "excitement",
        "amusement":       "excitement",
        "optimism":        "excitement",
        "pride":           "excitement",
        "relief":          "excitement",
        "gratitude":       "excitement",

        # anxiety group
        "nervousness":     "anxiety",
        "fear":            "anxiety",
        "embarrassment":   "anxiety",

        # anger group
        "anger":           "anger",
        "annoyance":       "anger",
        "disgust":         "anger",

        # sadness group
        "sadness":         "sadness",
        "grief":           "sadness",
        "disappointment":  "sadness",
        "remorse":         "sadness",

        # supportive group
        "admiration":      "supportive",
        "approval":        "supportive",
        "caring":          "supportive",
        "love":            "supportive",

        # surprise group
        "surprise":        "surprise",
        "realization":     "surprise",
        "confusion":       "surprise",
        "curiosity":       "surprise",

        # neutral
        "neutral":         "neutral",

        # other
        "desire":          "other",
        "disapproval":     "anger",
    }

    # Our final simplified emotion categories
    SIMPLIFIED_EMOTIONS: List[str] = [
        "excitement", "anxiety", "anger",
        "sadness", "supportive", "surprise",
        "neutral", "other",
    ]

    def __init__(self) -> None:
        """Model loads lazily on first use."""
        self._pipeline: Optional[Any] = None
        self.device: str = os.getenv("MODEL_DEVICE", "cpu")
        logger.info("EmotionClassifier ready (model not loaded yet)")

    def _load_model(self) -> None:
        """Load the GoEmotions model (only once)."""
        if self._pipeline is not None:
            return

        if not TRANSFORMERS_AVAILABLE:
            logger.warning("Transformers library not available. Using fallback.")
            return

        logger.info(
            f"📥 Loading emotion model: {self.MODEL_NAME}\n"
            "   First run may take 1-2 minutes..."
        )
        try:
            device_id = 0 if self.device == "cuda" and torch.cuda.is_available() else -1
            self._pipeline = pipeline(
                task="text-classification",
                model=self.MODEL_NAME,
                tokenizer=self.MODEL_NAME,
                device=device_id,
                top_k=None,          # Return ALL emotion scores
                max_length=512,
                truncation=True,
            )
            logger.success("✅ Emotion model loaded!")
        except Exception as e:
            logger.error(f"Failed to load emotion model: {e}")
            self._pipeline = None

    def _fallback_emotions(self, text: str) -> Dict[str, float]:
        """
        Simple keyword-based emotion detection as fallback.
        Used when the AI model is not available.
        """
        text_lower = text.lower()

        keyword_emotions = {
            "excitement": [
                "amazing", "awesome", "love", "great",
                "fantastic", "excited", "happy", "joy",
            ],
            "anxiety": [
                "worried", "scared", "afraid", "nervous",
                "anxious", "fear", "panic", "stressed",
            ],
            "anger": [
                "angry", "hate", "terrible", "awful",
                "disgusting", "mad", "furious", "outraged",
            ],
            "sadness": [
                "sad", "depressed", "crying", "heartbroken",
                "lonely", "grief", "miss", "disappointed",
            ],
            "supportive": [
                "support", "agree", "love", "care", "kind",
                "helpful", "thank", "grateful", "appreciate",
            ],
        }

        scores: Dict[str, float] = {emotion: 0.0 for emotion in self.SIMPLIFIED_EMOTIONS}

        for emotion, keywords in keyword_emotions.items():
            count = sum(1 for kw in keywords if kw in text_lower)
            if count > 0:
                scores[emotion] = min(count * 0.25, 0.9)

        # If nothing detected, mark as neutral
        if sum(scores.values()) == 0:
            scores["neutral"] = 0.8

        # Normalize so all scores sum to 1.0
        total = sum(scores.values())
        if total > 0:
            scores = {k: round(v / total, 4) for k, v in scores.items()}

        return scores

    def predict(self, text: str) -> Dict[str, Any]:
        """
        Predicts emotions present in the text.

        Args:
            text: Cleaned text to analyze

        Returns:
            dict with:
              primary_emotion: The strongest emotion detected
              emotion_scores:  Dict of {emotion: confidence_score}
        """
        if not text or not text.strip():
            return {
                "primary_emotion": "neutral",
                "emotion_scores": {"neutral": 1.0},
            }

        # Load model on first call
        self._load_model()

        # Use fallback if model unavailable
        if self._pipeline is None:
            raw_scores = self._fallback_emotions(text)
            primary = max(raw_scores, key=raw_scores.get)
            return {
                "primary_emotion": primary,
                "emotion_scores": raw_scores,
            }

        try:
            with torch.no_grad():
                raw_results = self._pipeline(text[:512])

            # raw_results shape: [[{label, score}, ...]]
            if isinstance(raw_results, list) and len(raw_results) > 0 and isinstance(raw_results[0], list):
                raw_results = raw_results[0]

            # Map raw labels to our simplified categories
            # Accumulate scores for each simplified emotion
            simplified_scores: Dict[str, float] = {
                e: 0.0 for e in self.SIMPLIFIED_EMOTIONS
            }

            for item in raw_results:
                raw_label = item["label"].lower()
                raw_score = float(item["score"])
                mapped_label = self.EMOTION_MAPPING.get(raw_label, "other")
                # Keep highest score observed for the simplified bucket
                if raw_score > simplified_scores[mapped_label]:
                    simplified_scores[mapped_label] = round(raw_score, 4)

            # Find dominant emotion
            primary_emotion = max(simplified_scores, key=simplified_scores.get)

            return {
                "primary_emotion": primary_emotion,
                "emotion_scores": simplified_scores,
            }

        except Exception as e:
            logger.error(f"Emotion prediction failed: {e}")
            fallback = self._fallback_emotions(text)
            return {
                "primary_emotion": max(fallback, key=fallback.get),
                "emotion_scores": fallback,
            }

    def predict_batch(self, texts: List[str]) -> List[Dict[str, Any]]:
        """Predict emotions for a list of texts."""
        return [self.predict(text) for text in texts]


# Singleton instance
emotion_classifier = EmotionClassifier()

__all__ = ["EmotionClassifier", "emotion_classifier"]
