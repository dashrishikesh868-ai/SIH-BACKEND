"""
trends/__init__.py
-------------------
Exports the main pipeline and aggregator.
"""

from trends.pipeline   import TrendsPipeline, trends_pipeline
from trends.aggregator import TrendsAggregator, trends_aggregator

__all__ = [
    "TrendsPipeline",
    "trends_pipeline",
    "TrendsAggregator",
    "trends_aggregator",
]
