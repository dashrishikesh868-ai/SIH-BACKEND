"""
network/pipeline.py
---------------------
The main network analysis orchestrator.
Combines GraphBuilder, CentralityAnalyzer, CommunityDetector,
and InfluencePropagation into one clean end-to-end pipeline.

WHAT IS A SOCIAL NETWORK GRAPH?
  Think of it like a map of connections:
    - Every USER is a NODE (circle on the map)
    - Every INTERACTION is an EDGE (line between circles)

  Interactions we track:
    - User A retweets User B   → edge A → B
    - User A replies to User B → edge A → B
    - User A mentions User B   → edge A → B

  Edge WEIGHT = how many times A interacted with B
  Higher weight = stronger connection

WHAT CAN WE LEARN FROM THIS GRAPH?

  1. PageRank (Influence Score)
     → Which users are most influential?
     → Same algorithm Google uses to rank web pages
     → Users with many influential followers score higher

  2. Betweenness Centrality (Bridge Score)
     → Which users connect different communities?
     → "Bridge" users spread information across groups

  3. Community Detection (Louvain Algorithm)
     → Which users form natural clusters/groups?
     → Like finding friend circles automatically

  4. Influence Propagation (ICM Model)
     → If a message starts with User X, how far does it spread?
     → Simulates viral content spread through the network

FLOW:
  Collected Posts (mentions, replies, retweets)
          │
          ▼
  [1] GraphBuilder         → build NetworkX DiGraph
          │
          ▼
  [2] CentralityAnalyzer   → PageRank + Betweenness + Degree
          │
          ▼
  [3] CommunityDetector    → Louvain clustering
          │
          ▼
  [4] InfluencePropagation → ICM simulation
          │
          ▼
  [5] Save to SQLite       → NetworkEdgeDB table
          │
          ▼
  [6] NetworkReport        → return to API
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from loguru import logger

try:
    import networkx as nx
except ImportError:
    pass

from shared.schemas import RawPost
from network.graph_builder         import graph_builder
from network.centrality            import centrality_analyzer
from network.community_detector    import community_detector
from network.influence_propagation import influence_propagation


class NetworkPipeline:
    """
    End-to-end network analysis pipeline.

    Usage:
        pipeline = NetworkPipeline()

        # Full analysis from database
        report = pipeline.run_full_analysis(
            platform="twitter", days_back=7
        )

        # Quick analysis from posts list
        report = pipeline.analyze_posts(list_of_raw_posts)

        # Get graph data for visualization
        graph_data = pipeline.get_graph_data(platform="reddit")
    """

    def __init__(self):
        """Initialize all sub-components."""
        logger.info("✅ NetworkPipeline initialized")

    def analyze_posts(
        self,
        posts:           List[RawPost],
        platform:        Optional[str] = None,
        run_propagation: bool = True,
        save_to_db:      bool = True,
    ) -> dict:
        """
        Runs full network analysis on a list of posts.

        Args:
            posts:           List of RawPost objects
            platform:        Platform label
            run_propagation: Whether to run ICM simulation
                            (can be slow for large graphs)
            save_to_db:      Save edges to SQLite

        Returns:
            dict with full network analysis results
        """
        if not posts:
            logger.warning("No posts to analyze")
            return self._empty_report(platform)

        logger.info(
            f"Running network analysis on "
            f"{len(posts)} posts..."
        )

        # ── STEP 1: Build graph ────────────────────────────────
        G = graph_builder.build_from_posts(posts, platform)

        if G.number_of_nodes() == 0:
            logger.warning(
                "Graph has no nodes. "
                "Posts may not have mentions/replies."
            )
            return self._empty_report(platform)

        return self._run_analysis(
            G, platform, run_propagation, save_to_db
        )

    def run_full_analysis(
        self,
        platform:        Optional[str] = None,
        days_back:       int  = 7,
        max_posts:       int  = 5000,
        run_propagation: bool = True,
        save_to_db:      bool = True,
    ) -> dict:
        """
        Runs full network analysis pulling data from the database.

        This is the main function called by the scheduler
        and the "run analysis" API endpoint.

        Args:
            platform:        Filter by platform
            days_back:       How many days of data to analyze
            max_posts:       Max posts to load (memory limit)
            run_propagation: Run ICM simulation
            save_to_db:      Save edges to database

        Returns:
            dict with complete network analysis results

        Example:
            report = pipeline.run_full_analysis(
                platform="twitter",
                days_back=7,
            )
            print(f"Nodes: {report['total_nodes']}")
            print(f"Communities: {len(report['communities'])}")
        """
        logger.info(
            f"Running full network analysis "
            f"[platform={platform}, days={days_back}]"
        )

        # ── STEP 1: Build graph from database ─────────────────
        G = graph_builder.build_from_db(
            platform  = platform,
            days_back = days_back,
            limit     = max_posts,
        )

        if G.number_of_nodes() == 0:
            logger.warning(
                "No interactions found in database. "
                "Collect data with mentions/replies first."
            )
            return self._empty_report(platform)

        return self._run_analysis(
            G, platform, run_propagation, save_to_db
        )

    def _run_analysis(
        self,
        G:               "nx.DiGraph",
        platform:        Optional[str],
        run_propagation: bool,
        save_to_db:      bool,
    ) -> dict:
        """
        Internal: runs all analysis steps on a built graph.
        Called by both analyze_posts() and run_full_analysis().
        """
        # ── STEP 2: Compute Centrality ─────────────────────────
        centrality_scores = centrality_analyzer.compute_all(G)

        # Get top influencers list
        top_influencers = centrality_analyzer.get_top_influencers(
            scores   = centrality_scores,
            top_n    = 20,
            platform = platform or "unknown",
            G        = G,
        )

        # ── STEP 3: Detect Communities ────────────────────────
        communities = community_detector.detect(
            G                  = G,
            centrality_scores  = centrality_scores,
            min_community_size = 2,
        )

        # Assign community IDs back to graph nodes
        G = community_detector.assign_community_ids_to_nodes(
            G, communities
        )

        # Update influencers with their community IDs
        node_to_community = {
            str(node): comm.community_id
            for comm in communities
            for node in comm.member_nodes
        }

        for influencer in top_influencers:
            uid = influencer["user_id_hashed"]
            influencer["community_id"] = node_to_community.get(
                uid, "0"
            )

        # ── STEP 4: Influence Propagation ─────────────────────
        propagation_result = None

        if run_propagation and top_influencers:
            # Simulate from top 3 most influential users
            seed_nodes = [
                inf["user_id_hashed"]
                for inf in top_influencers[:3]
            ]

            propagation_result = influence_propagation.simulate_icm(
                G               = G,
                seed_nodes      = seed_nodes,
                probability     = 0.1,
                num_simulations = 50,  # Balance speed vs accuracy
            )

        # ── STEP 5: Get graph stats ────────────────────────────
        stats = graph_builder.get_graph_stats(G)

        # ── STEP 6: Save edges to DB ───────────────────────────
        if save_to_db:
            self._save_edges_to_db(G, platform)

        # ── STEP 7: Build serializable result ─────────────────
        communities_dict = community_detector.to_dict_list(
            communities
        )

        result = {
            "platform":                   platform or "all",
            "total_nodes":                G.number_of_nodes(),
            "total_edges":                G.number_of_edges(),
            "avg_clustering_coefficient": stats.get(
                "avg_clustering", 0.0
            ),
            "density":                    stats.get("density", 0.0),
            "top_influencers":            top_influencers,
            "communities":                communities_dict,
            "propagation_result":         propagation_result,
            "graph_stats":                stats,
            "analyzed_at":                datetime.utcnow().isoformat(),
        }

        logger.success(
            f"✅ Network analysis complete: "
            f"{G.number_of_nodes()} nodes, "
            f"{G.number_of_edges()} edges, "
            f"{len(communities)} communities, "
            f"{len(top_influencers)} influencers identified"
        )

        return result

    def get_graph_data(
        self,
        platform:  Optional[str] = None,
        days_back: int = 7,
        max_nodes: int = 100,
    ) -> dict:
        """
        Returns graph data formatted for frontend visualization.
        Builds graph from DB and converts to nodes+edges JSON.

        Args:
            platform:  Filter by platform
            days_back: Days of data to include
            max_nodes: Limit for performance

        Returns:
            dict with "nodes" and "edges" lists for D3.js/Sigma.js
        """
        G = graph_builder.build_from_db(
            platform  = platform,
            days_back = days_back,
            limit     = max_nodes * 10,
        )

        if G.number_of_nodes() == 0:
            return {"nodes": [], "edges": []}

        # Compute centrality for node coloring
        centrality_scores = centrality_analyzer.compute_all(G)

        # Detect communities for node coloring
        communities = community_detector.detect(
            G, centrality_scores
        )

        # Build community lookup
        node_to_community = {
            str(node): comm.community_id
            for comm in communities
            for node in comm.member_nodes
        }

        # Convert to serializable format
        graph_data = graph_builder.to_serializable(G, max_nodes)

        # Enrich nodes with centrality and community data
        for node in graph_data["nodes"]:
            uid    = node["id"]
            scores = centrality_scores.get(uid, {})
            node["pagerank_score"]            = scores.get(
                "pagerank", 0.0
            )
            node["betweenness_centrality"]    = scores.get(
                "betweenness", 0.0
            )
            node["composite_influence_score"] = scores.get(
                "composite_score", 0.0
            )
            node["influence_type"]            = scores.get(
                "influence_type", "Regular"
            )
            node["community_id"]              = node_to_community.get(
                uid, "0"
            )

        return graph_data

    def _save_edges_to_db(
        self,
        G:        "nx.DiGraph",
        platform: Optional[str],
    ) -> int:
        """
        Saves graph edges to the NetworkEdgeDB table in SQLite.

        Args:
            G:        NetworkX graph
            platform: Platform label

        Returns:
            Number of edges saved
        """
        try:
            from database.db import SessionLocal
            from database.models import NetworkEdgeDB
            from shared.security import generate_record_id

            db    = SessionLocal()
            saved = 0

            for source, target, attrs in G.edges(data=True):
                # Check if edge already exists
                existing = db.query(NetworkEdgeDB).filter_by(
                    source_user = str(source),
                    target_user = str(target),
                    platform    = platform or "unknown",
                ).first()

                if existing:
                    # Update weight
                    existing.weight = max(
                        existing.weight,
                        attrs.get("weight", 1)
                    )
                else:
                    # Insert new edge
                    edge = NetworkEdgeDB(
                        record_id        = generate_record_id(),
                        source_user      = str(source),
                        target_user      = str(target),
                        interaction_type = ",".join(
                            attrs.get("interaction_types", ["unknown"])
                        ),
                        weight           = attrs.get("weight", 1),
                        platform         = platform or "unknown",
                        sentiment_score  = attrs.get(
                            "avg_sentiment", 0.0
                        ),
                        timestamp        = datetime.utcnow(),
                    )
                    db.add(edge)
                    saved += 1

            db.commit()
            logger.info(f"Saved {saved} new edges to database")
            return saved

        except Exception as e:
            logger.error(f"_save_edges_to_db failed: {e}")
            return 0

        finally:
            db.close()

    def _empty_report(self, platform: Optional[str]) -> dict:
        """Returns an empty report when no data available."""
        return {
            "platform":                   platform or "all",
            "total_nodes":                0,
            "total_edges":                0,
            "avg_clustering_coefficient": 0.0,
            "density":                    0.0,
            "top_influencers":            [],
            "communities":                [],
            "propagation_result":         None,
            "graph_stats":                {},
            "analyzed_at":                datetime.utcnow().isoformat(),
            "note": (
                "No network data yet. "
                "Collect posts with mentions/replies first."
            ),
        }


# Module-level singleton
network_pipeline = NetworkPipeline()
