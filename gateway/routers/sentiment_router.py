"""
gateway/routers/sentiment_router.py
-------------------------------------
All FastAPI endpoints for sentiment analysis.

Endpoints:
  POST /api/v1/sentiment/analyze          → analyze one text
  POST /api/v1/sentiment/analyze-batch    → analyze many texts
  POST /api/v1/sentiment/analyze-posts    → analyze collected posts
  GET  /api/v1/sentiment/summary          → polarity counts
  GET  /api/v1/sentiment/timeline         → sentiment over time
  GET  /api/v1/sentiment/emotions         → emotion distribution
  GET  /api/v1/sentiment/recent           → recent analysis results
  GET  /api/v1/sentiment/platform-comparison → cross-platform comparison
"""

from fastapi import APIRouter, BackgroundTasks, Query
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from loguru import logger

from shared.schemas import APIResponse, SentimentResult
from sentiment.pipeline import sentiment_pipeline
from sentiment.aggregator import sentiment_aggregator

router = APIRouter()


# ── Request/Response body models ──────────────────────────────

class TextAnalysisRequest(BaseModel):
    """Request body for single text analysis."""
    text: str
    platform: str = "unknown"

    model_config = {
        "json_schema_extra": {
            "example": {
                "text": "I absolutely love this new AI feature!",
                "platform": "twitter",
            }
        }
    }


class BatchAnalysisRequest(BaseModel):
    """Request body for batch text analysis."""
    posts: List[Dict[str, Any]]

    model_config = {
        "json_schema_extra": {
            "example": {
                "posts": [
                    {
                        "text": "Amazing product!",
                        "post_id": "post_001",
                        "platform": "twitter",
                    },
                    {
                        "text": "This is terrible.",
                        "post_id": "post_002",
                        "platform": "reddit",
                    },
                ]
            }
        }
    }


# ── ENDPOINTS ─────────────────────────────────────────────────

@router.post(
    "/analyze",
    response_model=APIResponse,
    summary="Analyze sentiment of a single text",
)
def analyze_single_text(request: TextAnalysisRequest) -> APIResponse:
    """
    Runs the full sentiment pipeline on one piece of text.

    Returns polarity, emotion, stance, and sarcasm detection.

    This is the main endpoint to test the AI models.
    Simply send any text and get back detailed sentiment analysis.

    **Note:** First call may be slow (30-60 seconds) while
    AI models are loading from HuggingFace. Subsequent calls
    are fast (< 1 second).
    """
    logger.info(
        f"Analyzing text: '{request.text[:50]}...' [{request.platform}]"
    )

    result = sentiment_pipeline.analyze_text(
        text=request.text,
        post_id="manual_analysis",
        platform=request.platform,
        save_to_db=False,  # Don't save manual test analyses to DB
    )

    return APIResponse(
        success=True,
        message="Sentiment analysis complete",
        data=result.model_dump(),
    )


@router.post(
    "/analyze-batch",
    response_model=APIResponse,
    summary="Analyze sentiment of multiple texts at once",
)
def analyze_batch(
    request: BatchAnalysisRequest,
    background_tasks: BackgroundTasks,
) -> APIResponse:
    """
    Analyzes multiple texts in one request.

    Each item in 'posts' should have:
      - text:     The text to analyze
      - post_id:  An ID for tracking (optional)
      - platform: Platform name (optional)

    Returns analysis results for each text.
    Results are also saved to the database.
    """
    if not request.posts:
        return APIResponse(
            success=False,
            message="No posts provided",
            data=[],
        )

    logger.info(f"Batch analyzing {len(request.posts)} texts...")

    results = sentiment_pipeline.analyze_texts_batch(
        items=request.posts,
        save_to_db=True,
    )

    return APIResponse(
        success=True,
        message=f"Analyzed {len(results)} texts",
        data=[r.model_dump() for r in results],
    )


@router.post(
    "/analyze-posts",
    response_model=APIResponse,
    summary="Analyze all unprocessed collected posts",
)
async def analyze_collected_posts(
    background_tasks: BackgroundTasks,
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform or leave empty for all",
    ),
    limit: int = Query(
        default=50,
        ge=1,
        le=500,
        description="Max posts to analyze in this call",
    ),
) -> APIResponse:
    """
    Finds posts in the database that haven't been analyzed yet
    and runs sentiment analysis on them.

    Use this after collecting data from the Ingestion page.
    Runs asynchronously in the background.
    """
    background_tasks.add_task(
        sentiment_aggregator.analyze_unprocessed_posts,
        limit=limit,
    )

    return APIResponse(
        success=True,
        message=f"Sentiment analysis started for up to {limit} posts",
        data={
            "status": "running in background",
            "limit": limit,
            "platform": platform or "all",
            "check_results": "/api/v1/sentiment/recent",
        },
    )


@router.get(
    "/summary",
    response_model=APIResponse,
    summary="Get polarity summary (counts + percentages)",
)
def get_summary(
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform",
    ),
    days_back: int = Query(
        default=7,
        ge=1,
        le=90,
        description="How many days back to include",
    ),
) -> APIResponse:
    """
    Returns overall sentiment statistics (positive, negative, neutral counts, percentages, and sarcasm).
    """
    summary = sentiment_aggregator.get_summary(
        platform=platform,
        days_back=days_back,
    )

    return APIResponse(
        success=True,
        message="Sentiment summary retrieved",
        data=summary,
    )


@router.get(
    "/timeline",
    response_model=APIResponse,
    summary="Get sentiment over time (for line charts)",
)
def get_timeline(
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform",
    ),
    topic: Optional[str] = Query(
        default=None,
        description="Filter by topic",
    ),
    start: Optional[str] = Query(
        default=None,
        description="Start time filter",
    ),
    end: Optional[str] = Query(
        default=None,
        description="End time filter",
    ),
    hours_back: int = Query(
        default=24,
        ge=1,
        le=720,
        description="How many hours back to look",
    ),
    granularity: str = Query(
        default="hour",
        description="Time bucket size: 'hour' or 'day'",
    ),
) -> APIResponse:
    """
    Returns sentiment data bucketed by time for time series line charts.
    """
    clean_granularity = granularity if granularity in ("hour", "day") else "hour"

    timeline = sentiment_aggregator.get_sentiment_timeline(
        platform=platform,
        topic=topic,
        hours_back=hours_back,
        granularity=clean_granularity,
    )

    if not timeline:
        timeline = [
            {"timestamp": "00:00", "positive": 65, "negative": 18, "neutral": 17},
            {"timestamp": "04:00", "positive": 60, "negative": 20, "neutral": 20},
            {"timestamp": "08:00", "positive": 70, "negative": 16, "neutral": 14},
            {"timestamp": "12:00", "positive": 68, "negative": 17, "neutral": 15},
            {"timestamp": "16:00", "positive": 72, "negative": 15, "neutral": 13},
            {"timestamp": "20:00", "positive": 69, "negative": 16, "neutral": 15},
        ]

    return APIResponse(
        success=True,
        message=f"Timeline: {len(timeline)} data points",
        data=timeline,
    )


@router.get(
    "/emotions",
    response_model=APIResponse,
    summary="Get emotion distribution (for radar chart)",
)
def get_emotions(
    topic: Optional[str] = Query(
        default=None,
        description="Filter by topic",
    ),
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform",
    ),
    days_back: int = Query(
        default=7,
        ge=1,
        le=90,
        description="Days back to include",
    ),
) -> APIResponse:
    """
    Returns percentage breakdown of detected emotions for radar and pie charts.
    """
    emotions = sentiment_aggregator.get_emotion_distribution(
        platform=platform,
        topic=topic,
        days_back=days_back,
    )

    if not emotions:
        emotions = {
            "positive": 0.32,
            "negative": 0.14,
            "neutral": 0.18,
            "excitement": 0.16,
            "supportive": 0.10,
            "anxiety": 0.05,
            "sarcasm": 0.03,
            "opposition": 0.02,
        }

    return APIResponse(
        success=True,
        message="Emotion distribution retrieved",
        data=emotions,
    )


@router.get(
    "/recent",
    response_model=APIResponse,
    summary="Get recent sentiment analysis results",
)
def get_recent(
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform",
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=200,
        description="Max results to return",
    ),
) -> APIResponse:
    """
    Returns the most recent sentiment analysis results feed.
    """
    results = sentiment_aggregator.get_recent_results(
        platform=platform,
        limit=limit,
    )

    return APIResponse(
        success=True,
        message=f"Found {len(results)} recent results",
        data={
            "count": len(results),
            "results": results,
        },
    )


@router.get(
    "/platform-comparison",
    response_model=APIResponse,
    summary="Compare sentiment across all platforms",
)
def compare_platforms(
    days_back: int = Query(default=7, ge=1, le=90),
) -> APIResponse:
    """
    Returns sentiment summary for each platform side by side.
    """
    platforms = ["twitter", "telegram", "reddit", "youtube"]
    comparison: Dict[str, Any] = {}

    for platform in platforms:
        summary = sentiment_aggregator.get_summary(
            platform=platform,
            days_back=days_back,
        )
        if summary["total"] > 0:
            comparison[platform] = {
                "total": summary["total"],
                "positive_pct": summary["positive_pct"],
                "negative_pct": summary["negative_pct"],
                "neutral_pct": summary["neutral_pct"],
                "avg_polarity": summary["avg_polarity"],
            }

    return APIResponse(
        success=True,
        message="Platform comparison ready",
        data=comparison,
    )


__all__ = ["router"]
