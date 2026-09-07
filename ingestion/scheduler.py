"""
ingestion/scheduler.py
-----------------------
Automatically collects data from all platforms on a schedule.
Uses APScheduler (no Celery, no Redis, no Docker needed).

Like a cron job, but running inside our Python app.
"""

import os
from datetime import datetime
from typing import List, Optional
from loguru import logger
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from dotenv import load_dotenv

from ingestion.connectors.twitter_connector import twitter_connector
from ingestion.connectors.telegram_connector import telegram_connector
from ingestion.connectors.reddit_connector import reddit_connector
from ingestion.connectors.youtube_connector import youtube_connector
from ingestion.connectors.facebook_connector import facebook_connector
from ingestion.connectors.instagram_connector import instagram_connector
from shared.schemas import RawPost

load_dotenv()

# ── In-memory store for recently collected posts ───────────────
# Fast in-memory cache for recent UI views (capped at 1000 items)
recent_posts: List[RawPost] = []
MAX_MEMORY_POSTS = 1000  # Keep memory footprint small


def save_posts_to_memory(posts: List[RawPost]) -> None:
    """
    Adds newly collected posts to our in-memory cache.
    Trims the list to MAX_MEMORY_POSTS to prevent memory bloat.
    """
    global recent_posts
    recent_posts.extend(posts)

    if len(recent_posts) > MAX_MEMORY_POSTS:
        recent_posts = recent_posts[-MAX_MEMORY_POSTS:]

    logger.info(f"📦 Memory cache: {len(recent_posts)} posts total")


def save_posts_to_db(posts: List[RawPost]) -> None:
    """
    Saves posts to SQLite / Supabase database.
    Checks for duplicates by (platform, post_id). Safe with empty lists.
    """
    if not posts:
        return

    try:
        from database.db import SessionLocal
        from database.models import RawPostDB

        db = SessionLocal()
        saved = 0

        for post in posts:
            # Check if post already exists to prevent duplicate rows
            existing = (
                db.query(RawPostDB)
                .filter_by(platform=post.platform, post_id=post.post_id)
                .first()
            )

            if existing:
                continue

            db_post = RawPostDB(
                record_id=post.record_id,
                platform=post.platform,
                collected_at=post.collected_at,
                post_id=post.post_id,
                user_id_hashed=post.user_id_hashed,
                content=post.content,
                language=post.language,
                location_raw=post.location_raw,
                hashtags=post.hashtags,
                mentions=post.mentions,
                likes=post.engagement.likes,
                shares=post.engagement.shares,
                replies=post.engagement.replies,
                views=post.engagement.views,
                media_type=post.media_type,
                parent_post_id=post.parent_post_id,
                raw_metadata=post.raw_metadata,
            )
            db.add(db_post)
            saved += 1

        db.commit()
        db.close()

        logger.success(f"💾 Saved {saved} new posts to database")

    except Exception as e:
        logger.error(f"Database save error: {e}")


# ── Default search queries per platform ───────────────────────
TWITTER_QUERIES = [
    q.strip()
    for q in os.getenv(
        "TWITTER_QUERIES", "AI technology,climate change,crypto"
    ).split(",")
    if q.strip()
]

REDDIT_SUBREDDITS = [
    s.strip()
    for s in os.getenv(
        "REDDIT_SUBREDDITS", "technology,worldnews,science"
    ).split(",")
    if s.strip()
]

TELEGRAM_CHANNELS = [
    c.strip()
    for c in os.getenv("TELEGRAM_CHANNELS", "").split(",")
    if c.strip()
]

YOUTUBE_QUERIES = [
    y.strip()
    for y in os.getenv(
        "YOUTUBE_QUERIES", "artificial intelligence 2024,technology news"
    ).split(",")
    if y.strip()
]


# ── Individual job functions ───────────────────────────────────

def collect_twitter() -> None:
    """Fetches tweets for all configured search queries."""
    logger.info("⏰ [Scheduler] Running Twitter collection job...")
    all_posts: List[RawPost] = []

    for query in TWITTER_QUERIES:
        if query:
            posts = twitter_connector.fetch_recent_tweets(query, max_results=50)
            all_posts.extend(posts)

    if all_posts:
        save_posts_to_memory(all_posts)
        save_posts_to_db(all_posts)

    logger.info(f"[Twitter] Job done. Collected {len(all_posts)} posts.")


def collect_telegram() -> None:
    """Fetches messages from configured public Telegram channels."""
    logger.info("⏰ [Scheduler] Running Telegram collection job...")

    if not TELEGRAM_CHANNELS:
        logger.info(
            "[Telegram] No channels configured. Set TELEGRAM_CHANNELS in .env"
        )
        return

    posts = telegram_connector.fetch_multiple_channels(
        TELEGRAM_CHANNELS, limit_per_channel=30
    )

    if posts:
        save_posts_to_memory(posts)
        save_posts_to_db(posts)

    logger.info(f"[Telegram] Job done. Collected {len(posts)} messages.")


def collect_reddit() -> None:
    """Fetches posts from configured subreddits."""
    logger.info("⏰ [Scheduler] Running Reddit collection job...")

    posts = reddit_connector.fetch_multiple_subreddits(
        REDDIT_SUBREDDITS, limit_each=25
    )

    if posts:
        save_posts_to_memory(posts)
        save_posts_to_db(posts)

    logger.info(f"[Reddit] Job done. Collected {len(posts)} posts.")


def collect_youtube() -> None:
    """Fetches comments from YouTube videos about configured queries."""
    logger.info("⏰ [Scheduler] Running YouTube collection job...")
    all_posts: List[RawPost] = []

    for query in YOUTUBE_QUERIES:
        if query:
            posts = youtube_connector.fetch_comments_for_query(
                query, videos_count=3, comments_per_video=30
            )
            all_posts.extend(posts)

    if all_posts:
        save_posts_to_memory(all_posts)
        save_posts_to_db(all_posts)

    logger.info(f"[YouTube] Job done. Collected {len(all_posts)} comments.")


def collect_facebook() -> None:
    """Fetches Facebook posts for configured topics/pages."""
    logger.info("⏰ [Scheduler] Running Facebook collection job...")
    if not facebook_connector.is_available():
        logger.debug("Facebook collection skipped: token not configured")
        return

    query = os.getenv("FACEBOOK_QUERY", "AI")
    posts = facebook_connector.fetch_posts(query, max_results=25)

    if posts:
        save_posts_to_memory(posts)
        save_posts_to_db(posts)
        logger.info(f"[Facebook] Job done. Collected {len(posts)} posts.")


def collect_instagram() -> None:
    """Fetches Instagram posts/reels for configured topics."""
    logger.info("⏰ [Scheduler] Running Instagram collection job...")
    if not instagram_connector.is_available():
        logger.debug("Instagram collection skipped: token not configured")
        return

    query = os.getenv("INSTAGRAM_QUERY", "AI")
    posts = instagram_connector.fetch_posts(query, max_results=25)

    if posts:
        save_posts_to_memory(posts)
        save_posts_to_db(posts)
        logger.info(f"[Instagram] Job done. Collected {len(posts)} posts.")


def auto_analyze_new_posts() -> None:
    """
    Automatically runs sentiment analysis on newly collected posts.
    Called every 20 minutes by the scheduler.
    Processes up to 50 new posts per run.
    """
    logger.info("⏰ [Scheduler] Running auto sentiment analysis job...")
    try:
        from sentiment.aggregator import sentiment_aggregator
        count = sentiment_aggregator.analyze_unprocessed_posts(limit=50)
        logger.info(f"[Sentiment] Auto-analyzed {count} new posts.")
    except Exception as e:
        logger.error(f"Auto sentiment analysis failed: {e}")


def auto_profile_users() -> None:
    """
    Automatically runs demographic profiling on
    newly collected user data.
    Called every 30 minutes by the scheduler.
    Processes up to 50 unprocessed users per run.
    """
    logger.info(
        "⏰ [Scheduler] Running auto demographic profiling job..."
    )
    try:
        from demographics.pipeline import demographics_pipeline
        count = demographics_pipeline.profile_unprocessed_users(
            limit=50
        )
        logger.info(
            f"[Demographics] Auto-profiled {count} users."
        )
    except Exception as e:
        logger.error(f"Auto demographic profiling failed: {e}")


def auto_detect_trends() -> None:
    """
    Automatically runs trend detection on recent posts.
    Called every 15 minutes by the scheduler.
    Processes the most recent 300 posts.
    """
    logger.info(
        "⏰ [Scheduler] Running auto trend detection job..."
    )
    try:
        from trends.pipeline import trends_pipeline
        report = trends_pipeline.process_new_posts_from_db(
            limit=300
        )
        trend_count = len(report.get("top_trends", []))
        anomaly_count = len(report.get("anomalies", []))
        logger.info(
            f"[Trends] Auto-detected {trend_count} trends, "
            f"{anomaly_count} anomalies."
        )
    except Exception as e:
        logger.error(f"Auto trend detection failed: {e}")


def auto_run_network_analysis() -> None:
    """
    Automatically runs network analysis every 2 hours.
    Builds the interaction graph from recent posts
    and detects communities and influencers.
    Results are cached in network_router._last_analysis_cache.
    """
    logger.info(
        "⏰ [Scheduler] Running auto network analysis job..."
    )
    try:
        from network.pipeline import network_pipeline
        result = network_pipeline.run_full_analysis(
            days_back       = 7,
            run_propagation = False,  # Skip for speed
            save_to_db      = True,
        )
        # Cache in router
        from gateway.routers.network_router import (
            _last_analysis_cache
        )
        _last_analysis_cache["all"] = result
        logger.info(
            f"[Network] Analysis complete: "
            f"{result.get('total_nodes', 0)} nodes, "
            f"{result.get('total_edges', 0)} edges"
        )
    except Exception as e:
        logger.error(f"Auto network analysis failed: {e}")


# ── Scheduler setup ───────────────────────────────────────────

# Create background scheduler instance
scheduler = BackgroundScheduler(
    job_defaults={
        "coalesce": True,       # Merge missed execution runs into one
        "max_instances": 1,     # Prevent concurrent duplicate executions of the same job
    }
)


def setup_scheduler() -> BackgroundScheduler:
    """
    Sets up all recurring collection jobs with their execution intervals.
    Returns the configured scheduler (not yet started).

    Schedule:
        Twitter:      every 10 minutes
        Telegram:     every 5 minutes
        Reddit:       every 15 minutes
        YouTube:      every 30 minutes
        Sentiment:    every 20 minutes
        Demographics: every 30 minutes
        Trends:       every 15 minutes
        Network:      every 2 hours
    """
    # Twitter — runs every 10 minutes
    scheduler.add_job(
        func=collect_twitter,
        trigger=IntervalTrigger(minutes=10),
        id="twitter_job",
        name="Twitter Data Collection",
        replace_existing=True,
    )

    # Telegram — runs every 5 minutes
    scheduler.add_job(
        func=collect_telegram,
        trigger=IntervalTrigger(minutes=5),
        id="telegram_job",
        name="Telegram Data Collection",
        replace_existing=True,
    )

    # Reddit — runs every 15 minutes
    scheduler.add_job(
        func=collect_reddit,
        trigger=IntervalTrigger(minutes=15),
        id="reddit_job",
        name="Reddit Data Collection",
        replace_existing=True,
    )

    # YouTube — runs every 30 minutes
    scheduler.add_job(
        func=collect_youtube,
        trigger=IntervalTrigger(minutes=30),
        id="youtube_job",
        name="YouTube Data Collection",
        replace_existing=True,
    )

    # Facebook — runs every 20 minutes if token configured
    if facebook_connector.is_available():
        scheduler.add_job(
            func=collect_facebook,
            trigger=IntervalTrigger(minutes=20),
            id="facebook_job",
            name="Facebook Data Collection",
            replace_existing=True,
        )

    # Instagram — runs every 20 minutes if token configured
    if instagram_connector.is_available():
        scheduler.add_job(
            func=collect_instagram,
            trigger=IntervalTrigger(minutes=20),
            id="instagram_job",
            name="Instagram Data Collection",
            replace_existing=True,
        )

    # Auto-analyze new posts every 20 minutes
    scheduler.add_job(
        func=auto_analyze_new_posts,
        trigger=IntervalTrigger(minutes=20),
        id="sentiment_auto_job",
        name="Auto Sentiment Analysis",
        replace_existing=True,
    )

    # Auto-profile new users every 30 minutes
    scheduler.add_job(
        func=auto_profile_users,
        trigger=IntervalTrigger(minutes=30),
        id="demographics_auto_job",
        name="Auto Demographic Profiling",
        replace_existing=True,
    )

    # Auto-detect trends every 15 minutes
    scheduler.add_job(
        func=auto_detect_trends,
        trigger=IntervalTrigger(minutes=15),
        id="trends_auto_job",
        name="Auto Trend Detection",
        replace_existing=True,
    )

    # Auto network analysis every 2 hours
    scheduler.add_job(
        func=auto_run_network_analysis,
        trigger=IntervalTrigger(hours=2),
        id="network_auto_job",
        name="Auto Network Analysis",
        replace_existing=True,
    )

    logger.info("📅 All collection, sentiment, demographic, trend, and network jobs registered with scheduler")
    return scheduler


def start_scheduler() -> None:
    """Start the background scheduler."""
    if not scheduler.running:
        setup_scheduler()
        scheduler.start()
        logger.success(
            "🚀 Scheduler started! Data collection, sentiment analysis, demographic profiling, trend detection, and network analysis running in background."
        )
        logger.info(
            "Scheduled jobs:\n"
            "  • Twitter      → every 10 minutes\n"
            "  • Telegram     → every 5 minutes\n"
            "  • Reddit       → every 15 minutes\n"
            "  • YouTube      → every 30 minutes\n"
            "  • Sentiment    → every 20 minutes\n"
            "  • Demographics → every 30 minutes\n"
            "  • Network      → every 2 hours"
        )


def stop_scheduler() -> None:
    """Stop the background scheduler cleanly."""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("⏹️ Scheduler stopped.")


def get_recent_posts(
    platform: Optional[str] = None,
    limit: int = 100,
) -> List[RawPost]:
    """
    Returns recent posts from the memory cache.

    Args:
        platform: Filter by platform name, or None for all platforms
        limit:    Maximum number of posts to return (default: 100)
    """
    posts = recent_posts

    if platform:
        posts = [p for p in posts if p.platform == platform]

    # Return most recent posts first
    return list(reversed(posts))[:limit]


__all__ = [
    "recent_posts",
    "save_posts_to_memory",
    "save_posts_to_db",
    "collect_twitter",
    "collect_telegram",
    "collect_reddit",
    "collect_youtube",
    "collect_facebook",
    "collect_instagram",
    "auto_analyze_new_posts",
    "auto_profile_users",
    "auto_detect_trends",
    "auto_run_network_analysis",
    "scheduler",
    "setup_scheduler",
    "start_scheduler",
    "stop_scheduler",
    "get_recent_posts",
]


