"""
trends/topic_modeler.py
--------------------------
Groups related keywords into topics using clustering.

SIMPLIFIED APPROACH (no heavy ML):
  Full BERTopic requires transformers + UMAP + HDBSCAN (~2GB models).
  For our prototype, we use a lightweight alternative:

  1. Group keywords by semantic similarity
     (using simple word overlap and co-occurrence)

  2. Label each group with its top keyword

  3. Optional: Use SentenceTransformers if available
     (falls back gracefully if not)

This gives us topic clusters without the heavy infrastructure.

Example output:
  Topic 1: "ai & technology"
    → ["ai", "chatgpt", "openai", "machine learning"]
  Topic 2: "finance & markets"
    → ["stocks", "bitcoin", "crypto", "trading"]
  Topic 3: "politics & news"
    → ["election", "government", "policy", "vote"]
"""

from typing import List, Dict, Optional, Tuple
from loguru import logger
from dataclasses import dataclass, field


@dataclass
class TopicCluster:
    """Represents a group of related keywords/trends."""
    topic_id:    int
    label:       str
    keywords:    List[str] = field(default_factory=list)
    post_count:  int       = 0
    trend_score: float     = 0.0


class TopicModeler:
    """
    Groups trending keywords into semantic topic clusters.

    Uses keyword co-occurrence and predefined taxonomies
    as a lightweight alternative to full BERTopic.

    Usage:
        modeler = TopicModeler()
        topics = modeler.cluster_keywords(keyword_list)
        for topic in topics:
            print(f"{topic.label}: {topic.keywords}")
    """

    def __init__(self):
        """Initialize with topic taxonomy."""

        # Predefined topic taxonomy
        # Maps topic labels → related seed keywords
        self.topic_taxonomy = {
            "Technology & AI": [
                "ai", "artificial intelligence", "chatgpt", "openai",
                "machine learning", "deep learning", "neural",
                "robot", "automation", "tech", "software", "coding",
                "programming", "developer", "app", "cloud", "data",
                "algorithm", "model", "llm", "gpt",
            ],
            "Finance & Crypto": [
                "bitcoin", "crypto", "blockchain", "ethereum",
                "stocks", "trading", "market", "investment", "nft",
                "defi", "finance", "economy", "dollar", "price",
                "bull", "bear", "coin", "wallet", "exchange",
            ],
            "Politics & News": [
                "election", "vote", "government", "policy", "law",
                "president", "minister", "parliament", "politics",
                "democracy", "protest", "rights", "news", "breaking",
                "war", "peace", "treaty", "sanction", "diplomacy",
            ],
            "Sports & Entertainment": [
                "football", "soccer", "basketball", "nba", "fifa",
                "sports", "game", "match", "goal", "champion",
                "movie", "music", "album", "concert", "award",
                "celebrity", "actor", "singer", "show", "viral",
            ],
            "Health & Science": [
                "health", "covid", "vaccine", "virus", "disease",
                "medicine", "doctor", "hospital", "science", "study",
                "research", "climate", "environment", "space", "nasa",
                "planet", "discovery", "cancer", "mental", "therapy",
            ],
            "Social Issues": [
                "racism", "equality", "rights", "justice", "protest",
                "gender", "diversity", "inclusion", "poverty",
                "immigration", "refugee", "education", "school",
                "safety", "crime", "police", "community",
            ],
        }

        logger.info(
            f"TopicModeler initialized "
            f"({len(self.topic_taxonomy)} predefined topics)"
        )

    def _match_keyword_to_topic(
        self, keyword: str
    ) -> Optional[str]:
        """
        Finds the best matching topic for a keyword.

        Checks if any seed words in our taxonomy
        appear in the keyword (or vice versa).

        Args:
            keyword: Single keyword string

        Returns:
            Topic label string, or None if no match
        """
        keyword_lower = keyword.lower().strip("#")

        best_topic = None
        best_score = 0

        for topic_label, seed_words in self.topic_taxonomy.items():
            score = 0
            for seed in seed_words:
                # Check if seed appears in keyword or vice versa
                if (seed in keyword_lower or
                        keyword_lower in seed or
                        any(w in keyword_lower
                            for w in seed.split())):
                    score += 1

            if score > best_score:
                best_score = score
                best_topic = topic_label

        return best_topic if best_score > 0 else None

    def cluster_keywords(
        self,
        keywords:  List[str],
        min_cluster_size: int = 1,
    ) -> List[TopicCluster]:
        """
        Groups a list of keywords into topic clusters.

        Args:
            keywords:         List of keyword strings
            min_cluster_size: Skip clusters smaller than this

        Returns:
            List of TopicCluster objects

        Example:
            topics = modeler.cluster_keywords([
                "#ai", "#chatgpt", "#bitcoin", "#election"
            ])
            # Returns:
            # [TopicCluster("Technology & AI", ["#ai", "#chatgpt"]),
            #  TopicCluster("Finance & Crypto", ["#bitcoin"]),
            #  TopicCluster("Politics & News", ["#election"])]
        """
        if not keywords:
            return []

        # Map each keyword to its topic
        topic_groups: Dict[str, List[str]] = {}

        for keyword in keywords:
            topic = self._match_keyword_to_topic(keyword)
            if topic is None:
                topic = "Other"

            if topic not in topic_groups:
                topic_groups[topic] = []
            topic_groups[topic].append(keyword)

        # Build TopicCluster objects
        clusters = []
        for i, (label, kws) in enumerate(topic_groups.items()):
            if len(kws) < min_cluster_size:
                continue

            clusters.append(TopicCluster(
                topic_id   = i,
                label      = label,
                keywords   = kws,
                post_count = len(kws),
                trend_score= float(len(kws)),
            ))

        # Sort by size (largest cluster first)
        clusters.sort(key=lambda x: x.post_count, reverse=True)

        logger.info(
            f"Clustered {len(keywords)} keywords into "
            f"{len(clusters)} topic groups"
        )

        return clusters

    def cluster_trends(
        self,
        trends: List,  # List of ScoredTrend objects
    ) -> List[TopicCluster]:
        """
        Groups ScoredTrend objects into topic clusters.
        Aggregates trend scores per cluster.

        Args:
            trends: List of ScoredTrend from TrendScorer

        Returns:
            List of TopicCluster with aggregated scores
        """
        topic_groups: Dict[str, Dict] = {}

        for trend in trends:
            topic = self._match_keyword_to_topic(trend.topic)
            if topic is None:
                topic = "Other"

            if topic not in topic_groups:
                topic_groups[topic] = {
                    "keywords":   [],
                    "score_sum":  0.0,
                    "post_count": 0,
                }

            topic_groups[topic]["keywords"].append(trend.topic)
            topic_groups[topic]["score_sum"]  += trend.trend_score
            topic_groups[topic]["post_count"] += trend.post_count

        clusters = []
        for i, (label, data) in enumerate(topic_groups.items()):
            clusters.append(TopicCluster(
                topic_id    = i,
                label       = label,
                keywords    = data["keywords"],
                post_count  = data["post_count"],
                trend_score = round(data["score_sum"], 4),
            ))

        clusters.sort(key=lambda x: x.trend_score, reverse=True)
        return clusters


# Singleton instance
topic_modeler = TopicModeler()
