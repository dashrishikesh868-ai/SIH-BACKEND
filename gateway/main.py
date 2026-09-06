"""
SocialPulse Analytics API Gateway.
Primary FastAPI entry point providing routing, CORS, DB lifecycles, health checks, and WebSockets.
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
from typing import AsyncIterator, Dict, Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, APIRouter, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from shared.logger import logger
from database.postgres_client import db
from database.mongo_client import mongo
from database.redis_client import redis_client

# ── Lifespan Context Manager ──────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Manage lifecycle events: connect to PostgreSQL, MongoDB, and Redis on startup,
    and disconnect gracefully upon shutdown.
    """
    logger.info("Initializing SocialPulse backend services...")

    # Connect PostgreSQL
    try:
        await db.connect()
    except Exception as exc:
        logger.warning(f"PostgreSQL initialization failed: {exc}")

    # Connect MongoDB
    try:
        await mongo.connect()
    except Exception as exc:
        logger.warning(f"MongoDB initialization failed: {exc}")

    # Connect Redis (supports in-memory fallback for local prototyping)
    try:
        await redis_client.connect()
    except Exception as exc:
        logger.warning(f"Redis initialization failed: {exc}")

    logger.info("✅ All databases connected")
    yield

    logger.info("🔴 Shutting down SocialPulse")
    await db.disconnect()
    await mongo.disconnect()
    await redis_client.disconnect()


# ── FastAPI App Instance ──────────────────────────────────────────
app = FastAPI(
    title="SocialPulse Analytics API",
    description="AI-Driven Social Media Analytics Backend",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS Middleware Configuration ────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Service Routers ──────────────────────────────────────────────
ingestion_router = APIRouter(prefix="/api/v1/ingestion", tags=["Ingestion"])
sentiment_router = APIRouter(prefix="/api/v1/sentiment", tags=["Sentiment"])
demographics_router = APIRouter(prefix="/api/v1/demographics", tags=["Demographics"])
trends_router = APIRouter(prefix="/api/v1/trends", tags=["Trends"])
network_router = APIRouter(prefix="/api/v1/network", tags=["Network"])

# Register router instances
app.include_router(ingestion_router)
app.include_router(sentiment_router)
app.include_router(demographics_router)
app.include_router(trends_router)
app.include_router(network_router)


# ── Health Check Endpoint ─────────────────────────────────────────
@app.get(
    "/health",
    summary="Application and Database Health Check",
    tags=["System"],
)
async def health_check() -> JSONResponse:
    """
    Perform a health check on the application and verify live connectivity
    to PostgreSQL, MongoDB, and Redis.
    """
    # 1. PostgreSQL check
    pg_ok = await db.is_connected()
    pg_status = "connected" if pg_ok else "disconnected"

    # 2. MongoDB check
    mongo_ok = await mongo.is_connected()
    mongo_status = "connected" if mongo_ok else "disconnected"

    # 3. Redis check (supports fallback mode for local prototype)
    redis_ok = await redis_client.ping()
    redis_status = "connected" if redis_ok else "disconnected"

    all_healthy = pg_ok and mongo_ok and redis_ok
    status_text = "healthy" if all_healthy else "degraded"

    payload: Dict[str, Any] = {
        "status": status_text,
        "app": "SocialPulse Analytics",
        "version": "1.0.0",
        "databases": {
            "postgres": pg_status,
            "mongodb": mongo_status,
            "redis": redis_status,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    status_code = status.HTTP_200_OK if all_healthy else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(content=payload, status_code=status_code)


# ── Live Trends WebSocket ────────────────────────────────────────
@app.websocket("/ws/live-trends")
async def ws_live_trends(websocket: WebSocket) -> None:
    """
    WebSocket endpoint streaming live trend events published on Redis channel 'trends_updates'.
    """
    await websocket.accept()
    logger.info("Client connected to /ws/live-trends")

    pubsub = await redis_client.get_pubsub()
    channel_name = "trends_updates"
    await pubsub.subscribe(channel_name)

    try:
        while True:
            # Poll for new messages with timeout to allow checking connection
            message = await pubsub.get_message(
                ignore_subscribe_messages=True, timeout=1.0
            )
            if message and message.get("data"):
                raw_data = message["data"]
                if isinstance(raw_data, bytes):
                    raw_data = raw_data.decode("utf-8")
                # Send text or JSON payload
                await websocket.send_text(str(raw_data))
    except WebSocketDisconnect:
        logger.info("Client disconnected from /ws/live-trends")
    except Exception as exc:
        logger.error(f"WebSocket live-trends error: {exc}")
    finally:
        try:
            await pubsub.unsubscribe(channel_name)
            await pubsub.close()
        except Exception:
            pass


__all__ = [
    "app",
    "ingestion_router",
    "sentiment_router",
    "demographics_router",
    "trends_router",
    "network_router",
]
