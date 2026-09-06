"""
network/__init__.py
--------------------
Exports the main pipeline and aggregator for network analysis.
"""

from network.pipeline import NetworkPipeline, network_pipeline
from network.aggregator import NetworkAggregator, network_aggregator

__all__ = [
    "NetworkPipeline",
    "network_pipeline",
    "NetworkAggregator",
    "network_aggregator",
]
