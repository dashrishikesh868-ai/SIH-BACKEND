"""
ingestion/connectors/twitter_connector.py
-----------------------------------------
Fetches tweets from the Twitter API using Tweepy.
Requires a Twitter Developer Account with API v2 access.

HOW TO GET API KEYS:
1. Go to https://developer.twitter.com/
2. Create a project and app
3. Copy Bearer Token into your .env file
"""

import os
import time
from typing import List, Optional, Dict, Any
from loguru import logger
from dotenv import load_dotenv
from ingestion.normalizer import normalize
from shared.schemas import RawPost

load_dotenv()

# We use a simple try/except to verify if tweepy is installed
try:
    import tweepy
    TWEEPY_AVAILABLE = True
except ImportError:
    TWEEPY_AVAILABLE = False
    logger.warning("Tweepy not installed. Run: pip install tweepy")


class TwitterConnector:
    """
    Connects to Twitter API v2 and fetches tweets.

    Simple usage:
        connector = TwitterConnector()
        posts = connector.fetch_recent_tweets("artificial intelligence")
    """

    def __init__(self) -> None:
        """Set up the Twitter API client."""
        self.client: Optional[Any] = None

        if not TWEEPY_AVAILABLE:
            return

        bearer_token = os.getenv("TWITTER_BEARER_TOKEN")

        if not bearer_token or bearer_token == "REPLACE_WITH_YOUR_TOKEN":
            logger.warning(
                "⚠️ Twitter Bearer Token not set. "
                "Add TWITTER_BEARER_TOKEN to your .env file."
            )
            return

        # Create tweepy client (v2 API)
        try:
            self.client = tweepy.Client(
                bearer_token=bearer_token,
                wait_on_rate_limit=True,  # Auto-waits if rate limited
            )
            logger.info("✅ Twitter connector initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Twitter client: {e}")
            self.client = None

    def is_available(self) -> bool:
        """Check if the Twitter connection is ready."""
        return self.client is not None

    def fetch_recent_tweets(
        self,
        query: str,
        max_results: int = 100,
    ) -> List[RawPost]:
        """
        Searches for recent tweets matching a query.

        Args:
            query:       Search term (e.g., "climate change")
            max_results: How many tweets to fetch (max 100 per call)

        Returns:
            List of RawPost objects ready to be stored

        Example:
            posts = connector.fetch_recent_tweets("#AI", max_results=50)
        """
        if not self.is_available():
            logger.error("Twitter client not initialized. Check your API keys in .env.")
            return []

        # Cap at 100 (Twitter API v2 basic limit per request)
        max_results = min(max_results, 100)
        max_results = max(max_results, 10)  # Must be at least 10 for Twitter API

        # Add -is:retweet to avoid duplicate retweet content
        clean_query = f"{query} -is:retweet lang:en"

        logger.info(
            f"🔍 Fetching up to {max_results} tweets for query: '{query}'"
        )

        posts: List[RawPost] = []
        try:
            response = self.client.search_recent_tweets(
                query=clean_query,
                max_results=max_results,
                tweet_fields=[
                    "created_at",
                    "author_id",
                    "lang",
                    "public_metrics",
                    "referenced_tweets",
                    "conversation_id",
                    "geo",
                ],
                expansions=["author_id", "geo.place_id"],
            )

            if not response or not response.data:
                logger.info(f"No tweets found for query: '{query}'")
                return []

            # Normalize each tweet into our standard format
            for tweet in response.data:
                tweet_dict = {
                    "id": tweet.id,
                    "id_str": str(tweet.id),
                    "text": tweet.text,
                    "author_id": str(tweet.author_id),
                    "lang": tweet.lang,
                    "public_metrics": tweet.public_metrics or {},
                    "referenced_tweets": tweet.referenced_tweets,
                    "conversation_id": tweet.conversation_id,
                    "created_at": tweet.created_at,
                }

                post = normalize(tweet_dict, "twitter")
                if post:
                    posts.append(post)

            logger.success(
                f"✅ Fetched and normalized {len(posts)} tweets for query: '{query}'"
            )
            return posts

        except tweepy.TooManyRequests:
            logger.warning(
                "⏳ Twitter rate limit hit. Waiting 60 seconds..."
            )
            time.sleep(60)
            return []

        except tweepy.TwitterServerError as e:
            logger.error(f"Twitter server error: {e}")
            return []

        except Exception as e:
            logger.error(f"Unexpected error fetching tweets: {e}")
            return []

    def fetch_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetches public profile info for a Twitter user.
        Returns raw dict (normalizer handles hashing).
        """
        if not self.is_available():
            return None

        try:
            user = self.client.get_user(
                id=user_id,
                user_fields=[
                    "description",
                    "location",
                    "public_metrics",
                    "created_at",
                    "verified",
                ],
            )

            if not user or not user.data:
                return None

            u = user.data
            metrics = u.public_metrics or {}
            return {
                "id_str": str(u.id),
                "username": u.username,
                "bio": u.description,
                "location_raw": u.location,
                "follower_count": metrics.get("followers_count", 0),
                "following_count": metrics.get("following_count", 0),
                "post_count": metrics.get("tweet_count", 0),
                "verified": bool(u.verified),
            }

        except Exception as e:
            logger.error(f"Error fetching Twitter user {user_id}: {e}")
            return None


# Module-level instance (create once, reuse everywhere)
twitter_connector = TwitterConnector()

__all__ = ["TwitterConnector", "twitter_connector"]
