"""
tests/test_demographics.py
----------------------------
Tests for the demographic profiling pipeline.
"""

import pytest
from demographics.bio_parser import BioParser
from demographics.models.age_inferencer import AgeInferencer
from demographics.models.gender_inferencer import GenderInferencer
from demographics.models.location_resolver import LocationResolver


class TestBioParser:
    """Tests for the bio text parser."""

    def setup_method(self):
        self.parser = BioParser()

    def test_extract_pronouns_she_her(self):
        bio      = "Software Engineer | she/her | NYC"
        features = self.parser.parse(bio)
        assert "she/her" in features.pronouns_detected

    def test_extract_pronouns_he_him(self):
        bio      = "Data Scientist | he/him | London"
        features = self.parser.parse(bio)
        assert "he/him" in features.pronouns_detected

    def test_extract_occupation_keywords(self):
        bio      = "Senior Software Engineer at Google"
        features = self.parser.parse(bio)
        assert any("engineer" in kw or "software" in kw
                   for kw in features.occupation_keywords)

    def test_extract_interest_keywords(self):
        bio      = "Tech enthusiast | crypto trader | gaming fan"
        features = self.parser.parse(bio)
        assert len(features.interest_keywords) > 0

    def test_extract_age_signal_birth_year(self):
        bio      = "Developer | born in 1992 | NYC"
        features = self.parser.parse(bio)
        assert any("1992" in signal
                   for signal in features.age_signals)

    def test_extract_languages(self):
        bio      = "Arabic/English speaker | Dubai"
        features = self.parser.parse(bio)
        assert "arabic" in features.languages_mentioned or \
               "english" in features.languages_mentioned

    def test_empty_bio_returns_empty_features(self):
        features = self.parser.parse("")
        assert features.raw_bio           == ""
        assert features.occupation_keywords == []
        assert features.interest_keywords   == []

    def test_parse_returns_bio_features(self):
        from demographics.bio_parser import BioFeatures
        features = self.parser.parse("Engineer | NYC")
        assert isinstance(features, BioFeatures)


class TestAgeInferencer:
    """Tests for age group inference."""

    def setup_method(self):
        self.inferencer = AgeInferencer()

    def test_age_to_group_under_18(self):
        assert self.inferencer._age_to_group(15) == "<18"

    def test_age_to_group_young_adult(self):
        assert self.inferencer._age_to_group(21) == "18-24"

    def test_age_to_group_adult(self):
        assert self.inferencer._age_to_group(30) == "25-34"

    def test_age_to_group_senior(self):
        assert self.inferencer._age_to_group(50) == "45+"

    def test_infer_from_gen_z_keyword(self):
        from demographics.bio_parser import BioFeatures
        features         = BioFeatures(raw_bio="Gen Z developer")
        features.age_signals = ["gen z"]
        result = self.inferencer.infer(features)
        assert result["age_group"]  == "18-24"
        assert result["confidence"] >  0.0

    def test_infer_from_millennial_keyword(self):
        from demographics.bio_parser import BioFeatures
        features             = BioFeatures(raw_bio="Proud millennial")
        features.age_signals = ["millennial"]
        result = self.inferencer.infer(features)
        assert result["age_group"] == "25-34"

    def test_infer_from_retired_career(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(raw_bio="Retired engineer")
        features.occupation_keywords = ["retired"]
        result = self.inferencer.infer(features)
        assert result["age_group"] == "45+"

    def test_no_signals_returns_unknown(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(raw_bio="I like things")
        result   = self.inferencer.infer(features)
        assert result["age_group"] == "unknown"


class TestGenderInferencer:
    """Tests for gender inference."""

    def setup_method(self):
        self.inferencer = GenderInferencer()

    def test_infer_female_from_pronouns(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(raw_bio="Engineer | she/her")
        features.pronouns_detected = ["she/her"]
        result = self.inferencer.infer(features)
        assert result["gender"]     == "female"
        assert result["confidence"] >= 0.9

    def test_infer_male_from_pronouns(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(raw_bio="Developer | he/him")
        features.pronouns_detected = ["he/him"]
        result = self.inferencer.infer(features)
        assert result["gender"]     == "male"
        assert result["confidence"] >= 0.9

    def test_nonbinary_returns_unknown(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(raw_bio="they/them | designer")
        features.pronouns_detected = ["they/them"]
        result = self.inferencer.infer(features)
        assert result["gender"] == "unknown"

    def test_female_from_bio_phrase(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(
            raw_bio="Software engineer and proud mother of two"
        )
        result = self.inferencer.infer(features)
        assert result["gender"] == "female"

    def test_no_signals_returns_unknown(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(raw_bio="Software developer")
        result   = self.inferencer.infer(features)
        assert result["gender"] == "unknown"

    def test_female_name_from_username(self):
        from demographics.bio_parser import BioFeatures
        features = BioFeatures(raw_bio="")
        result   = self.inferencer.infer(
            features, username="emma_codes"
        )
        assert result["gender"] == "female"


class TestLocationResolver:
    """Tests for location string resolution."""

    def setup_method(self):
        self.resolver = LocationResolver()

    def test_resolve_nyc(self):
        result = self.resolver.resolve("NYC")
        assert result["country"]      == "United States"
        assert result["country_code"] == "US"
        assert result["city"]         == "New York"

    def test_resolve_london(self):
        result = self.resolver.resolve("London")
        assert result["country"]      == "United Kingdom"
        assert result["country_code"] == "GB"

    def test_resolve_riyadh(self):
        result = self.resolver.resolve("Riyadh")
        assert result["country"]      == "Saudi Arabia"
        assert result["country_code"] == "SA"

    def test_resolve_arabic_riyadh(self):
        result = self.resolver.resolve("الرياض")
        assert result["country"] == "Saudi Arabia"

    def test_resolve_ksa_abbreviation(self):
        result = self.resolver.resolve("KSA")
        assert result["country"] == "Saudi Arabia"

    def test_resolve_empty_returns_none_fields(self):
        result = self.resolver.resolve("")
        assert result["country"]      is None
        assert result["country_code"] is None

    def test_resolve_uses_cache(self):
        """Same input should use cache on second call."""
        self.resolver.resolve("Dubai")
        self.resolver.resolve("Dubai")
        stats = self.resolver.get_cache_stats()
        assert stats["cached_locations"] >= 1

    def test_resolve_comma_separated(self):
        """Handle 'City, Country' format."""
        result = self.resolver.resolve("London, UK")
        assert result["country"] == "United Kingdom"
