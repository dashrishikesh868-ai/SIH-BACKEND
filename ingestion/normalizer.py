"""
ingestion/normalizer.py
-----------------------
Converts raw API data from any platform into our standard RawPost format.

Think of this as a universal translator:
  Twitter data  ──► RawPost
  Telegram data ──► RawPost
  Reddit data   ──► RawPost
  YouTube data  ──► RawPost
"""

import re
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
try:
    from langdetect import detect, LangDetectException
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False
    detect = None  # type: ignore
    LangDetectException = Exception  # type: ignore

from loguru import logger
from shared.schemas import RawPost, EngagementMetrics
from shared.security import hash_user_id


def detect_language(text: str) -> Optional[str]:
    """
    Detects the language of a text string.
    Returns language code like 'en', 'es', 'ar', 'fr'.
    Returns None if detection fails or text is too short.
    """
    if not LANGDETECT_AVAILABLE:
        return "en"
    try:
        if not text or len(text.strip()) < 10:
            return None
        return detect(text)
    except LangDetectException:
        return None


def extract_hashtags(text: str) -> List[str]:
    """
    Finds all hashtags in text.
    Example: "I love #AI and #Python" → ["#AI", "#Python"]
    """
    if not text:
        return []
    return re.findall(r"#\w+", text)


def extract_mentions(text: str) -> List[str]:
    """
    Finds all @mentions in text.
    Example: "Hello @john and @mary" → ["@john", "@mary"]
    """
    if not text:
        return []
    return re.findall(r"@\w+", text)


def to_utc_datetime(value: Any) -> datetime:
    """
    Converts various datetime formats to a standardized UTC datetime.
    Handles: datetime objects, Unix timestamps, and ISO strings.
    """
    if value is None:
        return datetime.now(timezone.utc)

    # Already a datetime object
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc)
        return value.replace(tzinfo=timezone.utc)

    # Unix timestamp (integer or float)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)

    # ISO string like "2024-01-15T10:30:00Z"
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc)
        except ValueError:
            logger.warning(f"Could not parse datetime string: {value}")
            return datetime.now(timezone.utc)

    return datetime.now(timezone.utc)


def normalize_twitter_post(raw: Dict[str, Any]) -> Optional[RawPost]:
    """
    Converts a raw Twitter API v2 response into a normalized RawPost object.

    Args:
        raw: Dict returned by tweepy (tweet._json or tweet data dict)
    """
    try:
        # Get text content
        text = raw.get("text", "") or raw.get("full_text", "")
        if not text.strip():
            return None

        # Get user ID and hash it immediately
        user_id = str(
            raw.get("author_id")
            or raw.get("user", {}).get("id_str", "unknown")
        )

        # Extract engagement metrics
        metrics = raw.get("public_metrics", {})
        engagement = EngagementMetrics(
            likes=metrics.get("like_count", 0),
            shares=metrics.get("retweet_count", 0),
            replies=metrics.get("reply_count", 0),
        )

        return RawPost(
            record_id=str(uuid.uuid4()),
            platform="twitter",
            collected_at=datetime.now(timezone.utc),
            post_id=str(raw.get("id") or raw.get("id_str", "")),
            user_id_hashed=hash_user_id(user_id),
            content=text,
            language=raw.get("lang") or detect_language(text),
            location_raw=(
                raw.get("geo", {}).get("place_id")
                if raw.get("geo")
                else None
            ),
            hashtags=extract_hashtags(text),
            mentions=extract_mentions(text),
            engagement=engagement,
            media_type="text",
            parent_post_id=(
                raw.get("referenced_tweets", [{}])[0].get("id")
                if raw.get("referenced_tweets")
                else None
            ),
            raw_metadata={
                "conversation_id": raw.get("conversation_id"),
                "source": raw.get("source"),
            },
        )
    except Exception as e:
        logger.error(f"Failed to normalize Twitter post: {e}")
        return None


def normalize_telegram_post(raw: Dict[str, Any]) -> Optional[RawPost]:
    """
    Converts a raw Telegram message dict into a normalized RawPost object.

    Args:
        raw: Dict from telethon message or bot handler
    """
    try:
        text = raw.get("text") or raw.get("message", "")
        if not text or not text.strip():
            return None

        # Telegram user or channel ID
        sender_id = str(
            raw.get("sender_id") or raw.get("from_id") or "unknown"
        )

        return RawPost(
            record_id=str(uuid.uuid4()),
            platform="telegram",
            collected_at=datetime.now(timezone.utc),
            post_id=str(raw.get("id", uuid.uuid4())),
            user_id_hashed=hash_user_id(sender_id),
            content=text,
            language=detect_language(text),
            location_raw=None,
            hashtags=extract_hashtags(text),
            mentions=extract_mentions(text),
            engagement=EngagementMetrics(
                views=raw.get("views", 0),
                replies=raw.get("replies", 0),
            ),
            media_type="text",
            parent_post_id=(
                str(raw.get("reply_to_msg_id"))
                if raw.get("reply_to_msg_id")
                else None
            ),
            raw_metadata={
                "chat_id": str(raw.get("chat_id", "")),
                "forwards": raw.get("forwards", 0),
            },
        )
    except Exception as e:
        logger.error(f"Failed to normalize Telegram post: {e}")
        return None


def normalize_reddit_post(raw: Dict[str, Any]) -> Optional[RawPost]:
    """
    Converts a raw Reddit submission or comment into a normalized RawPost object.

    Args:
        raw: Dict from PRAW submission or comment
    """
    try:
        # Reddit posts have title + selftext; comments have body
        text = raw.get("body") or (
            f"{raw.get('title', '')} {raw.get('selftext', '')}".strip()
        )
        if not text.strip():
            return None

        author = str(raw.get("author") or "deleted")

        return RawPost(
            record_id=str(uuid.uuid4()),
            platform="reddit",
            collected_at=datetime.now(timezone.utc),
            post_id=str(raw.get("id", uuid.uuid4())),
            user_id_hashed=hash_user_id(author),
            content=text,
            language=detect_language(text),
            location_raw=raw.get("subreddit"),
            hashtags=extract_hashtags(text),
            mentions=extract_mentions(text),
            engagement=EngagementMetrics(
                likes=raw.get("score", 0),
                replies=raw.get("num_comments", 0),
            ),
            media_type="text",
            parent_post_id=raw.get("parent_id"),
            raw_metadata={
                "subreddit": raw.get("subreddit"),
                "flair": raw.get("link_flair_text"),
                "url": raw.get("url"),
            },
        )
    except Exception as e:
        logger.error(f"Failed to normalize Reddit post: {e}")
        return None


def normalize_youtube_comment(raw: Dict[str, Any]) -> Optional[RawPost]:
    """
    Converts a raw YouTube comment API response into a normalized RawPost object.

    Args:
        raw: Dict from YouTube Data API commentThread
    """
    try:
        snippet = (
            raw.get("snippet", {})
            .get("topLevelComment", {})
            .get("snippet", {})
        )
        text = snippet.get("textDisplay", "")
        if not text.strip():
            return None

        author_channel_id = (
            snippet.get("authorChannelId", {}).get("value", "unknown")
        )

        return RawPost(
            record_id=str(uuid.uuid4()),
            platform="youtube",
            collected_at=datetime.now(timezone.utc),
            post_id=raw.get("id", str(uuid.uuid4())),
            user_id_hashed=hash_user_id(author_channel_id),
            content=text,
            language=detect_language(text),
            location_raw=None,
            hashtags=extract_hashtags(text),
            mentions=extract_mentions(text),
            engagement=EngagementMetrics(
                likes=snippet.get("likeCount", 0),
            ),
            media_type="text",
            parent_post_id=raw.get("snippet", {}).get("videoId"),
            raw_metadata={
                "video_id": raw.get("snippet", {}).get("videoId"),
                "reply_count": raw.get("snippet", {}).get(
                    "totalReplyCount", 0
                ),
            },
        )
    except Exception as e:
        logger.error(f"Failed to normalize YouTube comment: {e}")
        return None


def normalize_facebook_post(raw: Dict[str, Any]) -> Optional[RawPost]:
    """
    Converts a raw Facebook Graph API post into a normalized RawPost object.

    Args:
        raw: Dict from Facebook Graph API post or feed item
    """
    try:
        text = raw.get("message") or raw.get("story") or raw.get("content", "")
        if not text.strip():
            return None

        author_id = str(raw.get("from", {}).get("id") or raw.get("author_id", "facebook_user"))
        created_str = raw.get("created_time")
        collected_at = datetime.now(timezone.utc)
        if created_str:
            try:
                collected_at = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
            except Exception:
                pass

        likes = 0
        reactions = raw.get("reactions", {})
        if isinstance(reactions, dict):
            likes = reactions.get("summary", {}).get("total_count", 0)
        elif isinstance(raw.get("likes"), int):
            likes = raw.get("likes")

        shares = 0
        shares_data = raw.get("shares", {})
        if isinstance(shares_data, dict):
            shares = shares_data.get("count", 0)
        elif isinstance(raw.get("shares"), int):
            shares = raw.get("shares")

        replies = 0
        comments_data = raw.get("comments", {})
        if isinstance(comments_data, dict):
            replies = comments_data.get("summary", {}).get("total_count", 0)
        elif isinstance(raw.get("comments"), int):
            replies = raw.get("comments")

        return RawPost(
            record_id=str(uuid.uuid4()),
            platform="facebook",
            collected_at=collected_at,
            post_id=str(raw.get("id", uuid.uuid4())),
            user_id_hashed=hash_user_id(author_id),
            content=text,
            language=detect_language(text),
            location_raw=raw.get("place", {}).get("name") if isinstance(raw.get("place"), dict) else None,
            hashtags=extract_hashtags(text),
            mentions=extract_mentions(text),
            engagement=EngagementMetrics(
                likes=likes,
                shares=shares,
                replies=replies,
            ),
            media_type="text" if not raw.get("attachments") else "mixed",
            parent_post_id=raw.get("parent_id"),
            raw_metadata={
                "page_name": raw.get("from", {}).get("name"),
                "permalink_url": raw.get("permalink_url"),
            },
        )
    except Exception as e:
        logger.error(f"Failed to normalize Facebook post: {e}")
        return None


def normalize_instagram_post(raw: Dict[str, Any]) -> Optional[RawPost]:
    """
    Converts a raw Instagram Graph API post or media object into a normalized RawPost object.

    Args:
        raw: Dict from Instagram Graph API media endpoint
    """
    try:
        text = raw.get("caption") or raw.get("content") or ""
        if not text.strip():
            return None

        author_id = str(raw.get("username") or raw.get("user_id", "instagram_user"))
        created_str = raw.get("timestamp") or raw.get("created_time")
        collected_at = datetime.now(timezone.utc)
        if created_str:
            try:
                collected_at = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
            except Exception:
                pass

        likes = raw.get("like_count", raw.get("likes", 0))
        comments = raw.get("comments_count", raw.get("replies", 0))

        raw_media_type = raw.get("media_type", "IMAGE")
        media_type = "image"
        if raw_media_type == "VIDEO":
            media_type = "video"
        elif raw_media_type in ("CAROUSEL_ALBUM", "mixed"):
            media_type = "mixed"

        return RawPost(
            record_id=str(uuid.uuid4()),
            platform="instagram",
            collected_at=collected_at,
            post_id=str(raw.get("id", uuid.uuid4())),
            user_id_hashed=hash_user_id(author_id),
            content=text,
            language=detect_language(text),
            location_raw=raw.get("location_raw"),
            hashtags=extract_hashtags(text),
            mentions=extract_mentions(text),
            engagement=EngagementMetrics(
                likes=likes,
                shares=raw.get("shares", 0),
                replies=comments,
            ),
            media_type=media_type,
            parent_post_id=raw.get("parent_id"),
            raw_metadata={
                "permalink": raw.get("permalink"),
                "username": raw.get("username"),
            },
        )
    except Exception as e:
        logger.error(f"Failed to normalize Instagram post: {e}")
        return None


# ── Master normalize function ─────────────────────────────────

def normalize(raw: Dict[str, Any], platform: str) -> Optional[RawPost]:
    """
    Main entry point for post normalization. Routes to the correct normalizer.

    Usage:
        post = normalize(raw_twitter_data, "twitter")
        post = normalize(raw_reddit_data, "reddit")
    """
    normalizers = {
        "twitter": normalize_twitter_post,
        "telegram": normalize_telegram_post,
        "reddit": normalize_reddit_post,
        "youtube": normalize_youtube_comment,
        "facebook": normalize_facebook_post,
        "instagram": normalize_instagram_post,
    }

    fn = normalizers.get(platform)
    if not fn:
        logger.warning(f"No normalizer found for platform: {platform}")
        return None

    return fn(raw)


__all__ = [
    "detect_language",
    "extract_hashtags",
    "extract_mentions",
    "to_utc_datetime",
    "normalize_twitter_post",
    "normalize_telegram_post",
    "normalize_reddit_post",
    "normalize_youtube_comment",
    "normalize_facebook_post",
    "normalize_instagram_post",
    "normalize",
]
