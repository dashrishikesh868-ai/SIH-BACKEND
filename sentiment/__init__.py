"""
sentiment/__init__.py
---------------------
Exposes the core sentiment analysis pipeline and aggregator classes.
"""

from sentiment.pipeline import SentimentPipeline, sentiment_pipeline
from sentiment.aggregator import SentimentAggregator, sentiment_aggregator

__all__ = [
    "SentimentPipeline",
    "sentiment_pipeline",
    "SentimentAggregator",
    "sentiment_aggregator",
]
