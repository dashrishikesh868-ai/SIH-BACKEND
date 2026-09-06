"""
demographics/bio_parser.py
---------------------------
Extracts useful demographic signals from user profile bios
using Natural Language Processing (NLP).

A "bio" is the short description users write on their profiles:
  Example Twitter bio:
    "Software Engineer at Google 🚀 | Tech blogger | he/him | NYC"

From this, we can infer:
  - Occupation:  "Software Engineer"
  - Employer:    "Google"
  - Interests:   "Tech blogger"
  - Gender hint: "he/him"
  - Location:    "NYC"

TOOL USED: spaCy
  spaCy is an NLP library that can identify "named entities"
  (people, places, organizations) in text.
  We use the small English model: en_core_web_sm
"""

import re
from typing import List, Optional, Dict, Tuple
from loguru import logger
from dataclasses import dataclass, field

# Try to import spaCy
try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False
    logger.warning(
        "spaCy not installed. Run: pip install spacy && "
        "python -m spacy download en_core_web_sm"
    )


@dataclass
class BioFeatures:
    """
    Stores all features extracted from a user bio.
    Uses Python dataclass for clean, typed structure.
    """
    raw_bio:              str            = ""
    # Named entities found (companies, places, people)
    organizations:        List[str]      = field(default_factory=list)
    locations_mentioned:  List[str]      = field(default_factory=list)
    # Job/career keywords found in bio
    occupation_keywords:  List[str]      = field(default_factory=list)
    # Hobby/interest keywords found in bio
    interest_keywords:    List[str]      = field(default_factory=list)
    # Pronouns detected (for gender inference)
    pronouns_detected:    List[str]      = field(default_factory=list)
    # Age signals found
    age_signals:          List[str]      = field(default_factory=list)
    # Languages mentioned or detected in bio
    languages_mentioned:  List[str]      = field(default_factory=list)
    # All extracted keywords combined
    all_keywords:         List[str]      = field(default_factory=list)


class BioParser:
    """
    Parses social media profile bios to extract
    demographic signals using spaCy NLP.

    Usage:
        parser = BioParser()
        features = parser.parse("Software engineer | he/him | NYC 🗽")
        print(features.occupation_keywords)  # ["software engineer"]
        print(features.pronouns_detected)    # ["he/him"]
        print(features.locations_mentioned)  # ["NYC"]
    """

    def __init__(self):
        """Load spaCy model — small English model is sufficient."""
        self._nlp = None

        # ── Occupation keyword lists ─────────────────────────
        # When these words appear in a bio, we infer occupation
        self.occupation_keywords = {
            # Tech
            "engineer", "developer", "programmer", "coder",
            "software", "hardware", "data scientist", "analyst",
            "designer", "architect", "devops", "sysadmin",
            "cybersecurity", "ai researcher", "ml engineer",
            "full stack", "frontend", "backend", "web developer",
            "mobile developer", "ios developer", "android developer",
            # Business
            "ceo", "cto", "cfo", "founder", "co-founder",
            "entrepreneur", "startup", "manager", "director",
            "consultant", "executive", "president", "vp",
            # Creative
            "writer", "journalist", "blogger", "author",
            "photographer", "videographer", "filmmaker",
            "artist", "illustrator", "animator", "musician",
            "content creator", "youtuber", "streamer",
            # Healthcare
            "doctor", "physician", "nurse", "pharmacist",
            "surgeon", "therapist", "psychologist", "dentist",
            "veterinarian", "researcher", "scientist",
            # Education
            "student", "professor", "teacher", "lecturer",
            "phd", "undergraduate", "graduate", "intern",
            "researcher", "academic",
            # Finance
            "trader", "investor", "banker", "accountant",
            "economist", "financial advisor", "crypto",
            # Legal
            "lawyer", "attorney", "legal", "advocate",
            # Sports/Fitness
            "athlete", "coach", "trainer", "fitness",
            "footballer", "basketball", "runner",
        }

        # ── Interest keyword lists ───────────────────────────
        self.interest_keywords = {
            "technology", "tech", "ai", "crypto", "blockchain",
            "gaming", "gamer", "esports", "anime", "manga",
            "music", "photography", "travel", "foodie", "cooking",
            "fitness", "gym", "yoga", "meditation", "wellness",
            "politics", "news", "science", "philosophy",
            "books", "reading", "film", "movies", "tv shows",
            "fashion", "style", "beauty", "skincare",
            "nature", "environment", "sustainability", "climate",
            "sports", "football", "basketball", "tennis",
            "art", "design", "architecture", "photography",
            "investing", "stocks", "finance", "economics",
            "family", "parenting", "education", "teaching",
            "mental health", "psychology", "self-improvement",
        }

        # ── Pronoun patterns for gender signals ──────────────
        self.pronoun_patterns = [
            r"\bhe[/|]him\b",
            r"\bshe[/|]her\b",
            r"\bthey[/|]them\b",
            r"\bhe/him/his\b",
            r"\bshe/her/hers\b",
        ]

        # ── Age signal patterns ──────────────────────────────
        self.age_patterns = [
            # Birth year: "born in 1990", "b. 1985"
            r"\bborn\s+in\s+(\d{4})\b",
            r"\bb\.\s*(\d{4})\b",
            # Class year: "class of 2020", "grad 2018"
            r"\bclass\s+of\s+(\d{4})\b",
            r"\bgrad(?:uated)?\s+(?:in\s+)?(\d{4})\b",
            # Age directly: "24 y/o", "age 30"
            r"\b(\d{2})\s*y(?:ears?)?(?:\s*old|/o)\b",
            r"\bage\s+(\d{2})\b",
            # Generational markers
            r"\b(millennial|gen\s*z|gen\s*x|boomer|zoomer)\b",
            # Student/Grad markers
            r"\b(student|undergraduate|grad\s*student|phd\s*student)\b",
            r"\b(retired|senior)\b",
        ]

        logger.info("BioParser initialized")

    def _load_spacy(self) -> None:
        """Load spaCy model on first use (lazy loading)."""
        if self._nlp is not None:
            return

        if not SPACY_AVAILABLE:
            return

        try:
            # Load small English model
            self._nlp = spacy.load("en_core_web_sm")
            logger.success("✅ spaCy model loaded")
        except OSError:
            logger.warning(
                "spaCy model 'en_core_web_sm' not found.\n"
                "Run: python -m spacy download en_core_web_sm\n"
                "Falling back to pattern-based parsing only."
            )
            self._nlp = None

    def extract_pronouns(self, text: str) -> List[str]:
        """
        Finds pronoun declarations in bio text.
        Example: "she/her" → ["she/her"]
                 "he | him" → ["he/him"]
        """
        found = []
        text_lower = text.lower()

        for pattern in self.pronoun_patterns:
            matches = re.findall(pattern, text_lower)
            found.extend(matches)

        # Also check for simpler pronoun mentions
        if "he/him" in text_lower or "(he)" in text_lower:
            if "he/him" not in found:
                found.append("he/him")
        if "she/her" in text_lower or "(she)" in text_lower:
            if "she/her" not in found:
                found.append("she/her")
        if "they/them" in text_lower:
            if "they/them" not in found:
                found.append("they/them")

        return list(set(found))

    def extract_age_signals(self, text: str) -> List[str]:
        """
        Finds age-related clues in bio text.

        Example: "Class of 2015 grad | 28 y/o"
        Returns: ["class_of_2015", "age_28"]
        """
        signals = []
        text_lower = text.lower()

        for pattern in self.age_patterns:
            matches = re.findall(pattern, text_lower, re.IGNORECASE)
            for match in matches:
                if match:
                    signals.append(str(match).strip())

        return list(set(signals))

    def extract_occupation_interests(
        self, text: str
    ) -> Tuple[List[str], List[str]]:
        """
        Finds occupation and interest keywords in bio text.

        Returns:
            Tuple of (occupation_list, interest_list)

        Example:
            bio = "Software engineer | tech blogger | gaming 🎮"
            occupations, interests = extract_occupation_interests(bio)
            # occupations = ["software engineer", "engineer"]
            # interests   = ["gaming", "tech"]
        """
        text_lower = text.lower()
        found_occupations = []
        found_interests   = []

        # Check for each occupation keyword
        for keyword in self.occupation_keywords:
            if keyword in text_lower:
                found_occupations.append(keyword)

        # Check for each interest keyword
        for keyword in self.interest_keywords:
            if keyword in text_lower:
                found_interests.append(keyword)

        return found_occupations, found_interests

    def extract_languages(self, text: str) -> List[str]:
        """
        Detects language mentions in bio.
        Example: "🇸🇦 Arabic/English" → ["arabic", "english"]
        """
        language_keywords = {
            "english", "arabic", "spanish", "french", "german",
            "portuguese", "chinese", "japanese", "korean",
            "hindi", "urdu", "turkish", "persian", "russian",
            "italian", "dutch", "swedish", "norwegian",
        }
        text_lower = text.lower()
        found = [lang for lang in language_keywords
                 if lang in text_lower]
        return found

    def parse(self, bio_text: str) -> BioFeatures:
        """
        Main function — parses a full bio string.

        Args:
            bio_text: Raw profile bio text

        Returns:
            BioFeatures dataclass with all extracted signals

        Example:
            features = parser.parse(
                "ML Engineer @OpenAI | PhD CS | he/him | "
                "SF Bay Area | Tech & Science enthusiast"
            )
            features.occupation_keywords  # ["engineer", "phd"]
            features.pronouns_detected    # ["he/him"]
            features.locations_mentioned  # ["SF Bay Area"]
            features.interest_keywords    # ["tech", "science"]
        """
        if not bio_text or not bio_text.strip():
            return BioFeatures(raw_bio="")

        features = BioFeatures(raw_bio=bio_text)

        # ── Step 1: Load spaCy (lazy) ─────────────────────────
        self._load_spacy()

        # ── Step 2: spaCy Named Entity Recognition ────────────
        if self._nlp:
            try:
                doc = self._nlp(bio_text[:500])  # Limit length
                for ent in doc.ents:
                    if ent.label_ == "ORG":
                        features.organizations.append(ent.text)
                    elif ent.label_ in ("GPE", "LOC"):
                        features.locations_mentioned.append(ent.text)
            except Exception as e:
                logger.warning(f"spaCy NER failed: {e}")

        # ── Step 3: Pattern-based extraction ──────────────────
        features.pronouns_detected = self.extract_pronouns(bio_text)
        features.age_signals       = self.extract_age_signals(bio_text)
        features.languages_mentioned = self.extract_languages(bio_text)

        occ, interests = self.extract_occupation_interests(bio_text)
        features.occupation_keywords = occ
        features.interest_keywords   = interests

        # ── Step 4: Build combined keyword list ───────────────
        features.all_keywords = list(set(
            features.occupation_keywords +
            features.interest_keywords +
            features.organizations[:3]  # Top 3 orgs only
        ))

        logger.debug(
            f"Bio parsed → "
            f"occupations={features.occupation_keywords[:2]}, "
            f"interests={features.interest_keywords[:3]}, "
            f"pronouns={features.pronouns_detected}"
        )

        return features

    def parse_batch(
        self, bio_texts: List[str]
    ) -> List[BioFeatures]:
        """
        Parse multiple bios at once.
        """
        return [self.parse(bio) for bio in bio_texts]


# Module-level singleton
bio_parser = BioParser()
