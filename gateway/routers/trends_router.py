"""
gateway/routers/trends_router.py
----------------------------------
All FastAPI endpoints for trend detection.

Endpoints:
  POST /api/v1/trends/detect          → run trend detection
  GET  /api/v1/trends/current         → get current top trends
  GET  /api/v1/trends/topics          → topic cluster breakdown
  GET  /api/v1/trends/anomalies       → detected spikes
  GET  /api/v1/trends/history         → trend history for a topic
  GET  /api/v1/trends/keyword-test    → test keyword extraction
  POST /api/v1/trends/detect-all      → detect from all platforms
"""

from fastapi import APIRouter, BackgroundTasks, Query
from typing import Optional
from pydantic import BaseModel, ConfigDict
from loguru import logger

from shared.schemas import APIResponse
from trends.pipeline   import trends_pipeline
from trends.aggregator import trends_aggregator

router = APIRouter()

# Cache last detection result
_last_trends_cache: dict = {}


class DetectRequest(BaseModel):
    """Request body for triggering trend detection."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "platform":   "twitter",
                "days_back":  1,
                "top_n":      20,
                "save_to_db": True,
            }
        }
    )
    platform:   Optional[str] = None
    days_back:  int           = 1
    top_n:      int           = 20
    save_to_db: bool          = True


@router.post(
    "/detect",
    response_model=APIResponse,
    summary="Run trend detection on collected posts",
)
async def detect_trends(
    request:          DetectRequest,
    background_tasks: BackgroundTasks,
):
    """
    Analyzes collected posts and detects trending topics.

    Runs in background — check /current after 10-20 seconds.

    Steps:
      1. Extract hashtags + YAKE keywords from posts
      2. Compute velocity (growth rate) for each keyword
      3. Score with EWMA algorithm
      4. Detect anomalies (unusual spikes)
      5. Save top trends to database
    """
    def _run_detection():
        global _last_trends_cache
        try:
            result = trends_pipeline.detect_from_db(
                platform  = request.platform,
                days_back = request.days_back,
                top_n     = request.top_n,
                save_to_db= request.save_to_db,
            )
            key = request.platform or "all"
            _last_trends_cache[key] = result
            logger.success(
                f"Trend detection complete: "
                f"{len(result.get('trends', []))} trends found"
            )
        except Exception as e:
            logger.error(f"Trend detection background task failed: {e}")

    background_tasks.add_task(_run_detection)

    return APIResponse(
        success = True,
        message = "Trend detection started in background",
        data    = {
            "status":        "running",
            "platform":      request.platform or "all",
            "check_results": "/api/v1/trends/current",
            "note":          "Check /current after 10-20 seconds",
        }
    )


@router.post(
    "/detect-all",
    response_model=APIResponse,
    summary="Detect trends from all platforms combined",
)
async def detect_all_platforms(background_tasks: BackgroundTasks):
    """
    Runs trend detection across ALL platforms combined.
    Gives a global picture of what's trending everywhere.
    """
    def _detect_all():
        global _last_trends_cache
        result = trends_pipeline.detect_from_db(
            platform  = None,  # All platforms
            days_back = 1,
            top_n     = 30,
            save_to_db= True,
        )
        _last_trends_cache["all"] = result

    background_tasks.add_task(_detect_all)

    return APIResponse(
        success = True,
        message = "Global trend detection started",
        data    = {"check_results": "/api/v1/trends/current"}
    )


@router.get(
    "/current",
    response_model=APIResponse,
    summary="Get currently trending topics",
)
def get_current_trends(
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform",
    ),
    top_n: int = Query(
        default=20,
        ge=1,
        le=100,
        description="How many trends to return",
    ),
    hours_back: int = Query(
        default=24,
        ge=1,
        le=168,
        description="Look back N hours",
    ),
    run_fresh: bool = Query(
        default=False,
        description="Set True to run fresh detection (slower)",
    ),
):
    """
    Returns the currently trending topics.

    Uses cached results by default (fast).
    Set run_fresh=true to trigger a fresh detection (slower).

    Each trend includes:
      - rank:             position in the ranking
      - topic:            trending keyword or hashtag
      - trend_score:      our computed score
      - velocity_percent: how fast it's growing
      - sentiment_lean:   positive/negative/neutral
      - is_anomaly:       whether it's an unusual spike
      - post_count:       number of posts mentioning it
    """
    cache_key = platform or "all"

    # Return cached if available and not requesting fresh
    if not run_fresh and cache_key in _last_trends_cache:
        cached = _last_trends_cache[cache_key]
        trends = cached.get("trends", [])[:top_n]
        return APIResponse(
            success = True,
            message = (
                f"Top {len(trends)} trends "
                f"[platform={platform or 'all'}] (cached)"
            ),
            data = {
                "trends":       trends,
                "total_found":  len(cached.get("trends", [])),
                "analyzed_at":  cached.get("analyzed_at"),
                "cached":       True,
                "summary":      cached.get("summary", {}),
            }
        )

    # Query DB for stored trends
    db_trends = trends_aggregator.get_current_trends(
        platform   = platform,
        top_n      = top_n,
        hours_back = hours_back,
    )

    # If DB is empty, run fresh detection
    if not db_trends:
        fresh = trends_pipeline.detect_from_db(
            platform  = platform,
            days_back = 1,
            top_n     = top_n,
        )
        db_trends = fresh.get("trends", [])
        _last_trends_cache[cache_key] = fresh

    return APIResponse(
        success = True,
        message = f"Top {len(db_trends)} trends",
        data    = {
            "trends":     db_trends,
            "total_found":len(db_trends),
            "platform":   platform or "all",
            "cached":     False,
        }
    )


@router.get(
    "/topics",
    response_model=APIResponse,
    summary="Get topic cluster breakdown",
)
def get_topic_clusters(
    platform:  Optional[str] = Query(default=None),
    days_back: int = Query(default=1, ge=1, le=30),
):
    """
    Returns topics grouped into semantic clusters.
    Shows which broad themes are trending.

    Example response:
    ```
    [
      {"label": "Technology & AI",   "keywords": ["#ai", "chatgpt"],
       "trend_score": 94.5},
      {"label": "Finance & Crypto",  "keywords": ["#bitcoin"],
       "trend_score": 72.3},
    ]
    ```
    """
    cache_key = platform or "all"

    if cache_key in _last_trends_cache:
        topics = _last_trends_cache[cache_key].get("topics", [])
        return APIResponse(
            success = True,
            message = f"{len(topics)} topic clusters (cached)",
            data    = topics,
        )

    # Run fresh
    result = trends_pipeline.detect_from_db(
        platform  = platform,
        days_back = days_back,
    )
    _last_trends_cache[cache_key] = result

    return APIResponse(
        success = True,
        message = f"{len(result.get('topics', []))} topic clusters",
        data    = result.get("topics", []),
    )


@router.get(
    "/anomalies",
    response_model=APIResponse,
    summary="Get detected anomalies and spikes",
)
def get_anomalies(
    hours_back: int = Query(default=24, ge=1, le=168),
):
    """
    Returns topics with unusually sudden spikes.
    These could be breaking news, viral events, or bot activity.

    Severity levels:
      low:      slight spike above normal
      medium:   notable spike worth watching
      high:     significant spike — investigate
      critical: extreme spike — possibly viral or bot attack
    """
    cache_key = "all"

    if cache_key in _last_trends_cache:
        anomalies = _last_trends_cache[cache_key].get("anomalies", [])
        return APIResponse(
            success = True,
            message = f"{len(anomalies)} anomalies (cached)",
            data    = anomalies,
        )

    # Also check DB for stored anomaly trends
    db_anomalies = trends_aggregator.get_anomalies_summary(
        hours_back=hours_back
    )

    return APIResponse(
        success = True,
        message = f"{len(db_anomalies)} anomalies detected",
        data    = db_anomalies,
    )


@router.get(
    "/history",
    response_model=APIResponse,
    summary="Get historical trend scores for a topic",
)
def get_trend_history(
    topic:     str = Query(description="Topic keyword to look up"),
    days_back: int = Query(default=7, ge=1, le=90),
):
    """
    Returns historical trend score data for a specific topic.
    Used to draw the trend score over time chart.

    Example: ?topic=%23AI&days_back=7
    Returns: list of {timestamp, trend_score, rank} points
    """
    history = trends_aggregator.get_trend_history(
        topic     = topic,
        days_back = days_back,
    )

    return APIResponse(
        success = True,
        message = f"Found {len(history)} historical data points for '{topic}'",
        data    = {
            "topic":   topic,
            "history": history,
        }
    )


@router.get(
    "/keyword-test",
    response_model=APIResponse,
    summary="Test keyword extraction on custom text",
)
def test_keyword_extraction(
    text: str = Query(
        default=(
            "Artificial Intelligence is transforming every "
            "industry. #AI #MachineLearning is the future!"
        ),
        description="Text to extract keywords from",
    ),
    top_n: int = Query(default=10, ge=1, le=30),
):
    """
    Test endpoint to see what keywords are extracted from any text.

    Useful for understanding how the keyword extractor works.
    Try pasting a social media post and see what it finds!
    """
    from trends.keyword_extractor import keyword_extractor

    # Extract hashtags manually
    import re
    hashtags = re.findall(r"#\w+", text)

    # Extract YAKE keywords
    yake_kws = keyword_extractor.extract_yake(text, top_n=top_n)

    return APIResponse(
        success = True,
        message = "Keyword extraction test complete",
        data    = {
            "input_text":   text,
            "hashtags_found": hashtags,
            "yake_keywords": [
                {
                    "text":   kw.text,
                    "score":  kw.score,
                    "source": kw.source,
                }
                for kw in yake_kws
            ],
        }
    )


@router.delete(
    "/cache",
    response_model=APIResponse,
    summary="Clear trend detection cache",
)
def clear_cache():
    """Clears cached results so next request runs fresh detection."""
    global _last_trends_cache
    count = len(_last_trends_cache)
    _last_trends_cache = {}
    return APIResponse(
        success = True,
        message = f"Cleared {count} cached trend results",
    )
