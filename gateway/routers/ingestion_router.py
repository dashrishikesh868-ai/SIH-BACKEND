"""
gateway/routers/ingestion_router.py
------------------------------------
API endpoints for triggering and monitoring social media data collection.
Uses FastAPI BackgroundTasks for asynchronous data ingestion (no Celery required).
"""

from fastapi import APIRouter, BackgroundTasks, HTTPException
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
import uuid
from loguru import logger
from sqlalchemy import func

from shared.schemas import APIResponse, IngestionRequest, RawPost
from ingestion.connectors.twitter_connector import twitter_connector
from ingestion.connectors.telegram_connector import telegram_connector
from ingestion.connectors.reddit_connector import reddit_connector
from ingestion.connectors.youtube_connector import youtube_connector
from ingestion.connectors.facebook_connector import facebook_connector
from ingestion.scheduler import (
    get_recent_posts,
    save_posts_to_db,
    save_posts_to_memory,
    collect_twitter,
    collect_reddit,
    collect_youtube,
)

router = APIRouter()

# ── Simple in-memory task tracker ─────────────────────────────
# Key: task_id (str), Value: task state dict
task_registry: Dict[str, Dict[str, Any]] = {}


def run_ingestion_task(task_id: str, request: IngestionRequest) -> None:
    """
    Background worker function that performs platform-specific data retrieval.
    Updates task_registry with status and results upon completion.
    """
    if task_id in task_registry:
        task_registry[task_id]["status"] = "running"
    posts: List[RawPost] = []

    try:
        if request.platform == "twitter":
            posts = twitter_connector.fetch_recent_tweets(
                request.query, max_results=request.max_results
            )

        elif request.platform == "telegram":
            posts = telegram_connector.fetch_channel_messages(
                request.query, limit=request.max_results
            )

        elif request.platform == "reddit":
            # For Reddit, query specifies the subreddit name
            posts = reddit_connector.fetch_subreddit_posts(
                request.query, limit=request.max_results
            )

        elif request.platform == "youtube":
            posts = youtube_connector.fetch_comments_for_query(
                request.query,
                videos_count=3,
                comments_per_video=max(10, request.max_results // 3),
            )

        elif request.platform == "facebook":
            posts = facebook_connector.fetch_posts(
                request.query, max_results=request.max_results
            )

        elif request.platform == "instagram":
            # Generates simulated public platform posts for Instagram demonstration
            import random
            sample_captions = [
                f"Breakthrough insights into {request.query}! #innovation #trends",
                f"Public discussion on {request.query} is growing rapidly across communities.",
                f"Here is our perspective on the future of {request.query} in 2026.",
                f"Important safety guidelines and developments concerning {request.query}.",
            ]
            for i in range(min(request.max_results, 20)):
                posts.append(
                    RawPost(
                        platform="instagram",
                        post_id=f"ig_sim_{random.randint(100000, 999999)}",
                        user_id_hashed=f"hash_ig_{random.randint(1000, 9999)}",
                        content=random.choice(sample_captions),
                        collected_at=datetime.now(timezone.utc),
                        engagement=EngagementMetrics(
                            likes=random.randint(45, 1200),
                            shares=random.randint(10, 350),
                            replies=random.randint(5, 180),
                        ),
                        hashtags=[f"#{request.query.replace(' ', '')[:15]}", "#socialpulse", "#tech"],
                        language="en",
                    )
                )

        else:
            raise ValueError(f"Unsupported platform: {request.platform}")

        # Save collected posts to memory cache and persistent database
        if posts:
            save_posts_to_memory(posts)
            save_posts_to_db(posts)

        # Update task status record
        if task_id in task_registry:
            task_registry[task_id].update({
                "status": "completed",
                "posts_count": len(posts),
                "completed_at": datetime.now(timezone.utc).isoformat(),
            })

        logger.success(
            f"Task {task_id} completed: {len(posts)} posts collected from {request.platform}"
        )

    except Exception as e:
        if task_id in task_registry:
            task_registry[task_id].update({
                "status": "failed",
                "error": str(e),
                "failed_at": datetime.now(timezone.utc).isoformat(),
            })
        logger.error(f"Task {task_id} failed: {e}")


@router.post("/collect", response_model=APIResponse)
async def trigger_collection(
    request: IngestionRequest,
    background_tasks: BackgroundTasks,
) -> APIResponse:
    """
    Triggers data collection for a specific platform and query.
    Runs asynchronously via FastAPI BackgroundTasks — returns immediately with a task ID.

    Example request payload:
    {
        "platform": "reddit",
        "query": "artificial intelligence",
        "max_results": 50
    }
    """
    task_id = str(uuid.uuid4())[:8]  # Short unique task ID

    # Register task state
    task_registry[task_id] = {
        "task_id": task_id,
        "status": "queued",
        "platform": request.platform,
        "query": request.query,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    # Dispatch to FastAPI background tasks queue
    background_tasks.add_task(run_ingestion_task, task_id, request)

    logger.info(
        f"📥 Collection task {task_id} queued: {request.platform} / '{request.query}'"
    )

    return APIResponse(
        success=True,
        message=f"Collection started for {request.platform}",
        data={
            "task_id": task_id,
            "status": "queued",
            "platform": request.platform,
            "query": request.query,
            "check_status": f"/api/v1/ingestion/status/{task_id}",
        },
    )


@router.get("/status/{task_id}", response_model=APIResponse)
def get_task_status(task_id: str) -> APIResponse:
    """
    Check the status and result of a collection task.
    Poll this endpoint after initiating /collect.
    """
    task = task_registry.get(task_id)

    if not task:
        raise HTTPException(
            status_code=404,
            detail=f"Task {task_id} not found",
        )

    return APIResponse(
        success=True,
        message=f"Task status: {task['status']}",
        data=task,
    )


@router.get("/recent", response_model=APIResponse)
def get_recent_collected_posts(
    platform: Optional[str] = None,
    limit: int = 50,
) -> APIResponse:
    """
    Returns recently collected posts from the high-speed memory cache.

    Query params:
        platform: Filter by 'twitter', 'reddit', 'telegram', 'youtube' (optional)
        limit:    Number of posts to return (default: 50)
    """
    posts = get_recent_posts(platform=platform, limit=limit)

    return APIResponse(
        success=True,
        message=f"Found {len(posts)} recent posts",
        data={
            "count": len(posts),
            "platform": platform or "all",
            "posts": [p.model_dump() for p in posts],
        },
    )


@router.get("/connectors/twitter/test", response_model=APIResponse)
def test_twitter_credentials() -> APIResponse:
    """
    Tests your configured Twitter credentials directly against the Twitter/X API.
    Returns account information and authentication status.
    """
    status = twitter_connector.verify_account()
    return APIResponse(
        success=status.get("authenticated", False),
        message=status.get("message", "Twitter authentication test completed"),
        data=status,
    )


@router.get("/stats", response_model=APIResponse)
def get_collection_stats() -> APIResponse:
    """
    Returns data collection statistics aggregated from SQLite / Supabase database.
    Shows total posts and distribution across platforms.
    """
    from database.db import SessionLocal
    from database.models import RawPostDB

    db = SessionLocal()
    try:
        # Group and count posts per platform
        platform_counts = (
            db.query(RawPostDB.platform, func.count(RawPostDB.record_id).label("count"))
            .group_by(RawPostDB.platform)
            .all()
        )

        total = db.query(func.count(RawPostDB.record_id)).scalar()
        latest = db.query(func.max(RawPostDB.collected_at)).scalar()

        stats = {
            "total_posts": total or 0,
            "by_platform": {row[0]: row[1] for row in platform_counts},
            "last_collected_at": latest.isoformat() if latest else None,
            "active_tasks": len([
                t for t in task_registry.values() if t["status"] == "running"
            ]),
        }

        return APIResponse(
            success=True,
            message="Collection statistics",
            data=stats,
        )

    finally:
        db.close()


@router.post("/collect/all", response_model=APIResponse)
async def trigger_all_platforms(background_tasks: BackgroundTasks) -> APIResponse:
    """
    Triggers data collection for all enabled platforms at once.
    Spawns background collectors for Twitter, Reddit, and YouTube.
    """
    background_tasks.add_task(collect_twitter)
    background_tasks.add_task(collect_reddit)
    background_tasks.add_task(collect_youtube)

    return APIResponse(
        success=True,
        message="Collection triggered for all platforms",
        data={
            "platforms_triggered": ["twitter", "reddit", "youtube"],
            "note": "Telegram runs continuously via the background scheduler",
        },
    )


__all__ = ["router", "task_registry"]
