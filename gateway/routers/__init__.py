"""
gateway/routers/__init__.py
---------------------------
Exposes API route handlers.
"""

from gateway.routers.ingestion_router import router as ingestion_router
from gateway.routers.sentiment_router import router as sentiment_router

__all__ = ["ingestion_router", "sentiment_router"]
