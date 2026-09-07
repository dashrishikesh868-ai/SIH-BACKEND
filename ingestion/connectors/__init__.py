"""
ingestion/connectors/__init__.py
--------------------------------
Social platform connectors (Twitter, Telegram, Reddit, YouTube).
"""

from ingestion.connectors.twitter_connector import twitter_connector, TwitterConnector
from ingestion.connectors.telegram_connector import telegram_connector, TelegramConnector
from ingestion.connectors.reddit_connector import reddit_connector, RedditConnector
from ingestion.connectors.youtube_connector import youtube_connector, YouTubeConnector
from ingestion.connectors.facebook_connector import facebook_connector, FacebookConnector
from ingestion.connectors.instagram_connector import instagram_connector, InstagramConnector

__all__ = [
    "twitter_connector",
    "TwitterConnector",
    "telegram_connector",
    "TelegramConnector",
    "reddit_connector",
    "RedditConnector",
    "youtube_connector",
    "YouTubeConnector",
    "facebook_connector",
    "FacebookConnector",
    "instagram_connector",
    "InstagramConnector",
]
