"""
sentiment/preprocessor.py
--------------------------
Cleans raw social media text before passing it to AI models.

Why is this needed?
  Raw social media text is messy:
  - "OMG this is 🔥🔥🔥 https://t.co/abc LOL"
  - Emojis confuse the model
  - URLs add noise
  - ALL CAPS, weird spacing etc.

This module standardizes the text so our AI models
can focus on what matters: the actual meaning.
"""

import re
import unicodedata
from typing import List, Dict

# Try to import emoji library (converts 🔥 to ":fire:")
try:
    import emoji
    EMOJI_AVAILABLE = True
except ImportError:
    EMOJI_AVAILABLE = False

# Try to import contractions library (don't → do not)
try:
    import contractions
    CONTRACTIONS_AVAILABLE = True
except ImportError:
    CONTRACTIONS_AVAILABLE = False

from loguru import logger


class TextPreprocessor:
    """
    Cleans and normalizes social media text.

    Usage:
        preprocessor = TextPreprocessor()
        clean_text = preprocessor.clean("OMG this is 🔥 https://t.co/abc")
        # Returns: "oh my god this is fire"
    """

    def __init__(self) -> None:
        """Load a simple slang dictionary for normalization."""
        # Common internet slang → formal equivalents
        # This improves model accuracy
        self.slang_dict: Dict[str, str] = {
            "lol":   "laughing",
            "lmao":  "laughing",
            "omg":   "oh my god",
            "wtf":   "what the heck",
            "ngl":   "not going to lie",
            "imo":   "in my opinion",
            "imho":  "in my humble opinion",
            "tbh":   "to be honest",
            "idk":   "i do not know",
            "irl":   "in real life",
            "smh":   "shaking my head",
            "goat":  "greatest of all time",
            "fwiw":  "for what it is worth",
            "afaik": "as far as i know",
            "brb":   "be right back",
            "gr8":   "great",
            "u":     "you",
            "r":     "are",
            "ur":    "your",
            "b4":    "before",
            "2day":  "today",
            "4ever": "forever",
            "plz":   "please",
            "thx":   "thanks",
            "luv":   "love",
            "w/":    "with",
            "w/o":   "without",
        }
        logger.info("✅ TextPreprocessor initialized")

    def remove_urls(self, text: str) -> str:
        """
        Removes all URLs from text.
        Example: "Check https://google.com now" → "Check  now"
        """
        url_pattern = re.compile(
            r"https?://\S+|www\.\S+",
            re.IGNORECASE
        )
        return url_pattern.sub(" ", text)

    def remove_html_tags(self, text: str) -> str:
        """
        Removes HTML tags that sometimes appear in scraped content.
        Example: "<b>Hello</b> world" → "Hello world"
        """
        html_pattern = re.compile(r"<[^>]+>")
        return html_pattern.sub(" ", text)

    def convert_emojis(self, text: str) -> str:
        """
        Converts emojis to their text description.
        Example: "I love 🍕" → "I love :pizza:"

        If emoji library not installed, just removes emojis.
        """
        if EMOJI_AVAILABLE:
            # demojize converts 🔥 → :fire:
            text = emoji.demojize(text, delimiters=(" ", " "))
            # Replace underscores in emoji descriptions with spaces (e.g. :fire_engine: -> fire engine)
            text = text.replace(":", " ")
        else:
            # Fallback: remove emoji characters using unicode ranges
            emoji_pattern = re.compile(
                "["
                "\U0001F600-\U0001F64F"  # emoticons
                "\U0001F300-\U0001F5FF"  # symbols & pictographs
                "\U0001F680-\U0001F6FF"  # transport & map
                "\U0001F1E0-\U0001F1FF"  # flags
                "\U00002702-\U000027B0"  # dingbats
                "\U000024C2-\U0001F251"  # enclosed characters
                "]+",
                flags=re.UNICODE,
            )
            text = emoji_pattern.sub(" ", text)
        return text

    def expand_contractions(self, text: str) -> str:
        """
        Expands contractions to full words for better understanding.
        Example: "I don't like it" → "I do not like it"
        Example: "She's amazing" → "She is amazing"

        This helps the model understand negations better.
        """
        if CONTRACTIONS_AVAILABLE:
            try:
                return contractions.fix(text)
            except Exception:
                pass
        return text

    def normalize_slang(self, text: str) -> str:
        """
        Replaces common internet slang with formal equivalents.
        Example: "tbh this is gr8" → "to be honest this is great"
        """
        words = text.split()
        normalized: List[str] = []
        for word in words:
            # Check lowercase version against our slang dictionary
            lower = word.lower().strip(".,!?")
            if lower in self.slang_dict:
                normalized.append(self.slang_dict[lower])
            else:
                normalized.append(word)
        return " ".join(normalized)

    def normalize_whitespace(self, text: str) -> str:
        """
        Removes extra spaces, tabs, and newlines.
        Example: "Hello   world\\n\\n!" → "Hello world !"
        """
        # Replace multiple whitespace with single space
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def normalize_unicode(self, text: str) -> str:
        """
        Normalizes Unicode characters to standard form.
        Handles special characters from different keyboards.
        Example: "caf\\u00e9" → "cafe" (after normalization)
        """
        # NFKC normalization handles most special character cases
        # We keep it mild so Arabic/Chinese text still works
        return unicodedata.normalize("NFKC", text)

    def remove_repeated_chars(self, text: str) -> str:
        """
        Reduces excessive repeated characters.
        Example: "AMAZINGGGGG!!!!!!" → "AMAZINGG!!"

        Note: We keep 2 repeats (not 1) because
        "soooo good" still conveys emphasis.
        """
        # Replace 3+ repeated chars with just 2
        return re.sub(r"(.)\1{2,}", r"\1\1", text)

    def is_arabic(self, text: str) -> bool:
        """
        Detects if text contains Arabic characters.
        Arabic text needs special handling (keep RTL, don't lowercase).
        """
        arabic_pattern = re.compile(
            r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]+"
        )
        return bool(arabic_pattern.search(text))

    def clean(self, text: str) -> str:
        """
        Main cleaning function — runs all steps in order.

        Args:
            text: Raw social media text

        Returns:
            Cleaned text ready for AI model input

        Example:
            raw   = "OMG this AI is 🔥🔥🔥!!! https://t.co/abc lmao"
            clean = preprocessor.clean(raw)
            # Returns: "oh my god this AI is fire fire fire laughing"
        """
        if not text or not text.strip():
            return ""

        # Step 1: Normalize Unicode first
        text = self.normalize_unicode(text)

        # Step 2: Remove HTML tags
        text = self.remove_html_tags(text)

        # Step 3: Remove URLs
        text = self.remove_urls(text)

        # Step 4: Convert emojis to text
        text = self.convert_emojis(text)

        # Step 5: Expand contractions (only for non-Arabic text)
        if not self.is_arabic(text):
            text = self.expand_contractions(text)

        # Step 6: Normalize slang
        text = self.normalize_slang(text)

        # Step 7: Reduce repeated characters
        text = self.remove_repeated_chars(text)

        # Step 8: Clean up whitespace
        text = self.normalize_whitespace(text)

        # Step 9: Lowercase only for non-Arabic text
        # (Arabic has no case distinction)
        if not self.is_arabic(text):
            text = text.lower()

        return text

    def clean_batch(self, texts: List[str]) -> List[str]:
        """
        Cleans a list of texts at once.

        Args:
            texts: List of raw text strings

        Returns:
            List of cleaned text strings
        """
        cleaned: List[str] = []
        for text in texts:
            try:
                cleaned.append(self.clean(text))
            except Exception as e:
                logger.warning(f"Failed to clean text: {e}")
                cleaned.append(text)  # Return original if cleaning fails
        return cleaned


# Module-level singleton — create once, reuse everywhere
preprocessor = TextPreprocessor()

__all__ = ["TextPreprocessor", "preprocessor"]
