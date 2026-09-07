"""
trends/keyword_extractor.py
-----------------------------
Extracts trending keywords from social media posts.

TWO APPROACHES:

1. Hashtag Extraction (fast, accurate)
   → Simply counts #hashtags in posts
   → Very reliable because users label content themselves
   → Example: "#AI appearing 450 times today"

2. YAKE Keyword Extraction (smarter)
   → Statistical algorithm to find important phrases
   → Works on any text, not just hashtags
   → Example: finds "artificial intelligence" even without hashtag
   → YAKE = Yet Another Keyword Extractor

WHY BOTH?
  Hashtags are explicit signals but not everyone uses them.
  YAKE catches implicit topics in the text body.
  Combining both gives better trend coverage.
"""

import re
from collections import Counter
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from loguru import logger
from dataclasses import dataclass, field

# Try to import YAKE
try:
    import yake  # type: ignore[import-untyped]
    YAKE_AVAILABLE = True
except ImportError:
    yake = None  # type: ignore[assignment]
    YAKE_AVAILABLE = False
    logger.warning(
        "YAKE not installed. Run: pip install yake\n"
        "Falling back to hashtag-only extraction."
    )

# Try to import KeyBERT
try:
    from keybert import KeyBERT  # type: ignore[import-untyped]
    KEYBERT_AVAILABLE = True
except ImportError:
    KeyBERT = None  # type: ignore[assignment,misc]
    KEYBERT_AVAILABLE = False


@dataclass
class ExtractedKeyword:
    """Represents a single extracted keyword with metadata."""
    text:      str
    score:     float     # Relevance score (higher = more important)
    frequency: int       # How many times it appeared
    source:    str       # "hashtag", "yake", or "keybert"
    first_seen: Optional[datetime] = None
    last_seen:  Optional[datetime] = None


class KeywordExtractor:
    """
    Extracts trending keywords from a list of posts.

    Usage:
        extractor = KeywordExtractor()

        # Extract from a batch of posts
        keywords = extractor.extract_from_posts(posts)
        for kw in keywords[:5]:
            print(f"{kw.text}: {kw.frequency} times")

        # Extract from raw text
        keywords = extractor.extract_yake("AI is transforming...")
    """

    def __init__(self):
        """Initialize extractors."""
        self._yake_extractor = None
        self._keybert_model  = None

        # Common English stop words to filter out
        self.stop_words = {
            "the", "a", "an", "and", "or", "but", "in", "on",
            "at", "to", "for", "of", "with", "by", "from", "is",
            "are", "was", "were", "be", "been", "being", "have",
            "has", "had", "do", "does", "did", "will", "would",
            "could", "should", "may", "might", "shall", "can",
            "not", "no", "nor", "so", "yet", "both", "either",
            "this", "that", "these", "those", "i", "me", "my",
            "we", "our", "you", "your", "he", "she", "it", "they",
            "what", "which", "who", "how", "when", "where", "why",
            "all", "each", "every", "any", "some", "more", "most",
            "just", "also", "still", "very", "too", "then", "than",
            "about", "up", "out", "over", "after", "before",
            "if", "as", "like", "get", "make", "go", "come",
            "rt", "via", "amp", "https", "http",
        }

        logger.info("KeywordExtractor initialized")

    @staticmethod
    def _get_post_attr(post, attr_name: str, default=None):
        """Helper to extract attribute from either a dict or object (supporting text/content aliases)."""
        if isinstance(post, dict):
            val = post.get(attr_name, None)
            if val is None and attr_name == "content":
                val = post.get("text", default)
            return val if val is not None else default
        val = getattr(post, attr_name, None)
        if val is None and attr_name == "content":
            val = getattr(post, "text", default)
        return val if val is not None else default

    def _load_yake(self):
        """Load YAKE extractor (lazy loading)."""
        if self._yake_extractor is not None:
            return

        if not YAKE_AVAILABLE:
            return

        try:
            self._yake_extractor = yake.KeywordExtractor(
                lan      = "en",   # Language: English
                n        = 2,      # Max n-gram size (2 = bigrams)
                dedupLim = 0.7,    # Deduplication threshold
                top      = 20,     # Return top 20 keywords
            )
            logger.info("YAKE extractor loaded")
        except Exception as e:
            logger.error(f"Failed to load YAKE: {e}")

    def extract_hashtags(
        self,
        posts: List,  # List of RawPost objects
    ) -> List[ExtractedKeyword]:
        """
        Counts hashtag frequencies across all posts.

        Args:
            posts: List of RawPost objects

        Returns:
            List of ExtractedKeyword sorted by frequency

        Example:
            keywords = extractor.extract_hashtags(posts)
            # [ExtractedKeyword(text="#AI", frequency=450), ...]
        """
        hashtag_counts: Counter = Counter()
        hashtag_times:  Dict[str, List[datetime]] = {}

        for post in posts:
            # Get hashtags from post
            tags = self._get_post_attr(post, 'hashtags', [])
            if not tags:
                # Also try to extract from content / text
                content = self._get_post_attr(post, 'content', '') or ''
                tags = re.findall(r"#\w+", content)

            for tag in tags:
                # Normalize: lowercase, strip #
                tag_clean = tag.lower().strip()
                if len(tag_clean) < 2:  # Skip single char hashtags
                    continue

                hashtag_counts[tag_clean] += 1

                # Track when this hashtag appeared
                if tag_clean not in hashtag_times:
                    hashtag_times[tag_clean] = []
                collected_at = self._get_post_attr(post, 'collected_at', None)
                if collected_at:
                    hashtag_times[tag_clean].append(collected_at)

        # Convert to ExtractedKeyword objects
        keywords = []
        for tag, count in hashtag_counts.most_common(50):
            times = hashtag_times.get(tag, [])
            keywords.append(ExtractedKeyword(
                text       = tag,
                score      = float(count),  # Score = frequency for hashtags
                frequency  = count,
                source     = "hashtag",
                first_seen = min(times) if times else None,
                last_seen  = max(times) if times else None,
            ))

        logger.debug(
            f"Extracted {len(keywords)} unique hashtags"
        )
        return keywords

    def extract_yake(
        self,
        text:  str,
        top_n: int = 10,
    ) -> List[ExtractedKeyword]:
        """
        Uses YAKE algorithm to find key phrases in text.

        YAKE scores keywords by:
          - Term frequency (how often it appears)
          - Term position (earlier = more important)
          - Term spread (appears in many different sentences)
          - Co-occurrence (appears with other important terms)
          Note: LOWER YAKE score = MORE relevant (opposite of intuition!)

        Args:
            text:  Text to analyze
            top_n: How many keywords to return

        Returns:
            List of ExtractedKeyword objects

        Example:
            keywords = extractor.extract_yake(
                "AI is changing the world rapidly"
            )
            # [ExtractedKeyword(text="AI changing world", score=0.02)]
        """
        if not text or len(text.strip()) < 10:
            return []

        self._load_yake()

        if self._yake_extractor is None:
            return self._fallback_extraction(text, top_n)

        try:
            # YAKE returns [(keyword, score), ...] list
            # Lower score = more relevant
            raw_keywords = self._yake_extractor.extract_keywords(
                text[:2000]  # Limit text length
            )

            keywords = []
            for kw_text, kw_score in raw_keywords[:top_n]:
                # Skip if too short or is a stop word
                if (len(kw_text) < 3 or
                        kw_text.lower() in self.stop_words):
                    continue

                # Invert score so higher = better
                # (YAKE uses lower = better, we use higher = better)
                inverted_score = 1.0 / (kw_score + 1e-10)

                keywords.append(ExtractedKeyword(
                    text      = kw_text.lower(),
                    score     = round(inverted_score, 4),
                    frequency = 1,
                    source    = "yake",
                ))

            return keywords

        except Exception as e:
            logger.error(f"YAKE extraction failed: {e}")
            return self._fallback_extraction(text, top_n)

    def _fallback_extraction(
        self,
        text:  str,
        top_n: int,
    ) -> List[ExtractedKeyword]:
        """
        Simple word frequency fallback when YAKE unavailable.
        Counts word frequencies after removing stop words.
        """
        words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
        filtered = [w for w in words if w not in self.stop_words]
        counts = Counter(filtered).most_common(top_n)

        return [
            ExtractedKeyword(
                text      = word,
                score     = float(count),
                frequency = count,
                source    = "fallback_frequency",
            )
            for word, count in counts
        ]

    def extract_from_posts(
        self,
        posts:  List,
        top_n:  int  = 30,
        use_yake: bool = True,
    ) -> List[ExtractedKeyword]:
        """
        Main function — extracts all keywords from a list of posts.
        Combines hashtag extraction + YAKE text analysis.

        Args:
            posts:    List of RawPost objects
            top_n:    Max keywords to return
            use_yake: Whether to use YAKE for text extraction

        Returns:
            List of ExtractedKeyword sorted by score (highest first)

        Example:
            all_keywords = extractor.extract_from_posts(posts, top_n=20)
            for kw in all_keywords:
                print(f"{kw.text}: freq={kw.frequency} score={kw.score}")
        """
        all_keywords: Dict[str, ExtractedKeyword] = {}

        # ── Part 1: Extract hashtags ───────────────────────────
        hashtag_keywords = self.extract_hashtags(posts)
        for kw in hashtag_keywords:
            all_keywords[kw.text] = kw

        # ── Part 2: YAKE on combined text ─────────────────────
        if use_yake and posts:
            # Combine all post content into one large text
            combined_text = " ".join([
                self._get_post_attr(p, 'content', '') or ''
                for p in posts[:500]  # Limit for speed
            ])

            yake_keywords = self.extract_yake(
                combined_text, top_n=top_n
            )

            for kw in yake_keywords:
                if kw.text in all_keywords:
                    # Merge: boost score for keywords found both ways
                    all_keywords[kw.text].score += kw.score
                else:
                    all_keywords[kw.text] = kw

        # Sort by score descending
        sorted_keywords = sorted(
            all_keywords.values(),
            key=lambda k: k.score,
            reverse=True,
        )

        logger.info(
            f"Extracted {len(sorted_keywords)} unique keywords "
            f"from {len(posts)} posts"
        )

        return sorted_keywords[:top_n]

    def compute_velocity(
        self,
        keyword:       str,
        current_count: int,
        previous_count: int,
    ) -> float:
        """
        Computes how fast a keyword is growing.

        velocity = (current - previous) / previous × 100

        Examples:
          current=100, previous=50  → velocity=+100% (doubling!)
          current=50,  previous=100 → velocity=-50%  (dying)
          current=100, previous=0   → velocity=+∞    (new trend!)

        Args:
            keyword:        The keyword (for logging)
            current_count:  Count in current time window
            previous_count: Count in previous time window

        Returns:
            Velocity as a percentage float
        """
        if previous_count == 0:
            # Brand new keyword appearing
            if current_count > 0:
                return 100.0 * current_count  # High velocity score
            return 0.0

        velocity = (
            (current_count - previous_count) / previous_count
        ) * 100.0

        return round(velocity, 2)


# Singleton instance
keyword_extractor = KeywordExtractor()
