"""
sentiment/models/polarity_model.py
------------------------------------
Detects whether text is POSITIVE, NEGATIVE, or NEUTRAL.

Model used:
  cardiffnlp/twitter-roberta-base-sentiment-latest
  → Trained on 124 million tweets
  → Understands Twitter-style language very well
  → 3 output labels: Positive, Negative, Neutral

For Arabic text:
  CAMeL-Lab/bert-base-arabic-camelbert-mix
  → Arabic-specific BERT model

HOW LAZY LOADING WORKS:
  The model is NOT loaded when the app starts.
  It loads only when the first prediction is requested.
  After that, it stays in memory for fast subsequent calls.
  This saves startup time and memory.
"""

import os
from typing import Optional, Dict, Any, List
from loguru import logger

# HuggingFace Transformers
try:
    from transformers import pipeline
    import torch
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    logger.warning("Transformers / torch not installed yet.")


class PolarityClassifier:
    """
    Classifies text as positive, negative, or neutral.

    Usage:
        classifier = PolarityClassifier()
        result = classifier.predict("This product is amazing!")
        # Returns: {"label": "positive", "score": 0.95, "polarity_score": 0.95}
    """

    # English model name
    MODEL_EN: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"
    # Arabic model name
    MODEL_AR: str = "CAMeL-Lab/bert-base-arabic-camelbert-mix"

    def __init__(self) -> None:
        """
        Does NOT load the model yet.
        Model loads on first prediction call (lazy loading).
        """
        self._pipeline_en: Optional[Any] = None  # English model (loaded lazily)
        self._pipeline_ar: Optional[Any] = None  # Arabic model (loaded lazily)
        self.device: str = os.getenv("MODEL_DEVICE", "cpu")
        logger.info("PolarityClassifier ready (model not loaded yet)")

    def _load_english_model(self) -> None:
        """
        Loads the English sentiment model.
        Called automatically on first use.
        """
        if self._pipeline_en is not None:
            return  # Already loaded

        if not TRANSFORMERS_AVAILABLE:
            logger.warning("Transformers not installed. Using rule-based fallback.")
            return

        logger.info(
            f"📥 Loading English polarity model: {self.MODEL_EN}\n"
            "   This may take a minute on first run..."
        )
        try:
            device_id = 0 if self.device == "cuda" and torch.cuda.is_available() else -1
            self._pipeline_en = pipeline(
                task="sentiment-analysis",
                model=self.MODEL_EN,
                tokenizer=self.MODEL_EN,
                device=device_id,
                max_length=512,
                truncation=True,
                top_k=None,  # Return scores for all labels
            )
            logger.success("✅ English polarity model loaded!")
        except Exception as e:
            logger.error(f"Failed to load English polarity model: {e}")
            logger.warning("Falling back to rule-based sentiment detection.")
            self._pipeline_en = None

    def _load_arabic_model(self) -> None:
        """
        Loads the Arabic sentiment model.
        Called automatically when Arabic text is detected.
        """
        if self._pipeline_ar is not None:
            return

        if not TRANSFORMERS_AVAILABLE:
            return

        logger.info(f"📥 Loading Arabic polarity model: {self.MODEL_AR}")
        try:
            device_id = 0 if self.device == "cuda" and torch.cuda.is_available() else -1
            self._pipeline_ar = pipeline(
                task="sentiment-analysis",
                model=self.MODEL_AR,
                device=device_id,
                max_length=512,
                truncation=True,
                top_k=None,
            )
            logger.success("✅ Arabic polarity model loaded!")
        except Exception as e:
            logger.warning(f"Arabic model failed to load: {e}")
            self._pipeline_ar = None

    def _rule_based_fallback(self, text: str) -> Dict[str, Any]:
        """
        Simple keyword-based fallback when model is unavailable.
        Not as accurate as the transformer model, but guaranteed to never crash.
        """
        positive_words = {
            "good", "great", "amazing", "excellent", "love",
            "wonderful", "fantastic", "best", "happy", "awesome",
            "brilliant", "perfect", "nice", "beautiful", "outstanding",
        }
        negative_words = {
            "bad", "terrible", "awful", "hate", "worst", "horrible",
            "disgusting", "poor", "ugly", "disappointing", "sad",
            "angry", "frustrated", "useless", "pathetic", "failure",
        }

        words = set(text.lower().split())
        pos_count = len(words & positive_words)
        neg_count = len(words & negative_words)

        if pos_count > neg_count:
            score = round(min(0.5 + pos_count * 0.1, 0.95), 4)
            return {
                "label": "positive",
                "score": score,
                "polarity_score": score,
                "all_scores": {"positive": score, "neutral": 0.2, "negative": 0.1},
            }
        elif neg_count > pos_count:
            score = round(min(0.5 + neg_count * 0.1, 0.95), 4)
            return {
                "label": "negative",
                "score": score,
                "polarity_score": -score,
                "all_scores": {"negative": score, "neutral": 0.2, "positive": 0.1},
            }
        else:
            return {
                "label": "neutral",
                "score": 0.6,
                "polarity_score": 0.0,
                "all_scores": {"neutral": 0.6, "positive": 0.2, "negative": 0.2},
            }

    def _is_arabic(self, text: str) -> bool:
        """Check if text contains Arabic characters."""
        import re
        return bool(re.search(r"[\u0600-\u06FF]", text))

    def _map_label_to_standard(self, raw_label: str) -> str:
        """
        Different models use different label names.
        This maps all of them to our standard format.

        Examples:
          "LABEL_2" → "positive"  (cardiffnlp model)
          "LABEL_1" → "neutral"
          "LABEL_0" → "negative"
          "POS"     → "positive"
          "NEG"     → "negative"
        """
        label_lower = raw_label.lower()

        # Handle cardiffnlp label format
        if "label_2" in label_lower or "pos" in label_lower:
            return "positive"
        if "label_0" in label_lower or "neg" in label_lower:
            return "negative"
        if "label_1" in label_lower or "neu" in label_lower:
            return "neutral"

        # Direct string matches
        if label_lower in ["positive", "pos", "1"]:
            return "positive"
        if label_lower in ["negative", "neg", "-1"]:
            return "negative"
        return "neutral"

    def predict(self, text: str) -> Dict[str, Any]:
        """
        Predicts polarity of a single text.

        Args:
            text: Cleaned text to analyze

        Returns:
            dict with keys:
              label:          "positive" | "negative" | "neutral"
              score:          confidence 0.0 to 1.0
              polarity_score: -1.0 (very negative) to +1.0 (very positive)
              all_scores:     dict of score per category
        """
        if not text or not text.strip():
            return {
                "label": "neutral",
                "score": 0.5,
                "polarity_score": 0.0,
                "all_scores": {"positive": 0.0, "neutral": 1.0, "negative": 0.0},
            }

        # Choose model based on detected language
        if self._is_arabic(text):
            self._load_arabic_model()
            pipe = self._pipeline_ar
        else:
            self._load_english_model()
            pipe = self._pipeline_en

        # Fall back to rule-based heuristic if model is unavailable
        if pipe is None:
            return self._rule_based_fallback(text)

        try:
            # Run model inference with PyTorch no_grad
            with torch.no_grad():
                results = pipe(text[:512])  # Truncate input to 512 chars

            # results shape: [[{label, score}, {label, score}, ...]]
            if results and isinstance(results[0], list):
                scores_list = results[0]
            else:
                scores_list = results

            # Find the label with highest score
            best = max(scores_list, key=lambda x: x["score"])
            label = self._map_label_to_standard(best["label"])
            confidence = round(float(best["score"]), 4)

            # Convert to -1.0 to +1.0 continuous polarity score
            if label == "positive":
                polarity_score = confidence
            elif label == "negative":
                polarity_score = -confidence
            else:
                polarity_score = 0.0

            all_scores = {
                self._map_label_to_standard(s["label"]): round(float(s["score"]), 4)
                for s in scores_list
            }

            return {
                "label": label,
                "score": confidence,
                "polarity_score": round(polarity_score, 4),
                "all_scores": all_scores,
            }

        except Exception as e:
            logger.error(f"Polarity prediction failed: {e}")
            return self._rule_based_fallback(text)

    def predict_batch(self, texts: List[str]) -> List[Dict[str, Any]]:
        """
        Predicts polarity for a list of texts.

        Args:
            texts: List of cleaned text strings

        Returns:
            List of prediction dicts (same format as predict())
        """
        return [self.predict(text) for text in texts]


# Singleton — load once, reuse everywhere
polarity_classifier = PolarityClassifier()

__all__ = ["PolarityClassifier", "polarity_classifier"]
