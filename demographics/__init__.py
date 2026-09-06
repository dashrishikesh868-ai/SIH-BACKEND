"""
demographics/__init__.py
-------------------------
Exports the main pipeline and aggregator classes.
"""

from demographics.pipeline import DemographicsPipeline, demographics_pipeline
from demographics.aggregator import DemographicsAggregator, demographics_aggregator

__all__ = [
    "DemographicsPipeline",
    "demographics_pipeline",
    "DemographicsAggregator",
    "demographics_aggregator",
]
