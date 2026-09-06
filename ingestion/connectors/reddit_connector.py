"""
ingestion/connectors/reddit_connector.py
-----------------------------------------
Fetches posts and comments from Reddit using PRAW.
Reddit is ideal for rich topical discussions and deep sentiment analysis.

HOW TO GET API KEYS:
1. Go to https://www.reddit.com/prefs/apps
2. Click "Create another app..." → choose "script"
3. Copy client_id and client_secret to your .env file
"""

import os
from typing import List, Optional, Any
from loguru import logger
from dotenv import load_dotenv
from ingestion.normalizer import normalize
from shared.schemas import RawPost

load_dotenv()

try:
    import praw
    PRAW_AVAILABLE = True
except ImportError:
    PRAW_AVAILABLE = False
    logger.warning("PRAW not installed. Run: pip install praw")


class RedditConnector:
    """
    Connects to Reddit and fetches submissions and comments.

    Simple usage:
        connector = RedditConnector()
        posts = connector.fetch_subreddit_posts("technology", limit=50)
    """

    def __init__(self) -> None:
        """Set up the Reddit API client."""
        self.reddit: Optional[Any] = None

        if not PRAW_AVAILABLE:
            return

        client_id = os.getenv("REDDIT_CLIENT_ID")
        client_secret = os.getenv("REDDIT_CLIENT_SECRET")
        user_agent = os.getenv("REDDIT_USER_AGENT", "SocialPulse/1.0")

        if not client_id or client_id == "REPLACE_WITH_YOUR_CLIENT_ID":
            logger.warning(
                "⚠️ Reddit API credentials not set. "
                "Add REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET to your .env file."
            )
            return

        try:
            # Read-only Reddit instance (no user password required)
            self.reddit = praw.Reddit(
                client_id=client_id,
                client_secret=client_secret,
                user_agent=user_agent,
            )
            self.reddit.read_only = True
            logger.info("✅ Reddit connector initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Reddit client: {e}")
            self.reddit = None

    def is_available(self) -> bool:
        """Check if the Reddit client is operational."""
        return self.reddit is not None

    def fetch_subreddit_posts(
        self,
        subreddit_name: str,
        limit: int = 50,
        sort: str = "hot",
    ) -> List[RawPost]:
        """
        Fetches posts from a subreddit.

        Args:
            subreddit_name: Name without r/ prefix (e.g., 'technology')
            limit:          Number of posts
            sort:           'hot', 'new', 'rising', or 'top'

        Returns:
            List of RawPost objects
        """
        if not self.is_available():
            logger.error("Reddit client not ready. Check your API keys in .env.")
            return []

        posts: List[RawPost] = []
        clean_name = subreddit_name.lstrip("r/").strip()

        try:
            logger.info(f"📰 Fetching {limit} {sort} posts from r/{clean_name}")

            subreddit = self.reddit.subreddit(clean_name)

            # Map sort method string to subreddit callables
            sort_map = {
                "hot": subreddit.hot,
                "new": subreddit.new,
                "rising": subreddit.rising,
                "top": subreddit.top,
            }
            fetch_fn = sort_map.get(sort, subreddit.hot)

            for submission in fetch_fn(limit=limit):
                raw = {
                    "id": submission.id,
                    "title": submission.title,
                    "selftext": submission.selftext,
                    "author": (
                        str(submission.author)
                        if submission.author
                        else "deleted"
                    ),
                    "score": submission.score,
                    "num_comments": submission.num_comments,
                    "created_utc": submission.created_utc,
                    "url": submission.url,
                    "subreddit": clean_name,
                    "link_flair_text": submission.link_flair_text,
                }
                post = normalize(raw, "reddit")
                if post:
                    posts.append(post)

            logger.success(f"✅ Fetched {len(posts)} posts from r/{clean_name}")
            return posts

        except Exception as e:
            logger.error(f"Error fetching from r/{clean_name}: {e}")
            return []

    def fetch_post_comments(
        self,
        post_id: str,
        limit: int = 50,
    ) -> List[RawPost]:
        """
        Fetches top comments from a Reddit post.

        Args:
            post_id: Reddit post ID (e.g., 'abc123')
            limit:   Max number of comments

        Returns:
            List of RawPost objects (one per comment)
        """
        if not self.is_available():
            return []

        comments: List[RawPost] = []

        try:
            submission = self.reddit.submission(id=post_id)
            # Replace MoreComments objects with actual comments
            submission.comments.replace_more(limit=0)

            count = 0
            for comment in submission.comments.list():
                if count >= limit:
                    break
                if not comment.body or comment.body == "[deleted]":
                    continue

                raw = {
                    "id": comment.id,
                    "body": comment.body,
                    "author": (
                        str(comment.author)
                        if comment.author
                        else "deleted"
                    ),
                    "score": comment.score,
                    "parent_id": comment.parent_id,
                    "subreddit": str(submission.subreddit),
                    "created_utc": comment.created_utc,
                }
                post = normalize(raw, "reddit")
                if post:
                    comments.append(post)
                    count += 1

            logger.info(f"Fetched {len(comments)} comments from post {post_id}")
            return comments

        except Exception as e:
            logger.error(f"Error fetching Reddit comments: {e}")
            return []

    def fetch_multiple_subreddits(
        self,
        subreddits: List[str],
        limit_each: int = 25,
    ) -> List[RawPost]:
        """
        Fetches posts from multiple subreddits at once.
        Useful for broad domain surveillance.
        """
        all_posts: List[RawPost] = []
        for sr in subreddits:
            posts = self.fetch_subreddit_posts(sr, limit=limit_each)
            all_posts.extend(posts)

        logger.success(f"✅ Total Reddit posts collected: {len(all_posts)}")
        return all_posts


# Module-level instance
reddit_connector = RedditConnector()

__all__ = ["RedditConnector", "reddit_connector"]
