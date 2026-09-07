"""
ingestion/connectors/telegram_connector.py
------------------------------------------
Fetches messages from Telegram channels using Telethon.
Telethon connects via Telegram's MTProto protocol for high-performance retrieval.

HOW TO GET API KEYS:
1. Go to https://my.telegram.org/apps
2. Create an app — copy API_ID and API_HASH
3. (Optional) Get Bot Token from @BotFather on Telegram
4. Add credentials to your .env file
"""

import os
from typing import Any, List, Optional
from loguru import logger
from dotenv import load_dotenv
from ingestion.normalizer import normalize
from shared.schemas import RawPost

load_dotenv()

# Check if telethon is installed
try:
    from telethon.sync import TelegramClient
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False
    logger.warning("Telethon not installed. Run: pip install telethon")


class TelegramConnector:
    """
    Connects to Telegram and fetches messages from public channels or groups.

    Simple usage:
        connector = TelegramConnector()
        posts = connector.fetch_channel_messages("durov", limit=50)

    NOTE: First run with user credentials may prompt in terminal for phone verification.
    This creates a local session file (socialpulse_session.session) so you stay logged in.
    """

    def __init__(self) -> None:
        """Set up the Telegram client."""
        self.api_id = os.getenv("TELEGRAM_API_ID")
        self.api_hash = os.getenv("TELEGRAM_API_HASH")
        self.client: Optional[Any] = None

        if not TELETHON_AVAILABLE:
            return

        if not self.api_id or self.api_id == "REPLACE_WITH_YOUR_API_ID":
            logger.warning(
                "⚠️ Telegram API credentials not set. "
                "Add TELEGRAM_API_ID and TELEGRAM_API_HASH to your .env file."
            )
            return

        try:
            # Session file saved locally so authentication persists
            self.client = TelegramClient(
                "socialpulse_session",
                int(self.api_id),
                self.api_hash,
            )
            logger.info("✅ Telegram connector initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Telegram client: {e}")
            self.client = None

    def is_available(self) -> bool:
        """Check if the Telegram client is ready."""
        return self.client is not None

    def fetch_channel_messages(
        self,
        channel_username: str,
        limit: int = 50,
    ) -> List[RawPost]:
        """
        Fetches recent messages from a public Telegram channel.

        Args:
            channel_username: Channel username without '@' (e.g., 'techcrunch')
            limit:            Number of messages to fetch

        Returns:
            List of normalized RawPost objects
        """
        if not self.is_available():
            logger.error("Telegram client not ready. Check your API keys in .env.")
            return []

        clean_username = channel_username.lstrip("@").strip()
        posts: List[RawPost] = []

        try:
            logger.info(
                f"📨 Fetching {limit} messages from Telegram channel: @{clean_username}"
            )

            # Connect and fetch messages
            with self.client:
                messages = self.client.get_messages(clean_username, limit=limit)

                for msg in messages:
                    # Skip empty messages or media-only messages without captions
                    text = msg.text or ""
                    if not text.strip():
                        continue

                    raw = {
                        "id": msg.id,
                        "text": text,
                        "sender_id": str(msg.sender_id or clean_username),
                        "chat_id": str(msg.chat_id),
                        "reply_to_msg_id": msg.reply_to_msg_id,
                        "views": getattr(msg, "views", 0) or 0,
                        "forwards": getattr(msg, "forwards", 0) or 0,
                        "replies": (
                            getattr(msg.replies, "replies", 0)
                            if getattr(msg, "replies", None)
                            else 0
                        ),
                    }

                    post = normalize(raw, "telegram")
                    if post:
                        posts.append(post)

            logger.success(
                f"✅ Fetched {len(posts)} messages from @{clean_username}"
            )
            return posts

        except Exception as e:
            logger.error(f"Failed to fetch from Telegram @{clean_username}: {e}")
            return []

    def fetch_multiple_channels(
        self,
        channels: List[str],
        limit_per_channel: int = 30,
    ) -> List[RawPost]:
        """
        Fetches from multiple Telegram channels at once.

        Args:
            channels:          List of channel usernames
            limit_per_channel: Max messages per channel

        Returns:
            Combined list of posts from all channels
        """
        all_posts: List[RawPost] = []
        for channel in channels:
            posts = self.fetch_channel_messages(channel, limit=limit_per_channel)
            all_posts.extend(posts)
            logger.info(f"Collected {len(posts)} posts from @{channel}")

        logger.success(f"✅ Total Telegram posts collected: {len(all_posts)}")
        return all_posts


# Module-level instance
telegram_connector = TelegramConnector()

__all__ = ["TelegramConnector", "telegram_connector"]
