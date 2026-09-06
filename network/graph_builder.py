"""
network/graph_builder.py
--------------------------
Builds a directed graph (DiGraph) from social media posts.

WHAT IS A DIRECTED GRAPH?
  A directed graph has ARROWS on its edges.
  Arrow direction = who influenced whom.

  Example:
    User A retweets User B:
    A ──→ B  (A is influenced by / promotes B's content)

  vs. undirected graph:
    A ─── B  (just connected, no direction)

  We use DIRECTED because influence has a direction!

NODES = Users (identified by hashed user ID)
EDGES = Interactions between users

Edge attributes we track:
  - weight:           how many times they interacted
  - interaction_type: "retweet", "reply", or "mention"
  - sentiment_score:  average sentiment of interactions
  - last_interaction: most recent timestamp

Node attributes we track:
  - post_count:    how many posts this user made
  - platform:      which platform they're on
  - avg_sentiment: their average sentiment score
"""

from datetime import datetime
from typing import List, Optional, Dict, Tuple
from loguru import logger

try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
except ImportError:
    NETWORKX_AVAILABLE = False
    logger.error(
        "NetworkX not installed! Run: pip install networkx"
    )

from shared.schemas import RawPost


class GraphBuilder:
    """
    Builds a NetworkX directed graph from social media posts.

    Analyzes post content to find interactions:
      - @mentions    → creates edge from author to mentioned user
      - reply_to     → creates edge from author to replied-to user
      - parent_post  → creates edge between related posts' authors

    Usage:
        builder = GraphBuilder()
        graph = builder.build_from_posts(list_of_raw_posts)
        print(f"Nodes: {graph.number_of_nodes()}")
        print(f"Edges: {graph.number_of_edges()}")
    """

    def __init__(self):
        """No external models needed — pure graph logic."""
        if not NETWORKX_AVAILABLE:
            raise ImportError(
                "NetworkX required. Run: pip install networkx"
            )
        logger.info("GraphBuilder initialized")

    def _extract_interactions(
        self,
        post: RawPost,
    ) -> List[Tuple[str, str, str]]:
        """
        Extracts (source, target, interaction_type) tuples
        from a single post.

        Types of interactions we detect:
          1. mentions:   post.mentions contains @usernames
          2. reply:      post.parent_post_id is set
          3. hashtag:    (not an edge, but used for node labels)

        Args:
            post: A single RawPost object

        Returns:
            List of (source_id, target_id, interaction_type) tuples
            where both IDs are hashed user IDs

        Example:
            interactions = builder._extract_interactions(post)
            # [("hash_A", "hash_B", "mention"),
            #  ("hash_A", "hash_C", "reply")]
        """
        interactions: List[Tuple[str, str, str]] = []
        source = post.user_id_hashed

        if not source:
            return []

        # ── Type 1: Mentions (@username) ──────────────────────
        # Each @mention in the post = an edge to that user
        for mention in (post.mentions or []):
            # Clean up the mention: "@john" → "john"
            clean_mention = mention.lstrip("@").strip().lower()
            if clean_mention and clean_mention != source:
                # Create a pseudo-hashed ID for mentioned users
                # (we don't have their real hashed ID)
                mention_id = f"mention_{clean_mention}"
                interactions.append(
                    (source, mention_id, "mention")
                )

        # ── Type 2: Reply (parent post exists) ───────────────
        # If this post is a reply, create edge to parent author
        # Note: We only have parent_post_id, not parent author
        # We store this as a "reply" edge with post ID as target
        if post.parent_post_id:
            parent_node = f"post_{post.parent_post_id}"
            interactions.append(
                (source, parent_node, "reply")
            )

        return interactions

    def build_from_posts(
        self,
        posts:    List[RawPost],
        platform: Optional[str] = None,
    ) -> "nx.DiGraph":
        """
        Main function — builds a directed graph from posts.

        Args:
            posts:    List of RawPost objects
            platform: Optional filter (only used for logging)

        Returns:
            NetworkX DiGraph where:
              Nodes = hashed user IDs
              Edges = interactions (mentions, replies, retweets)

        Example:
            posts = [post1, post2, post3, ...]
            graph = builder.build_from_posts(posts)
            print(graph.number_of_nodes())  # e.g., 250
            print(graph.number_of_edges())  # e.g., 480
        """
        if not posts:
            logger.warning("No posts provided to build graph")
            return nx.DiGraph()

        logger.info(
            f"Building graph from {len(posts)} posts "
            f"[platform={platform or 'all'}]..."
        )

        # Create empty directed graph
        G = nx.DiGraph()

        # Track edge weights and attributes
        # edge_data[(source, target)] = {weight, sentiment, types}
        edge_data: Dict[Tuple[str, str], Dict] = {}

        # Track node attributes
        node_data: Dict[str, Dict] = {}

        for post in posts:
            source = post.user_id_hashed
            if not source:
                continue

            # ── Add/update source node ─────────────────────────
            if source not in node_data:
                node_data[source] = {
                    "post_count":      0,
                    "platform":        post.platform,
                    "sentiment_sum":   0.0,
                    "sentiment_count": 0,
                }
            node_data[source]["post_count"] += 1

            # ── Extract interactions from this post ────────────
            interactions = self._extract_interactions(post)

            for source_id, target_id, itype in interactions:
                if source_id == target_id:
                    continue  # Skip self-loops

                # Add target node if not seen
                if target_id not in node_data:
                    node_data[target_id] = {
                        "post_count":      0,
                        "platform":        post.platform,
                        "sentiment_sum":   0.0,
                        "sentiment_count": 0,
                    }

                # Add or update edge
                edge_key = (source_id, target_id)
                if edge_key not in edge_data:
                    edge_data[edge_key] = {
                        "weight":          0,
                        "types":           set(),
                        "sentiment_sum":   0.0,
                        "sentiment_count": 0,
                        "first_seen":      post.collected_at,
                        "last_seen":       post.collected_at,
                    }

                edge_data[edge_key]["weight"] += 1
                edge_data[edge_key]["types"].add(itype)

                # Track when this interaction happened
                if post.collected_at:
                    last_s = edge_data[edge_key].get("last_seen")
                    if last_s is None or post.collected_at > last_s:
                        edge_data[edge_key]["last_seen"] = post.collected_at

        # ── Add all nodes to graph ─────────────────────────────
        for node_id, attrs in node_data.items():
            # Calculate average sentiment for node
            if attrs["sentiment_count"] > 0:
                avg_sentiment = (
                    attrs["sentiment_sum"] /
                    attrs["sentiment_count"]
                )
            else:
                avg_sentiment = 0.0

            G.add_node(
                node_id,
                post_count    = attrs["post_count"],
                platform      = attrs["platform"],
                avg_sentiment = round(avg_sentiment, 4),
            )

        # ── Add all edges to graph ────────────────────────────
        for (source, target), attrs in edge_data.items():
            avg_sentiment = (
                attrs["sentiment_sum"] / attrs["sentiment_count"]
                if attrs["sentiment_count"] > 0 else 0.0
            )

            G.add_edge(
                source,
                target,
                weight           = attrs["weight"],
                interaction_types= list(attrs["types"]),
                avg_sentiment    = round(avg_sentiment, 4),
                first_seen       = str(attrs["first_seen"]),
                last_seen        = str(attrs["last_seen"]),
            )

        logger.success(
            f"✅ Graph built: "
            f"{G.number_of_nodes()} nodes, "
            f"{G.number_of_edges()} edges"
        )

        return G

    def build_from_db(
        self,
        platform: Optional[str] = None,
        days_back: int = 7,
        limit: int = 5000,
    ) -> "nx.DiGraph":
        """
        Builds a graph directly from the database.
        Fetches recent posts and builds the interaction graph.

        Args:
            platform:  Filter by platform
            days_back: How many days of posts to include
            limit:     Max posts to load (keep memory manageable)

        Returns:
            NetworkX DiGraph

        Example:
            # Build graph from last 7 days of Twitter data
            graph = builder.build_from_db(
                platform="twitter", days_back=7
            )
        """
        try:
            from database.db import SessionLocal
            from database.models import RawPostDB
            from datetime import timedelta

            db = SessionLocal()
            since = datetime.utcnow() - timedelta(days=days_back)

            query = db.query(RawPostDB).filter(
                RawPostDB.collected_at >= since
            )

            if platform:
                query = query.filter(
                    RawPostDB.platform == platform
                )

            db_posts = query.order_by(
                RawPostDB.collected_at.desc()
            ).limit(limit).all()

            db.close()

            logger.info(
                f"Loaded {len(db_posts)} posts from DB "
                f"[platform={platform}, days={days_back}]"
            )

            # Convert DB models to RawPost schemas
            raw_posts = []
            for p in db_posts:
                try:
                    raw_posts.append(RawPost(
                        record_id      = p.record_id,
                        platform       = p.platform,
                        collected_at   = p.collected_at,
                        post_id        = p.post_id,
                        user_id_hashed = p.user_id_hashed,
                        content        = p.content or "",
                        language       = p.language,
                        location_raw   = p.location_raw,
                        hashtags       = p.hashtags or [],
                        mentions       = p.mentions or [],
                        parent_post_id = p.parent_post_id,
                    ))
                except Exception as e:
                    logger.debug(f"Skipping malformed post: {e}")

            return self.build_from_posts(raw_posts, platform)

        except Exception as e:
            logger.error(f"build_from_db failed: {e}")
            return nx.DiGraph()

    def get_graph_stats(self, G: "nx.DiGraph") -> dict:
        """
        Returns basic statistics about the graph.

        Args:
            G: NetworkX DiGraph

        Returns:
            Dict with node_count, edge_count, density,
            avg_degree, is_connected
        """
        if G.number_of_nodes() == 0:
            return {
                "node_count": 0, "edge_count": 0,
                "density": 0.0, "avg_degree": 0.0,
                "avg_clustering": 0.0,
                "is_weakly_connected": False,
                "num_weakly_connected_components": 0,
            }

        try:
            # Convert to undirected for some metrics
            undirected = G.to_undirected()

            return {
                "node_count": G.number_of_nodes(),
                "edge_count": G.number_of_edges(),
                "density":    round(nx.density(G), 6),
                "avg_degree": round(
                    sum(dict(G.degree()).values()) /
                    G.number_of_nodes(), 2
                ),
                "avg_clustering": round(
                    nx.average_clustering(undirected), 4
                ),
                "is_weakly_connected": nx.is_weakly_connected(G),
                "num_weakly_connected_components":
                    nx.number_weakly_connected_components(G),
            }
        except Exception as e:
            logger.error(f"get_graph_stats failed: {e}")
            return {
                "node_count": G.number_of_nodes(),
                "edge_count": G.number_of_edges(),
                "density":    0.0,
            }

    def to_serializable(
        self,
        G: "nx.DiGraph",
        max_nodes: int = 100,
    ) -> dict:
        """
        Converts the NetworkX graph to a JSON-serializable
        format for the frontend visualization (D3.js/Sigma.js).

        Args:
            G:         NetworkX DiGraph
            max_nodes: Limit nodes for performance

        Returns:
            dict with "nodes" and "edges" lists

        Node format:
            {"id": "hash_abc", "post_count": 5,
             "platform": "twitter"}

        Edge format:
            {"source": "hash_abc", "target": "hash_def",
             "weight": 3}
        """
        if G.number_of_nodes() == 0:
            return {"nodes": [], "edges": []}

        # If too many nodes, keep only the most connected ones
        if G.number_of_nodes() > max_nodes:
            # Sort by degree (most connected first)
            top_nodes = sorted(
                G.nodes(),
                key=lambda n: G.degree(n),
                reverse=True,
            )[:max_nodes]

            # Create subgraph with only top nodes
            G = G.subgraph(top_nodes)

        nodes = []
        for node_id, attrs in G.nodes(data=True):
            nodes.append({
                "id":           str(node_id),
                "post_count":   attrs.get("post_count", 0),
                "platform":     attrs.get("platform", "unknown"),
                "avg_sentiment":attrs.get("avg_sentiment", 0.0),
                # These will be added by centrality analyzer
                "pagerank_score":             0.0,
                "betweenness_centrality":     0.0,
                "composite_influence_score":  0.0,
                "influence_type":             "Regular",
                "community_id":               "0",
            })

        edges = []
        for source, target, attrs in G.edges(data=True):
            edges.append({
                "source": str(source),
                "target": str(target),
                "weight": attrs.get("weight", 1),
                "types":  attrs.get("interaction_types", []),
            })

        return {"nodes": nodes, "edges": edges}


# Singleton instance
graph_builder = GraphBuilder()
