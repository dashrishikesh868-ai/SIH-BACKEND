"""
shared/constants.py
-------------------
All fixed values used across the project.
Change these here and they update everywhere.
"""

from typing import List

# ── Platform Names ────────────────────────────────────────────
PLATFORM_TWITTER: str = "twitter"
PLATFORM_TELEGRAM: str = "telegram"
PLATFORM_REDDIT: str = "reddit"
PLATFORM_YOUTUBE: str = "youtube"
PLATFORM_INSTAGRAM: str = "instagram"

ALL_PLATFORMS: List[str] = [
    PLATFORM_TWITTER,
    PLATFORM_TELEGRAM,
    PLATFORM_REDDIT,
    PLATFORM_YOUTUBE,
    PLATFORM_INSTAGRAM,
]

# ── Sentiment Labels ──────────────────────────────────────────
POLARITY_POSITIVE: str = "positive"
POLARITY_NEGATIVE: str = "negative"
POLARITY_NEUTRAL: str = "neutral"

# ── Stance Labels ─────────────────────────────────────────────
STANCE_SUPPORTIVE: str = "supportive"
STANCE_AGAINST: str = "against"
STANCE_NEUTRAL: str = "neutral"

# ── Age Groups ────────────────────────────────────────────────
AGE_GROUPS: List[str] = ["<18", "18-24", "25-34", "35-44", "45+", "unknown"]

# ── Gender Labels ─────────────────────────────────────────────
GENDER_MALE: str = "male"
GENDER_FEMALE: str = "female"
GENDER_UNKNOWN: str = "unknown"

# ── Influence Node Types ──────────────────────────────────────
INFLUENCE_KOL: str = "Key Opinion Leader"
INFLUENCE_BRIDGE: str = "Bridge"
INFLUENCE_BROADCASTER: str = "Broadcaster"
INFLUENCE_REGULAR: str = "Regular"

# ── Trend Time Windows (in hours) ─────────────────────────────
WINDOW_1H: int = 1
WINDOW_6H: int = 6
WINDOW_24H: int = 24

# ── Scoring Weights for Influence Score ───────────────────────
PAGERANK_WEIGHT: float = 0.4
BETWEENNESS_WEIGHT: float = 0.3
IN_DEGREE_WEIGHT: float = 0.3

# ── Sarcasm: if confidence above this, flip polarity ──────────
SARCASM_FLIP_THRESHOLD: float = 0.75

# ── How many posts to process at once through AI models ───────
SENTIMENT_BATCH_SIZE: int = 16

# ── HuggingFace Model Names ───────────────────────────────────
MODEL_SENTIMENT: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"
MODEL_EMOTION: str = "SamLowe/roberta-base-go_emotions"
MODEL_EMBEDDINGS: str = "all-MiniLM-L6-v2"

# ── Trend Scoring & Network Propagation ───────────────────────
EWMA_ALPHA: float = 0.3
ICM_DEFAULT_PROB: float = 0.1
ICM_NUM_SIMULATIONS: int = 50

# ── Max posts fetched per API call ────────────────────────────
MAX_POSTS_PER_FETCH: int = 100

__all__ = [
    "PLATFORM_TWITTER",
    "PLATFORM_TELEGRAM",
    "PLATFORM_REDDIT",
    "PLATFORM_YOUTUBE",
    "PLATFORM_INSTAGRAM",
    "ALL_PLATFORMS",
    "POLARITY_POSITIVE",
    "POLARITY_NEGATIVE",
    "POLARITY_NEUTRAL",
    "STANCE_SUPPORTIVE",
    "STANCE_AGAINST",
    "STANCE_NEUTRAL",
    "AGE_GROUPS",
    "GENDER_MALE",
    "GENDER_FEMALE",
    "GENDER_UNKNOWN",
    "INFLUENCE_KOL",
    "INFLUENCE_BRIDGE",
    "INFLUENCE_BROADCASTER",
    "INFLUENCE_REGULAR",
    "WINDOW_1H",
    "WINDOW_6H",
    "WINDOW_24H",
    "PAGERANK_WEIGHT",
    "BETWEENNESS_WEIGHT",
    "IN_DEGREE_WEIGHT",
    "SARCASM_FLIP_THRESHOLD",
    "SENTIMENT_BATCH_SIZE",
    "MODEL_SENTIMENT",
    "MODEL_EMOTION",
    "MODEL_EMBEDDINGS",
    "MAX_POSTS_PER_FETCH",
    "EWMA_ALPHA",
    "ICM_DEFAULT_PROB",
    "ICM_NUM_SIMULATIONS",
]
