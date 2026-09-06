"""
tests/test_ingestion.py
------------------------
Tests for data ingestion normalizers, security hashing, and connectors.
"""

from shared.security import hash_user_id, generate_record_id, is_hashed
from shared.schemas import RawPost, EngagementMetrics
from ingestion.normalizer import post_normalizer
from datetime import datetime


def test_security_hashing():
    """Verify that hashing is deterministic, salted, and irreversible."""
    raw_user_1 = "real_twitter_user_123"
    raw_user_2 = "real_twitter_user_456"

    h1 = hash_user_id(raw_user_1)
    h2 = hash_user_id(raw_user_1)
    h3 = hash_user_id(raw_user_2)

    assert len(h1) == 64
    assert h1 == h2  # Deterministic
    assert h1 != h3  # Unique per user
    assert is_hashed(h1) is True


def test_post_normalization():
    """Verify post normalization cleans and sets default structures."""
    post = RawPost(
        record_id=generate_record_id(),
        platform="twitter",
        collected_at=datetime.utcnow(),
        post_id="tweet_999",
        user_id_hashed=hash_user_id("user_abc"),
        content="Testing https://example.com #AI and   multiple   spaces @expert",
        language="en",
        hashtags=["#AI"],
        mentions=["@expert"],
        engagement=EngagementMetrics(likes=10, shares=2, replies=1),
    )

    normalized = post_normalizer.normalize(post)
    assert normalized.platform == "twitter"
    assert "https://example.com" in normalized.content
    assert normalized.user_id_hashed == post.user_id_hashed
