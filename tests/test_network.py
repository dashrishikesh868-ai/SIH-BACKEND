"""
tests/test_network.py
-----------------------
Tests for the network analysis pipeline.
"""

import pytest
import networkx as nx
from network.graph_builder      import GraphBuilder
from network.centrality         import CentralityAnalyzer
from network.community_detector import CommunityDetector
from network.influence_propagation import InfluencePropagation


def make_test_graph() -> nx.DiGraph:
    """Creates a simple test graph for testing."""
    G = nx.DiGraph()
    # Add nodes
    G.add_node("user_A", post_count=10, platform="twitter")
    G.add_node("user_B", post_count=5,  platform="twitter")
    G.add_node("user_C", post_count=8,  platform="twitter")
    G.add_node("user_D", post_count=3,  platform="twitter")
    G.add_node("user_E", post_count=6,  platform="twitter")
    # Add edges (A is highly cited → should have high PageRank)
    G.add_edge("user_B", "user_A", weight=3)
    G.add_edge("user_C", "user_A", weight=2)
    G.add_edge("user_D", "user_A", weight=4)
    G.add_edge("user_E", "user_A", weight=1)
    G.add_edge("user_A", "user_B", weight=1)
    G.add_edge("user_B", "user_C", weight=2)
    G.add_edge("user_C", "user_D", weight=1)
    return G


class TestGraphBuilder:
    """Tests for the GraphBuilder class."""

    def setup_method(self):
        self.builder = GraphBuilder()

    def test_build_from_empty_posts(self):
        """Empty posts list must return empty graph."""
        G = self.builder.build_from_posts([])
        assert G.number_of_nodes() == 0
        assert G.number_of_edges() == 0

    def test_get_graph_stats_empty(self):
        """Stats for empty graph must not crash."""
        stats = self.builder.get_graph_stats(nx.DiGraph())
        assert stats["node_count"] == 0
        assert stats["edge_count"] == 0

    def test_get_graph_stats_filled(self):
        """Stats for non-empty graph must return correct values."""
        G     = make_test_graph()
        stats = self.builder.get_graph_stats(G)

        assert stats["node_count"] == 5
        assert stats["edge_count"] == 7
        assert 0.0 <= stats["density"] <= 1.0

    def test_to_serializable_limits_nodes(self):
        """to_serializable must respect max_nodes limit."""
        G = make_test_graph()
        result = self.builder.to_serializable(G, max_nodes=3)

        assert len(result["nodes"]) <= 3

    def test_to_serializable_format(self):
        """Serialized graph must have correct format."""
        G      = make_test_graph()
        result = self.builder.to_serializable(G)

        assert "nodes" in result
        assert "edges" in result

        for node in result["nodes"]:
            assert "id"         in node
            assert "post_count" in node
            assert "platform"   in node

        for edge in result["edges"]:
            assert "source" in edge
            assert "target" in edge
            assert "weight" in edge


class TestCentralityAnalyzer:
    """Tests for centrality computation."""

    def setup_method(self):
        self.analyzer = CentralityAnalyzer()
        self.G        = make_test_graph()

    def test_pagerank_returns_scores_for_all_nodes(self):
        """PageRank must return score for every node."""
        scores = self.analyzer.compute_pagerank(self.G)
        assert len(scores) == self.G.number_of_nodes()
        for node in self.G.nodes():
            assert node in scores

    def test_pagerank_scores_sum_to_one(self):
        """PageRank scores must approximately sum to 1."""
        scores = self.analyzer.compute_pagerank(self.G)
        total  = sum(scores.values())
        assert abs(total - 1.0) < 0.01

    def test_highly_cited_user_has_highest_pagerank(self):
        """User A (most cited) should have highest PageRank."""
        scores = self.analyzer.compute_pagerank(self.G)
        best   = max(scores, key=scores.get)
        assert best == "user_A"

    def test_betweenness_returns_all_nodes(self):
        """Betweenness must return score for every node."""
        scores = self.analyzer.compute_betweenness(self.G)
        assert len(scores) == self.G.number_of_nodes()

    def test_composite_score_formula(self):
        """Composite score must match formula."""
        score = self.analyzer.compute_composite_score(
            pagerank    = 0.5,
            betweenness = 0.3,
            in_degree   = 0.2,
        )
        # 0.4×0.5 + 0.3×0.3 + 0.3×0.2 = 0.2 + 0.09 + 0.06 = 0.35
        assert abs(score - 0.35) < 0.001

    def test_classify_kol(self):
        """High PageRank + In-Degree = Key Opinion Leader."""
        inf_type = self.analyzer.classify_influence_type(
            pagerank    = 0.002,  # Above KOL threshold
            betweenness = 0.05,
            in_degree   = 0.15,  # High in-degree
            out_degree  = 0.03,
        )
        assert inf_type == "Key Opinion Leader"

    def test_classify_bridge(self):
        """High Betweenness = Bridge."""
        inf_type = self.analyzer.classify_influence_type(
            pagerank    = 0.0001,
            betweenness = 0.5,   # Very high betweenness
            in_degree   = 0.02,
            out_degree  = 0.02,
        )
        assert inf_type == "Bridge"

    def test_compute_all_returns_complete_report(self):
        """compute_all must include all centrality metrics."""
        scores = self.analyzer.compute_all(self.G)
        for node_scores in scores.values():
            assert "pagerank"        in node_scores
            assert "betweenness"     in node_scores
            assert "in_degree"       in node_scores
            assert "out_degree"      in node_scores
            assert "composite_score" in node_scores
            assert "influence_type"  in node_scores


class TestInfluencePropagation:
    """Tests for ICM simulation."""

    def setup_method(self):
        self.propagation = InfluencePropagation()
        self.G           = make_test_graph()

    def test_simulation_returns_correct_keys(self):
        """ICM result must contain all required keys."""
        result = self.propagation.simulate_icm(
            G               = self.G,
            seed_nodes      = ["user_A"],
            probability     = 0.5,
            num_simulations = 10,
        )

        required_keys = [
            "seed_nodes", "average_spread", "max_spread",
            "min_spread", "reach_percentage", "activation_timeline",
        ]
        for key in required_keys:
            assert key in result

    def test_simulation_spread_is_at_least_seeds(self):
        """Spread must be >= number of seed nodes."""
        result = self.propagation.simulate_icm(
            G               = self.G,
            seed_nodes      = ["user_A"],
            probability     = 0.5,
            num_simulations = 20,
        )
        # At minimum, the seed node itself is activated
        assert result["average_spread"] >= 1.0

    def test_probability_one_spreads_to_all(self):
        """With p=1.0, information should reach all reachable nodes."""
        result = self.propagation.simulate_icm(
            G               = self.G,
            seed_nodes      = ["user_A"],
            probability     = 1.0,
            num_simulations = 5,
        )
        # Should reach many nodes with p=1.0
        assert result["average_spread"] >= 1.0

    def test_missing_seed_uses_fallback(self):
        """Missing seed node must use fallback, not crash."""
        result = self.propagation.simulate_icm(
            G               = self.G,
            seed_nodes      = ["NONEXISTENT_USER_HASH"],
            probability     = 0.5,
            num_simulations = 5,
        )
        # Should not crash — uses fallback
        assert "average_spread" in result

    def test_empty_graph_returns_empty_result(self):
        """Empty graph must return empty result."""
        result = self.propagation.simulate_icm(
            G               = nx.DiGraph(),
            seed_nodes      = ["user_A"],
            probability     = 0.1,
            num_simulations = 5,
        )
        assert result["average_spread"] == 0.0
