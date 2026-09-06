"""
database/supabase_client.py
---------------------------
Supabase Python SDK client wrapper.
Provides access to Supabase Auth, Storage, and Realtime/REST API.

Usage:
    from database.supabase_client import get_supabase_client, supabase_client

    client = get_supabase_client()
    if client:
        # Query tables directly via Supabase SDK
        data = client.table("raw_posts").select("*").limit(10).execute()
"""

import os
from typing import Optional, Dict, Any
from dotenv import load_dotenv
from loguru import logger

load_dotenv()

try:
    from supabase import create_client, Client
    SUPABASE_SDK_AVAILABLE = True
except ImportError:
    SUPABASE_SDK_AVAILABLE = False
    Client = None  # type: ignore


class SupabaseClientManager:
    """
    Manages the Supabase SDK client connection and health checks.
    """

    def __init__(self):
        self.url: Optional[str] = (
            os.getenv("SUPABASE_URL")
            or os.getenv("NEXT_PUBLIC_SUPABASE_URL")
        )
        self.key: Optional[str] = (
            os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            or os.getenv("SUPABASE_KEY")
            or os.getenv("SUPABASE_ANON_KEY")
            or os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY")
        )
        self._client: Optional[Client] = None
        self._initialize()

    def _initialize(self) -> None:
        """Initialize the Supabase client if credentials are provided."""
        if not SUPABASE_SDK_AVAILABLE:
            logger.debug("supabase-py SDK is not installed.")
            return

        if not self.url or not self.key or "YOUR-PROJECT" in self.url:
            logger.info("Supabase API keys not configured. Operating in database/SQLAlchemy mode.")
            return

        try:
            self._client = create_client(self.url, self.key)
            logger.success(f"✅ Supabase SDK connected to project: {self.url}")
        except Exception as e:
            logger.error(f"Failed to initialize Supabase SDK client: {e}")
            self._client = None

    @property
    def client(self) -> Optional[Client]:
        """Returns active Supabase client instance or None."""
        if not self._client and self.url and self.key:
            self._initialize()
        return self._client

    def is_configured(self) -> bool:
        """Check if Supabase credentials are configured."""
        return bool(self.url and self.key and "YOUR-PROJECT" not in self.url)

    def get_status(self) -> Dict[str, Any]:
        """Returns the operational status of the Supabase integration."""
        return {
            "configured": self.is_configured(),
            "sdk_available": SUPABASE_SDK_AVAILABLE,
            "project_url": self.url if self.is_configured() else None,
            "has_service_role": bool(os.getenv("SUPABASE_SERVICE_ROLE_KEY")),
        }


# Singleton manager instance
supabase_manager = SupabaseClientManager()


def get_supabase_client() -> Optional[Client]:
    """Helper function to get the current Supabase client."""
    return supabase_manager.client


__all__ = [
    "supabase_manager",
    "get_supabase_client",
    "SupabaseClientManager",
]
