"""
network/influence_propagation.py
----------------------------------
Simulates how information/influence spreads through the network.

WHAT IS THE INDEPENDENT CASCADE MODEL (ICM)?
  Imagine you post something on social media.
  Some of your followers share it.
  Some of THEIR followers share it too.
  This chain reaction = influence propagation.

  ICM simulates this mathematically:

  1. Start with "seed" nodes (initial posters)
  2. Each seed tries to "activate" each neighbor
     with probability p (e.g., 0.1 = 10% chance)
  3. Each newly activated node tries to activate ITS neighbors
  4. Continue until no more activations possible
  5. Count total activated nodes = the "spread"

  We run this simulation MANY TIMES (Monte Carlo)
  and take the AVERAGE spread for stability.

WHY IS THIS USEFUL?
  - "If we start from these 5 users, how many people see it?"
  - "Which user gives maximum reach if they post first?"
  - "How many 'rounds' before content goes viral?"
  - Find the optimal seed set for maximum influence

EXAMPLE:
  Input:  seed=[top_influencer_hash], probability=0.1
  Output: average_spread=1250 users
          reach_percentage=12.5% of network
          activation_timeline={
            round_0: [seed],
            round_1: [10 users],
            round_2: [80 users],
            round_3: [350 users],
          }
"""

import random
from typing import List, Dict, Optional, Set, Tuple
from loguru import logger
from shared.constants import ICM_DEFAULT_PROB, ICM_NUM_SIMULATIONS

try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
except ImportError:
    NETWORKX_AVAILABLE = False


class InfluencePropagation:
    """
    Simulates information spreading through a social network.

    Uses the Independent Cascade Model (ICM) algorithm.

    Usage:
        propagation = InfluencePropagation()

        # Simulate from one seed node
        result = propagation.simulate_icm(
            graph,
            seed_nodes=["top_user_hash_abc"],
            probability=0.1,
        )
        print(f"Average reach: {result['average_spread']} users")
        print(f"As % of network: {result['reach_percentage']}%")
    """

    def __init__(self):
        """No models to load."""
        logger.info("InfluencePropagation initialized (ICM model)")

    def _single_simulation(
        self,
        G:           "nx.DiGraph",
        seed_nodes:  List[str],
        probability: float,
    ) -> Tuple[int, Dict[int, List[str]]]:
        """
        Runs ONE simulation of the ICM algorithm.

        Args:
            G:           The social network graph
            seed_nodes:  Starting nodes (initial "infected" users)
            probability: Chance each neighbor gets activated (0-1)

        Returns:
            Tuple of:
              - int: total nodes activated
              - dict: {round_number: [newly_activated_nodes]}

        Example:
            count, timeline = sim._single_simulation(
                G, ["userA"], 0.1
            )
            # count = 47
            # timeline = {0: ["userA"], 1: ["userB", "userC"], ...}
        """
        # Set of currently active nodes
        active: Set[str] = set(seed_nodes)

        # Nodes that became active THIS round (to try activating)
        newly_active: List[str] = [
            n for n in seed_nodes if G.has_node(n)
        ]

        # Track activation by round for timeline
        timeline: Dict[int, List[str]] = {0: list(newly_active)}

        round_num = 0

        # Continue while there are new activations to spread
        while newly_active:
            round_num   += 1
            next_active: List[str] = []

            for node in newly_active:
                # Try to activate each neighbor
                for neighbor in G.successors(node):
                    if neighbor in active:
                        continue  # Already active

                    # Get edge weight (stronger connection = more influence)
                    edge_data = G.get_edge_data(node, neighbor, {})
                    weight    = edge_data.get("weight", 1)

                    # Probability increases with edge weight
                    # But capped at probability * 3 to stay reasonable
                    effective_prob = min(
                        probability * (1 + weight * 0.1),
                        probability * 3,
                        0.95,  # Never more than 95%
                    )

                    # Random trial: does this neighbor get activated?
                    if random.random() < effective_prob:
                        active.add(neighbor)
                        next_active.append(neighbor)

            if next_active:
                timeline[round_num] = next_active

            newly_active = next_active

            # Safety limit: stop after 20 rounds
            # (prevents infinite loops in unusual graphs)
            if round_num >= 20:
                logger.debug(
                    "ICM: reached max rounds (20), stopping"
                )
                break

        return len(active), timeline

    def simulate_icm(
        self,
        G:               "nx.DiGraph",
        seed_nodes:      List[str],
        probability:     float = ICM_DEFAULT_PROB,
        num_simulations: int   = ICM_NUM_SIMULATIONS,
    ) -> dict:
        """
        Runs Monte Carlo ICM simulation (many simulations,
        then averages the results for reliability).

        Args:
            G:               NetworkX DiGraph
            seed_nodes:      Starting nodes to simulate from
                            (must be node IDs that exist in G)
            probability:     Propagation probability (0.0 to 1.0)
                            0.1 = 10% chance each neighbor activates
            num_simulations: How many Monte Carlo runs to average
                            More = more accurate but slower

        Returns:
            dict with:
              seed_nodes:          List of starting nodes used
              propagation_probability: The p value used
              num_simulations:     How many simulations ran
              average_spread:      Average nodes activated
              max_spread:          Best case spread
              min_spread:          Worst case spread
              reach_percentage:    avg_spread / total_nodes * 100
              activation_timeline: Most typical timeline (step by step)

        Example:
            result = propagation.simulate_icm(
                graph,
                seed_nodes=["top_influencer_hash"],
                probability=0.1,
                num_simulations=50,
            )
            print(f"Expected reach: {result['average_spread']} users")
            print(f"({result['reach_percentage']:.1f}% of network)")
        """
        if not NETWORKX_AVAILABLE:
            return self._empty_result(seed_nodes, probability)

        if G.number_of_nodes() == 0:
            logger.warning("Empty graph — cannot simulate propagation")
            return self._empty_result(seed_nodes, probability)

        # Filter seeds to only include nodes that exist in graph
        valid_seeds = [str(n) for n in seed_nodes if G.has_node(n)]

        if not valid_seeds:
            logger.warning(
                f"None of the seed nodes exist in the graph. "
                f"Provided: {seed_nodes[:3]}"
            )
            # Use top node by degree as fallback seed
            if G.number_of_nodes() > 0:
                fallback = max(
                    G.nodes(),
                    key=lambda n: G.in_degree(n)
                )
                valid_seeds = [str(fallback)]
                logger.info(
                    f"Using fallback seed: {str(fallback)[:16]}..."
                )
            else:
                return self._empty_result(seed_nodes, probability)

        total_nodes   = G.number_of_nodes()
        spread_counts = []
        best_timeline: Dict[int, List[str]] = {}
        best_spread   = 0

        logger.info(
            f"Running ICM simulation: "
            f"{num_simulations} runs, "
            f"p={probability}, "
            f"seeds={len(valid_seeds)}"
        )

        # ── Monte Carlo: run many simulations ─────────────────
        for _ in range(num_simulations):
            count, timeline = self._single_simulation(
                G, valid_seeds, probability
            )
            spread_counts.append(count)

            # Track the best timeline (for reporting)
            if count > best_spread:
                best_spread   = count
                best_timeline = timeline

        # ── Calculate statistics ───────────────────────────────
        avg_spread = sum(spread_counts) / len(spread_counts)
        max_spread = max(spread_counts)
        min_spread = min(spread_counts)
        reach_pct  = round(
            (avg_spread / total_nodes) * 100, 2
        ) if total_nodes > 0 else 0.0

        logger.success(
            f"✅ ICM simulation complete: "
            f"avg_spread={avg_spread:.1f} "
            f"({reach_pct:.1f}% of {total_nodes} nodes)"
        )

        # Limit timeline for API response (show first 5 rounds)
        limited_timeline = {
            str(k): v[:20]  # Max 20 nodes per round shown
            for k, v in best_timeline.items()
            if k <= 5
        }

        return {
            "seed_nodes":              valid_seeds[:5],
            "propagation_probability": probability,
            "num_simulations":         num_simulations,
            "average_spread":          round(avg_spread, 2),
            "max_spread":              max_spread,
            "min_spread":              min_spread,
            "reach_percentage":        reach_pct,
            "total_network_size":      total_nodes,
            "activation_timeline":     limited_timeline,
            "computed_at":             __import__(
                "datetime"
            ).datetime.utcnow().isoformat(),
        }

    def find_optimal_seeds(
        self,
        G:             "nx.DiGraph",
        k:             int   = 5,
        probability:   float = ICM_DEFAULT_PROB,
        n_simulations: int   = 20,  # Fewer sims for speed
    ) -> List[str]:
        """
        Finds the BEST k seed nodes to maximize spread.

        Uses a greedy algorithm:
          1. Find the single node that maximizes spread
          2. Add it to seed set
          3. Find the next node that, when added to seed set,
             maximizes additional spread
          4. Repeat k times

        This is NOT the perfect solution (that would require
        trying all combinations, which is exponential) but
        it gives a good approximation quickly.

        Args:
            G:             The network graph
            k:             How many seed nodes to find
            probability:   ICM propagation probability
            n_simulations: Monte Carlo simulations per candidate

        Returns:
            List of k node IDs (hashed) that maximize reach

        Example:
            best_seeds = propagation.find_optimal_seeds(graph, k=3)
            # Returns 3 user IDs that, if they post together,
            # reach the most people in the network
        """
        if G.number_of_nodes() == 0:
            return []

        # Limit candidates to most connected nodes (faster)
        # No need to try every node — just top by degree
        candidates = sorted(
            G.nodes(),
            key=lambda n: G.in_degree(n) + G.out_degree(n),
            reverse=True,
        )[:min(50, G.number_of_nodes())]

        selected_seeds: List[str] = []
        current_spread = 0.0

        logger.info(
            f"Finding optimal {k} seeds from "
            f"{len(candidates)} candidates..."
        )

        for _ in range(k):
            best_new_seed   = None
            best_new_spread = current_spread

            for candidate in candidates:
                cand_str = str(candidate)
                if cand_str in selected_seeds:
                    continue

                # Test adding this candidate to seed set
                test_seeds = selected_seeds + [cand_str]
                result = self.simulate_icm(
                    G,
                    seed_nodes      = test_seeds,
                    probability     = probability,
                    num_simulations = n_simulations,
                )

                if result["average_spread"] > best_new_spread:
                    best_new_spread = float(result["average_spread"])
                    best_new_seed   = cand_str

            if best_new_seed:
                selected_seeds.append(best_new_seed)
                current_spread = best_new_spread
                logger.debug(
                    f"Added seed {str(best_new_seed)[:16]}... "
                    f"→ spread now {current_spread:.0f}"
                )
            else:
                break  # No improvement possible

        logger.success(
            f"✅ Optimal seeds found: {len(selected_seeds)} nodes, "
            f"expected spread={current_spread:.0f}"
        )

        return selected_seeds

    def _empty_result(
        self,
        seed_nodes:  List[str],
        probability: float,
    ) -> dict:
        """Returns empty result when simulation cannot run."""
        return {
            "seed_nodes":              seed_nodes,
            "propagation_probability":  probability,
            "num_simulations":         0,
            "average_spread":          0.0,
            "max_spread":              0,
            "min_spread":              0,
            "reach_percentage":        0.0,
            "total_network_size":      0,
            "activation_timeline":     {},
        }


# Singleton instance
influence_propagation = InfluencePropagation()
