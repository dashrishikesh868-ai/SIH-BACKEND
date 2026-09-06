"""
SocialPulse API Gateway package.
"""

from gateway.main import (
    app,
    lifespan,
    ingestion_router,
    sentiment_router,
    demographics_router,
    trends_router,
    network_router,
)

__all__ = [
    "app",
    "lifespan",
    "ingestion_router",
    "sentiment_router",
    "demographics_router",
    "trends_router",
    "network_router",
]
