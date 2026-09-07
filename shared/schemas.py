"""
shared/schemas.py
-----------------
Defines the shape of data flowing through our API.
Pydantic validates that all incoming and outgoing data matches these shapes.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime, timezone
import uuid


def new_id() -> str:
    """Generate a random UUIDv4 string."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


# ── RAW DATA MODELS ───────────────────────────────────────────

class EngagementMetrics(BaseModel):
    """How users interacted with a post (likes, shares, comments, views)."""
    likes: int = 0
    shares: int = 0
    replies: int = 0
    views: Optional[int] = None


class RawPost(BaseModel):
    """
    A single social media post collected from any platform.
    This is the universal format all connectors output.
    """
    record_id: str = Field(default_factory=new_id)
    platform: Literal["twitter", "telegram", "instagram", "reddit", "youtube", "facebook"]
    collected_at: datetime = Field(default_factory=utc_now)
    post_id: str
    user_id_hashed: str  # Always hashed — never store the real raw user ID
    content: str
    language: Optional[str] = None
    location_raw: Optional[str] = None
    hashtags: List[str] = Field(default_factory=list)
    mentions: List[str] = Field(default_factory=list)
    engagement: EngagementMetrics = Field(default_factory=EngagementMetrics)
    media_type: Literal["text", "image", "video", "mixed"] = "text"
    parent_post_id: Optional[str] = None
    raw_metadata: Optional[Dict[str, Any]] = None

    @field_validator("content")
    @classmethod
    def content_not_empty(cls, v: str) -> str:
        """Make sure post has actual content."""
        if not v or not v.strip():
            raise ValueError("Post content cannot be empty")
        return v.strip()


class RawUserProfile(BaseModel):
    """Public profile info — anonymized before storage."""
    user_id_hashed: str
    platform: str
    username: Optional[str] = None
    bio: Optional[str] = None
    location_raw: Optional[str] = None
    follower_count: Optional[int] = None
    following_count: Optional[int] = None
    post_count: Optional[int] = None
    verified: bool = False
    account_created_at: Optional[datetime] = None
    collected_at: datetime = Field(default_factory=utc_now)


# ── SENTIMENT MODELS ──────────────────────────────────────────

class SentimentResult(BaseModel):
    """Output of the sentiment analysis pipeline."""
    record_id: str = Field(default_factory=new_id)
    post_id: str
    platform: str
    polarity: Literal["positive", "negative", "neutral"]
    polarity_score: float  # -1.0 = most negative, +1.0 = most positive
    emotions: Dict[str, float] = Field(default_factory=dict)
    primary_emotion: str
    stance: Literal["supportive", "against", "neutral"]
    stance_score: float = 0.0
    is_sarcastic: bool = False
    sarcasm_confidence: float = 0.0
    analyzed_at: datetime = Field(default_factory=utc_now)
    model_version: str = "1.0.0"

    @field_validator("polarity_score")
    @classmethod
    def clamp_score(cls, v: float) -> float:
        """Keep polarity score strictly between -1.0 and +1.0."""
        return max(-1.0, min(1.0, float(v)))


class SentimentTimePoint(BaseModel):
    """Aggregated sentiment at a point in time (for charts and graphs)."""
    bucket: datetime
    platform: str
    avg_polarity: float
    dominant_emotion: str
    post_count: int
    positive_pct: float
    negative_pct: float
    neutral_pct: float


# ── DEMOGRAPHIC MODELS ────────────────────────────────────────

class DemographicProfile(BaseModel):
    """Inferred (AI-estimated) demographic info for a user."""
    record_id: str = Field(default_factory=new_id)
    user_id_hashed: str
    platform: str
    age_group: Literal["<18", "18-24", "25-34", "35-44", "45+", "unknown"] = "unknown"
    age_confidence: float = 0.0
    gender: Literal["male", "female", "unknown"] = "unknown"
    gender_confidence: float = 0.0
    country: Optional[str] = None
    city: Optional[str] = None
    country_code: Optional[str] = None
    primary_language: Optional[str] = None
    interest_cluster_id: Optional[int] = None
    interest_cluster_label: Optional[str] = None
    profiled_at: datetime = Field(default_factory=utc_now)


class AudienceStats(BaseModel):
    """Aggregated demographics for a group of users."""
    platform: str
    topic: Optional[str] = None
    total_analyzed: int
    age_distribution: Dict[str, float] = Field(default_factory=dict)
    gender_distribution: Dict[str, float] = Field(default_factory=dict)
    top_countries: List[Dict[str, Any]] = Field(default_factory=list)
    top_languages: List[Dict[str, Any]] = Field(default_factory=list)
    interest_clusters: List[Dict[str, Any]] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=utc_now)


# ── TREND MODELS ──────────────────────────────────────────────

class RankedTrend(BaseModel):
    """A single detected trending topic."""
    rank: int
    topic: str
    keywords: List[str] = Field(default_factory=list)
    trend_score: float
    velocity_percent: float = 0.0
    sentiment_lean: str = "neutral"
    platform_breakdown: Dict[str, int] = Field(default_factory=dict)
    first_seen: datetime
    peak_at: Optional[datetime] = None
    is_anomaly: bool = False
    post_count: int = 0
    snapshot_time: datetime = Field(default_factory=utc_now)


class AnomalyPoint(BaseModel):
    """A detected volume spike or statistical anomaly."""
    timestamp: datetime
    keyword: str
    observed_value: float
    expected_value: float
    severity: float
    severity_label: Literal["low", "medium", "high", "critical"]


# ── NETWORK MODELS ────────────────────────────────────────────

class InfluencerNode(BaseModel):
    """A user node identified as having significant influence."""
    user_id_hashed: str
    platform: str
    pagerank_score: float
    betweenness_centrality: float
    in_degree_centrality: float
    out_degree_centrality: float
    composite_influence_score: float
    community_id: str
    influence_type: Literal[
        "Key Opinion Leader", "Bridge", "Broadcaster", "Regular"
    ]
    estimated_reach: int = 0


class CommunityProfile(BaseModel):
    """A detected community/cluster in the social network graph."""
    community_id: str
    size: int
    member_nodes: List[str] = Field(default_factory=list)
    modularity_score: float
    top_keywords: List[str] = Field(default_factory=list)
    dominant_sentiment: Optional[str] = None
    cohesion_score: float = 0.0


class PropagationResult(BaseModel):
    """Result of influence spread simulation (Independent Cascade Model)."""
    seed_nodes: List[str]
    propagation_probability: float
    num_simulations: int
    average_spread: float
    max_spread: int
    min_spread: int
    reach_percentage: float
    computed_at: datetime = Field(default_factory=utc_now)


class NetworkReport(BaseModel):
    """Full network analysis summary report."""
    report_id: str = Field(default_factory=new_id)
    platform: Optional[str] = None
    total_nodes: int
    total_edges: int
    avg_clustering_coefficient: float
    density: float
    top_influencers: List[InfluencerNode] = Field(default_factory=list)
    communities: List[CommunityProfile] = Field(default_factory=list)
    propagation_result: Optional[PropagationResult] = None
    analyzed_at: datetime = Field(default_factory=utc_now)


# ── API RESPONSE WRAPPERS ─────────────────────────────────────

class APIResponse(BaseModel):
    """
    Standard wrapper for all API responses.
    Every endpoint returns this consistent shape.
    """
    success: bool = True
    message: str = "OK"
    data: Optional[Any] = None
    errors: Optional[List[str]] = None
    timestamp: datetime = Field(default_factory=utc_now)


class TaskStatus(BaseModel):
    """Status of an asynchronous background task."""
    task_id: str
    status: Literal["queued", "running", "completed", "failed"]
    message: str = ""
    result: Optional[Any] = None
    created_at: datetime = Field(default_factory=utc_now)


class IngestionRequest(BaseModel):
    """Request body to trigger data collection."""
    platform: Literal["twitter", "telegram", "reddit", "youtube", "instagram", "facebook"]
    query: str = Field(..., min_length=1, description="Search term or channel name")
    max_results: int = Field(default=50, ge=1, le=500)


# ── Export list ───────────────────────────────────────────────
__all__ = [
    "EngagementMetrics",
    "RawPost",
    "RawUserProfile",
    "SentimentResult",
    "SentimentTimePoint",
    "DemographicProfile",
    "AudienceStats",
    "RankedTrend",
    "AnomalyPoint",
    "InfluencerNode",
    "CommunityProfile",
    "PropagationResult",
    "NetworkReport",
    "APIResponse",
    "TaskStatus",
    "IngestionRequest",
]
