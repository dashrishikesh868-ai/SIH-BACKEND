"""
App-wide constants for the SocialPulse Analytics Platform.
"""

from typing import List

# Platform names as string constants
PLATFORM_TWITTER: str = "twitter"
PLATFORM_TELEGRAM: str = "telegram"
PLATFORM_INSTAGRAM: str = "instagram"
PLATFORM_REDDIT: str = "reddit"
PLATFORM_YOUTUBE: str = "youtube"

ALL_PLATFORMS: List[str] = [
    PLATFORM_TWITTER,
    PLATFORM_TELEGRAM,
    PLATFORM_INSTAGRAM,
    PLATFORM_REDDIT,
    PLATFORM_YOUTUBE,
]

# Kafka topic names
TOPIC_TWITTER_RAW: str = "twitter_raw"
TOPIC_TELEGRAM_RAW: str = "telegram_raw"
TOPIC_INSTAGRAM_RAW: str = "instagram_raw"
TOPIC_REDDIT_RAW: str = "reddit_raw"
TOPIC_YOUTUBE_RAW: str = "youtube_raw"
TOPIC_SENTIMENT_PROCESSED: str = "sentiment_processed"
TOPIC_TRENDS_PROCESSED: str = "trends_processed"

# Sentiment labels
POLARITY_POSITIVE: str = "positive"
POLARITY_NEGATIVE: str = "negative"
POLARITY_NEUTRAL: str = "neutral"

# Stance labels
STANCE_SUPPORTIVE: str = "supportive"
STANCE_AGAINST: str = "against"
STANCE_NEUTRAL: str = "neutral"

# Age groups
AGE_GROUPS: List[str] = ["<18", "18-24", "25-34", "35-44", "45+", "unknown"]

# Gender labels
GENDER_MALE: str = "male"
GENDER_FEMALE: str = "female"
GENDER_UNKNOWN: str = "unknown"

# Influence types
INFLUENCE_KOL: str = "Key Opinion Leader"
INFLUENCE_BRIDGE: str = "Bridge"
INFLUENCE_BROADCASTER: str = "Broadcaster"
INFLUENCE_REGULAR: str = "Regular"

# Trend windows (hours)
WINDOW_1H: int = 1
WINDOW_6H: int = 6
WINDOW_24H: int = 24

# Scoring weights for composite influence score
PAGERANK_WEIGHT: float = 0.4
BETWEENNESS_WEIGHT: float = 0.3
IN_DEGREE_WEIGHT: float = 0.3

# EWMA alpha for trend scoring
EWMA_ALPHA: float = 0.3

# ICM default propagation probability
ICM_DEFAULT_PROB: float = 0.1
ICM_NUM_SIMULATIONS: int = 100

# Redis TTL values (seconds)
TTL_LOCATION_CACHE: int = 86400    # 24 hours
TTL_RATE_LIMIT: int = 900          # 15 minutes
TTL_TREND_CACHE: int = 300         # 5 minutes

# Batch sizes
KAFKA_BATCH_SIZE: int = 500
SENTIMENT_BATCH_SIZE: int = 32
NEO4J_BATCH_SIZE: int = 500

# Model names
MODEL_POLARITY_EN: str = "cardiffnlp/twitter-roberta-base-sentiment-latest"
MODEL_POLARITY_AR: str = "CAMeL-Lab/bert-base-arabic-camelbert-mix"
MODEL_EMOTION: str = "SamLowe/roberta-base-go_emotions"
MODEL_SARCASM: str = "helinivan/english-sarcasm-detector"
MODEL_STANCE: str = "cardiffnlp/twitter-roberta-base-stance"
MODEL_EMBEDDINGS: str = "all-MiniLM-L6-v2"

# Sarcasm inversion threshold
SARCASM_INVERSION_THRESHOLD: float = 0.75

__all__ = [
    "PLATFORM_TWITTER",
    "PLATFORM_TELEGRAM",
    "PLATFORM_INSTAGRAM",
    "PLATFORM_REDDIT",
    "PLATFORM_YOUTUBE",
    "ALL_PLATFORMS",
    "TOPIC_TWITTER_RAW",
    "TOPIC_TELEGRAM_RAW",
    "TOPIC_INSTAGRAM_RAW",
    "TOPIC_REDDIT_RAW",
    "TOPIC_YOUTUBE_RAW",
    "TOPIC_SENTIMENT_PROCESSED",
    "TOPIC_TRENDS_PROCESSED",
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
    "EWMA_ALPHA",
    "ICM_DEFAULT_PROB",
    "ICM_NUM_SIMULATIONS",
    "TTL_LOCATION_CACHE",
    "TTL_RATE_LIMIT",
    "TTL_TREND_CACHE",
    "KAFKA_BATCH_SIZE",
    "SENTIMENT_BATCH_SIZE",
    "NEO4J_BATCH_SIZE",
    "MODEL_POLARITY_EN",
    "MODEL_POLARITY_AR",
    "MODEL_EMOTION",
    "MODEL_SARCASM",
    "MODEL_STANCE",
    "MODEL_EMBEDDINGS",
    "SARCASM_INVERSION_THRESHOLD",
]
