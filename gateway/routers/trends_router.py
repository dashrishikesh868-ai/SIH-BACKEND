"""
gateway/routers/trends_router.py
----------------------------------
All FastAPI endpoints for trend detection.

Endpoints:
  POST /api/v1/trends/process         → process posts for trends
  GET  /api/v1/trends/current         → get current top trends
  GET  /api/v1/trends/topics          → get topic clusters
  GET  /api/v1/trends/anomalies       → get detected anomalies
  GET  /api/v1/trends/keyword-velocity→ check one keyword velocity
  GET  /api/v1/trends/history         → trend history for a topic
  GET  /api/v1/trends/summary         → high-level trend stats
  GET  /api/v1/trends/platform-split  → trends per platform
  GET  /api/v1/trends/window-stats    → window manager stats
  POST /api/v1/trends/refresh         → trigger fresh trend detection
"""

from fastapi import APIRouter, BackgroundTasks, Query
from typing import Optional
from loguru import logger

from shared.schemas import APIResponse
from trends.pipeline   import trends_pipeline
from trends.aggregator import trends_aggregator
from trends.window_manager import window_manager

router = APIRouter()


# ── ENDPOINTS ──────────────────────────────────────────────────

@router.post(
    "/process",
    response_model=APIResponse,
    summary="Process collected posts for trends",
)
async def process_posts_for_trends(
    background_tasks: BackgroundTasks,
    limit: int = Query(
        default=200,
        ge=10,
        le=1000,
        description="Number of recent posts to process",
    ),
):
    """
    Fetches recent posts from the database and runs
    full trend detection on them.

    This runs in the BACKGROUND so you get an immediate response.

    **When to use:**
    After collecting new data from the Ingestion page,
    run this to update your trends.

    **Processing steps:**
    1. Extract keywords from each post
    2. Update rolling time windows
    3. Run topic modeling (BERTopic)
    4. Score and rank all trends
    5. Detect anomalies
    6. Save snapshots to database
    """
    background_tasks.add_task(
        trends_pipeline.process_new_posts_from_db,
        limit=limit,
    )

    return APIResponse(
        success = True,
        message = f"Trend processing started for up to {limit} posts",
        data    = {
            "status":        "running in background",
            "limit":         limit,
            "check_results": "/api/v1/trends/current",
        }
    )


@router.get(
    "/current",
    response_model=APIResponse,
    summary="Get current top trending topics",
)
def get_current_trends(
    top_n: int = Query(
        default=20,
        ge=1,
        le=100,
        description="How many trends to return",
    ),
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform",
    ),
    window_hours: int = Query(
        default=1,
        ge=1,
        le=24,
        description="Time window: 1, 6, or 24 hours",
    ),
):
    """
    Returns the current top trending topics.

    First checks the live window manager (real-time data),
    then falls back to the database if no live data available.

    Each trend includes:
      - rank:             Position (1 = hottest)
      - topic:            Keyword or topic name
      - trend_score:      Score 0-100 (higher = more trending)
      - velocity_percent: Growth rate (% change vs previous window)
      - sentiment_lean:   Overall sentiment (positive/negative/neutral)
      - is_anomaly:       Whether this is an unusual spike
      - post_count:       How many posts mention this topic
      - platform_breakdown: Distribution across platforms

    **Tip:** Refresh every 5 minutes to see updated trends.
    """
    # Try live window first (fastest)
    live_trends = trends_pipeline.get_current_trends(
        top_n        = top_n,
        window_hours = window_hours,
        platform     = platform,
    )

    if live_trends:
        return APIResponse(
            success = True,
            message = f"Top {len(live_trends)} live trends",
            data    = {
                "source":       "live_window",
                "window_hours": window_hours,
                "platform":     platform or "all",
                "count":        len(live_trends),
                "trends":       live_trends,
            }
        )

    # Fall back to database
    db_trends = trends_aggregator.get_current_trends(
        top_n      = top_n,
        platform   = platform,
        hours_back = 24,
    )

    return APIResponse(
        success = True,
        message = f"Top {len(db_trends)} trends from database",
        data    = {
            "source":   "database",
            "platform": platform or "all",
            "count":    len(db_trends),
            "trends":   db_trends,
            "note":     "Live window empty. "
                        "Collect data and run /trends/process "
                        "to get real-time trends.",
        }
    )


def topic_modeler_summary():
    """Helper to get topic summary safely."""
    try:
        from trends.models.topic_modeler import topic_modeler
        return topic_modeler.get_topics_summary()
    except Exception:
        return []


@router.get(
    "/topics",
    response_model=APIResponse,
    summary="Get discovered topic clusters",
)
def get_topic_clusters(
    platform: Optional[str] = Query(default=None),
):
    """
    Returns automatically discovered topic clusters.

    Topics are found by BERTopic which groups similar
    posts together automatically.

    Example topics:
      Topic 1: "AI & Technology"   (320 posts)
      Topic 2: "Finance & Crypto"  (185 posts)
      Topic 3: "Sports Results"    (210 posts)

    **Note:** Topics update each time you run /trends/process
    """
    topics = [
        {
            "topic_id":       t["topic_id"],
            "label":          t["label"],
            "keywords":       t["keywords"],
            "document_count": t["document_count"],
            "examples":       t.get("top_examples", [])[:2],
        }
        for t in topic_modeler_summary()
    ]

    return APIResponse(
        success = True,
        message = f"Found {len(topics)} topic clusters",
        data    = {
            "count":  len(topics),
            "topics": topics,
            "note":   "Run POST /trends/process to update topics",
        }
    )


@router.get(
    "/anomalies",
    response_model=APIResponse,
    summary="Get detected trend anomalies (unusual spikes)",
)
def get_anomalies(
    hours_back: int = Query(
        default=24,
        ge=1,
        le=168,
        description="How many hours back to look",
    ),
    platform: Optional[str] = Query(default=None),
):
    """
    Returns keywords/topics with unusual activity spikes.

    An anomaly is when a keyword's frequency is significantly
    higher than its normal baseline — suggesting a breaking
    news event, viral content, or sudden controversy.

    Severity levels:
      low      → slightly unusual
      medium   → moderately unusual
      high     → very unusual
      critical → extremely unusual (major event likely)
    """
    anomalies = trends_aggregator.get_anomalies(
        hours_back = hours_back,
        platform   = platform,
    )

    return APIResponse(
        success = True,
        message = f"Found {len(anomalies)} anomalies in last {hours_back}h",
        data    = {
            "count":      len(anomalies),
            "anomalies":  anomalies,
            "hours_back": hours_back,
        }
    )


@router.get(
    "/keyword-velocity",
    response_model=APIResponse,
    summary="Check growth velocity of a specific keyword",
)
def get_keyword_velocity(
    keyword: str = Query(
        ...,
        description="Keyword or hashtag to check",
        example="#AI",
    ),
):
    """
    Returns real-time velocity data for a specific keyword.

    Velocity = how fast the keyword is growing.
      +200% means it doubled in the last hour
      -50%  means it halved

    Also returns counts for 1h, 6h, and 24h windows
    so you can see the trend pattern.

    Example: /trends/keyword-velocity?keyword=%23AI
    """
    result = trends_aggregator.get_keyword_velocity(keyword)

    return APIResponse(
        success = True,
        message = (
            f"Velocity for '{keyword}': "
            f"{result['direction']} {result['emoji']}"
        ),
        data = result,
    )


@router.get(
    "/history",
    response_model=APIResponse,
    summary="Get trend score history for a topic",
)
def get_trend_history(
    topic: str = Query(
        ...,
        description="Topic or keyword to get history for",
        example="bitcoin",
    ),
    hours_back: int = Query(
        default=24,
        ge=1,
        le=168,
        description="How far back to look (hours)",
    ),
):
    """
    Returns the historical trend score timeline for a topic.
    Used to draw trend history charts in the dashboard.

    Shows how the topic's popularity changed over time —
    useful to find when it started trending and when it peaked.
    """
    history = trends_aggregator.get_trend_history(
        topic      = topic,
        hours_back = hours_back,
    )

    return APIResponse(
        success = True,
        message = f"History for '{topic}': {len(history)} data points",
        data    = {
            "topic":      topic,
            "hours_back": hours_back,
            "count":      len(history),
            "history":    history,
        }
    )


@router.get(
    "/summary",
    response_model=APIResponse,
    summary="Get high-level trend summary statistics",
)
def get_summary(
    hours_back: int = Query(default=24, ge=1, le=168),
):
    """
    Returns summary statistics about current trends.

    Includes:
      - Total number of trending topics detected
      - Number of anomalies detected
      - Top trending topic right now
      - Average velocity across all trends
      - How many topics are rising vs falling
    """
    stats = trends_aggregator.get_trend_summary_stats(
        hours_back=hours_back
    )

    return APIResponse(
        success = True,
        message = "Trend summary statistics",
        data    = stats,
    )


@router.get(
    "/platform-split",
    response_model=APIResponse,
    summary="Get top trends broken down per platform",
)
def get_platform_split(
    top_n:      int = Query(default=5,  ge=1, le=20),
    hours_back: int = Query(default=24, ge=1, le=168),
):
    """
    Returns top trends separately for each platform.

    Useful for comparing what's trending on Twitter vs Reddit.
    Only includes platforms that have trend data.
    """
    result = trends_aggregator.get_platform_trends(
        top_n      = top_n,
        hours_back = hours_back,
    )

    return APIResponse(
        success = True,
        message = f"Platform trends: {len(result)} platforms",
        data    = result,
    )


@router.get(
    "/window-stats",
    response_model=APIResponse,
    summary="Get window manager statistics",
)
def get_window_stats():
    """
    Returns statistics about the in-memory window manager.

    Shows:
      - How many keywords are currently being tracked
      - How many are active in each time window
      - Memory usage estimate

    Useful for debugging and monitoring the trend system.
    """
    stats = window_manager.get_window_stats()

    return APIResponse(
        success = True,
        message = "Window manager statistics",
        data    = {
            **stats,
            "note": "Window data is in-memory and resets on restart. "
                    "Historical trends persist in SQLite.",
        }
    )


@router.post(
    "/refresh",
    response_model=APIResponse,
    summary="Trigger immediate trend detection refresh",
)
async def refresh_trends(
    background_tasks: BackgroundTasks,
    limit: int = Query(default=300, ge=10, le=1000),
):
    """
    Triggers a fresh trend detection run immediately.
    Same as the scheduled job but on-demand.

    Use this when:
      - You just collected new data and want instant trends
      - You want to force-refresh the trend rankings
      - You're testing the system

    Runs in the background — check /trends/current after ~30 seconds.
    """
    background_tasks.add_task(
        trends_pipeline.process_new_posts_from_db,
        limit=limit,
    )

    return APIResponse(
        success = True,
        message = "Trend detection refresh triggered",
        data    = {
            "status":        "running in background",
            "limit":         limit,
            "estimated_time":"10-60 seconds (depends on posts count)",
            "check_results": "/api/v1/trends/current",
        }
    )
