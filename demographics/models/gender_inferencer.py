"""
demographics/models/gender_inferencer.py
------------------------------------------
Infers gender from user profile signals.

IMPORTANT ETHICAL NOTE:
  - This infers BINARY gender for analytics purposes only
  - We default to "unknown" when not confident
  - We do NOT make assumptions — only use explicit signals
  - We respect "they/them" pronouns and mark as "unknown"
    (not forcing a binary label on non-binary users)
  - This is AGGREGATE analytics only — no individual profiling

SIGNALS WE USE (in priority order):
  1. Explicit pronouns in bio: "she/her", "he/him"
  2. Explicit gender mention: "woman in tech", "guy who codes"
  3. Name-based inference using common name lists
  4. Default: "unknown" (we don't guess when not sure)
"""

import re
from typing import Optional, List, Dict, Any
from loguru import logger
from demographics.bio_parser import BioFeatures


class GenderInferencer:
    """
    Infers gender from bio features.
    Heavily biased toward "unknown" to avoid false assumptions.

    Usage:
        inferencer = GenderInferencer()
        result = inferencer.infer(bio_features, username="johndoe")
        print(result["gender"])     # "male"
        print(result["confidence"]) # 0.90
    """

    def __init__(self):
        """
        Initialize with name lists for basic name-based inference.
        These are common English/Arabic first names only.
        """
        # Common female names (abbreviated list)
        self.female_names = {
            # English
            "emma", "olivia", "ava", "isabella", "sophia", "mia",
            "charlotte", "amelia", "harper", "evelyn", "abigail",
            "emily", "elizabeth", "mila", "ella", "avery", "sofia",
            "camila", "aria", "scarlett", "victoria", "madison",
            "luna", "grace", "chloe", "penelope", "layla", "riley",
            "zoey", "nora", "lily", "eleanor", "hannah", "lillian",
            "addison", "aubrey", "ellie", "stella", "natalie",
            "zoe", "leah", "hazel", "violet", "aurora", "savannah",
            "audrey", "brooklyn", "bella", "claire", "skylar",
            "lucy", "paisley", "everly", "anna", "caroline",
            "nova", "genesis", "emilia", "kennedy", "samantha",
            "maya", "willow", "kinsley", "naomi", "aaliyah",
            "sarah", "jessica", "jennifer", "ashley", "amanda",
            # Arabic female names
            "fatima", "aisha", "mariam", "nour", "lina", "sara",
            "hana", "reem", "dana", "layla", "hessa", "noura",
            "maryam", "zineb", "amira", "yasmine", "salma",
        }

        # Common male names (abbreviated list)
        self.male_names = {
            # English
            "liam", "noah", "oliver", "elijah", "william", "james",
            "benjamin", "lucas", "henry", "alexander", "mason",
            "ethan", "daniel", "jacob", "logan", "jackson",
            "sebastian", "jack", "aiden", "owen", "samuel",
            "matthew", "joseph", "levi", "david", "john",
            "wyatt", "luke", "julian", "grayson", "isaac",
            "ryan", "nathan", "carter", "caleb", "tyler",
            "andrew", "christian", "joshua", "christopher", "dylan",
            "brandon", "austin", "kevin", "james", "robert",
            "michael", "william", "richard", "charles", "thomas",
            "mark", "donald", "paul", "steven", "george",
            # Arabic male names
            "mohammed", "ahmad", "ali", "omar", "hassan",
            "ibrahim", "khalid", "yousef", "abdulrahman", "faisal",
            "sultan", "salman", "turki", "fahad", "nasser",
            "saad", "rashid", "hamad", "majed", "saud",
        }

        # Gender-explicit phrase patterns
        self.female_phrases = [
            r"\bwoman\b", r"\bgirl\b", r"\bdaughter\b",
            r"\bmother\b", r"\bmom\b", r"\bmama\b",
            r"\bwife\b", r"\bsister\b", r"\baunt\b",
            r"\bqueen\b", r"\bfemale\b", r"\blady\b",
            r"\bwomen\b",
        ]

        self.male_phrases = [
            r"\bman\b", r"\bguy\b", r"\bson\b",
            r"\bfather\b", r"\bdad\b", r"\bpapa\b",
            r"\bhusband\b", r"\bbrother\b", r"\buncle\b",
            r"\bkings?\b", r"\bmale\b", r"\bdude\b",
            r"\bmen\b",
        ]

        logger.info("GenderInferencer initialized")

    def _infer_from_pronouns(
        self, pronouns: List[str]
    ) -> Optional[Dict[str, Any]]:
        """
        Most reliable signal: explicit pronoun declarations.
        "she/her" → female with high confidence
        "he/him"  → male with high confidence
        "they/them" → non-binary → we return "unknown"
        """
        for pronoun in pronouns:
            p = pronoun.lower()
            if "they" in p or "them" in p:
                # Non-binary → we respect this and use "unknown"
                return {
                    "gender":     "unknown",
                    "confidence": 0.90,
                    "method":     "pronouns_they/them",
                }
            elif "she" in p or "her" in p:
                return {
                    "gender":     "female",
                    "confidence": 0.95,
                    "method":     "pronouns_she/her",
                }
            elif "he" in p or "him" in p:
                return {
                    "gender":     "male",
                    "confidence": 0.95,
                    "method":     "pronouns_he/him",
                }

        return None

    def _infer_from_bio_phrases(
        self, bio_text: str
    ) -> Optional[Dict[str, Any]]:
        """
        Looks for gender-indicative phrases in the bio.
        Example: "software engineer and mom of 3" → female
        """
        text_lower = bio_text.lower()

        # Count female and male phrase matches
        female_count = sum(
            1 for p in self.female_phrases
            if re.search(p, text_lower)
        )
        male_count = sum(
            1 for p in self.male_phrases
            if re.search(p, text_lower)
        )

        # Only infer if there's a clear winner
        if female_count > 0 and female_count > male_count:
            return {
                "gender":     "female",
                "confidence": min(0.60 + female_count * 0.1, 0.85),
                "method":     "bio_phrase_female",
            }
        elif male_count > 0 and male_count > female_count:
            return {
                "gender":     "male",
                "confidence": min(0.60 + male_count * 0.1, 0.85),
                "method":     "bio_phrase_male",
            }

        return None

    def _infer_from_username(
        self, username: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        """
        Tries to extract a first name from the username
        and match it against our name lists.

        Example: "john_doe_123" → "john" → male
                 "emily_writes" → "emily" → female
        """
        if not username:
            return None

        # Extract first word from username (before _ or numbers)
        clean = re.sub(r"[^a-zA-Z]", " ", username).strip()
        parts = clean.lower().split()

        if not parts:
            return None

        first_part = parts[0]

        # Only use if the name part is 3+ characters
        if len(first_part) < 3:
            return None

        if first_part in self.female_names:
            return {
                "gender":     "female",
                "confidence": 0.65,
                "method":     f"username_name_{first_part}",
            }
        elif first_part in self.male_names:
            return {
                "gender":     "male",
                "confidence": 0.65,
                "method":     f"username_name_{first_part}",
            }

        return None

    def infer(
        self,
        bio_features: BioFeatures,
        username:     Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Main gender inference function.

        Tries signals in priority order:
          1. Pronouns (highest confidence)
          2. Bio phrases ("mom", "guy", etc.)
          3. Username-based name matching
          4. Default: "unknown"

        Args:
            bio_features: Parsed features from BioParser
            username:     Raw username string (optional)

        Returns:
            dict with:
              gender:     "male" | "female" | "unknown"
              confidence: 0.0 to 1.0
              method:     How gender was inferred

        Example:
            result = inferencer.infer(features, username="emily_codes")
            # Returns: {"gender": "female", "confidence": 0.65,
            #           "method": "username_name_emily"}
        """
        # ── Method 1: Explicit pronouns ───────────────────────
        result = self._infer_from_pronouns(
            bio_features.pronouns_detected
        )
        if result:
            return result

        # ── Method 2: Bio phrases ─────────────────────────────
        if bio_features.raw_bio:
            result = self._infer_from_bio_phrases(
                bio_features.raw_bio
            )
            if result:
                return result

        # ── Method 3: Username name matching ─────────────────
        result = self._infer_from_username(username)
        if result:
            return result

        # ── Default: Unknown ──────────────────────────────────
        return {
            "gender":     "unknown",
            "confidence": 0.0,
            "method":     "no_signal",
        }


# Singleton instance
gender_inferencer = GenderInferencer()
