"""
sentiment/models/sarcasm_model.py
------------------------------------
Detects sarcasm and irony in text.

WHY SARCASM DETECTION MATTERS:
  "Oh great, another Monday 🙄"
  → Without sarcasm detection: POSITIVE (detected "great")
  → With sarcasm detection:    NEGATIVE (it's sarcastic!)

  Without sarcasm detection, your sentiment analysis is wrong
  for a significant percentage of social media posts.

Model used:
  helinivan/english-sarcasm-detector
  → Fine-tuned BERT model for sarcasm detection
  → Returns: SARCASM or NOT_SARCASM with confidence score

KEY RULE:
  If sarcasm_confidence > 0.75 → FLIP the polarity
  e.g., predicted positive + sarcasm detected → becomes negative
"""

import os
import re
from typing import Dict, Any, Optional
from loguru import logger

try:
    from transformers import pipeline
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False


class SarcasmDetector:
    """
    Detects whether text is sarcastic or ironic.

    Usage:
        detector = SarcasmDetector()
        result = detector.detect("Oh wow, because THAT went SO well last time")
        # Returns: {"is_sarcastic": True, "confidence": 0.91}
    """

    MODEL_NAME: str = "helinivan/english-sarcasm-detector"

    def __init__(self) -> None:
        """Lazy loading — model loads on first use."""
        self._pipeline: Optional[Any] = None
        self.device: str = os.getenv("MODEL_DEVICE", "cpu")
        logger.info("SarcasmDetector ready (model not loaded yet)")

    def _load_model(self) -> None:
        """Load the sarcasm detection model (only once)."""
        if self._pipeline is not None:
            return

        if not TRANSFORMERS_AVAILABLE:
            logger.warning("Transformers not installed. Using sarcasm heuristic.")
            return

        logger.info(f"📥 Loading sarcasm model: {self.MODEL_NAME}")
        try:
            device_id = 0 if self.device == "cuda" and torch.cuda.is_available() else -1
            self._pipeline = pipeline(
                task="text-classification",
                model=self.MODEL_NAME,
                tokenizer=self.MODEL_NAME,
                device=device_id,
                max_length=512,
                truncation=True,
            )
            logger.success("✅ Sarcasm model loaded!")
        except Exception as e:
            logger.warning(
                f"Sarcasm model failed to load: {e}\n"
                "Falling back to pattern-based sarcasm detection."
            )
            self._pipeline = None

    def _pattern_based_fallback(self, text: str) -> Dict[str, Any]:
        """
        Rule-based sarcasm detection as fallback.
        Looks for common sarcasm patterns, ironic constructs, and markers.
        """
        text_lower = text.lower()

        # Strong sarcasm indicators
        sarcasm_patterns = [
            "oh great",
            "oh wow",
            "yeah right",
            "sure thing",
            "totally",
            "oh really",
            "like that ever",
            "because that worked so well",
            "oh because",
            "sure, sure",
            "oh obviously",
            "as if",
            "whatever",
            "thanks for nothing",
            "just what i needed",
            "wow thanks",
            "great job",
        ]

        # Sarcasm marker punctuation & slang patterns
        has_eyeroll = bool(re.search(r"🙄|/s|/sarcasm|\bsmh\b", text))
        has_caps_emphasis = bool(re.search(r"\b[A-Z]{3,}\b", text)) and any(
            w in text_lower for w in ["great", "wow", "sure", "totally"]
        )

        pattern_matches = sum(1 for p in sarcasm_patterns if p in text_lower)

        confidence = 0.0
        if has_eyeroll:
            confidence = max(confidence, 0.85)
        if has_caps_emphasis:
            confidence = max(confidence, 0.70)
        if pattern_matches >= 2:
            confidence = max(confidence, 0.75)
        elif pattern_matches == 1:
            confidence = max(confidence, 0.55)

        return {
            "is_sarcastic": confidence > 0.65,
            "confidence": round(confidence, 4),
        }

    def detect(self, text: str) -> Dict[str, Any]:
        """
        Detects if text is sarcastic.

        Args:
            text: Text to analyze (after preprocessing)

        Returns:
            dict with:
              is_sarcastic: True or False
              confidence:   How confident the model is (0.0 to 1.0)
        """
        if not text or not text.strip():
            return {"is_sarcastic": False, "confidence": 0.0}

        # Load model on first call
        self._load_model()

        # Use fallback if model unavailable
        if self._pipeline is None:
            return self._pattern_based_fallback(text)

        try:
            with torch.no_grad():
                result = self._pipeline(text[:512])

            # Result format: [{"label": "SARCASM", "score": 0.87}]
            if isinstance(result, list) and len(result) > 0:
                result = result[0]

            label = str(result.get("label", "")).upper()
            confidence = round(float(result.get("score", 0.0)), 4)

            is_sarcastic = ("SARCASM" in label or "LABEL_1" in label) and confidence > 0.5

            return {
                "is_sarcastic": is_sarcastic,
                "confidence": confidence,
            }

        except Exception as e:
            logger.error(f"Sarcasm detection failed: {e}")
            return self._pattern_based_fallback(text)


# Singleton instance
sarcasm_detector = SarcasmDetector()

__all__ = ["SarcasmDetector", "sarcasm_detector"]
