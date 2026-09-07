"""
gateway/routers/demographics_router.py
-----------------------------------------
All FastAPI endpoints for demographic profiling.

Endpoints:
  POST /api/v1/demographics/profile-user    → profile one user
  POST /api/v1/demographics/profile-posts   → profile users from posts
  POST /api/v1/demographics/auto-profile    → profile all unprocessed
  GET  /api/v1/demographics/audience        → full audience stats
  GET  /api/v1/demographics/distribution    → single metric breakdown
  GET  /api/v1/demographics/platform-comparison → compare platforms
  GET  /api/v1/demographics/clusters        → interest cluster details
  GET  /api/v1/demographics/location-test   → test location resolver
  GET  /api/v1/demographics/bio-test        → test bio parser

PRIVACY NOTE:
  All endpoints return AGGREGATE data only.
  No individual user profiles are exposed.
"""

from fastapi import APIRouter, BackgroundTasks, Query
from typing import Optional
from pydantic import BaseModel, ConfigDict
from loguru import logger

from shared.schemas import APIResponse, RawUserProfile
from demographics.pipeline   import demographics_pipeline
from demographics.aggregator import demographics_aggregator

router = APIRouter()


# ── Request Models ─────────────────────────────────────────────

class UserProfileRequest(BaseModel):
    """Request body for profiling a single user."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "user_id_hashed": "abc123def456...",
                "platform":       "twitter",
                "username":       "john_tech_nyc",
                "bio":            "Software Engineer | he/him | New York 🗽",
                "location_raw":   "New York, USA",
                "follower_count": 1500,
            }
        }
    )
    user_id_hashed: str
    platform:       str
    username:       Optional[str] = None
    bio:            Optional[str] = None
    location_raw:   Optional[str] = None
    follower_count: Optional[int] = None


# ── ENDPOINTS ──────────────────────────────────────────────────

@router.post(
    "/profile-user",
    response_model=APIResponse,
    summary="Profile a single user",
)
def profile_single_user(request: UserProfileRequest):
    """
    Runs demographic profiling on a single user profile.

    Infers: age group, gender, location, and interest cluster.
    All inferences are probabilistic — not guaranteed to be correct.

    **Privacy:** The result is stored in the database
    with only the hashed user ID (no real name or email).
    """
    logger.info(
        f"Profiling user: {request.user_id_hashed[:12]}... "
        f"[{request.platform}]"
    )

    raw_profile = RawUserProfile(
        user_id_hashed  = request.user_id_hashed,
        platform        = request.platform,
        username        = request.username,
        bio             = request.bio,
        location_raw    = request.location_raw,
        follower_count  = request.follower_count,
    )

    profile = demographics_pipeline.profile_user(
        raw_profile,
        save_to_db=True,
    )

    return APIResponse(
        success = True,
        message = "User profiled successfully",
        data    = {
            "user_id_hashed":        profile.user_id_hashed[:16] + "...",
            "platform":              profile.platform,
            "age_group":             profile.age_group,
            "age_confidence":        profile.age_confidence,
            "gender":                profile.gender,
            "gender_confidence":     profile.gender_confidence,
            "country":               profile.country,
            "city":                  profile.city,
            "country_code":          profile.country_code,
            "primary_language":      profile.primary_language,
            "interest_cluster_id":   profile.interest_cluster_id,
            "interest_cluster_label":profile.interest_cluster_label,
            "profiled_at":           profile.profiled_at.isoformat(),
            "privacy_note":          "Individual profiles are stored "
                                     "with hashed IDs only. "
                                     "No PII is retained.",
        }
    )


@router.post(
    "/profile-posts",
    response_model=APIResponse,
    summary="Extract and profile users from collected posts",
)
async def profile_users_from_posts(
    background_tasks: BackgroundTasks,
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform or leave empty for all"
    ),
    limit: int = Query(
        default=100,
        ge=1,
        le=1000,
        description="Max users to profile",
    ),
):
    """
    Extracts unique users from collected posts
    and runs demographic profiling on each one.

    Runs in the background — returns immediately.
    Check /demographics/audience to see results.

    **Tip:** Run this after collecting data from the Ingestion page.
    """
    def _run_profiling():
        """Background task function."""
        try:
            from database.db import SessionLocal
            from database.models import RawPostDB
            from shared.security import hash_user_id

            db = SessionLocal()

            # Get distinct users from posts
            query = db.query(
                RawPostDB.user_id_hashed,
                RawPostDB.platform,
            ).distinct()

            if platform:
                query = query.filter(
                    RawPostDB.platform == platform
                )

            users = query.limit(limit).all()
            db.close()

            logger.info(
                f"Found {len(users)} unique users to profile..."
            )

            profiled = 0
            for user_id_hashed, user_platform in users:
                try:
                    raw_profile = RawUserProfile(
                        user_id_hashed = user_id_hashed,
                        platform       = user_platform,
                    )
                    demographics_pipeline.profile_user(
                        raw_profile, save_to_db=True
                    )
                    profiled += 1
                except Exception as e:
                    logger.error(
                        f"Failed to profile {user_id_hashed[:12]}: {e}"
                    )

            logger.success(
                f"✅ Profiled {profiled} users from posts"
            )

        except Exception as e:
            logger.error(f"profile_users_from_posts task failed: {e}")

    background_tasks.add_task(_run_profiling)

    return APIResponse(
        success = True,
        message = f"Demographic profiling started for up to {limit} users",
        data    = {
            "status":        "running in background",
            "limit":         limit,
            "platform":      platform or "all",
            "check_results": "/api/v1/demographics/audience",
        }
    )


@router.post(
    "/auto-profile",
    response_model=APIResponse,
    summary="Auto-profile all users without demographic data",
)
async def auto_profile_all(
    background_tasks: BackgroundTasks,
    limit: int = Query(default=100, ge=1, le=500),
):
    """
    Automatically finds users that haven't been profiled yet
    and runs demographic profiling on them.

    This is the same function the scheduler runs automatically
    every 30 minutes. Use this to trigger it manually.
    """
    background_tasks.add_task(
        demographics_pipeline.profile_unprocessed_users,
        limit=limit,
    )

    return APIResponse(
        success = True,
        message = f"Auto-profiling started for up to {limit} users",
        data    = {
            "status":        "running in background",
            "limit":         limit,
            "check_results": "/api/v1/demographics/audience",
        }
    )


@router.get(
    "/audience",
    response_model=APIResponse,
    summary="Get full audience demographic statistics",
)
def get_audience_stats(
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform (twitter/reddit/etc.)",
    ),
    topic: Optional[str] = Query(
        default=None,
        description="Filter by topic",
    ),
    days_back: int = Query(
        default=30,
        ge=1,
        le=365,
        description="How many days of data to include",
    ),
):
    """
    Returns complete demographic breakdown of your audience.

    Includes:
      - Age distribution (% per age group)
      - Gender distribution (% male/female/unknown)
      - Top countries (count + percentage)
      - Top languages spoken
      - Interest clusters (what topics your audience cares about)
      - Most active UTC hours

    **Privacy:** All data is aggregate — no individual info exposed.

    Example use:
      "65% of our Twitter audience is 18-34 years old,
       mostly from Saudi Arabia, UAE, and Egypt,
       interested in Technology and Finance."
    """
    stats = demographics_aggregator.get_audience_stats(
        platform  = platform,
        days_back = days_back,
    )

    return APIResponse(
        success = True,
        message = (
            f"Audience stats for {platform or 'all platforms'}: "
            f"{stats['total_analyzed']} profiles analyzed"
        ),
        data = stats,
    )


@router.get(
    "/distribution",
    response_model=APIResponse,
    summary="Get distribution for a specific demographic metric",
)
def get_distribution(
    metric: str = Query(
        default="age",
        description="Metric: 'age', 'gender', 'location', "
                    "'interest', or 'language'",
    ),
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=30, ge=1, le=365),
):
    """
    Returns the distribution for ONE specific demographic metric.
    Simpler version of /audience for single-metric charts.

    Example — get age distribution:
      GET /demographics/distribution?metric=age&platform=twitter

    Example response:
      {"18-24": 34.2, "25-34": 41.1, "35-44": 18.3, ...}
    """
    result = demographics_aggregator.get_distribution(
        metric    = metric,
        platform  = platform,
        days_back = days_back,
    )

    return APIResponse(
        success = True,
        message = f"{metric} distribution retrieved",
        data    = result,
    )


@router.get(
    "/platform-comparison",
    response_model=APIResponse,
    summary="Compare audience demographics across platforms",
)
def compare_platforms(
    days_back: int = Query(default=30, ge=1, le=365),
):
    """
    Returns demographic summaries for each platform side by side.

    Useful for questions like:
      "Is our Reddit audience older than our Twitter audience?"
      "Which platform has the most users from Saudi Arabia?"

    Returns one entry per platform with summary stats.
    Only includes platforms that have demographic data.
    """
    comparison = demographics_aggregator.get_stats_by_platform(
        days_back=days_back
    )

    return APIResponse(
        success = True,
        message = f"Platform comparison: {len(comparison)} platforms",
        data    = comparison,
    )


@router.get(
    "/clusters",
    response_model=APIResponse,
    summary="Get interest cluster details",
)
def get_interest_clusters(
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=30, ge=1, le=365),
):
    """
    Returns detailed breakdown of interest clusters.

    Shows which audience segments exist and their sizes.
    Example clusters:
      🖥️ Technology & AI:     450 users (36%)
      💰 Finance & Crypto:    280 users (22%)
      ⚽ Sports & Fitness:    190 users (15%)
      📚 Education & Research: 150 users (12%)
    """
    stats = demographics_aggregator.get_audience_stats(
        platform  = platform,
        days_back = days_back,
    )

    clusters = stats.get("interest_clusters", [])

    return APIResponse(
        success = True,
        message = f"Found {len(clusters)} interest clusters",
        data    = {
            "total_profiled": stats["total_analyzed"],
            "clusters":       clusters,
            "platform":       platform or "all",
        }
    )


@router.get(
    "/location-test",
    response_model=APIResponse,
    summary="Test the location resolver",
)
def test_location_resolver(
    location: str = Query(
        default="NYC",
        description="Location string to resolve",
    ),
):
    """
    Test endpoint to see how a location string gets resolved.

    Useful for debugging location issues.

    Examples to try:
      ?location=NYC
      ?location=Riyadh
      ?location=KSA
      ?location=London, UK
      ?location=الرياض
    """
    from demographics.models.location_resolver import location_resolver

    result = location_resolver.resolve(location)
    cache_stats = location_resolver.get_cache_stats()

    return APIResponse(
        success = True,
        message = f"Location '{location}' resolved",
        data    = {
            "input":       location,
            "resolved":    result,
            "cache_stats": cache_stats,
        }
    )


@router.get(
    "/bio-test",
    response_model=APIResponse,
    summary="Test the bio parser",
)
def test_bio_parser(
    bio: str = Query(
        default="Software Engineer at Google | he/him | NYC | "
                "Tech blogger | Born 1992",
        description="Bio text to parse",
    ),
):
    """
    Test endpoint to see what the bio parser extracts.

    Useful for debugging and understanding what signals
    the system can detect from a bio.

    Try any bio text and see what demographic signals it contains.
    """
    from demographics.bio_parser import bio_parser
    features = bio_parser.parse(bio)

    return APIResponse(
        success = True,
        message = "Bio parsed successfully",
        data    = {
            "input_bio":           bio,
            "organizations":       features.organizations,
            "locations_mentioned": features.locations_mentioned,
            "occupation_keywords": features.occupation_keywords,
            "interest_keywords":   features.interest_keywords,
            "pronouns_detected":   features.pronouns_detected,
            "age_signals":         features.age_signals,
            "languages_mentioned": features.languages_mentioned,
            "all_keywords":        features.all_keywords,
        }
    )
