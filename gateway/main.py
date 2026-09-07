"""
gateway/main.py
---------------
The main FastAPI application.
This is where all the pieces connect.

To run: python run.py
Then open: http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import AsyncIterator, Dict, Any
from loguru import logger
import sqlalchemy

from database.db import create_all_tables, engine
from ingestion.scheduler import start_scheduler, stop_scheduler, scheduler


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Runs on application startup and shutdown.
    Startup:  creates database tables, starts the background collection scheduler
    Shutdown: stops the background scheduler cleanly
    """
    # ── STARTUP ───────────────────────────────────────────────
    logger.info("🚀 Starting SocialPulse Analytics API...")

    # Create all database tables (safe if they already exist)
    try:
        create_all_tables()
        logger.info("✅ Database tables ready")
    except Exception as e:
        logger.warning(f"Database table verification deferred: {e}")

    # Start background data collection scheduler
    try:
        start_scheduler()
        logger.info("✅ Background scheduler started")
    except Exception as e:
        logger.warning(f"Background scheduler initialization deferred: {e}")

    logger.success(
        "✅ SocialPulse is running! Open http://127.0.0.1:8000/docs to explore the API"
    )

    yield  # App runs and serves requests here

    # ── SHUTDOWN ──────────────────────────────────────────────
    logger.info("🔴 Shutting down SocialPulse...")
    try:
        stop_scheduler()
    except Exception as e:
        logger.warning(f"Error stopping scheduler: {e}")
    logger.info("✅ Scheduler stopped. Goodbye!")


# ── Create FastAPI App ────────────────────────────────────────
app = FastAPI(
    title="SocialPulse Analytics API",
    description="""
    ## AI-Driven Social Media Analytics

    Collects data from Twitter, Telegram, Reddit & YouTube,
    then analyzes sentiment, demographics, trends, and networks.

    ### Quick Start:
    1. Add your API keys to the `.env` file
    2. Run `python run.py`
    3. Open `/docs` to explore all endpoints
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── Allow browser requests from any origin ────────────────────
# (Fine for local prototype — restrict in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Include Routers ───────────────────────────────────────────
# We include them with try/except so the application still starts
# even before all pipeline routers are generated.

try:
    from gateway.routers.ingestion_router import router as ingestion_router

    app.include_router(
        ingestion_router,
        prefix="/api/v1/ingestion",
        tags=["📥 Data Ingestion"],
    )
except Exception as e:
    logger.warning(f"Ingestion router not loaded: {e}")

try:
    from gateway.routers.sentiment_router import router as sentiment_router

    app.include_router(
        sentiment_router,
        prefix="/api/v1/sentiment",
        tags=["💬 Sentiment Analysis"],
    )
except Exception as e:
    logger.debug(f"Sentiment router not loaded yet: {e}")

try:
    from gateway.routers.demographics_router import router as demo_router

    app.include_router(
        demo_router,
        prefix="/api/v1/demographics",
        tags=["👥 Demographics"],
    )
except Exception as e:
    logger.debug(f"Demographics router not loaded yet: {e}")

try:
    from gateway.routers.trends_router import router as trends_router

    app.include_router(
        trends_router,
        prefix="/api/v1/trends",
        tags=["📈 Trends"],
    )
except Exception as e:
    logger.debug(f"Trends router not loaded yet: {e}")

try:
    from gateway.routers.network_router import router as network_router

    app.include_router(
        network_router,
        prefix="/api/v1/network",
        tags=["🕸️ Network Analysis"],
    )
except Exception as e:
    logger.debug(f"Network router not loaded yet: {e}")

try:
    from gateway.routers.supabase_router import router as supabase_router

    app.include_router(
        supabase_router,
        prefix="/api/v1/supabase",
        tags=["⚡ Supabase Integration"],
    )
except Exception as e:
    logger.debug(f"Supabase router not loaded: {e}")

try:
    from gateway.routers.ai_insights_router import router as ai_insights_router

    app.include_router(
        ai_insights_router,
        prefix="/api/v1/ai-insights",
        tags=["🧠 AI 5-Vector Synthesis"],
    )
except Exception as e:
    logger.debug(f"AI Insights router not loaded: {e}")

try:
    from gateway.routers.alerts_router import router as alerts_router

    app.include_router(
        alerts_router,
        prefix="/api/v1/alerts",
        tags=["🚨 Cognitive Threat Alerts"],
    )
except Exception as e:
    logger.debug(f"Alerts router not loaded: {e}")


# ── Health Check Endpoint ─────────────────────────────────────
@app.get("/health", tags=["⚙️ System"])
def health_check() -> Dict[str, Any]:
    """
    Check if the API is running correctly.
    Returns Supabase / database connectivity and background scheduler status.
    """
    from database.db import get_db_info
    from database.supabase_client import supabase_manager

    db_info = get_db_info()
    db_status = "connected" if db_info.get("connected") else "error"
    scheduler_running = bool(scheduler and scheduler.running)

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "app": "SocialPulse Analytics",
        "version": "1.0.0",
        "database": {
            "status": db_status,
            "is_supabase": db_info.get("is_supabase", False),
            "dialect": db_info.get("dialect", "sqlite"),
            "target": db_info.get("target", "unknown"),
            "error": db_info.get("error"),
        },
        "supabase_sdk": supabase_manager.get_status(),
        "scheduler_running": scheduler_running,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "docs_url": "/docs",
    }


# ── Root Endpoint ─────────────────────────────────────────────
@app.get("/", tags=["⚙️ System"])
def root() -> Dict[str, Any]:
    """Welcome message and quick navigation endpoints."""
    return {
        "message": "👋 Welcome to SocialPulse Analytics API",
        "version": "1.0.0",
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "ingestion": "/api/v1/ingestion",
            "sentiment": "/api/v1/sentiment",
            "demographics": "/api/v1/demographics",
            "trends": "/api/v1/trends",
            "network": "/api/v1/network",
        },
    }


# Router aliases for module exports
ingestion_router = getattr(app, "ingestion_router", None)
sentiment_router = getattr(app, "sentiment_router", None)
demographics_router = demo_router if 'demo_router' in locals() else None
trends_router = trends_router if 'trends_router' in locals() else None
network_router = network_router if 'network_router' in locals() else None
supabase_router = supabase_router if 'supabase_router' in locals() else None

__all__ = [
    "app",
    "lifespan",
    "ingestion_router",
    "sentiment_router",
    "demographics_router",
    "trends_router",
    "network_router",
    "supabase_router",
]
