"""
Pydantic v2 schemas and models for the SocialPulse Analytics Platform.
"""

from datetime import datetime, timezone
import uuid
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field, field_validator


def _utc_now() -> datetime:
    """Helper returning timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


# --- MODEL 1: EngagementMetrics ---
class EngagementMetrics(BaseModel):
    """Aggregated engagement metrics for a social post."""
    likes: int = 0
    shares: int = 0
    replies: int = 0
    views: Optional[int] = None
    reactions: Optional[Dict[str, int]] = None


# --- MODEL 2: RawPost ---
class RawPost(BaseModel):
    """Raw ingested post collected from any supported social platform."""
    record_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    platform: Literal["twitter", "telegram", "instagram", "reddit", "youtube"]
    collected_at: datetime
    post_id: str
    user_id_hashed: str
    content: str
    language: Optional[str] = None
    location_raw: Optional[str] = None
    hashtags: List[str] = Field(default_factory=list)
    mentions: List[str] = Field(default_factory=list)
    engagement: EngagementMetrics = Field(default_factory=EngagementMetrics)
    media_type: Literal["text", "image", "video", "mixed"] = "text"
    parent_post_id: Optional[str] = None
    topic_tags: List[str] = Field(default_factory=list)
    raw_metadata: Optional[Dict[str, Any]] = None

    @field_validator("content")
    @classmethod
    def validate_content_not_empty(cls, value: str) -> str:
        """Ensure post content is not an empty string or whitespace."""
        if not value or not value.strip():
            raise ValueError("Post content cannot be empty or whitespace only.")
        return value


# --- MODEL 3: RawUserProfile ---
class RawUserProfile(BaseModel):
    """Raw social media user profile metadata."""
    user_id_hashed: str
    platform: str
    username: Optional[str] = None
    bio: Optional[str] = None
    location_raw: Optional[str] = None
    follower_count: Optional[int] = None
    following_count: Optional[int] = None
    post_count: Optional[int] = None
    account_created_at: Optional[datetime] = None
    profile_image_url: Optional[str] = None
    verified: bool = False
    collected_at: datetime = Field(default_factory=_utc_now)


# --- MODEL 4: SentimentResult ---
class SentimentResult(BaseModel):
    """Detailed NLP sentiment, stance, emotion, and sarcasm analysis result."""
    record_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    post_id: str
    platform: str
    polarity: Literal["positive", "negative", "neutral"]
    polarity_score: float  # Clamped between -1.0 and 1.0
    emotions: Dict[str, float] = Field(default_factory=dict)
    primary_emotion: str
    stance: Literal["supportive", "against", "neutral"]
    stance_score: float
    is_sarcastic: bool
    sarcasm_confidence: float
    analyzed_at: datetime = Field(default_factory=_utc_now)
    model_version: str = "1.0"

    @field_validator("polarity_score")
    @classmethod
    def clamp_polarity_score(cls, value: float) -> float:
        """Clamp polarity score strictly between -1.0 and 1.0."""
        return max(-1.0, min(1.0, float(value)))


# --- MODEL 5: SentimentTimePoint ---
class SentimentTimePoint(BaseModel):
    """Aggregated sentiment time-bucket point for time series analytics."""
    bucket: datetime
    platform: str
    avg_polarity: float
    dominant_emotion: str
    post_count: int
    positive_pct: float
    negative_pct: float
    neutral_pct: float


# --- MODEL 6: BioFeatures ---
class BioFeatures(BaseModel):
    """Extracted entities and keywords from user biographical descriptions."""
    raw_bio: Optional[str] = None
    detected_entities: List[str] = Field(default_factory=list)
    occupation_keywords: List[str] = Field(default_factory=list)
    interest_keywords: List[str] = Field(default_factory=list)
    detected_locations: List[str] = Field(default_factory=list)
    languages_mentioned: List[str] = Field(default_factory=list)


# --- MODEL 7: DemographicProfile ---
class DemographicProfile(BaseModel):
    """Inferred user demographic attributes and interest cluster."""
    record_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id_hashed: str
    platform: str
    age_group: Literal["<18", "18-24", "25-34", "35-44", "45+", "unknown"]
    age_confidence: float = 0.0
    gender: Literal["male", "female", "unknown"]
    gender_confidence: float = 0.0
    country: Optional[str] = None
    city: Optional[str] = None
    country_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    primary_language: Optional[str] = None
    interest_cluster_id: Optional[int] = None
    interest_cluster_label: Optional[str] = None
    profiled_at: datetime = Field(default_factory=_utc_now)


# --- MODEL 8: AudienceStats ---
class AudienceStats(BaseModel):
    """Aggregated audience demographic breakdowns and active peak hours."""
    platform: str
    topic: Optional[str] = None
    total_analyzed: int
    age_distribution: Dict[str, float] = Field(default_factory=dict)
    gender_distribution: Dict[str, float] = Field(default_factory=dict)
    top_countries: List[Dict[str, Any]] = Field(default_factory=list)
    top_languages: List[Dict[str, Any]] = Field(default_factory=list)
    interest_clusters: List[Dict[str, Any]] = Field(default_factory=list)
    active_hours_utc: List[int] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=_utc_now)


# --- MODEL 9: Keyword ---
class Keyword(BaseModel):
    """Extracted keyword with relevance score and extraction source."""
    text: str
    score: float
    frequency: int = 0
    source: Literal["yake", "keybert", "hashtag", "manual"] = "yake"


# --- MODEL 10: HashtagVelocity ---
class HashtagVelocity(BaseModel):
    """Velocity and growth metrics for a given hashtag over a time window."""
    hashtag: str
    current_count: int
    previous_count: int
    velocity_percent: float
    window_hours: int
    computed_at: datetime = Field(default_factory=_utc_now)


# --- MODEL 11: RankedTrend ---
class RankedTrend(BaseModel):
    """Ranked trending topic snapshot with momentum and platform breakdown."""
    rank: int
    topic: str
    keywords: List[str] = Field(default_factory=list)
    trend_score: float
    velocity_percent: float
    sentiment_lean: str = "neutral"
    platform_breakdown: Dict[str, int] = Field(default_factory=dict)
    first_seen: datetime
    peak_at: Optional[datetime] = None
    is_anomaly: bool = False
    post_count: int = 0
    snapshot_time: datetime = Field(default_factory=_utc_now)


# --- MODEL 12: AnomalyPoint ---
class AnomalyPoint(BaseModel):
    """Detected spike or statistical anomaly in conversation volume."""
    timestamp: datetime
    keyword: str
    observed_value: float
    expected_value: float
    severity: float
    severity_label: Literal["low", "medium", "high", "critical"]


# --- MODEL 13: InfluencerNode ---
class InfluencerNode(BaseModel):
    """Network node representation with graph centrality and influence classification."""
    user_id_hashed: str
    platform: str
    pagerank_score: float
    betweenness_centrality: float
    in_degree_centrality: float
    out_degree_centrality: float
    eigenvector_centrality: float
    composite_influence_score: float
    community_id: str
    influence_type: Literal[
        "Key Opinion Leader", "Bridge", "Broadcaster", "Regular"
    ]
    estimated_reach: int = 0
    avg_sentiment_spread: Optional[float] = None


# --- MODEL 14: CommunityProfile ---
class CommunityProfile(BaseModel):
    """Detected Louvain community cluster with modularity and cohesion metrics."""
    community_id: str
    size: int
    member_nodes: List[str] = Field(default_factory=list)
    modularity_score: float
    top_keywords: List[str] = Field(default_factory=list)
    dominant_sentiment: Optional[str] = None
    cohesion_score: float = 0.0
    top_influencer: Optional[str] = None


# --- MODEL 15: PropagationResult ---
class PropagationResult(BaseModel):
    """Independent Cascade Model (ICM) simulation results for information diffusion."""
    seed_nodes: List[str]
    propagation_probability: float
    num_simulations: int
    average_spread: float
    max_spread: int
    min_spread: int
    reach_percentage: float
    activation_timeline: Dict[int, List[str]] = Field(default_factory=dict)
    computed_at: datetime = Field(default_factory=_utc_now)


# --- MODEL 16: NetworkReport ---
class NetworkReport(BaseModel):
    """Comprehensive graph network topology, communities, and key influencer report."""
    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    platform: Optional[str] = None
    total_nodes: int
    total_edges: int
    avg_clustering_coefficient: float
    density: float
    top_influencers: List[InfluencerNode] = Field(default_factory=list)
    communities: List[CommunityProfile] = Field(default_factory=list)
    propagation_result: Optional[PropagationResult] = None
    analyzed_at: datetime = Field(default_factory=_utc_now)


# --- MODEL 17: APIResponse (generic wrapper) ---
class APIResponse(BaseModel):
    """Standardized API response envelope for all endpoints."""
    success: bool = True
    message: str = "OK"
    data: Optional[Any] = None
    errors: Optional[List[str]] = None
    timestamp: datetime = Field(default_factory=_utc_now)


# --- MODEL 18: TaskResponse ---
class TaskResponse(BaseModel):
    """Response returned when submitting an asynchronous Celery or background task."""
    task_id: str
    status: Literal["queued", "running", "completed", "failed"]
    result: Optional[Any] = None
    created_at: datetime = Field(default_factory=_utc_now)


__all__ = [
    "EngagementMetrics",
    "RawPost",
    "RawUserProfile",
    "SentimentResult",
    "SentimentTimePoint",
    "BioFeatures",
    "DemographicProfile",
    "AudienceStats",
    "Keyword",
    "HashtagVelocity",
    "RankedTrend",
    "AnomalyPoint",
    "InfluencerNode",
    "CommunityProfile",
    "PropagationResult",
    "NetworkReport",
    "APIResponse",
    "TaskResponse",
]
