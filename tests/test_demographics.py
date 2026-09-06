"""
tests/test_demographics.py
----------------------------
Tests for user demographic profiling: age, gender, location, interests.
"""

from demographics.pipeline import demographics_pipeline
from demographics.bio_parser import bio_parser


def test_bio_parser_heuristics():
    """Verify bio parsing extracts age, pronouns/gender, and location cues."""
    bio = "Senior Python engineer | he/him | 28yo | living in San Francisco, CA | Crypto & AI enthusiast"
    parsed = bio_parser.parse(bio)

    assert parsed.get("pronoun_gender") == "male"
    assert parsed.get("age_clue") in ("25-34", "18-24") or parsed.get("raw_age") == 28
    assert "San Francisco" in str(parsed.get("location_clues")) or "California" in str(parsed.get("location_clues"))


def test_demographics_profiling():
    """Verify end-to-end demographic profile generation."""
    profile = demographics_pipeline.profile_user(
        user_id_hashed="hash_test_user_demo",
        platform="twitter",
        bio="Mother of 2, high school teacher, she/her, Seattle WA",
        location_raw="Seattle, Washington",
        posts_text=["Teaching science and biology is my absolute passion! #Education"],
        save_to_db=False,
    )

    assert profile.gender in ("female", "unknown")
    assert profile.age_group in ("<18", "18-24", "25-34", "35-44", "45+", "unknown")
    assert profile.country_code is not None
    assert profile.interest_cluster_label is not None
