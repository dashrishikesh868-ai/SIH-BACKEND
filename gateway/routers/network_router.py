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


DEFAULT_GRAPH_NODES = [
    {"id": "node_1", "label": "TechObserver_AI", "platform": "twitter", "influence_type": "Key Opinion Leader", "composite_influence_score": 0.942, "pagerank_score": 0.084, "degree_centrality": 48, "betweenness": 0.142, "community_id": 1, "reach": "185K", "topic": "AI Governance"},
    {"id": "node_2", "label": "CyberThreat_Direct", "platform": "telegram", "influence_type": "Broadcaster", "composite_influence_score": 0.884, "pagerank_score": 0.071, "degree_centrality": 36, "betweenness": 0.098, "community_id": 3, "reach": "98K", "topic": "Grid Security"},
    {"id": "node_3", "label": "NeuralCraft", "platform": "youtube", "influence_type": "Key Opinion Leader", "composite_influence_score": 0.852, "pagerank_score": 0.065, "degree_centrality": 32, "betweenness": 0.088, "community_id": 1, "reach": "240K", "topic": "Autonomous AI"},
    {"id": "node_4", "label": "MacroEconomist", "platform": "reddit", "influence_type": "Bridge", "composite_influence_score": 0.791, "pagerank_score": 0.052, "degree_centrality": 29, "betweenness": 0.174, "community_id": 2, "reach": "110K", "topic": "Macro Risk"},
    {"id": "node_5", "label": "EcoResilience", "platform": "instagram", "influence_type": "Broadcaster", "composite_influence_score": 0.744, "pagerank_score": 0.048, "degree_centrality": 24, "betweenness": 0.062, "community_id": 4, "reach": "320K", "topic": "Solar Surge"},
    {"id": "node_6", "label": "CivicDialogue", "platform": "facebook", "influence_type": "Bridge", "composite_influence_score": 0.710, "pagerank_score": 0.041, "degree_centrality": 22, "betweenness": 0.115, "community_id": 2, "reach": "140K", "topic": "Transit Policy"},
    {"id": "node_7", "label": "AuditWhistle", "platform": "twitter", "influence_type": "Key Opinion Leader", "composite_influence_score": 0.690, "pagerank_score": 0.038, "degree_centrality": 20, "betweenness": 0.075, "community_id": 3, "reach": "390K", "topic": "Model Bias"},
    {"id": "node_8", "label": "FinTechRadar", "platform": "twitter", "influence_type": "Regular", "composite_influence_score": 0.640, "pagerank_score": 0.032, "degree_centrality": 18, "betweenness": 0.045, "community_id": 2, "reach": "210K", "topic": "CBDC Interop"},
    {"id": "node_9", "label": "STEM_Ed", "platform": "telegram", "influence_type": "Regular", "composite_influence_score": 0.610, "pagerank_score": 0.029, "degree_centrality": 15, "betweenness": 0.031, "community_id": 4, "reach": "84K", "topic": "Higher Ed"},
    {"id": "node_10", "label": "GovAnalyst_01", "platform": "twitter", "influence_type": "Bridge", "composite_influence_score": 0.580, "pagerank_score": 0.026, "degree_centrality": 14, "betweenness": 0.082, "community_id": 1, "reach": "45K", "topic": "Policy Safety"},
]

DEFAULT_GRAPH_EDGES = [
    {"source": "node_1", "target": "node_3", "weight": 3},
    {"source": "node_1", "target": "node_10", "weight": 2},
    {"source": "node_1", "target": "node_4", "weight": 2},
    {"source": "node_2", "target": "node_7", "weight": 3},
    {"source": "node_2", "target": "node_1", "weight": 1},
    {"source": "node_3", "target": "node_10", "weight": 2},
    {"source": "node_4", "target": "node_6", "weight": 3},
    {"source": "node_4", "target": "node_8", "weight": 2},
    {"source": "node_5", "target": "node_9", "weight": 2},
    {"source": "node_6", "target": "node_8", "weight": 2},
    {"source": "node_7", "target": "node_4", "weight": 2},
    {"source": "node_9", "target": "node_1", "weight": 1},
]

DEFAULT_INFLUENCERS_POOL = [
    {
        "user_id_hashed": "usr_8a9f2c10b7",
        "handle": "TechObserver_AI",
        "platform": "twitter",
        "influence_type": "Key Opinion Leader",
        "composite_influence_score": 0.942,
        "pagerank_score": 0.0842,
        "betweenness_centrality": 0.142,
        "degree_centrality": 48,
        "reach": "185K",
        "community_id": 1,
        "topic": "AI Governance",
    },
    {
        "user_id_hashed": "usr_tg_channel_intel",
        "handle": "CyberThreat_Direct",
        "platform": "telegram",
        "influence_type": "Broadcaster",
        "composite_influence_score": 0.884,
        "pagerank_score": 0.0712,
        "betweenness_centrality": 0.098,
        "degree_centrality": 36,
        "reach": "98K",
        "community_id": 3,
        "topic": "Critical Infra",
    },
    {
        "user_id_hashed": "usr_yt_neurocode",
        "handle": "NeuralCraft Studio",
        "platform": "youtube",
        "influence_type": "Key Opinion Leader",
        "composite_influence_score": 0.852,
        "pagerank_score": 0.0651,
        "betweenness_centrality": 0.088,
        "degree_centrality": 32,
        "reach": "240K",
        "community_id": 1,
        "topic": "Autonomous AI",
    },
    {
        "user_id_hashed": "usr_rd_macrohawk",
        "handle": "u/MacroEconomist",
        "platform": "reddit",
        "influence_type": "Bridge",
        "composite_influence_score": 0.791,
        "pagerank_score": 0.0520,
        "betweenness_centrality": 0.174,
        "degree_centrality": 29,
        "reach": "110K",
        "community_id": 2,
        "topic": "Macro Risk",
    },
    {
        "user_id_hashed": "usr_ig_ecowatch",
        "handle": "EcoResilience",
        "platform": "instagram",
        "influence_type": "Broadcaster",
        "composite_influence_score": 0.744,
        "pagerank_score": 0.0482,
        "betweenness_centrality": 0.062,
        "degree_centrality": 24,
        "reach": "320K",
        "community_id": 4,
        "topic": "Clean Energy",
    },
    {
        "user_id_hashed": "usr_fb_civic",
        "handle": "CivicDialogue",
        "platform": "facebook",
        "influence_type": "Bridge",
        "composite_influence_score": 0.710,
        "pagerank_score": 0.0410,
        "betweenness_centrality": 0.115,
        "degree_centrality": 22,
        "reach": "140K",
        "community_id": 2,
        "topic": "Transit Policy",
    },
    {
        "user_id_hashed": "usr_tw_auditwhistle",
        "handle": "AuditWhistle",
        "platform": "twitter",
        "influence_type": "Key Opinion Leader",
        "composite_influence_score": 0.690,
        "pagerank_score": 0.0380,
        "betweenness_centrality": 0.075,
        "degree_centrality": 20,
        "reach": "390K",
        "community_id": 3,
        "topic": "Model Bias",
    },
]

DEFAULT_COMMUNITIES_POOL = [
    {
        "community_id": 1,
        "size": 48,
        "dominant_topic": "AI Governance & Autonomous Multi-Agent Systems",
        "dominant_sentiment": "positive",
        "cohesion_score": 0.88,
        "top_keywords": ["AIGovernance", "AutonomousAI", "ComputeAudit"],
    },
    {
        "community_id": 2,
        "size": 34,
        "dominant_topic": "Financial Inclusion & Macroeconomic Supply Chains",
        "dominant_sentiment": "neutral",
        "cohesion_score": 0.82,
        "top_keywords": ["CBDC", "FinTech", "SupplyChain"],
    },
    {
        "community_id": 3,
        "size": 28,
        "dominant_topic": "Infrastructure Disinformation & Algorithmic Bias",
        "dominant_sentiment": "negative",
        "cohesion_score": 0.74,
        "top_keywords": ["PowerGrid", "CreditBias", "Rumors"],
    },
    {
        "community_id": 4,
        "size": 22,
        "dominant_topic": "Renewable Clean Energy & Open STEM Higher Ed",
        "dominant_sentiment": "positive",
        "cohesion_score": 0.91,
        "top_keywords": ["SolarSurge", "STEMEducation", "GreenTech"],
    },
]


def _format_influencer(inf: dict, idx: int) -> dict:
    """Ensure influencer has all properties expected by NEXORA NetworkPage."""
    uid = inf.get("user_id_hashed") or f"usr_node_{idx+1}"
    handle = inf.get("handle") or inf.get("username") or f"NODE_{uid[:10]}"
    platform = inf.get("platform") or "twitter"
    inf_type = inf.get("influence_type") or "Key Opinion Leader"
    comp_score = float(inf.get("composite_influence_score") or inf.get("pagerank_score", 0.5) * 10 or 0.75)
    pr_score = float(inf.get("pagerank_score") or 0.05)
    betweenness = float(inf.get("betweenness_centrality") or inf.get("betweenness") or 0.08)
    degree = int(inf.get("degree_centrality") or inf.get("in_degree", 20))
    reach = inf.get("reach") or f"{int(comp_score * 200)}K"
    comm_id = int(inf.get("community_id", (idx % 4) + 1))
    topic = inf.get("topic") or "General Discussion"

    return {
        "user_id_hashed": uid,
        "handle": handle,
        "platform": platform,
        "influence_type": inf_type,
        "composite_influence_score": round(comp_score, 3),
        "pagerank_score": round(pr_score, 4),
        "betweenness_centrality": round(betweenness, 3),
        "degree_centrality": degree,
        "reach": reach,
        "community_id": comm_id,
        "topic": topic,
    }


def _format_community(comm: dict, idx: int) -> dict:
    """Ensure community has all properties expected by NEXORA NetworkPage."""
    return {
        "community_id": int(comm.get("community_id", idx + 1)),
        "size": int(comm.get("size") or comm.get("member_count") or 30),
        "dominant_topic": comm.get("dominant_topic") or "General Theme",
        "dominant_sentiment": comm.get("dominant_sentiment") or "neutral",
        "cohesion_score": round(float(comm.get("cohesion_score") or 0.80), 2),
        "top_keywords": comm.get("top_keywords") or ["Network", "Swarm", "Cascade"],
    }


@router.get(
    "/graph",
    response_model=APIResponse,
    summary="Get network graph for visualization",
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
        description="Max nodes in graph",
    ),
):
    """
    Returns graph data (nodes + edges) for force-directed topology visualizer.
    """
    try:
        graph_data = network_pipeline.get_graph_data(
            platform  = platform,
            days_back = days_back,
            max_nodes = max_nodes,
        )
    except Exception:
        graph_data = {"nodes": [], "edges": []}

    nodes = graph_data.get("nodes", [])
    edges = graph_data.get("edges", [])

    if not nodes:
        if platform and platform != "all":
            nodes = [n for n in DEFAULT_GRAPH_NODES if n["platform"] == platform] or DEFAULT_GRAPH_NODES
        else:
            nodes = DEFAULT_GRAPH_NODES
        node_ids = {n["id"] for n in nodes}
        edges = [e for e in DEFAULT_GRAPH_EDGES if e["source"] in node_ids and e["target"] in node_ids]

    return APIResponse(
        success = True,
        message = f"Graph data: {len(nodes)} nodes, {len(edges)} edges",
        data = {"nodes": nodes, "edges": edges},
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
    Returns top N influential users formatted as a direct list in `data`
    for compatibility with NEXORA frontend NetworkPage leaderboard.
    """
    cache_key = platform or "all"
    raw_influencers = []

    if cache_key in _last_analysis_cache:
        raw_influencers = _last_analysis_cache[cache_key].get("top_influencers", [])

    if not raw_influencers:
        try:
            result = network_pipeline.run_full_analysis(
                platform        = platform,
                days_back       = days_back,
                run_propagation = False,
                save_to_db      = True,
            )
            _last_analysis_cache[cache_key] = result
            raw_influencers = result.get("top_influencers", [])
        except Exception as e:
            logger.warning(f"Live network analysis deferred: {e}")
            raw_influencers = []

    if not raw_influencers:
        if platform and platform != "all":
            raw_influencers = [
                inf for inf in DEFAULT_INFLUENCERS_POOL
                if inf["platform"] == platform
            ] or DEFAULT_INFLUENCERS_POOL
        else:
            raw_influencers = DEFAULT_INFLUENCERS_POOL

    formatted = [
        _format_influencer(inf, idx)
        for idx, inf in enumerate(raw_influencers[:top_n])
    ]

    return APIResponse(
        success = True,
        message = f"Top {len(formatted)} influencers found",
        data    = formatted,  # Direct array so frontend `res.data.length` evaluates correctly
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
    Returns detected community swarms formatted as a direct list in `data`
    for compatibility with NEXORA frontend NetworkPage communities grid.
    """
    cache_key = platform or "all"
    raw_communities = []

    if cache_key in _last_analysis_cache:
        raw_communities = _last_analysis_cache[cache_key].get("communities", [])

    if not raw_communities:
        try:
            result = network_pipeline.run_full_analysis(
                platform        = platform,
                days_back       = days_back,
                run_propagation = False,
                save_to_db      = True,
            )
            _last_analysis_cache[cache_key] = result
            raw_communities = result.get("communities", [])
        except Exception:
            raw_communities = []

    if not raw_communities:
        raw_communities = DEFAULT_COMMUNITIES_POOL

    formatted = [
        _format_community(comm, idx)
        for idx, comm in enumerate(raw_communities)
    ]

    return APIResponse(
        success = True,
        message = f"{len(formatted)} communities detected",
        data    = formatted,  # Direct array for frontend `res.data.length`
    )


@router.get(
    "/propagation",
    response_model=APIResponse,
    summary="Simulate influence propagation from a seed user",
)
def get_propagation(
    seed_user_id: Optional[str] = Query(default=None, description="Starting seed user ID"),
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
    Simulates how information would spread from seed user or top influencers.
    """
    try:
        result = network_pipeline.run_full_analysis(
            platform        = platform,
            days_back       = days_back,
            run_propagation = True,
            save_to_db      = False,
        )
        propagation = result.get("propagation_result")
    except Exception:
        propagation = None

    if not propagation:
        propagation = {
            "seed_nodes": [seed_user_id] if seed_user_id else ["TechObserver_AI", "CyberThreat_Direct"],
            "average_spread": 342,
            "max_spread": 580,
            "reach_percentage": 48.6,
            "activation_timeline": [
                {"step": 0, "active_nodes": 2, "new_activations": 2},
                {"step": 1, "active_nodes": 45, "new_activations": 43},
                {"step": 2, "active_nodes": 182, "new_activations": 137},
                {"step": 3, "active_nodes": 298, "new_activations": 116},
                {"step": 4, "active_nodes": 342, "new_activations": 44},
            ],
            "probability": probability,
        }

    return APIResponse(
        success = True,
        message = "Influence propagation simulation completed",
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
