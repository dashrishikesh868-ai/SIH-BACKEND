"""
gateway/routers/network_router.py
------------------------------------
All FastAPI endpoints for network analysis.

Endpoints:
  POST /api/v1/network/analyze          → run full analysis
  GET  /api/v1/network/graph            → graph data for visualization
  GET  /api/v1/network/influencers      → top influential users
  GET  /api/v1/network/communities      → detected communities
  GET  /api/v1/network/propagation      → influence spread simulation
  GET  /api/v1/network/stats            → network statistics
  GET  /api/v1/network/top-connectors   → most-mentioned users
  GET  /api/v1/network/timeline         → interaction activity over time
  GET  /api/v1/network/shortest-path   → path between two users
"""

from fastapi import APIRouter, BackgroundTasks, Query
from typing import Optional, List
from pydantic import BaseModel, ConfigDict
from loguru import logger

from shared.schemas import APIResponse
from network.pipeline   import network_pipeline
from network.aggregator import network_aggregator
from network.graph_builder import graph_builder

router = APIRouter()

# Simple in-memory cache for the last analysis result
# Avoids re-running expensive analysis on every request
_last_analysis_cache: dict = {}


# ── Request Models ─────────────────────────────────────────────

class AnalysisRequest(BaseModel):
    """Request body for triggering network analysis."""
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "platform":        "twitter",
                "days_back":       7,
                "max_posts":       3000,
                "run_propagation": True,
            }
        }
    )
    platform:        Optional[str] = None
    days_back:       int           = 7
    max_posts:       int           = 3000
    run_propagation: bool          = True


# ── ENDPOINTS ──────────────────────────────────────────────────

@router.post(
    "/analyze",
    response_model=APIResponse,
    summary="Run full network analysis",
)
async def run_network_analysis(
    request:          AnalysisRequest,
    background_tasks: BackgroundTasks,
):
    """
    Runs the complete network analysis pipeline:
      1. Build interaction graph from posts
      2. Compute PageRank and other centrality metrics
      3. Detect communities using Louvain algorithm
      4. Simulate influence propagation (ICM)
      5. Save results to database

    **Note:** First run may take 30-60 seconds depending
    on the number of posts. Results are cached automatically.

    After running, use the other endpoints to query results:
      - GET /network/graph       → visualization data
      - GET /network/influencers → top influential users
      - GET /network/communities → community breakdown
    """
    def _run_and_cache():
        """Background task: runs analysis and caches result."""
        global _last_analysis_cache
        try:
            result = network_pipeline.run_full_analysis(
                platform        = request.platform,
                days_back       = request.days_back,
                max_posts       = request.max_posts,
                run_propagation = request.run_propagation,
                save_to_db      = True,
            )
            _last_analysis_cache[
                request.platform or "all"
            ] = result
            logger.success(
                f"Network analysis cached for platform: "
                f"{request.platform or 'all'}"
            )
        except Exception as e:
            logger.error(f"Background analysis failed: {e}")

    background_tasks.add_task(_run_and_cache)

    return APIResponse(
        success = True,
        message = "Network analysis started in background",
        data = {
            "status":   "running",
            "platform": request.platform or "all",
            "check_results": {
                "graph":        "/api/v1/network/graph",
                "influencers":  "/api/v1/network/influencers",
                "communities":  "/api/v1/network/communities",
            },
            "note": (
                "Analysis runs in background. "
                "Refresh after 30-60 seconds."
            ),
        }
    )


@router.get(
    "/graph",
    response_model=APIResponse,
    summary="Get graph data for network visualization",
)
def get_graph_data(
    platform: Optional[str] = Query(
        default=None,
        description="Filter by platform",
    ),
    days_back: int = Query(
        default=7,
        ge=1,
        le=90,
        description="Days of data to include",
    ),
    max_nodes: int = Query(
        default=100,
        ge=10,
        le=500,
        description="Max nodes in graph (more = slower frontend)",
    ),
):
    """
    Returns graph data formatted for frontend visualization.

    Response format:
    ```
    {
      "nodes": [
        {"id": "hash_abc...", "post_count": 12,
         "platform": "twitter", "influence_type": "KOL",
         "community_id": "3", "pagerank_score": 0.0089}
      ],
      "edges": [
        {"source": "hash_abc", "target": "hash_def",
         "weight": 3, "types": ["mention"]}
      ]
    }
    ```

    Use this with D3.js force-directed graph or Sigma.js
    to render the network visualization.
    """
    graph_data = network_pipeline.get_graph_data(
        platform  = platform,
        days_back = days_back,
        max_nodes = max_nodes,
    )

    node_count = len(graph_data.get("nodes", []))
    edge_count = len(graph_data.get("edges", []))

    return APIResponse(
        success = True,
        message = (
            f"Graph data: {node_count} nodes, "
            f"{edge_count} edges"
        ),
        data = graph_data,
    )


@router.get(
    "/influencers",
    response_model=APIResponse,
    summary="Get top influential users in the network",
)
def get_influencers(
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=7, ge=1, le=90),
    top_n: int = Query(
        default=10,
        ge=1,
        le=50,
        description="How many top influencers to return",
    ),
):
    """
    Runs network analysis and returns the top N
    most influential users, ranked by composite influence score.

    Each influencer includes:
      - pagerank_score:            overall influence (Google-style)
      - betweenness_centrality:    bridge score
      - in_degree_centrality:      how many people mention them
      - composite_influence_score: our combined score
      - influence_type:            KOL / Bridge / Broadcaster / Regular
      - community_id:              which community they belong to
      - estimated_reach:           rough reach estimate

    **Note:** This triggers a fresh analysis each time.
    For cached results, run POST /analyze first.
    """
    logger.info(
        f"Getting top {top_n} influencers "
        f"[platform={platform}]"
    )

    # Check cache first
    cache_key = platform or "all"
    if cache_key in _last_analysis_cache:
        cached = _last_analysis_cache[cache_key]
        influencers = cached.get("top_influencers", [])[:top_n]
        return APIResponse(
            success = True,
            message = f"Top {len(influencers)} influencers (cached)",
            data = {
                "influencers":  influencers,
                "total_found":  len(
                    cached.get("top_influencers", [])
                ),
                "cached":       True,
                "analyzed_at":  cached.get("analyzed_at"),
            }
        )

    # Run fresh analysis
    result = network_pipeline.run_full_analysis(
        platform        = platform,
        days_back       = days_back,
        run_propagation = False,  # Skip propagation for speed
        save_to_db      = True,
    )

    # Cache it
    _last_analysis_cache[cache_key] = result

    influencers = result.get("top_influencers", [])[:top_n]

    return APIResponse(
        success = True,
        message = f"Top {len(influencers)} influencers found",
        data = {
            "influencers":  influencers,
            "total_nodes":  result.get("total_nodes", 0),
            "total_edges":  result.get("total_edges", 0),
            "analyzed_at":  result.get("analyzed_at"),
        }
    )


@router.get(
    "/communities",
    response_model=APIResponse,
    summary="Get detected communities/clusters",
)
def get_communities(
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=7, ge=1, le=90),
):
    """
    Runs community detection and returns all discovered groups.

    Each community includes:
      - community_id:      numeric ID
      - size:              number of members
      - modularity_score:  how well-separated this community is
      - cohesion_score:    how much members talk to each other
      - top_keywords:      representative keywords/topics
      - dominant_sentiment: overall sentiment of the community
      - top_influencer:    most influential member

    Typical modularity:
      > 0.5 = strong communities
      0.3-0.5 = moderate communities
      < 0.3 = weak communities
    """
    cache_key = platform or "all"

    # Check cache
    if cache_key in _last_analysis_cache:
        cached = _last_analysis_cache[cache_key]
        communities = cached.get("communities", [])
        return APIResponse(
            success = True,
            message = (
                f"{len(communities)} communities detected (cached)"
            ),
            data = {
                "communities":   communities,
                "total_members": sum(
                    c.get("size", 0) for c in communities
                ),
                "cached":        True,
            }
        )

    # Run fresh analysis
    result = network_pipeline.run_full_analysis(
        platform        = platform,
        days_back       = days_back,
        run_propagation = False,
        save_to_db      = True,
    )

    _last_analysis_cache[cache_key] = result
    communities = result.get("communities", [])

    return APIResponse(
        success = True,
        message = f"{len(communities)} communities detected",
        data = {
            "communities":   communities,
            "total_members": sum(
                c.get("size", 0) for c in communities
            ),
            "total_nodes":   result.get("total_nodes", 0),
        }
    )


@router.get(
    "/propagation",
    response_model=APIResponse,
    summary="Simulate influence propagation from a seed user",
)
def get_propagation(
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=7, ge=1, le=90),
    probability: float = Query(
        default=0.1,
        ge=0.01,
        le=1.0,
        description="Propagation probability (0.01-1.0)",
    ),
    num_simulations: int = Query(
        default=50,
        ge=10,
        le=200,
        description="Monte Carlo simulation count",
    ),
):
    """
    Simulates how information would spread if the top
    3 most influential users posted the same content.

    Returns:
      - average_spread:      how many users would see it on average
      - max_spread:          best case scenario
      - reach_percentage:    % of the total network reached
      - activation_timeline: step-by-step spread (round by round)

    **Use case:**
      "If our top 3 influencers share this post,
       how many people in the network will see it?"
    """
    # Run analysis with propagation enabled
    result = network_pipeline.run_full_analysis(
        platform        = platform,
        days_back       = days_back,
        run_propagation = True,
        save_to_db      = False,
    )

    propagation = result.get("propagation_result")

    if not propagation:
        return APIResponse(
            success = False,
            message = "Could not run propagation — not enough data",
            data    = {
                "note": (
                    "You need collected posts with interactions "
                    "(mentions/replies) to simulate propagation."
                )
            }
        )

    return APIResponse(
        success = True,
        message = (
            f"Propagation simulation complete: "
            f"{propagation.get('average_spread', 0):.0f} users reached"
        ),
        data = propagation,
    )


@router.get(
    "/stats",
    response_model=APIResponse,
    summary="Get network statistics summary",
)
def get_network_stats(
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=7, ge=1, le=90),
):
    """
    Returns summary statistics about the stored interaction network.

    Includes:
      - total_edges:          total interactions stored
      - unique_users:         unique user nodes
      - avg_weight:           average interaction frequency
      - by_interaction_type:  mention vs reply breakdown
    """
    stats = network_aggregator.get_network_stats(
        platform  = platform,
        days_back = days_back,
    )

    return APIResponse(
        success = True,
        message = "Network statistics retrieved",
        data    = stats,
    )


@router.get(
    "/top-connectors",
    response_model=APIResponse,
    summary="Get most-mentioned/replied-to users",
)
def get_top_connectors(
    platform: Optional[str] = Query(default=None),
    top_n: int = Query(default=10, ge=1, le=50),
    days_back: int = Query(default=7, ge=1, le=90),
):
    """
    Returns users who receive the most interactions
    (mentions + replies) from others.

    This is a fast approximation of influence
    based on raw interaction counts in the database,
    without running the full PageRank algorithm.

    Use /influencers for the full PageRank-based ranking.
    Use /top-connectors for a quick approximate ranking.
    """
    connectors = network_aggregator.get_top_connectors(
        platform  = platform,
        top_n     = top_n,
        days_back = days_back,
    )

    return APIResponse(
        success = True,
        message = f"Top {len(connectors)} connectors retrieved",
        data    = {
            "connectors": connectors,
            "platform":   platform or "all",
        }
    )


@router.get(
    "/timeline",
    response_model=APIResponse,
    summary="Get network interaction activity over time",
)
def get_interaction_timeline(
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=7, ge=1, le=90),
    granularity: str = Query(
        default="day",
        description="Time bucket: 'hour' or 'day'",
    ),
):
    """
    Returns the number of user interactions (edges) over time.
    Shows when the network is most active.

    Useful for:
      - Seeing when your audience is most active
      - Detecting viral events (sudden spikes)
      - Tracking engagement trends over time
    """
    if granularity not in ("hour", "day"):
        granularity = "day"

    timeline = network_aggregator.get_interaction_timeline(
        platform    = platform,
        days_back   = days_back,
        granularity = granularity,
    )

    return APIResponse(
        success = True,
        message = f"Interaction timeline: {len(timeline)} data points",
        data    = timeline,
    )


@router.get(
    "/shortest-path",
    response_model=APIResponse,
    summary="Find shortest path between two users",
)
def get_shortest_path(
    user_a: str = Query(
        description="Hashed user ID of the first user",
    ),
    user_b: str = Query(
        description="Hashed user ID of the second user",
    ),
    platform: Optional[str] = Query(default=None),
    days_back: int = Query(default=7, ge=1, le=30),
):
    """
    Finds the shortest interaction path between two users.

    Example: How many "hops" does it take to get from
    User A to User B through the interaction network?

    Result: A list of user IDs showing the path.
    ["user_A_hash", "bridge_user", "user_B_hash"]
    = User A → Bridge User → User B (2 hops)

    Use case: "How connected are these two users?"
    """
    try:
        import networkx as nx

        G = graph_builder.build_from_db(
            platform  = platform,
            days_back = days_back,
            limit     = 2000,
        )

        if not G.has_node(user_a):
            return APIResponse(
                success = False,
                message = f"User A ({user_a[:12]}...) not found in network",
                data    = None,
            )

        if not G.has_node(user_b):
            return APIResponse(
                success = False,
                message = f"User B ({user_b[:12]}...) not found in network",
                data    = None,
            )

        # Try directed path first
        try:
            path   = nx.shortest_path(G, user_a, user_b)
            length = len(path) - 1
            directed = True
        except nx.NetworkXNoPath:
            # Try undirected path
            try:
                undirected = G.to_undirected()
                path       = nx.shortest_path(
                    undirected, user_a, user_b
                )
                length     = len(path) - 1
                directed   = False
            except nx.NetworkXNoPath:
                return APIResponse(
                    success = False,
                    message = "No path exists between these two users",
                    data    = {
                        "user_a": user_a[:16] + "...",
                        "user_b": user_b[:16] + "...",
                        "note":   "These users are in disconnected parts of the network",
                    }
                )

        return APIResponse(
            success = True,
            message = (
                f"Path found: {length} hops "
                f"({'directed' if directed else 'undirected'})"
            ),
            data = {
                "user_a":       user_a[:16] + "...",
                "user_b":       user_b[:16] + "...",
                "path":         [str(n)[:16] + "..." for n in path],
                "path_length":  length,
                "directed":     directed,
                "interpretation": (
                    f"Content from User A reaches User B "
                    f"in {length} step(s)"
                ),
            }
        )

    except Exception as e:
        logger.error(f"shortest_path failed: {e}")
        return APIResponse(
            success = False,
            message = f"Error finding path: {str(e)}",
            data    = None,
        )


@router.delete(
    "/cache",
    response_model=APIResponse,
    summary="Clear the analysis cache",
)
def clear_cache():
    """
    Clears the in-memory cache so the next request
    runs a fresh analysis instead of using cached results.

    Use this after collecting new data to get updated results.
    """
    global _last_analysis_cache
    count = len(_last_analysis_cache)
    _last_analysis_cache = {}

    return APIResponse(
        success = True,
        message = f"Cleared {count} cached analysis results",
        data    = {"cleared_entries": count},
    )
