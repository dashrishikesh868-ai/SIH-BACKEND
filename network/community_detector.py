"""
network/community_detector.py
--------------------------------
Detects communities (clusters/groups) in the social network.

WHAT IS A COMMUNITY?
  A community is a group of users who interact with each other
  MORE than they interact with users outside the group.
  Think of them as "friend circles" or "echo chambers".

  Example communities in a political network:
    Community 1: Progressive users (mostly talk to each other)
    Community 2: Conservative users (mostly talk to each other)
    Community 3: Tech journalists (bridge between groups)

WHY DOES THIS MATTER?
  - Understand different audience segments
  - Find echo chambers (communities that never interact)
  - Target specific communities with relevant content
  - See how information spreads BETWEEN communities

ALGORITHM USED: Louvain Method
  - Fast and produces high-quality communities
  - Works by optimizing "modularity"
  - Modularity = measure of how well communities are separated
  - Higher modularity = more distinct communities

HOW LOUVAIN WORKS (simplified):
  1. Start: each user is their own community
  2. Move users to neighboring communities if it improves modularity
  3. Repeat until no more improvements possible
  4. Result: optimal community assignment

LIBRARY: python-louvain (community)
  Install: pip install python-louvain
"""

from typing import List, Dict, Optional, Any
from loguru import logger
from dataclasses import dataclass, field

try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
except ImportError:
    NETWORKX_AVAILABLE = False

try:
    import community as community_louvain
    LOUVAIN_AVAILABLE = True
except ImportError:
    LOUVAIN_AVAILABLE = False
    logger.warning(
        "python-louvain not installed. "
        "Run: pip install python-louvain\n"
        "Falling back to simple connected components."
    )


@dataclass
class CommunityResult:
    """
    Stores information about one detected community.
    """
    community_id:      str
    size:              int
    member_nodes:      List[str]   = field(default_factory=list)
    modularity_score:  float       = 0.0
    top_keywords:      List[str]   = field(default_factory=list)
    dominant_sentiment: Optional[str] = None
    cohesion_score:    float       = 0.0
    top_influencer:    Optional[str] = None


class CommunityDetector:
    """
    Detects communities in a social network graph.

    Uses the Louvain algorithm by default.
    Falls back to connected components if Louvain unavailable.

    Usage:
        detector = CommunityDetector()
        communities = detector.detect(graph)
        for community in communities:
            print(f"Community {community.community_id}: "
                  f"{community.size} members")
    """

    def __init__(self):
        """No model loading needed."""
        if LOUVAIN_AVAILABLE:
            logger.info(
                "CommunityDetector initialized (Louvain algorithm)"
            )
        else:
            logger.warning(
                "CommunityDetector initialized "
                "(fallback: connected components)"
            )

    def _detect_louvain(
        self,
        G: "nx.DiGraph",
    ) -> Dict[str, int]:
        """
        Runs the Louvain community detection algorithm.

        Args:
            G: NetworkX DiGraph

        Returns:
            Dict mapping node_id → community_id (integer)

        Example:
            partition = detector._detect_louvain(graph)
            # {"user_hash_a": 0, "user_hash_b": 0,
            #  "user_hash_c": 1, "user_hash_d": 2, ...}
        """
        try:
            # Louvain requires undirected graph
            # We convert directed → undirected
            undirected = G.to_undirected()

            # Run Louvain algorithm
            # Returns: {node: community_id} dict
            partition = community_louvain.best_partition(
                undirected,
                weight     = "weight",
                resolution = 1.0,  # Higher = more communities
            )

            num_communities = len(set(partition.values()))
            logger.info(
                f"Louvain detected {num_communities} communities "
                f"from {G.number_of_nodes()} nodes"
            )

            return partition

        except Exception as e:
            logger.error(f"Louvain algorithm failed: {e}")
            return {}

    def _detect_fallback(
        self,
        G: "nx.DiGraph",
    ) -> Dict[str, int]:
        """
        Fallback: uses weakly connected components.
        Less sophisticated than Louvain but always works.

        Connected components = groups of nodes that are
        connected to each other (directly or indirectly).
        """
        try:
            undirected = G.to_undirected()
            partition: Dict[str, int] = {}

            for i, component in enumerate(
                nx.connected_components(undirected)
            ):
                for node in component:
                    partition[str(node)] = i

            logger.info(
                f"Fallback: detected "
                f"{len(set(partition.values()))} components"
            )
            return partition

        except Exception as e:
            logger.error(f"Fallback community detection failed: {e}")
            # Last resort: everyone in community 0
            return {str(node): 0 for node in G.nodes()}

    def _compute_modularity(
        self,
        G:         "nx.DiGraph",
        partition: Dict[str, int],
    ) -> float:
        """
        Computes how well-separated the communities are.
        Modularity ranges from -0.5 to 1.0.
        Higher = better separated communities.
        Typical good values: 0.3 to 0.7
        """
        try:
            undirected = G.to_undirected()
            if LOUVAIN_AVAILABLE:
                return round(
                    community_louvain.modularity(
                        partition, undirected
                    ), 4
                )
            return 0.0
        except Exception:
            return 0.0

    def _compute_cohesion(
        self,
        G:           "nx.DiGraph",
        member_nodes: List[str],
    ) -> float:
        """
        Measures how tightly connected community members are
        to each other vs. to outsiders.

        cohesion = internal_edges / (internal_edges + external_edges)
        Range: 0.0 (no cohesion) to 1.0 (fully isolated)

        Example:
          A community where all members talk only to each other
          → cohesion ≈ 1.0 (echo chamber!)

          A community where half of interactions are with outsiders
          → cohesion ≈ 0.5
        """
        if not member_nodes or len(member_nodes) < 2:
            return 0.0

        try:
            member_set     = set(member_nodes)
            internal_edges = 0
            external_edges = 0

            for node in member_nodes:
                if not G.has_node(node):
                    continue
                for neighbor in G.neighbors(node):
                    if neighbor in member_set:
                        internal_edges += 1
                    else:
                        external_edges += 1

            total = internal_edges + external_edges
            if total == 0:
                return 0.0

            return round(internal_edges / total, 4)

        except Exception as e:
            logger.debug(f"_compute_cohesion failed: {e}")
            return 0.0

    def _get_top_keywords_for_community(
        self,
        G:            "nx.DiGraph",
        member_nodes: List[str],
    ) -> List[str]:
        """
        Gets the most common hashtags/topics for a community.
        Uses the 'topic_tags' node attribute if available.
        Falls back to empty list if no keywords found.
        """
        # We'll use a simplified approach:
        # return top nodes by in-degree as proxy for keywords
        # In a real system, you'd join with post hashtags

        if not member_nodes:
            return []

        try:
            # Find the most connected nodes (they define the topic)
            valid_members = [n for n in member_nodes if G.has_node(n)]
            if not valid_members:
                return []

            top_nodes = sorted(
                valid_members,
                key=lambda n: G.in_degree(n),
                reverse=True,
            )[:5]

            # Return shortened node IDs as "keywords"
            return [f"user_{str(n)[:8]}" for n in top_nodes]

        except Exception:
            return []

    def _find_top_influencer(
        self,
        G:            "nx.DiGraph",
        member_nodes: List[str],
        centrality_scores: Optional[Dict] = None,
    ) -> Optional[str]:
        """
        Finds the most influential member of a community.
        Uses composite centrality score if available,
        otherwise uses in-degree as proxy.
        """
        if not member_nodes:
            return None

        try:
            valid_members = [n for n in member_nodes if G.has_node(n)]
            if not valid_members:
                return str(member_nodes[0])

            if centrality_scores:
                # Find member with highest composite score
                best = max(
                    valid_members,
                    key=lambda n: centrality_scores.get(
                        n, {}
                    ).get("composite_score", 0),
                )
            else:
                # Use in-degree as proxy
                best = max(
                    valid_members,
                    key=lambda n: G.in_degree(n),
                )
            return str(best)

        except Exception:
            return None

    def detect(
        self,
        G:                  "nx.DiGraph",
        centrality_scores:  Optional[Dict] = None,
        min_community_size: int = 2,
    ) -> List[CommunityResult]:
        """
        Main function — detects all communities in the graph.

        Args:
            G:                  NetworkX DiGraph to analyze
            centrality_scores:  Optional output from CentralityAnalyzer
                               (used to find top influencer per community)
            min_community_size: Skip communities smaller than this

        Returns:
            List of CommunityResult objects sorted by size (largest first)

        Example:
            communities = detector.detect(graph, centrality_scores)
            for comm in communities:
                print(f"Community {comm.community_id}: "
                      f"{comm.size} members, "
                      f"cohesion={comm.cohesion_score:.2f}")
        """
        if G.number_of_nodes() == 0:
            logger.warning("Empty graph — no communities to detect")
            return []

        logger.info(
            f"Detecting communities in graph with "
            f"{G.number_of_nodes()} nodes..."
        )

        # ── Step 1: Get partition (node → community_id) ───────
        partition: Dict[str, int] = {}
        if LOUVAIN_AVAILABLE:
            partition = self._detect_louvain(G)
        
        # If Louvain failed or was unavailable, use fallback
        if not partition:
            partition = self._detect_fallback(G)

        if not partition:
            logger.warning("Community detection returned empty partition")
            return []

        # ── Step 2: Compute overall modularity ────────────────
        overall_modularity = self._compute_modularity(G, partition)
        logger.info(f"Overall modularity: {overall_modularity:.4f}")

        # ── Step 3: Group nodes by community ──────────────────
        community_groups: Dict[int, List[str]] = {}
        for node, comm_id in partition.items():
            if comm_id not in community_groups:
                community_groups[comm_id] = []
            community_groups[comm_id].append(str(node))

        # ── Step 4: Build CommunityResult for each group ──────
        results: List[CommunityResult] = []

        for comm_id, members in community_groups.items():
            # Skip tiny communities
            if len(members) < min_community_size:
                continue

            # Compute cohesion for this community
            cohesion = self._compute_cohesion(G, members)

            # Get top keywords
            top_keywords = self._get_top_keywords_for_community(
                G, members
            )

            # Find top influencer in this community
            top_influencer = self._find_top_influencer(
                G, members, centrality_scores
            )

            results.append(CommunityResult(
                community_id      = str(comm_id),
                size              = len(members),
                member_nodes      = members,
                modularity_score  = overall_modularity,
                top_keywords      = top_keywords,
                dominant_sentiment= None,  # Set after sentiment analysis
                cohesion_score    = cohesion,
                top_influencer    = top_influencer,
            ))

        # Sort by size (largest community first)
        results.sort(key=lambda x: x.size, reverse=True)

        logger.success(
            f"✅ Detected {len(results)} communities "
            f"(modularity={overall_modularity:.4f})"
        )

        return results

    def assign_community_ids_to_nodes(
        self,
        G:           "nx.DiGraph",
        communities: List[CommunityResult],
    ) -> "nx.DiGraph":
        """
        Updates each node in the graph with its community_id.
        Useful for coloring nodes in visualization.

        Args:
            G:           Graph to update
            communities: List of detected communities

        Returns:
            Updated graph with community_id node attribute
        """
        # Build node → community_id mapping
        node_to_community = {}
        for comm in communities:
            for node in comm.member_nodes:
                node_to_community[node] = comm.community_id

        # Update graph nodes
        nx.set_node_attributes(
            G,
            node_to_community,
            name="community_id",
        )

        return G

    def to_dict_list(
        self,
        communities: List[CommunityResult],
    ) -> List[dict]:
        """
        Converts CommunityResult list to JSON-serializable dicts.
        Used by the API router.
        """
        return [
            {
                "community_id":      c.community_id,
                "size":              c.size,
                "member_nodes":      c.member_nodes[:20],  # Limit for API
                "modularity_score":  c.modularity_score,
                "top_keywords":      c.top_keywords,
                "dominant_sentiment":c.dominant_sentiment,
                "cohesion_score":    c.cohesion_score,
                "top_influencer":    c.top_influencer,
            }
            for c in communities
        ]


# Singleton instance
community_detector = CommunityDetector()
