"""
ingestion/connectors/youtube_connector.py
------------------------------------------
Fetches comments from YouTube videos using the YouTube Data API v3.

HOW TO GET API KEY:
1. Go to https://console.cloud.google.com/
2. Create a project → Enable "YouTube Data API v3"
3. Create API Key → Add to your .env file

Free quota: 10,000 units/day (each request costs 1-100 units)
"""

import os
from typing import List, Optional, Dict, Any
from loguru import logger
from dotenv import load_dotenv
from ingestion.normalizer import normalize
from shared.schemas import RawPost

load_dotenv()

try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    YOUTUBE_AVAILABLE = True
except ImportError:
    YOUTUBE_AVAILABLE = False
    logger.warning(
        "google-api-python-client not installed. "
        "Run: pip install google-api-python-client"
    )


class YouTubeConnector:
    """
    Fetches YouTube video comments for text analysis.
    Comments are great for understanding audience sentiment and public reception!

    Simple usage:
        connector = YouTubeConnector()
        posts = connector.fetch_video_comments("dQw4w9WgXcQ", max_results=100)
    """

    def __init__(self) -> None:
        """Set up the YouTube API client."""
        self.youtube: Optional[Any] = None

        if not YOUTUBE_AVAILABLE:
            return

        api_key = os.getenv("YOUTUBE_API_KEY")

        if not api_key or api_key == "REPLACE_WITH_YOUR_KEY":
            logger.warning(
                "⚠️ YouTube API key not set. "
                "Add YOUTUBE_API_KEY to your .env file."
            )
            return

        try:
            self.youtube = build("youtube", "v3", developerKey=api_key)
            logger.info("✅ YouTube connector initialized")
        except Exception as e:
            logger.error(f"Failed to initialize YouTube client: {e}")
            self.youtube = None

    def is_available(self) -> bool:
        """Check if the YouTube client is ready."""
        return self.youtube is not None

    def search_videos(
        self,
        query: str,
        max_results: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Searches YouTube for videos matching a query.
        Returns video metadata (id, title, channel, description).

        Args:
            query:       Search term
            max_results: Number of videos to find
        """
        if not self.is_available():
            return []

        try:
            response = self.youtube.search().list(
                part="snippet",
                q=query,
                type="video",
                maxResults=max_results,
                order="relevance",
            ).execute()

            videos: List[Dict[str, Any]] = []
            for item in response.get("items", []):
                snippet = item.get("snippet", {})
                videos.append({
                    "video_id": item["id"]["videoId"],
                    "title": snippet.get("title", ""),
                    "channel": snippet.get("channelTitle", ""),
                    "published": snippet.get("publishedAt", ""),
                    "description": snippet.get("description", ""),
                })

            logger.info(
                f"Found {len(videos)} YouTube videos for query: '{query}'"
            )
            return videos

        except Exception as e:
            logger.error(f"YouTube search error: {e}")
            return []

    def fetch_video_comments(
        self,
        video_id: str,
        max_results: int = 100,
    ) -> List[RawPost]:
        """
        Fetches top comments from a YouTube video.

        Args:
            video_id:    YouTube video ID (e.g., 'dQw4w9WgXcQ')
            max_results: Number of comments to fetch

        Returns:
            List of RawPost objects (one per comment)
        """
        if not self.is_available():
            logger.error("YouTube client not ready. Check your API key in .env.")
            return []

        posts: List[RawPost] = []
        page_token: Optional[str] = None
        fetched = 0

        logger.info(
            f"💬 Fetching up to {max_results} comments from video: {video_id}"
        )

        try:
            while fetched < max_results:
                this_batch = min(100, max_results - fetched)

                request_params: Dict[str, Any] = {
                    "part": "snippet",
                    "videoId": video_id,
                    "maxResults": this_batch,
                    "order": "relevance",
                    "textFormat": "plainText",
                }
                if page_token:
                    request_params["pageToken"] = page_token

                response = self.youtube.commentThreads().list(
                    **request_params
                ).execute()

                items = response.get("items", [])
                if not items:
                    break

                for item in items:
                    post = normalize(item, "youtube")
                    if post:
                        posts.append(post)
                        fetched += 1

                page_token = response.get("nextPageToken")
                if not page_token:
                    break

            logger.success(
                f"✅ Fetched {len(posts)} comments from video {video_id}"
            )
            return posts

        except Exception as e:
            if "commentsDisabled" in str(e):
                logger.warning(f"Comments are disabled for video {video_id}")
            else:
                logger.error(f"Error fetching YouTube comments for {video_id}: {e}")
            return []

    def fetch_comments_for_query(
        self,
        query: str,
        videos_count: int = 5,
        comments_per_video: int = 50,
    ) -> List[RawPost]:
        """
        Searches for videos by query then fetches their comments.
        Combines search + comment extraction into one unified call.
        """
        videos = self.search_videos(query, max_results=videos_count)
        if not videos:
            return []

        all_posts: List[RawPost] = []
        for video in videos:
            video_id = video["video_id"]
            logger.info(
                f"Fetching comments from: {video['title'][:50]}..."
            )
            posts = self.fetch_video_comments(
                video_id, max_results=comments_per_video
            )
            all_posts.extend(posts)

        logger.success(
            f"✅ Total YouTube comments collected: {len(all_posts)}"
        )
        return all_posts


# Module-level instance
youtube_connector = YouTubeConnector()

__all__ = ["YouTubeConnector", "youtube_connector"]
