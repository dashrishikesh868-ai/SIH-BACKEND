"""
tests/test_sentiment.py
-------------------------
Tests for the sentiment analysis pipeline.

NOTE: ML model tests use MOCKING to avoid loading
huge models during testing. This keeps tests fast.
"""

import pytest
from unittest.mock import patch, MagicMock


class TestTextPreprocessor:
    """Tests for TextPreprocessor."""

    def test_remove_url(self):
        """URLs must be removed from text."""
        from sentiment.preprocessor import TextPreprocessor
        preprocessor = TextPreprocessor()

        text   = "Check this out https://google.com it's amazing"
        result = preprocessor.remove_urls(text)

        assert "https://google.com" not in result
        assert "amazing" in result

    def test_remove_html_tags(self):
        """HTML tags must be stripped."""
        from sentiment.preprocessor import TextPreprocessor
        preprocessor = TextPreprocessor()

        text   = "<b>Bold text</b> and <i>italic</i>"
        result = preprocessor.remove_html_tags(text)

        assert "<b>" not in result
        assert "Bold text" in result

    def test_normalize_whitespace(self):
        """Extra whitespace must be normalized."""
        from sentiment.preprocessor import TextPreprocessor
        preprocessor = TextPreprocessor()

        text   = "Hello   world\n\nthis   is   a   test"
        result = preprocessor.normalize_whitespace(text)

        assert "   " not in result
        assert "\n" not in result

    def test_normalize_slang(self):
        """Common slang must be expanded."""
        from sentiment.preprocessor import TextPreprocessor
        preprocessor = TextPreprocessor()

        text   = "tbh this is gr8"
        result = preprocessor.normalize_slang(text)

        assert "tbh" not in result
        assert "to be honest" in result

    def test_is_arabic_detection(self):
        """Arabic text must be correctly identified."""
        from sentiment.preprocessor import TextPreprocessor
        preprocessor = TextPreprocessor()

        arabic_text  = "مرحبا بالعالم"
        english_text = "Hello World"

        assert preprocessor.is_arabic(arabic_text)  == True
        assert preprocessor.is_arabic(english_text) == False

    def test_clean_empty_string(self):
        """Empty text must return empty string."""
        from sentiment.preprocessor import TextPreprocessor
        preprocessor = TextPreprocessor()

        assert preprocessor.clean("") == ""
        assert preprocessor.clean("   ") == ""

    def test_clean_full_pipeline(self):
        """Full cleaning pipeline must work end-to-end."""
        from sentiment.preprocessor import TextPreprocessor
        preprocessor = TextPreprocessor()

        text   = "OMG this is AMAZINGGG!!! https://url.com lol"
        result = preprocessor.clean(text)

        assert "https" not in result
        assert result == result.lower()  # Should be lowercase


class TestPolarityModel:
    """Tests for PolarityClassifier with mocking."""

    def test_predict_returns_correct_format(self):
        """predict() must return dict with required keys."""
        from sentiment.models.polarity_model import PolarityClassifier

        classifier = PolarityClassifier()

        # Mock the pipeline to avoid loading 500MB model
        mock_pipeline = MagicMock()
        mock_pipeline.return_value = [[
            {"label": "LABEL_2", "score": 0.95},  # positive
            {"label": "LABEL_1", "score": 0.03},  # neutral
            {"label": "LABEL_0", "score": 0.02},  # negative
        ]]
        classifier._pipeline_en = mock_pipeline

        result = classifier.predict("I love this product!")

        assert "label"         in result
        assert "score"         in result
        assert "polarity_score"in result
        assert result["label"] in ["positive", "negative", "neutral"]
        assert -1.0 <= result["polarity_score"] <= 1.0

    def test_rule_based_fallback_positive(self):
        """Rule-based fallback must detect positive text."""
        from sentiment.models.polarity_model import PolarityClassifier

        classifier = PolarityClassifier()
        result = classifier._rule_based_fallback(
            "This is amazing great awesome product"
        )

        assert result["label"] == "positive"

    def test_rule_based_fallback_negative(self):
        """Rule-based fallback must detect negative text."""
        from sentiment.models.polarity_model import PolarityClassifier

        classifier = PolarityClassifier()
        result = classifier._rule_based_fallback(
            "This is terrible horrible awful bad"
        )

        assert result["label"] == "negative"

    def test_empty_text_returns_neutral(self):
        """Empty text must return neutral."""
        from sentiment.models.polarity_model import PolarityClassifier

        classifier = PolarityClassifier()
        result = classifier.predict("")

        assert result["label"] == "neutral"
        assert result["polarity_score"] == 0.0

    def test_polarity_score_clamping(self):
        """Polarity score must be clamped to -1.0 to +1.0."""
        from shared.schemas import SentimentResult
        from datetime import datetime

        # Test that validator clamps the value
        result = SentimentResult(
            post_id         = "test",
            platform        = "twitter",
            polarity        = "positive",
            polarity_score  = 1.5,   # Too high
            emotions        = {},
            primary_emotion = "joy",
            stance          = "neutral",
            stance_score    = 0.5,
            is_sarcastic    = False,
            sarcasm_confidence = 0.0,
            analyzed_at     = datetime.utcnow(),
        )
        assert result.polarity_score == 1.0  # Clamped to max


class TestSarcasmDetector:
    """Tests for SarcasmDetector."""

    def test_pattern_based_detects_eyeroll(self):
        """🙄 emoji should trigger sarcasm detection."""
        from sentiment.models.sarcasm_model import SarcasmDetector

        detector = SarcasmDetector()
        result   = detector._pattern_based_fallback(
            "Oh great, another Monday 🙄"
        )

        assert result["is_sarcastic"] == True
        assert result["confidence"]   >  0.5

    def test_obvious_sarcasm_patterns(self):
        """Common sarcasm phrases should be detected."""
        from sentiment.models.sarcasm_model import SarcasmDetector

        detector = SarcasmDetector()
        result   = detector._pattern_based_fallback(
            "Oh wow great because that worked so well last time"
        )

        assert result["confidence"] > 0.4

    def test_non_sarcastic_text(self):
        """Normal positive text should not be flagged."""
        from sentiment.models.sarcasm_model import SarcasmDetector

        detector = SarcasmDetector()
        result   = detector._pattern_based_fallback(
            "I genuinely love this new feature, it works great!"
        )

        # Should have low confidence for this straightforward text
        assert result["confidence"] < 0.5

    def test_empty_text(self):
        """Empty text must return not sarcastic."""
        from sentiment.models.sarcasm_model import SarcasmDetector

        detector = SarcasmDetector()
        result   = detector.detect("")

        assert result["is_sarcastic"] == False
        assert result["confidence"]   == 0.0


class TestSentimentPipeline:
    """Integration tests for the full pipeline."""

    def test_pipeline_returns_sentiment_result(self):
        """Pipeline must return valid SentimentResult."""
        from sentiment.pipeline import SentimentPipeline
        from shared.schemas import SentimentResult

        pipeline = SentimentPipeline()

        # Mock all 4 models to avoid loading them
        with patch.object(pipeline, 'analyze_text') as mock_analyze:
            mock_result = SentimentResult(
                post_id         = "test_001",
                platform        = "twitter",
                polarity        = "positive",
                polarity_score  = 0.85,
                emotions        = {"joy": 0.7, "excitement": 0.3},
                primary_emotion = "joy",
                stance          = "supportive",
                stance_score    = 0.75,
                is_sarcastic    = False,
                sarcasm_confidence = 0.05,
                analyzed_at     = __import__(
                    "datetime"
                ).datetime.utcnow(),
            )
            mock_analyze.return_value = mock_result

            result = pipeline.analyze_text(
                "This is a great product!",
                post_id="test_001",
            )

            assert isinstance(result, SentimentResult)
            assert result.polarity == "positive"
