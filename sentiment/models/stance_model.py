"""
sentiment/models/stance_model.py
------------------------------------
Detects the author's STANCE toward a topic.

Stance = the position the author takes:
  SUPPORTIVE → Author is FOR the topic/subject
  AGAINST    → Author is AGAINST the topic/subject
  NEUTRAL    → Author is just observing/reporting

Examples:
  "The new AI policy will save millions of jobs" → SUPPORTIVE
  "This AI policy will destroy employment"       → AGAINST
  "The government announced a new AI policy"     → NEUTRAL

Model:
  cardiffnlp/twitter-roberta-base-stance-climate
  With fallback to polarity-based stance inference.
"""

import os
from typing import Dict, Any, Optional
from loguru import logger

try:
    from transformers import pipeline
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class StanceClassifier:
    """
    Classifies the author's stance toward a topic.

    Usage:
        classifier = StanceClassifier()
        result = classifier.predict("We need more renewable energy now!")
        # Returns: {"stance": "supportive", "score": 0.82}
    """

    MODEL_NAME: str = "cardiffnlp/twitter-roberta-base-stance-climate"

    def __init__(self) -> None:
        """Lazy loading."""
        self._pipeline: Optional[Any] = None
        self.device: str = os.getenv("MODEL_DEVICE", "cpu")
        logger.info("StanceClassifier ready (model not loaded yet)")

    def _load_model(self) -> None:
        """Load stance model on first use."""
        if self._pipeline is not None:
            return

        if not TRANSFORMERS_AVAILABLE:
            logger.warning("Transformers not installed. Using polarity-based stance proxy.")
            return

        logger.info(f"📥 Loading stance model: {self.MODEL_NAME}")
        try:
            device_id = 0 if self.device == "cuda" and torch.cuda.is_available() else -1
            self._pipeline = pipeline(
                task="text-classification",
                model=self.MODEL_NAME,
                tokenizer=self.MODEL_NAME,
                device=device_id,
                max_length=512,
                truncation=True,
                top_k=None,
            )
            logger.success("✅ Stance model loaded!")
        except Exception as e:
            logger.warning(
                f"Stance model failed to load: {e}\n"
                "Will use polarity-based stance inference."
            )
            self._pipeline = None

    def _polarity_based_stance(
        self, polarity: str, polarity_score: float
    ) -> Dict[str, Any]:
        """
        Infers stance from polarity when model is unavailable.

        Logic:
          positive → likely supportive
          negative → likely against
          neutral  → neutral stance
        """
        if polarity == "positive" and polarity_score > 0.3:
            return {
                "stance": "supportive",
                "score": round(polarity_score * 0.8, 4),
            }
        elif polarity == "negative" and polarity_score < -0.3:
            return {
                "stance": "against",
                "score": round(abs(polarity_score) * 0.8, 4),
            }
        else:
            return {
                "stance": "neutral",
                "score": 0.6,
            }

    def _map_stance_label(self, raw_label: str) -> str:
        """
        Maps model output labels to our standard format.
        Different models use different label names.
        """
        label_lower = raw_label.lower()

        if any(x in label_lower for x in ["favor", "support", "pos", "label_2"]):
            return "supportive"
        if any(x in label_lower for x in ["against", "neg", "oppose", "label_0"]):
            return "against"
        return "neutral"

    def predict(
        self,
        text: str,
        polarity: str = "neutral",
        polarity_score: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Predicts the author's stance.

        Args:
            text:           Cleaned text to analyze
            polarity:       From polarity model (used as fallback)
            polarity_score: From polarity model (used as fallback)

        Returns:
            dict with:
              stance: "supportive" | "against" | "neutral"
              score:  confidence 0.0 to 1.0
        """
        if not text or not text.strip():
            return {"stance": "neutral", "score": 0.5}

        self._load_model()

        # Fallback to polarity-based if model unavailable
        if self._pipeline is None:
            return self._polarity_based_stance(polarity, polarity_score)

        try:
            with torch.no_grad():
                results = self._pipeline(text[:512])

            # Flatten results if list of lists
            if isinstance(results, list) and len(results) > 0 and isinstance(results[0], list):
                results = results[0]

            # Get best label
            best = max(results, key=lambda x: x["score"])
            stance = self._map_stance_label(best["label"])
            score = round(float(best["score"]), 4)

            return {"stance": stance, "score": score}

        except Exception as e:
            logger.error(f"Stance prediction failed: {e}")
            return self._polarity_based_stance(polarity, polarity_score)


# Singleton instance
stance_classifier = StanceClassifier()

__all__ = ["StanceClassifier", "stance_classifier"]
