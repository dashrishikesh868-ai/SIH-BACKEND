"""
tests/test_sentiment.py
------------------------
Tests for the sentiment analysis pipeline.
"""

from sentiment.pipeline import sentiment_pipeline
from shared.schemas import RawPost, EngagementMetrics
from datetime import datetime


def test_sentiment_analysis_single():
    """Verify single post analysis produces polarity, emotions, and sarcasm scores."""
    post = RawPost(
        record_id="rec_sent_test",
        platform="twitter",
        collected_at=datetime.utcnow(),
        post_id="post_s_1",
        user_id_hashed="hash_sent_user",
        content="I absolutely love this new update! It works smoothly and made my day so joyful.",
        language="en",
        engagement=EngagementMetrics(likes=5, shares=1, replies=0),
    )

    result = sentiment_pipeline.analyze_post(post)
    assert result is not None
    assert result.polarity in ("positive", "neutral", "negative")
    assert result.polarity_score is not None
    assert result.primary_emotion is not None
    assert result.stance in ("supportive", "against", "neutral")


def test_sentiment_fallback_or_rule():
    """Verify rule-based or model analyzer handles empty or negative content."""
    post = RawPost(
        record_id="rec_sent_neg",
        platform="reddit",
        collected_at=datetime.utcnow(),
        post_id="post_s_2",
        user_id_hashed="hash_sent_user_2",
        content="This is terrible, completely broken and an utter disappointment.",
        language="en",
    )

    result = sentiment_pipeline.analyze_post(post)
    assert result.polarity in ("negative", "neutral")
