"""
tests/test_ingestion.py
-------------------------
Tests for the data ingestion pipeline.

Run tests:
    pytest tests/test_ingestion.py -v

Or run all tests:
    pytest tests/ -v
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock


# ── Test DataNormalizer ────────────────────────────────────────

class TestDataNormalizer:
    """Tests for the data normalizer."""

    def test_normalize_twitter_post(self):
        """Test that Twitter API response normalizes correctly."""
        from ingestion.normalizer import normalize_twitter_post

        raw = {
            "id":        "12345",
            "text":      "Hello world! #AI #Tech @user1",
            "author_id": "user_abc_123",
            "lang":      "en",
            "public_metrics": {
                "like_count":    100,
                "retweet_count": 50,
                "reply_count":   10,
            },
        }

        result = normalize_twitter_post(raw)

        assert result is not None
        assert result.platform == "twitter"
        assert result.post_id == "12345"
        assert "#AI" in result.hashtags or "#ai" in result.hashtags
        assert result.engagement.likes == 100
        assert result.engagement.shares == 50
        # User ID must be hashed (not the original)
        assert result.user_id_hashed != "user_abc_123"
        assert len(result.user_id_hashed) == 64  # SHA-256 hex length

    def test_normalize_reddit_post(self):
        """Test Reddit post normalization."""
        from ingestion.normalizer import normalize_reddit_post

        raw = {
            "id":       "abc123",
            "title":    "Interesting AI news",
            "selftext": "This is a long post about artificial intelligence.",
            "author":   "reddit_user_xyz",
            "score":    250,
            "num_comments": 42,
            "subreddit": "technology",
        }

        result = normalize_reddit_post(raw)

        assert result is not None
        assert result.platform == "reddit"
        assert "Interesting AI news" in result.content
        assert result.engagement.likes == 250
        assert result.user_id_hashed != "reddit_user_xyz"

    def test_normalize_empty_content_returns_none(self):
        """Empty content should return None (not store empty posts)."""
        from ingestion.normalizer import normalize_twitter_post

        raw = {
            "id":        "99999",
            "text":      "",  # Empty!
            "author_id": "user_xyz",
        }

        result = normalize_twitter_post(raw)
        assert result is None

    def test_extract_hashtags(self):
        """Test hashtag extraction from text."""
        from ingestion.normalizer import extract_hashtags

        text = "Loving this #AI revolution! #MachineLearning is #Amazing"
        tags = extract_hashtags(text)

        assert "#AI" in tags or "#ai" in tags
        assert len(tags) == 3

    def test_extract_mentions(self):
        """Test mention extraction from text."""
        from ingestion.normalizer import extract_mentions

        text = "Thanks @john_doe and @jane_smith for the help!"
        mentions = extract_mentions(text)

        assert "@john_doe" in mentions
        assert "@jane_smith" in mentions
        assert len(mentions) == 2

    def test_normalize_unknown_platform(self):
        """Unknown platform should return None."""
        from ingestion.normalizer import normalize

        result = normalize({}, "unknown_platform")
        assert result is None

    def test_normalize_youtube_comment(self):
        """Test YouTube comment normalization."""
        from ingestion.normalizer import normalize_youtube_comment

        raw = {
            "id": "comment_xyz",
            "snippet": {
                "topLevelComment": {
                    "snippet": {
                        "textDisplay":     "Great video about AI!",
                        "authorChannelId": {"value": "channel_abc"},
                        "likeCount":       25,
                    }
                },
                "videoId": "video_123",
                "totalReplyCount": 5,
            }
        }

        result = normalize_youtube_comment(raw)
        assert result is not None
        assert result.platform == "youtube"
        assert "Great video" in result.content


# ── Test Security Functions ────────────────────────────────────

class TestSecurity:
    """Tests for privacy and security utilities."""

    def test_hash_user_id_is_deterministic(self):
        """Same input must always produce same hash."""
        from shared.security import hash_user_id

        hash1 = hash_user_id("user_123")
        hash2 = hash_user_id("user_123")
        assert hash1 == hash2

    def test_hash_user_id_length(self):
        """SHA-256 hex digest must be 64 characters."""
        from shared.security import hash_user_id

        result = hash_user_id("test_user")
        assert len(result) == 64

    def test_hash_user_id_different_inputs(self):
        """Different inputs must produce different hashes."""
        from shared.security import hash_user_id

        hash1 = hash_user_id("user_A")
        hash2 = hash_user_id("user_B")
        assert hash1 != hash2

    def test_hash_empty_raises(self):
        """Empty user ID must raise ValueError."""
        from shared.security import hash_user_id

        with pytest.raises(ValueError):
            hash_user_id("")

    def test_anonymize_text_removes_email(self):
        """Email addresses must be removed from text."""
        from shared.security import anonymize_text

        text   = "Contact me at john@example.com for info"
        result = anonymize_text(text)

        assert "john@example.com" not in result
        assert "[email]" in result

    def test_anonymize_text_removes_url(self):
        """URLs must be removed."""
        from shared.security import anonymize_text

        text   = "Check out https://example.com for details"
        result = anonymize_text(text)

        assert "https://example.com" not in result
        assert "[url]" in result

    def test_anonymize_masks_mentions(self):
        """@mentions must be masked."""
        from shared.security import anonymize_text

        text   = "Thank you @realname for your help!"
        result = anonymize_text(text)

        assert "@realname" not in result
        assert "@[user]" in result

    def test_is_pii_free_blocks_forbidden_keys(self):
        """Dicts with PII keys must be flagged."""
        from shared.security import is_pii_free

        safe_data    = {"platform": "twitter", "post_count": 5}
        unsafe_data  = {"platform": "twitter", "email": "user@test.com"}

        assert is_pii_free(safe_data)   == True
        assert is_pii_free(unsafe_data) == False
