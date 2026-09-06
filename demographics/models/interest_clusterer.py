"""
demographics/models/interest_clusterer.py
-------------------------------------------
Groups users into interest clusters based on their
bio keywords and hashtag usage patterns.

WHY CLUSTERING?
  Instead of looking at one user at a time,
  we group similar users together into "audiences".
  Example clusters:
    Cluster 1: Tech & AI enthusiasts
    Cluster 2: Sports & fitness fans
    Cluster 3: Finance & crypto traders
    Cluster 4: Politics & news followers
    Cluster 5: Entertainment & pop culture

HOW IT WORKS:
  1. Convert each user's keywords to a sentence
  2. Use SentenceTransformers to create a math vector
     (each user = a point in high-dimensional space)
  3. Use KMeans to group similar points into clusters
  4. Label each cluster using its most common keywords

TOOLS:
  - SentenceTransformers: "all-MiniLM-L6-v2" (lightweight)
  - sklearn KMeans: classic clustering algorithm
"""

from typing import List, Dict, Optional, Tuple
from loguru import logger
from dataclasses import dataclass, field


@dataclass
class ClusterResult:
    """Represents one interest cluster."""
    cluster_id:    int
    label:         str           # Human-readable label
    top_keywords:  List[str]     # Most common keywords
    member_count:  int           # How many users in this cluster
    member_ids:    List[str]     # User IDs (hashed) in cluster


class InterestClusterer:
    """
    Clusters users by interests using NLP embeddings + KMeans.

    Usage:
        clusterer = InterestClusterer()

        # Build clusters from user keyword data
        results = clusterer.cluster_users([
            {"user_id": "hash1", "keywords": ["ai", "tech", "coding"]},
            {"user_id": "hash2", "keywords": ["football", "sports"]},
            {"user_id": "hash3", "keywords": ["investing", "crypto"]},
        ])

        # Get cluster for a single user
        cluster_id = clusterer.assign_user(["tech", "machine learning"])
    """

    MODEL_NAME = "all-MiniLM-L6-v2"

    def __init__(self, n_clusters: int = 8):
        """
        Args:
            n_clusters: How many interest clusters to create.
                       8 is a good default for most datasets.
        """
        self.n_clusters  = n_clusters
        self._model      = None    # SentenceTransformer (lazy)
        self._kmeans     = None    # Fitted KMeans model
        self._fitted     = False   # Has the model been trained?
        self._cluster_labels: Dict[int, str] = {}  # id → label

        # Predefined interest taxonomy for labeling clusters
        self.interest_taxonomy = {
            "tech":       ["tech", "software", "ai", "coding", "developer",
                           "programmer", "python", "javascript", "engineer",
                           "machine learning", "data science", "startup",
                           "saas", "cloud", "cybersecurity", "blockchain"],
            "finance":    ["finance", "investing", "stocks", "crypto",
                           "bitcoin", "trading", "economics", "money",
                           "fintech", "defi", "nft", "wealth", "investor"],
            "sports":     ["sports", "football", "basketball", "soccer",
                           "tennis", "fitness", "gym", "athlete", "running",
                           "workout", "cricket", "baseball", "hockey"],
            "politics":   ["politics", "government", "news", "policy",
                           "democrat", "republican", "liberal", "conservative",
                           "election", "democracy", "human rights", "activism"],
            "arts":       ["art", "design", "music", "photography", "film",
                           "creative", "illustration", "fashion", "style",
                           "writing", "author", "poet", "animation"],
            "health":     ["health", "wellness", "mental health", "yoga",
                           "meditation", "nutrition", "diet", "medicine",
                           "doctor", "nurse", "fitness", "mindfulness"],
            "education":  ["education", "student", "teacher", "professor",
                           "learning", "academic", "research", "science",
                           "university", "phd", "books", "reading", "study"],
            "lifestyle":  ["travel", "food", "cooking", "lifestyle", "family",
                           "parenting", "home", "fashion", "beauty",
                           "entertainment", "gaming", "anime", "movies"],
        }

        logger.info(
            f"InterestClusterer initialized "
            f"(n_clusters={n_clusters})"
        )

    def _load_model(self) -> None:
        """Load SentenceTransformers model (lazy loading)."""
        if self._model is not None:
            return

        try:
            from sentence_transformers import SentenceTransformer
            logger.info(
                f"📥 Loading embedding model: {self.MODEL_NAME}"
            )
            self._model = SentenceTransformer(self.MODEL_NAME)
            logger.success("✅ Embedding model loaded!")
        except ImportError:
            logger.warning(
                "sentence-transformers not installed.\n"
                "Run: pip install sentence-transformers\n"
                "Falling back to keyword-based clustering."
            )
            self._model = None
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            self._model = None

    def _keywords_to_text(self, keywords: List[str]) -> str:
        """
        Converts a list of keywords to a sentence for embedding.
        Example: ["tech", "ai", "coding"] → "tech ai coding"
        """
        if not keywords:
            return "general interest"
        return " ".join(keywords[:20])  # Max 20 keywords

    def _label_cluster(
        self, cluster_keywords: List[str]
    ) -> str:
        """
        Assigns a human-readable label to a cluster
        by checking which interest category best matches
        the cluster's keywords.

        Example:
            keywords = ["bitcoin", "trading", "defi", "crypto"]
            label    = "Finance & Crypto"
        """
        if not cluster_keywords:
            return "General"

        # Count keyword matches per category
        category_scores: Dict[str, int] = {}
        keywords_lower = [k.lower() for k in cluster_keywords]

        for category, category_keywords in \
                self.interest_taxonomy.items():
            score = sum(
                1 for kw in category_keywords
                if any(kw in user_kw for user_kw in keywords_lower)
            )
            if score > 0:
                category_scores[category] = score

        if not category_scores:
            return "Mixed Interests"

        # Get top category
        top_category = max(
            category_scores, key=category_scores.get
        )

        # Format as human-readable label
        label_map = {
            "tech":      "🖥️ Technology & AI",
            "finance":   "💰 Finance & Crypto",
            "sports":    "⚽ Sports & Fitness",
            "politics":  "🏛️ Politics & News",
            "arts":      "🎨 Arts & Creative",
            "health":    "🏥 Health & Wellness",
            "education": "📚 Education & Research",
            "lifestyle": "✈️ Lifestyle & Entertainment",
        }

        return label_map.get(top_category, top_category.capitalize())

    def _fallback_cluster(
        self, keywords: List[str]
    ) -> int:
        """
        Rule-based cluster assignment when ML model unavailable.
        Returns cluster ID 0-7 based on keyword matching.
        """
        if not keywords:
            return 0

        keywords_lower = [k.lower() for k in keywords]

        best_score    = 0
        best_category = 0

        for i, (category, cat_keywords) in \
                enumerate(self.interest_taxonomy.items()):
            score = sum(
                1 for kw in cat_keywords
                if any(kw in uk for uk in keywords_lower)
            )
            if score > best_score:
                best_score    = score
                best_category = i

        return best_category % self.n_clusters

    def cluster_users(
        self,
        user_data: List[Dict],
    ) -> List[ClusterResult]:
        """
        Clusters a list of users by their interests.

        Args:
            user_data: List of dicts, each with:
              - user_id:  Hashed user ID string
              - keywords: List of interest/occupation keywords

        Returns:
            List of ClusterResult objects (one per cluster)

        Example:
            results = clusterer.cluster_users([
                {"user_id": "abc123", "keywords": ["ai", "tech"]},
                {"user_id": "def456", "keywords": ["football", "gym"]},
            ])
            for cluster in results:
                print(f"{cluster.label}: {cluster.member_count} users")
        """
        if len(user_data) < self.n_clusters:
            logger.warning(
                f"Not enough users ({len(user_data)}) "
                f"for {self.n_clusters} clusters. "
                f"Need at least {self.n_clusters}."
            )
            # Reduce cluster count for small datasets
            actual_clusters = max(1, len(user_data) // 2)
        else:
            actual_clusters = self.n_clusters

        if not user_data:
            return []

        # Convert keywords to text sentences
        texts    = [
            self._keywords_to_text(u.get("keywords", []))
            for u in user_data
        ]
        user_ids = [u.get("user_id", "") for u in user_data]

        # ── Try ML-based clustering ────────────────────────────
        self._load_model()

        cluster_assignments = None

        if self._model:
            try:
                from sklearn.cluster import KMeans
                import numpy as np

                logger.info(
                    f"Encoding {len(texts)} user profiles..."
                )

                # Step 1: Create vector embeddings for each user
                embeddings = self._model.encode(
                    texts,
                    show_progress_bar=False,
                    batch_size=32,
                )

                # Step 2: KMeans clustering
                logger.info(
                    f"Clustering into {actual_clusters} groups..."
                )
                kmeans = KMeans(
                    n_clusters   = actual_clusters,
                    random_state = 42,
                    n_init       = 10,
                )
                cluster_assignments = kmeans.fit_predict(embeddings)
                self._kmeans  = kmeans
                self._fitted  = True

                logger.success(
                    f"✅ Clustered {len(user_data)} users into "
                    f"{actual_clusters} groups"
                )

            except ImportError:
                logger.warning(
                    "scikit-learn not installed. "
                    "Run: pip install scikit-learn"
                )
            except Exception as e:
                logger.error(f"ML clustering failed: {e}")

        # ── Fallback to rule-based if ML failed ───────────────
        if cluster_assignments is None:
            logger.info("Using rule-based interest clustering...")
            cluster_assignments = [
                self._fallback_cluster(u.get("keywords", []))
                for u in user_data
            ]

        # ── Build ClusterResult objects ────────────────────────
        # Group users by cluster ID
        clusters: Dict[int, Dict] = {}

        for user_id, text, assignment in zip(
            user_ids, texts, cluster_assignments
        ):
            cid = int(assignment)
            if cid not in clusters:
                clusters[cid] = {
                    "member_ids": [],
                    "all_keywords": [],
                }
            clusters[cid]["member_ids"].append(user_id)
            clusters[cid]["all_keywords"].extend(text.split())

        # Create ClusterResult for each cluster
        results = []
        for cid, data in sorted(clusters.items()):
            # Find top keywords for this cluster
            keyword_counts: Dict[str, int] = {}
            for kw in data["all_keywords"]:
                if len(kw) > 3:  # Skip very short words
                    keyword_counts[kw] = keyword_counts.get(kw, 0) + 1

            top_keywords = sorted(
                keyword_counts,
                key=keyword_counts.get,
                reverse=True,
            )[:10]

            # Generate human-readable label
            label = self._label_cluster(top_keywords)
            self._cluster_labels[cid] = label

            results.append(ClusterResult(
                cluster_id   = cid,
                label        = label,
                top_keywords = top_keywords,
                member_count = len(data["member_ids"]),
                member_ids   = data["member_ids"],
            ))

        return results

    def assign_user(self, keywords: List[str]) -> Tuple[int, str]:
        """
        Assigns a single user to the best matching cluster.
        Can be used after cluster_users() has been called.

        Args:
            keywords: User's interest/occupation keywords

        Returns:
            Tuple of (cluster_id, cluster_label)
        """
        # If model is fitted, use it
        if self._fitted and self._model and self._kmeans:
            try:
                text      = self._keywords_to_text(keywords)
                embedding = self._model.encode([text])
                cid       = int(self._kmeans.predict(embedding)[0])
                label     = self._cluster_labels.get(
                    cid, f"Cluster {cid}"
                )
                return cid, label
            except Exception as e:
                logger.error(f"User assignment failed: {e}")

        # Fallback
        cid   = self._fallback_cluster(keywords)
        label = self._label_cluster(keywords)
        return cid, label


# Singleton instance
interest_clusterer = InterestClusterer()
