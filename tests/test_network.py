"""
tests/test_network.py
----------------------
Tests for graph building, centrality metrics, community detection, and ICM propagation.
"""

from network.graph_builder import graph_builder
from network.centrality import centrality_analyzer
from network.community_detector import community_detector
from network.influence_propagation import influence_propagation
from shared.schemas import RawPost, EngagementMetrics
from datetime import datetime


def test_network_graph_construction(sample_raw_posts):
    """Verify directed graph builds nodes and edges from mentions and replies."""
    G = graph_builder.build_from_posts(sample_raw_posts)

    assert G.number_of_nodes() >= 2
    assert G.number_of_edges() >= 1

    stats = graph_builder.get_graph_stats(G)
    assert stats["node_count"] == G.number_of_nodes()
    assert stats["edge_count"] == G.number_of_edges()


def test_centrality_and_communities(sample_raw_posts):
    """Verify PageRank and community detection run successfully."""
    G = graph_builder.build_from_posts(sample_raw_posts)

    scores = centrality_analyzer.compute_all(G)
    assert len(scores) == G.number_of_nodes()

    top_inf = centrality_analyzer.get_top_influencers(scores, top_n=5, G=G)
    assert len(top_inf) <= G.number_of_nodes()

    communities = community_detector.detect(G, centrality_scores=scores)
    assert isinstance(communities, list)


def test_influence_propagation(sample_raw_posts):
    """Verify Independent Cascade Model simulation returns reachable statistics."""
    G = graph_builder.build_from_posts(sample_raw_posts)
    nodes = list(G.nodes())

    if nodes:
        sim = influence_propagation.simulate_icm(
            G, seed_nodes=[nodes[0]], probability=0.5, num_simulations=5
        )
        assert "average_spread" in sim
        assert sim["average_spread"] >= 1.0
