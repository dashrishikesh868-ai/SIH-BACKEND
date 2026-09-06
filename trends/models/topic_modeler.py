"""
trends/models/topic_modeler.py
--------------------------------
Groups posts into topics using BERTopic.

WHAT IS TOPIC MODELING?
  Given 1000 posts, we want to automatically discover
  what topics people are talking about — WITHOUT being
  told in advance what topics exist.

  Example discovery:
    Topic 1: 320 posts about "AI and ChatGPT"
    Topic 2: 185 posts about "Football results"
    Topic 3: 210 posts about "Bitcoin price"
    Topic 4: 145 posts about "Climate policy"

HOW BERTOPIC WORKS (simplified):
  1. Convert each post to a math vector using BERT
     (each post = a point in high-dimensional space)
  2. Reduce dimensions using UMAP
     (compress 768 dimensions to 5 dimensions)
  3. Group nearby points using HDBSCAN clustering
     (similar posts end up close together)
  4. Label each cluster using top TF-IDF keywords

WHY BERTOPIC?
  Traditional methods like LDA just count word frequencies.
  BERTopic UNDERSTANDS meaning — it knows "automobile"
  and "car" are the same topic even without exact word match.

FALLBACK:
  If BERTopic is not available, we use simple TF-IDF
  + KMeans clustering as a fallback.
"""

import re
from typing import List, Dict, Optional, Tuple
from loguru import logger
from dataclasses import dataclass, field


@dataclass
class TopicResult:
    """Represents one discovered topic cluster."""
    topic_id:      int
    label:         str            # Human-readable topic name
    keywords:      List[str]      # Top keywords for this topic
    document_count: int           # How many posts in this topic
    representative_docs: List[str] = field(default_factory=list)
    # Post IDs belonging to this topic
    post_ids:      List[str]      = field(default_factory=list)


class TopicModeler:
    """
    Discovers topics from a collection of posts using BERTopic.

    Usage:
        modeler = TopicModeler()

        # Discover topics in a batch of posts
        topics = modeler.fit_and_discover(texts)

        # Assign a new post to existing topics
        topic_id = modeler.assign_topic("This post is about AI...")
    """

    MODEL_NAME = "all-MiniLM-L6-v2"

    def __init__(self, min_topic_size: int = 5):
        """
        Args:
            min_topic_size: Minimum posts needed to form a topic.
                           Lower = more (smaller) topics discovered.
                           Higher = fewer (bigger) topics.
        """
        self.min_topic_size = min_topic_size
        self._topic_model   = None   # BERTopic model (lazy)
        self._fitted        = False  # Has the model been trained?
        self._topic_results: List[TopicResult] = []
        logger.info(
            f"TopicModeler initialized "
            f"(min_topic_size={min_topic_size})"
        )

    def _load_bertopic(self) -> bool:
        """Load BERTopic with UMAP + HDBSCAN (lazy loading)."""
        if self._topic_model is not None:
            return True

        try:
            from bertopic import BERTopic
            from sentence_transformers import SentenceTransformer
            from umap import UMAP
            from hdbscan import HDBSCAN
            from sklearn.feature_extraction.text import CountVectorizer

            logger.info(
                "📥 Loading BERTopic components...\n"
                "   (UMAP + HDBSCAN + SentenceTransformers)"
            )

            # Embedding model (converts text to vectors)
            embedding_model = SentenceTransformer(self.MODEL_NAME)

            # UMAP: dimensionality reduction
            # Compresses high-dimensional vectors to 5D
            umap_model = UMAP(
                n_neighbors = 15,   # Consider 15 nearest neighbors
                n_components = 5,   # Reduce to 5 dimensions
                metric = "cosine",  # Cosine similarity for text
                random_state = 42,  # Reproducible results
            )

            # HDBSCAN: density-based clustering
            # Groups nearby points into clusters
            hdbscan_model = HDBSCAN(
                min_cluster_size = self.min_topic_size,
                metric = "euclidean",
                cluster_selection_method = "eom",
                prediction_data = True,
            )

            # Vectorizer: for extracting topic keywords
            vectorizer_model = CountVectorizer(
                stop_words = "english",
                ngram_range = (1, 2),  # 1-2 word phrases
                min_df = 2,
            )

            # Build BERTopic model
            self._topic_model = BERTopic(
                embedding_model   = embedding_model,
                umap_model        = umap_model,
                hdbscan_model     = hdbscan_model,
                vectorizer_model  = vectorizer_model,
                nr_topics         = "auto",  # Auto-detect count
                verbose           = False,
            )

            logger.success("✅ BERTopic model ready!")
            return True

        except ImportError as e:
            logger.warning(
                f"BERTopic dependencies not fully installed: {e}\n"
                "Run: pip install bertopic umap-learn hdbscan\n"
                "Falling back to simple keyword-based topics."
            )
            return False

        except Exception as e:
            logger.error(f"BERTopic load failed: {e}")
            return False

    def _fallback_topic_discovery(
        self,
        texts: List[str],
        post_ids: Optional[List[str]] = None,
    ) -> List[TopicResult]:
        """
        Simple fallback when BERTopic is unavailable.
        Uses keyword frequency to create pseudo-topics.

        Groups posts by their most frequent keyword.
        Not as sophisticated as BERTopic but always works.
        """
        logger.info("Using fallback keyword-based topic discovery...")

        # Define topic keywords (simple taxonomy)
        topic_keywords = {
            "Technology & AI":    [
                "ai", "tech", "software", "data", "algorithm",
                "chatgpt", "openai", "robot", "machine", "digital",
                "code", "programming", "developer", "app",
            ],
            "Finance & Crypto":   [
                "crypto", "bitcoin", "stock", "market", "invest",
                "economy", "price", "trading", "money", "dollar",
                "bank", "fund", "finance", "ethereum", "nft",
            ],
            "Politics & News":    [
                "government", "politics", "election", "president",
                "policy", "law", "rights", "vote", "democracy",
                "news", "world", "country", "leader", "minister",
            ],
            "Sports":             [
                "football", "soccer", "basketball", "sports",
                "game", "team", "player", "score", "win",
                "match", "championship", "league", "athlete",
            ],
            "Health & Wellness":  [
                "health", "medical", "doctor", "vaccine", "covid",
                "mental", "wellness", "fitness", "diet", "hospital",
                "medicine", "therapy", "exercise",
            ],
            "Entertainment":      [
                "movie", "music", "film", "show", "song", "artist",
                "album", "celebrity", "award", "series", "netflix",
                "actor", "actress", "concert",
            ],
            "Climate & Science":  [
                "climate", "environment", "nature", "science",
                "research", "space", "energy", "planet", "carbon",
                "renewable", "biodiversity", "ecology",
            ],
            "General":            [],
        }

        topic_counts: Dict[str, List] = {
            t: [] for t in topic_keywords
        }

        for i, text in enumerate(texts):
            text_lower = text.lower()
            best_topic = "General"
            best_score = 0

            for topic, keywords in topic_keywords.items():
                if topic == "General":
                    continue
                score = sum(
                    1 for kw in keywords if kw in text_lower
                )
                if score > best_score:
                    best_score = score
                    best_topic = topic

            doc_entry = {
                "text":    text[:100],
                "post_id": post_ids[i] if post_ids else str(i),
            }
            topic_counts[best_topic].append(doc_entry)

        results = []
        topic_id = 0

        for topic_name, docs in topic_counts.items():
            if len(docs) < 1:
                continue

            # Extract keywords from topic documents
            all_words = []
            for doc in docs:
                words = re.findall(r"\b[a-zA-Z]{4,}\b", doc["text"].lower())
                all_words.extend(words)

            from collections import Counter
            word_counts = Counter(all_words)
            # Remove stop words
            stop_words = {
                "this", "that", "with", "from", "they",
                "have", "been", "will", "about", "just",
            }
            top_words = [
                w for w, _ in word_counts.most_common(10)
                if w not in stop_words
            ]

            results.append(TopicResult(
                topic_id       = topic_id,
                label          = topic_name,
                keywords       = top_words[:8],
                document_count = len(docs),
                post_ids       = [d["post_id"] for d in docs],
                representative_docs = [
                    d["text"] for d in docs[:3]
                ],
            ))
            topic_id += 1

        # Sort by document count
        results.sort(key=lambda x: x.document_count, reverse=True)

        logger.info(
            f"Fallback discovered {len(results)} topics "
            f"from {len(texts)} documents"
        )
        return results

    def fit_and_discover(
        self,
        texts:    List[str],
        post_ids: Optional[List[str]] = None,
    ) -> List[TopicResult]:
        """
        Discovers topics from a collection of texts.

        This is the main function. Give it a list of post texts
        and it returns a list of discovered topics.

        Args:
            texts:    List of post text strings
            post_ids: Optional list of post IDs (for tracking)

        Returns:
            List of TopicResult objects, sorted by size

        Example:
            posts = ["AI is changing everything...",
                     "Bitcoin price rises...",
                     "New AI model released..."]
            topics = modeler.fit_and_discover(posts)
            for topic in topics:
                print(f"{topic.label}: {topic.document_count} posts")
        """
        if not texts:
            return []

        # Need at least min_topic_size * 2 documents
        if len(texts) < self.min_topic_size * 2:
            logger.warning(
                f"Only {len(texts)} texts — need at least "
                f"{self.min_topic_size * 2} for BERTopic. "
                "Using fallback."
            )
            return self._fallback_topic_discovery(texts, post_ids)

        # Try BERTopic
        bertopic_loaded = self._load_bertopic()

        if not bertopic_loaded or self._topic_model is None:
            return self._fallback_topic_discovery(texts, post_ids)

        try:
            logger.info(
                f"🧠 Running BERTopic on {len(texts)} documents..."
            )

            # Fit the model and get topic assignments
            # topics: list of topic IDs for each document
            # probs:  list of probability scores
            topics, probs = self._topic_model.fit_transform(texts)

            self._fitted = True

            # Get topic information from the model
            topic_info = self._topic_model.get_topic_info()

            results = []

            for _, row in topic_info.iterrows():
                topic_id = row["Topic"]

                # Topic -1 = noise/outliers → skip
                if topic_id == -1:
                    continue

                doc_count = row["Count"]
                if doc_count < 1:
                    continue

                # Get keywords for this topic
                topic_keywords_raw = self._topic_model.get_topic(
                    topic_id
                )
                keywords = [
                    kw for kw, _ in topic_keywords_raw[:8]
                ] if topic_keywords_raw else []

                # Generate human-readable label from top keywords
                label = self._generate_topic_label(keywords)

                # Find which post IDs belong to this topic
                topic_post_ids = []
                if post_ids:
                    topic_post_ids = [
                        post_ids[i]
                        for i, t in enumerate(topics)
                        if t == topic_id and i < len(post_ids)
                    ]

                # Get representative documents
                try:
                    rep_docs = self._topic_model.get_representative_docs(
                        topic_id
                    )
                    rep_docs = [d[:150] for d in rep_docs[:3]]
                except Exception:
                    rep_docs = []

                results.append(TopicResult(
                    topic_id       = topic_id,
                    label          = label,
                    keywords       = keywords,
                    document_count = doc_count,
                    representative_docs = rep_docs,
                    post_ids       = topic_post_ids,
                ))

            # Sort by document count
            results.sort(
                key=lambda x: x.document_count,
                reverse=True
            )

            self._topic_results = results

            logger.success(
                f"✅ BERTopic discovered {len(results)} topics "
                f"from {len(texts)} documents"
            )

            return results

        except Exception as e:
            logger.error(f"BERTopic fit_transform failed: {e}")
            return self._fallback_topic_discovery(texts, post_ids)

    def assign_topic(self, text: str) -> Tuple[int, str]:
        """
        Assigns a single new text to the closest existing topic.

        Args:
            text: The text to classify

        Returns:
            Tuple of (topic_id, topic_label)

        Note: Must call fit_and_discover() first.
        """
        if not self._fitted or self._topic_model is None:
            return (-1, "Unknown")

        try:
            topics, _ = self._topic_model.transform([text])
            topic_id  = topics[0]

            # Find label for this topic
            for result in self._topic_results:
                if result.topic_id == topic_id:
                    return (topic_id, result.label)

            return (topic_id, f"Topic {topic_id}")

        except Exception as e:
            logger.debug(f"Topic assignment failed: {e}")
            return (-1, "Unknown")

    def _generate_topic_label(
        self, keywords: List[str]
    ) -> str:
        """
        Creates a human-readable label from topic keywords.

        Example:
            keywords = ["bitcoin", "crypto", "ethereum", "price"]
            label    = "Crypto & Bitcoin"
        """
        if not keywords:
            return "General Discussion"

        # Take the top 2 most important keywords
        top_two = keywords[:2]

        # Capitalize and join
        label = " & ".join(w.title() for w in top_two)

        return label if label else "General Discussion"

    def get_topics_summary(self) -> List[dict]:
        """
        Returns a JSON-serializable summary of discovered topics.
        Used by the API endpoint.
        """
        return [
            {
                "topic_id":       t.topic_id,
                "label":          t.label,
                "keywords":       t.keywords,
                "document_count": t.document_count,
                "top_examples":   t.representative_docs[:2],
            }
            for t in self._topic_results
        ]


# Singleton instance
topic_modeler = TopicModeler(min_topic_size=5)
