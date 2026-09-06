"""
demographics/models/age_inferencer.py
----------------------------------------
Infers the age group of a user from their profile signals.

IMPORTANT: This is INFERENCE (educated guessing), NOT fact.
We never ask users for their age — we estimate from clues.

AGE GROUPS WE USE:
  "<18"   → under 18 (teenager)
  "18-24" → young adult
  "25-34" → adult
  "35-44" → mid-career adult
  "45+"   → senior adult
  "unknown" → not enough signals

HOW WE INFER AGE:
  1. Birth year mentioned → calculate age
  2. Graduation year      → estimate age from education level
  3. Career signals       → "intern"=young, "retired"=older
  4. Generational keywords → "Gen Z", "millennial", "boomer"
  5. Writing style        → emoji usage, slang patterns
  6. Account creation date → older accounts = older users

WHY THIS MATTERS FOR ANALYTICS:
  Knowing that 65% of your audience is 18-24 helps you
  understand how to interpret their content and sentiment.
"""

import re
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from loguru import logger
from demographics.bio_parser import BioFeatures


# Graduation year → education level → age estimate
# If someone graduated in 2020 with undergrad, they're ~22 in 2022
GRAD_YEAR_AGE_OFFSET = {
    "high_school":   18,  # Graduated high school → about 18
    "undergraduate": 22,  # Graduated undergrad → about 22
    "masters":       24,  # Masters → about 24
    "phd":           28,  # PhD → about 28-30
}

# Current year for age calculations
CURRENT_YEAR = datetime.now(timezone.utc).year


class AgeInferencer:
    """
    Infers age group from bio features and profile signals.

    Usage:
        inferencer = AgeInferencer()
        result = inferencer.infer(bio_features, account_created_at)
        print(result["age_group"])    # "25-34"
        print(result["confidence"])   # 0.72
    """

    def __init__(self):
        """No model to load — this is purely rule-based."""
        logger.info("AgeInferencer initialized (rule-based)")

    def _age_to_group(self, age: int) -> str:
        """
        Converts a numeric age to our age group labels.

        Example:
            _age_to_group(22) → "18-24"
            _age_to_group(31) → "25-34"
            _age_to_group(50) → "45+"
        """
        if age < 18:
            return "<18"
        elif age <= 24:
            return "18-24"
        elif age <= 34:
            return "25-34"
        elif age <= 44:
            return "35-44"
        else:
            return "45+"

    def _infer_from_birth_year(
        self, signals: List[str]
    ) -> Optional[Dict[str, Any]]:
        """
        Finds a birth year in signals and calculates age.

        Example signal: "1995" → age = 2024 - 1995 = 29 → "25-34"
        """
        for signal in signals:
            # Look for 4-digit years between 1950 and 2010
            years = re.findall(r"\b(19[5-9]\d|200\d|201[0-5])\b", signal)
            for year_str in years:
                year = int(year_str)
                age  = CURRENT_YEAR - year
                if 10 <= age <= 80:  # Reasonable age range
                    return {
                        "age_group":  self._age_to_group(age),
                        "confidence": 0.85,
                        "method":     f"birth_year_{year}",
                    }
        return None

    def _infer_from_graduation_year(
        self, signals: List[str]
    ) -> Optional[Dict[str, Any]]:
        """
        Estimates age from graduation year signals.

        Example: "class of 2020" → undergrad 2020 → age ~26 in 2024
        """
        for signal in signals:
            # Look for graduation year pattern
            grad_years = re.findall(r"\b(20[0-2]\d)\b", signal)
            for year_str in grad_years:
                year = int(year_str)
                # Assume undergrad graduation (most common)
                estimated_age = (CURRENT_YEAR - year) + 22
                if 18 <= estimated_age <= 75:
                    return {
                        "age_group":  self._age_to_group(estimated_age),
                        "confidence": 0.65,  # Less confident than birth year
                        "method":     f"grad_year_{year}",
                    }
        return None

    def _infer_from_generation_keywords(
        self, signals: List[str], bio_text: str
    ) -> Optional[Dict[str, Any]]:
        """
        Maps generational keywords to age groups.

        "Gen Z" / "Zoomer"   → 18-24 (born 1997-2012)
        "Millennial"         → 25-40 (born 1981-1996)
        "Gen X"              → 40-55 (born 1965-1980)
        "Boomer"             → 55+   (born 1946-1964)
        """
        text_lower = bio_text.lower()

        generation_map = {
            # Gen Z markers
            "gen z":      ("18-24", 0.75),
            "genz":       ("18-24", 0.75),
            "zoomer":     ("18-24", 0.75),
            # Millennial markers
            "millennial": ("25-34", 0.75),
            "gen y":      ("25-34", 0.70),
            # Gen X markers
            "gen x":      ("35-44", 0.70),
            "genx":       ("35-44", 0.70),
            # Boomer markers
            "boomer":     ("45+",   0.70),
            "baby boomer":("45+",   0.75),
        }

        for keyword, (age_group, confidence) in generation_map.items():
            if keyword in text_lower:
                return {
                    "age_group":  age_group,
                    "confidence": confidence,
                    "method":     f"generation_keyword_{keyword}",
                }

        # Check signals list too
        for signal in signals:
            signal_lower = signal.lower()
            for keyword, (age_group, confidence) in generation_map.items():
                if keyword in signal_lower:
                    return {
                        "age_group":  age_group,
                        "confidence": confidence,
                        "method":     f"generation_signal_{keyword}",
                    }

        return None

    def _infer_from_career_stage(
        self, occupation_keywords: List[str]
    ) -> Optional[Dict[str, Any]]:
        """
        Estimates age from career stage keywords.

        "student" / "intern" → likely younger (18-24)
        "senior engineer" / "director" → likely older (30+)
        "retired" → 45+
        """
        career_stage_map = {
            # Young/early career
            "student":      ("<18",   0.50),  # Could be any age
            "intern":       ("18-24", 0.65),
            "undergraduate":("18-24", 0.75),
            "grad student": ("22-28", 0.70),
            "phd student":  ("25-34", 0.70),
            # Mid career (doesn't tell us much)
            "engineer":     ("25-34", 0.40),
            "developer":    ("25-34", 0.40),
            "manager":      ("30-44", 0.45),
            # Senior career
            "director":     ("35-44", 0.55),
            "ceo":          ("35-44", 0.55),
            "founder":      ("25-44", 0.40),
            "professor":    ("35-44", 0.60),
            # End of career
            "retired":      ("45+",   0.80),
            "veteran":      ("35+",   0.55),
        }

        best_match = None
        best_confidence = 0.0

        for keyword in occupation_keywords:
            keyword_lower = keyword.lower()
            for career_key, (age_range, confidence) in career_stage_map.items():
                if career_key in keyword_lower:
                    if confidence > best_confidence:
                        best_confidence = confidence
                        best_match = {
                            "age_group":  age_range,
                            "confidence": confidence,
                            "method":     f"career_{career_key}",
                        }

        return best_match

    def _infer_from_account_age(
        self, account_created_at: Optional[datetime]
    ) -> Optional[Dict[str, Any]]:
        """
        Uses account creation date as a weak age signal.

        Very old accounts (2006-2010) → user was likely an adult
        then → they are probably older now.

        This is a weak signal used only as a last resort.
        """
        if not account_created_at:
            return None

        # Make naive if needed for diff calculation
        if account_created_at.tzinfo is not None:
            now = datetime.now(timezone.utc)
        else:
            now = datetime.utcnow()

        account_age_years = (now - account_created_at).days / 365.25

        # Very old account (10+ years) → user was likely adult
        # when they signed up → probably 30+ now
        if account_age_years >= 12:
            return {
                "age_group":  "35-44",
                "confidence": 0.30,  # Very weak signal
                "method":     "old_account",
            }
        elif account_age_years >= 8:
            return {
                "age_group":  "25-34",
                "confidence": 0.25,
                "method":     "mature_account",
            }

        return None

    def infer(
        self,
        bio_features:       BioFeatures,
        account_created_at: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Main inference function. Tries all methods in priority order
        and returns the result from the most reliable signal.

        Priority order (highest to lowest confidence):
          1. Birth year explicit mention (most reliable)
          2. Graduation year
          3. Generational keywords
          4. Career stage
          5. Account age (least reliable)

        Args:
            bio_features:       Parsed bio features from BioParser
            account_created_at: When the user created their account

        Returns:
            dict with:
              age_group:  "<18"|"18-24"|"25-34"|"35-44"|"45+"|"unknown"
              confidence: 0.0 to 1.0
              method:     How we inferred the age (for debugging)

        Example:
            result = inferencer.infer(bio_features)
            # Returns: {"age_group": "25-34", "confidence": 0.85,
            #           "method": "birth_year_1992"}
        """
        signals      = bio_features.age_signals
        bio_text     = bio_features.raw_bio
        occupations  = bio_features.occupation_keywords

        # ── Try methods in priority order ─────────────────────

        # Method 1: Direct birth year (most accurate)
        result = self._infer_from_birth_year(signals)
        if result and result["confidence"] >= 0.80:
            logger.debug(f"Age inferred from birth year: {result}")
            return result

        # Method 2: Graduation year
        result = self._infer_from_graduation_year(signals)
        if result and result["confidence"] >= 0.60:
            logger.debug(f"Age inferred from grad year: {result}")
            return result

        # Method 3: Generational keywords
        result = self._infer_from_generation_keywords(
            signals, bio_text
        )
        if result:
            logger.debug(f"Age inferred from generation: {result}")
            return result

        # Method 4: Career stage
        result = self._infer_from_career_stage(occupations)
        if result and result["confidence"] >= 0.55:
            logger.debug(f"Age inferred from career: {result}")
            return result

        # Method 5: Account age (weakest signal)
        result = self._infer_from_account_age(account_created_at)
        if result:
            logger.debug(f"Age inferred from account age: {result}")
            return result

        # No signals found → unknown
        logger.debug("Age: insufficient signals → unknown")
        return {
            "age_group":  "unknown",
            "confidence": 0.0,
            "method":     "no_signal",
        }


# Singleton instance
age_inferencer = AgeInferencer()
