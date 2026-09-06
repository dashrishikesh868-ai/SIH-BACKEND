"""
trends/models/keyword_extractor.py
------------------------------------
Extracts the most important keywords from social media text.

WHY KEYWORD EXTRACTION?
  A post like "The new ChatGPT update is revolutionizing
  how developers write code using AI tools" contains many words,
  but the IMPORTANT ones are:
    "ChatGPT update", "developers", "AI tools"

  We want to track THESE, not "the", "is", "how", "using".

TOOLS USED:

  1. YAKE (Yet Another Keyword Extractor):
     → Statistical method, works without any ML model
     → Fast and lightweight
     → Scores keywords: LOWER score = MORE important
     → Great for single documents

  2. KeyBERT:
     → Uses BERT embeddings to find semantically important keywords
     → Slower but more accurate
     → Uses Maximum Marginal Relevance (MMR) for diversity
     → Great for understanding topic relevance

  3. Hashtag Extraction:
     → Simple regex: finds all #tags in text
     → Most reliable trending signal on social media

  4. Frequency Counter:
     → Simply counts word frequencies across many posts
     → After removing stop words
     → The old-school but reliable method
"""

import re
from typing import List, Dict, Optional, Tuple
from loguru import logger
from collections import Counter


# Common English stop words to filter out
STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at",
    "to", "for", "of", "with", "by", "from", "is", "are",
    "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "will", "would", "could", "should",
    "may", "might", "shall", "can", "this", "that", "these",
    "those", "it", "its", "we", "you", "he", "she", "they",
    "i", "my", "your", "his", "her", "our", "their", "what",
    "which", "who", "how", "when", "where", "why", "not",
    "no", "so", "if", "as", "up", "out", "about", "into",
    "than", "more", "just", "also", "very", "now", "get",
    "all", "any", "one", "two", "new", "other", "said",
    "like", "time", "people", "way", "day", "year", "use",
    "via", "rt", "amp", "https", "http", "com", "www",
}


class KeywordExtractor:
    """
    Extracts important keywords from social media text
    using multiple methods for best results.

    Usage:
        extractor = KeywordExtractor()

        # Extract from single text
        keywords = extractor.extract(
            "OpenAI just launched GPT-5 with amazing capabilities!"
        )
        # Returns: ["OpenAI", "GPT-5", "AI", "capabilities"]

        # Extract from many posts at once
        all_keywords = extractor.extract_from_posts(posts)
    """

    def __init__(self):
        """
        Models load lazily on first use.
        No heavy loading at startup.
        """
        self._yake_extractor  = None  # YAKE model
        self._keybert_model   = None  # KeyBERT model
        self._sentence_model  = None  # SentenceTransformer for KeyBERT

        logger.info("KeywordExtractor initialized")

    def _load_yake(self):
        """Load YAKE keyword extractor (very lightweight)."""
        if self._yake_extractor is not None:
            return

        try:
            import yake
            # Configure YAKE:
            # lan=en, n=2 (up to 2-word phrases),
            # dedupLim=0.9 (remove near-duplicates)
            self._yake_extractor = yake.KeywordExtractor(
                lan="en",
                n=2,          # Max 2-word keyphrases
                dedupLim=0.9,
                top=15,       # Return top 15 keywords
                features=None,
            )
            logger.success("✅ YAKE keyword extractor loaded")
        except ImportError:
            logger.warning(
                "YAKE not installed. "
                "Run: pip install yake"
            )
            self._yake_extractor = None
        except Exception as e:
            logger.error(f"YAKE load failed: {e}")
            self._yake_extractor = None

    def _load_keybert(self):
        """Load KeyBERT model (heavier, but more accurate)."""
        if self._keybert_model is not None:
            return

        try:
            from keybert import KeyBERT
            from sentence_transformers import SentenceTransformer

            logger.info("📥 Loading KeyBERT model...")
            self._sentence_model = SentenceTransformer(
                "all-MiniLM-L6-v2"
            )
            self._keybert_model  = KeyBERT(
                model=self._sentence_model
            )
            logger.success("✅ KeyBERT model loaded")
        except ImportError:
            logger.warning(
                "KeyBERT or sentence-transformers not installed."
            )
            self._keybert_model = None
        except Exception as e:
            logger.warning(f"KeyBERT load failed: {e}")
            self._keybert_model = None

    def extract_hashtags(self, text: str) -> List[str]:
        """
        Extracts all hashtags from text.
        Simple but very reliable trending signal.

        Example:
            extract_hashtags("Love the #AI revolution! #ChatGPT")
            → ["#AI", "#ChatGPT"]
        """
        return re.findall(r"#\w+", text)

    def extract_mentions(self, text: str) -> List[str]:
        """
        Extracts @mentions from text.

        Example:
            extract_mentions("Great work @OpenAI!")
            → ["@OpenAI"]
        """
        return re.findall(r"@\w+", text)

    def extract_with_yake(
        self,
        text: str,
        top_n: int = 10,
    ) -> List[Tuple[str, float]]:
        """
        Extracts keywords using YAKE algorithm.

        YAKE works by analyzing:
          - How often words appear (frequency)
          - Their position in the text
          - Whether they co-occur with other important words
          - Case (capitalized = likely important)

        Args:
            text:  Text to extract from
            top_n: How many keywords to return

        Returns:
            List of (keyword, score) tuples
            LOWER score = MORE important (YAKE convention)

        Example:
            results = extractor.extract_with_yake(
                "Tesla stock price hits all-time high today"
            )
            → [("Tesla stock", 0.02), ("stock price", 0.04), ...]
        """
        self._load_yake()

        if not self._yake_extractor or not text.strip():
            return []

        try:
            keywords = self._yake_extractor.extract_keywords(
                text[:1000]  # Limit length
            )
            # Return top_n results
            return [(kw, score) for kw, score in keywords[:top_n]
                    if kw.lower() not in STOP_WORDS]

        except Exception as e:
            logger.debug(f"YAKE extraction failed: {e}")
            return []

    def extract_with_keybert(
        self,
        text:  str,
        top_n: int = 8,
    ) -> List[Tuple[str, float]]:
        """
        Extracts keywords using KeyBERT (semantic similarity).

        KeyBERT works by:
          1. Embedding the whole document into a vector
          2. Embedding individual words/phrases
          3. Finding words most similar to the document vector
          4. Using MMR to ensure diversity (no repetition)

        Args:
            text:  Text to extract from
            top_n: How many keywords to return

        Returns:
            List of (keyword, score) tuples
            HIGHER score = MORE relevant

        Example:
            results = extractor.extract_with_keybert(
                "Machine learning models are transforming healthcare"
            )
            → [("machine learning", 0.89), ("healthcare", 0.72), ...]
        """
        self._load_keybert()

        if not self._keybert_model or not text.strip():
            return []

        try:
            keywords = self._keybert_model.extract_keywords(
                text[:1000],
                keyphrase_ngram_range=(1, 2),  # 1-2 word phrases
                stop_words="english",
                use_mmr=True,    # Max Marginal Relevance diversity
                diversity=0.5,   # 0=repetitive, 1=very diverse
                top_n=top_n,
            )
            return [(kw, score) for kw, score in keywords]

        except Exception as e:
            logger.debug(f"KeyBERT extraction failed: {e}")
            return []

    def extract_frequency_based(
        self,
        texts: List[str],
        top_n: int = 20,
        min_length: int = 3,
    ) -> List[Tuple[str, int]]:
        """
        Counts word frequencies across many texts.
        Simple and effective for batch processing.

        Removes stop words, short words, and numbers.

        Args:
            texts:      List of text strings
            top_n:      How many top words to return
            min_length: Minimum word character length

        Returns:
            List of (word, count) tuples, sorted by count

        Example:
            extract_frequency_based([
                "AI is amazing", "AI revolution", "I love AI"
            ])
            → [("AI", 3), ("amazing", 1), ("revolution", 1)]
        """
        word_pattern = re.compile(r"\b[a-zA-Z]{%d,}\b" % min_length)
        counter: Counter = Counter()

        for text in texts:
            words = word_pattern.findall(text.lower())
            filtered = [
                w for w in words
                if w not in STOP_WORDS and len(w) >= min_length
            ]
            counter.update(filtered)

        return counter.most_common(top_n)

    def extract(
        self,
        text:  str,
        top_n: int = 10,
    ) -> List[str]:
        """
        Main extraction function. Combines YAKE + hashtags.
        Returns a clean list of keyword strings.

        Args:
            text:  Raw post text
            top_n: Max keywords to return

        Returns:
            List of keyword strings (no scores)

        Example:
            keywords = extractor.extract(
                "Breaking: OpenAI releases #GPT5 🚀 "
                "This changes everything for #AI developers!"
            )
            → ["openai", "gpt5", "ai", "developers", "#GPT5", "#AI"]
        """
        keywords = set()

        # Always extract hashtags (most reliable signal)
        hashtags = self.extract_hashtags(text)
        keywords.update(ht.lower() for ht in hashtags)

        # YAKE extraction
        yake_results = self.extract_with_yake(text, top_n=top_n)
        for kw, _ in yake_results:
            if len(kw) >= 3 and kw.lower() not in STOP_WORDS:
                keywords.add(kw.lower())

        # If we don't have enough, fall back to frequency method
        if len(keywords) < 3:
            text_lower = text.lower()
            word_pattern = re.compile(r"\b[a-zA-Z]{4,}\b")
            words = word_pattern.findall(text_lower)
            for w in words:
                if w not in STOP_WORDS:
                    keywords.add(w)

        return list(keywords)[:top_n]

    def extract_from_posts(
        self,
        posts: List[dict],
        use_keybert: bool = False,
    ) -> Dict[str, dict]:
        """
        Extracts keywords from a list of posts and
        returns frequency data for each keyword.

        Args:
            posts:      List of post dicts with 'content',
                        'hashtags', 'engagement' fields
            use_keybert: Whether to use KeyBERT (slower, better)

        Returns:
            Dict mapping keyword → keyword data:
            {
              "artificial intelligence": {
                "count": 45,
                "total_engagement": 1200.5,
                "platforms": {"twitter": 30, "reddit": 15},
                "sources": ["yake", "keybert"],
              },
              ...
            }
        """
        keyword_data: Dict[str, dict] = {}

        for post in posts:
            content   = post.get("content", "")
            hashtags  = post.get("hashtags", [])
            platform  = post.get("platform", "unknown")
            likes     = post.get("likes",    0) or 0
            shares    = post.get("shares",   0) or 0
            replies   = post.get("replies",  0) or 0

            engagement = (
                (likes * 1.0) + (shares * 2.0) + (replies * 1.5) + 1
            )

            # Extract keywords from this post
            extracted = self.extract(content)

            # Also add hashtags explicitly
            for ht in hashtags:
                ht_lower = ht.lower()
                if not ht_lower.startswith("#"):
                    ht_lower = "#" + ht_lower
                if ht_lower not in extracted:
                    extracted.append(ht_lower)

            # Optional: use KeyBERT for better extraction
            if use_keybert and len(content) > 50:
                kb_results = self.extract_with_keybert(content, top_n=5)
                for kw, _ in kb_results:
                    if kw.lower() not in extracted:
                        extracted.append(kw.lower())

            # Accumulate keyword data
            for kw in extracted:
                if kw not in keyword_data:
                    keyword_data[kw] = {
                        "count":            0,
                        "total_engagement": 0.0,
                        "platforms":        {},
                        "sources":          set(),
                    }

                keyword_data[kw]["count"] += 1
                keyword_data[kw]["total_engagement"] += engagement

                platforms = keyword_data[kw]["platforms"]
                platforms[platform] = platforms.get(platform, 0) + 1

        # Convert sets to lists for serialization
        for kw in keyword_data:
            keyword_data[kw]["sources"] = list(
                keyword_data[kw]["sources"]
            )

        return keyword_data


# Singleton instance
keyword_extractor = KeywordExtractor()
