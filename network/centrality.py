"""
network/centrality.py
-----------------------
Computes influence scores for every node in the graph.

CENTRALITY MEASURES EXPLAINED (for beginners):

1. PageRank (most important!)
   ─────────────────────────
   Originally designed by Google to rank web pages.
   A user has high PageRank if:
     - Many OTHER users mention/retweet them
     - Those other users are ALSO influential
   Think of it as "being popular among the popular"

   Scale: 0.0 (no influence) to 1.0 (maximum influence)
   Typical values are very small (e.g., 0.0045)

2. Betweenness Centrality (Bridge Score)
   ──────────────────────────────────────
   Measures how often a user lies on the SHORTEST PATH
   between two other users.
   High betweenness = information must flow THROUGH them.
   These are the "connectors" or "bridges" between groups.

   Scale: 0.0 to 1.0

3. In-Degree Centrality (Popularity)
   ────────────────────────────────────
   Simply: how many people mention/reply to this user?
   Easy to understand but can be gamed (bot farms).

   Scale: 0.0 to 1.0

4. Out-Degree Centrality (Broadcaster)
   ─────────────────────────────────────
   How many other people does this user mention/reply to?
   High out-degree = very active, reaches many people.

5. Composite Influence Score
   ──────────────────────────
   Our combined score using weighted average:
   composite = 0.4 × pagerank +
               0.3 × betweenness +
               0.3 × in_degree
"""

from typing import Dict, List, Optional
from loguru import logger
from shared.constants import (
    PAGERANK_WEIGHT,
    BETWEENNESS_WEIGHT,
    IN_DEGREE_WEIGHT,
    INFLUENCE_KOL,
    INFLUENCE_BRIDGE,
    INFLUENCE_BROADCASTER,
    INFLUENCE_REGULAR,
)

try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
except ImportError:
    NETWORKX_AVAILABLE = False


class CentralityAnalyzer:
    """
    Computes multiple centrality metrics for all graph nodes.

    Usage:
        analyzer = CentralityAnalyzer()
        scores   = analyzer.compute_all(graph)
        leaders  = analyzer.get_top_influencers(scores, top_n=10)
    """

    def __init__(self):
        """No models to load."""
        logger.info("CentralityAnalyzer initialized")

    def compute_pagerank(
        self,
        G: "nx.DiGraph",
        alpha: float = 0.85,
    ) -> Dict[str, float]:
        """
        Computes PageRank for every node.

        Args:
            G:     NetworkX DiGraph
            alpha: Damping factor (0.85 is standard)
                   Higher = more weight to direct connections

        Returns:
            Dict mapping node_id → pagerank_score

        Example:
            scores = analyzer.compute_pagerank(graph)
            # {"user_hash_abc": 0.0089, "user_hash_def": 0.0034, ...}
        """
        if G.number_of_nodes() == 0:
            return {}

        try:
            # nx.pagerank returns {node: score} dict
            scores = nx.pagerank(
                G,
                alpha    = alpha,
                max_iter = 100,
                tol      = 1e-6,
                weight   = "weight",  # Use edge weights
            )
            logger.debug(
                f"PageRank computed for {len(scores)} nodes"
            )
            return {k: round(v, 8) for k, v in scores.items()}

        except nx.PowerIterationFailedConvergence:
            # If PageRank doesn't converge, use more iterations
            logger.warning(
                "PageRank did not converge. "
                "Trying with more iterations..."
            )
            try:
                scores = nx.pagerank(
                    G, alpha=alpha, max_iter=500
                )
                return {k: round(v, 8) for k, v in scores.items()}
            except Exception as e:
                logger.error(f"PageRank failed: {e}")
                # Fallback: use in-degree as proxy
                total = G.number_of_nodes()
                return {
                    n: round(G.in_degree(n) / max(total, 1), 8)
                    for n in G.nodes()
                }

        except Exception as e:
            logger.error(f"compute_pagerank failed: {e}")
            total = G.number_of_nodes()
            if total > 0:
                in_degrees = {n: G.in_degree(n) for n in G.nodes()}
                total_in = sum(in_degrees.values())
                if total_in > 0:
                    return {n: round(deg / total_in, 8) for n, deg in in_degrees.items()}
                return {n: round(1.0 / total, 8) for n in G.nodes()}
            return {}

    def compute_betweenness(
        self,
        G:           "nx.DiGraph",
        normalized:  bool = True,
        sample_size: Optional[int] = 500,
    ) -> Dict[str, float]:
        """
        Computes Betweenness Centrality for every node.

        NOTE: This is computationally expensive for large graphs.
        We use sampling (k parameter) for graphs with many nodes.

        Args:
            G:           NetworkX DiGraph
            normalized:  Normalize scores to 0-1 range
            sample_size: Use only this many nodes for estimation
                        (faster for large graphs, slight accuracy loss)

        Returns:
            Dict mapping node_id → betweenness_score
        """
        if G.number_of_nodes() == 0:
            return {}

        try:
            # Use sampling for large graphs (faster)
            k = None
            if G.number_of_nodes() > 200 and sample_size:
                k = min(sample_size, G.number_of_nodes())
                logger.debug(
                    f"Using sampling (k={k}) for betweenness "
                    f"on {G.number_of_nodes()} node graph"
                )

            scores = nx.betweenness_centrality(
                G,
                normalized = normalized,
                weight     = "weight",
                k          = k,
            )
            logger.debug(
                f"Betweenness computed for {len(scores)} nodes"
            )
            return {k: round(v, 8) for k, v in scores.items()}

        except Exception as e:
            logger.error(f"compute_betweenness failed: {e}")
            return {}

    def compute_degree_centrality(
        self,
        G: "nx.DiGraph",
    ) -> Dict[str, Dict[str, float]]:
        """
        Computes both In-Degree and Out-Degree Centrality.

        In-Degree  = how many users point TO this user
                     (popularity / being cited)
        Out-Degree = how many users this user points TO
                     (broadcasting / reaching out)

        Returns:
            Dict with two sub-dicts:
              "in_degree":  {node: score}
              "out_degree": {node: score}
        """
        if G.number_of_nodes() == 0:
            return {"in_degree": {}, "out_degree": {}}

        try:
            in_deg  = nx.in_degree_centrality(G)
            out_deg = nx.out_degree_centrality(G)

            return {
                "in_degree": {
                    k: round(v, 8) for k, v in in_deg.items()
                },
                "out_degree": {
                    k: round(v, 8) for k, v in out_deg.items()
                },
            }

        except Exception as e:
            logger.error(f"compute_degree_centrality failed: {e}")
            return {"in_degree": {}, "out_degree": {}}

    def compute_eigenvector(
        self,
        G: "nx.DiGraph",
    ) -> Dict[str, float]:
        """
        Computes Eigenvector Centrality.
        Similar to PageRank — measures influence of connections.

        Returns:
            Dict mapping node_id → eigenvector_score
        """
        if G.number_of_nodes() == 0:
            return {}

        try:
            scores = nx.eigenvector_centrality(
                G,
                max_iter = 1000,
                weight   = "weight",
            )
            return {k: round(v, 8) for k, v in scores.items()}

        except (nx.PowerIterationFailedConvergence,
                nx.AmbiguousSolution):
            logger.warning(
                "Eigenvector centrality did not converge. "
                "Skipping."
            )
            return {n: 0.0 for n in G.nodes()}

        except Exception as e:
            logger.error(f"compute_eigenvector failed: {e}")
            return {}

    def compute_composite_score(
        self,
        pagerank:    float,
        betweenness: float,
        in_degree:   float,
    ) -> float:
        """
        Computes our custom composite influence score.

        Formula:
          composite = (PAGERANK_WEIGHT    × pagerank) +
                      (BETWEENNESS_WEIGHT × betweenness) +
                      (IN_DEGREE_WEIGHT   × in_degree)

        Default weights from constants.py:
          PageRank:    0.4 (most important)
          Betweenness: 0.3
          In-Degree:   0.3

        Args:
            pagerank:    PageRank score (0-1)
            betweenness: Betweenness score (0-1)
            in_degree:   In-Degree score (0-1)

        Returns:
            Composite float score (0-1)
        """
        return round(
            PAGERANK_WEIGHT    * pagerank +
            BETWEENNESS_WEIGHT * betweenness +
            IN_DEGREE_WEIGHT   * in_degree,
            8,
        )

    def classify_influence_type(
        self,
        pagerank:    float,
        betweenness: float,
        in_degree:   float,
        out_degree:  float,
        threshold_kol:    float = 0.001,
        threshold_bridge: float = 0.1,
        threshold_broad:  float = 0.05,
    ) -> str:
        """
        Classifies a user's influence role in the network.

        Categories:
          Key Opinion Leader (KOL):
            → High PageRank — many influential people follow them
            → The "celebrities" of the network

          Bridge:
            → High Betweenness — they connect different groups
            → Information must pass through them between communities

          Broadcaster:
            → High Out-Degree — they mention many people
            → They spread content widely

          Regular:
            → Average or below-average across all metrics

        Args:
            pagerank:         PageRank score
            betweenness:      Betweenness centrality
            in_degree:        In-degree centrality
            out_degree:       Out-degree centrality
            threshold_kol:    Min PageRank to be a KOL
            threshold_bridge: Min Betweenness to be a Bridge
            threshold_broad:  Min Out-Degree to be a Broadcaster

        Returns:
            One of: "Key Opinion Leader", "Bridge",
                    "Broadcaster", "Regular"
        """
        # KOL: high PageRank and high in-degree
        if pagerank >= threshold_kol and in_degree >= 0.05:
            return INFLUENCE_KOL

        # Bridge: high betweenness centrality
        if betweenness >= threshold_bridge:
            return INFLUENCE_BRIDGE

        # Broadcaster: high out-degree
        if out_degree >= threshold_broad:
            return INFLUENCE_BROADCASTER

        return INFLUENCE_REGULAR

    def compute_all(
        self,
        G: "nx.DiGraph",
    ) -> Dict[str, Dict[str, float]]:
        """
        Runs ALL centrality algorithms and combines results.

        This is the main function to call.
        Runs PageRank, Betweenness, Degree, and Eigenvector.
        Then combines them into a composite score.

        Args:
            G: NetworkX DiGraph

        Returns:
            Dict mapping node_id → all their scores:
              {
                "node_id": {
                  "pagerank":             0.0089,
                  "betweenness":          0.341,
                  "in_degree":            0.12,
                  "out_degree":           0.08,
                  "eigenvector":          0.045,
                  "composite_score":      0.128,
                  "influence_type":       "Key Opinion Leader"
                },
                ...
              }
        """
        if G.number_of_nodes() == 0:
            logger.warning("Empty graph — no centrality to compute")
            return {}

        logger.info(
            f"Computing centrality for "
            f"{G.number_of_nodes()} nodes..."
        )

        # ── Run all algorithms ─────────────────────────────────
        logger.debug("Computing PageRank...")
        pagerank = self.compute_pagerank(G)

        logger.debug("Computing Betweenness Centrality...")
        betweenness = self.compute_betweenness(G)

        logger.debug("Computing Degree Centrality...")
        degree = self.compute_degree_centrality(G)
        in_degree  = degree["in_degree"]
        out_degree = degree["out_degree"]

        logger.debug("Computing Eigenvector Centrality...")
        eigenvector = self.compute_eigenvector(G)

        # ── Combine into unified result ────────────────────────
        all_scores: Dict[str, Dict] = {}

        for node in G.nodes():
            pr  = pagerank.get(node, 0.0)
            bw  = betweenness.get(node, 0.0)
            ind = in_degree.get(node, 0.0)
            oud = out_degree.get(node, 0.0)
            ev  = eigenvector.get(node, 0.0)

            composite = self.compute_composite_score(pr, bw, ind)
            inf_type  = self.classify_influence_type(
                pr, bw, ind, oud
            )

            all_scores[node] = {
                "pagerank":            pr,
                "betweenness":         bw,
                "in_degree":           ind,
                "out_degree":          oud,
                "eigenvector":         ev,
                "composite_score":     composite,
                "influence_type":      inf_type,
            }

        logger.success(
            f"✅ Centrality computed for "
            f"{len(all_scores)} nodes"
        )

        return all_scores

    def get_top_influencers(
        self,
        scores:     Dict[str, Dict],
        top_n:      int = 10,
        min_score:  float = 0.0,
        platform:   Optional[str] = None,
        G:          Optional["nx.DiGraph"] = None,
    ) -> List[dict]:
        """
        Returns the top N most influential users.

        Args:
            scores:    Dict from compute_all()
            top_n:     Number of top users to return
            min_score: Minimum composite score to include
            platform:  Platform label to include in result
            G:         Optional graph for reach estimation

        Returns:
            List of dicts (one per influencer) sorted by
            composite_score descending

        Example:
            leaders = analyzer.get_top_influencers(scores, top_n=5)
            for leader in leaders:
                print(f"{leader['influence_type']}: "
                      f"{leader['composite_score']:.4f}")
        """
        if not scores:
            return []

        # Sort by composite score (highest first)
        sorted_nodes = sorted(
            scores.items(),
            key=lambda x: x[1]["composite_score"],
            reverse=True,
        )

        influencers = []
        for node_id, metrics in sorted_nodes[:top_n]:
            if metrics["composite_score"] < min_score:
                break

            # Estimate reach using in-degree × avg followers
            # (rough approximation)
            estimated_reach = 0
            if G and G.has_node(node_id):
                in_deg_count = G.in_degree(node_id)
                estimated_reach = in_deg_count * 150  # avg followers

            influencers.append({
                "user_id_hashed":          str(node_id),
                "platform":                platform or "unknown",
                "pagerank_score":          metrics["pagerank"],
                "betweenness_centrality":  metrics["betweenness"],
                "in_degree_centrality":    metrics["in_degree"],
                "out_degree_centrality":   metrics["out_degree"],
                "eigenvector_centrality":  metrics["eigenvector"],
                "composite_influence_score": metrics["composite_score"],
                "influence_type":          metrics["influence_type"],
                "community_id":            "0",  # Set by community detector
                "estimated_reach":         estimated_reach,
            })

        return influencers


# Singleton instance
centrality_analyzer = CentralityAnalyzer()
