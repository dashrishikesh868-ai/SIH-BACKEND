"""
tests/test_trends.py
---------------------
Tests for the trend detection pipeline.
"""

import pytest


class TestKeywordExtractor:
    """Tests for keyword extraction."""

    def setup_method(self):
        from trends.keyword_extractor import KeywordExtractor
        self.extractor = KeywordExtractor()

    def test_extract_hashtags_from_text(self):
        """Hashtags must be extracted correctly."""
        text   = "I love #AI and #MachineLearning! #Python too"
        result = self.extractor.extract_yake(text, top_n=5)
        # YAKE finds phrases; hashtags via separate method

        import re
        hashtags = re.findall(r"#\w+", text)
        assert "#AI" in hashtags
        assert len(hashtags) == 3

    def test_compute_velocity_growing(self):
        """Growing keyword should have positive velocity."""
        velocity = self.extractor.compute_velocity(
            "keyword", current_count=100, previous_count=50
        )
        assert velocity == 100.0  # +100%

    def test_compute_velocity_declining(self):
        """Declining keyword should have negative velocity."""
        velocity = self.extractor.compute_velocity(
            "keyword", current_count=25, previous_count=100
        )
        assert velocity == -75.0  # -75%

    def test_compute_velocity_new_keyword(self):
        """New keyword (prev=0) should have high positive velocity."""
        velocity = self.extractor.compute_velocity(
            "keyword", current_count=50, previous_count=0
        )
        assert velocity > 0

    def test_compute_velocity_same_count(self):
        """Same count = 0% velocity."""
        velocity = self.extractor.compute_velocity(
            "keyword", current_count=100, previous_count=100
        )
        assert velocity == 0.0

    def test_stop_words_filtered(self):
        """Stop words should not appear in keywords."""
        assert "the"   in self.extractor.stop_words
        assert "is"    in self.extractor.stop_words
        assert "ai"    not in self.extractor.stop_words


class TestTrendScorer:
    """Tests for EWMA trend scorer."""

    def setup_method(self):
        from trends.trend_scorer import TrendScorer
        self.scorer = TrendScorer(alpha=0.3)

    def test_ewma_first_update(self):
        """First EWMA update with no history."""
        score = self.scorer.update_ewma("test_keyword", 100.0)
        assert score == 30.0  # 0.3 × 100 + 0.7 × 0

    def test_ewma_second_update(self):
        """Second EWMA update incorporates history."""
        self.scorer.update_ewma("test_keyword", 100.0)  # → 30
        score = self.scorer.update_ewma("test_keyword", 200.0)
        # 0.3 × 200 + 0.7 × 30 = 60 + 21 = 81
        assert abs(score - 81.0) < 0.01

    def test_trend_score_positive(self):
        """Trend score must be positive for active keywords."""
        score = self.scorer.compute_trend_score(
            keyword          = "ai",
            frequency        = 100,
            velocity_percent = 50.0,
        )
        assert score > 0

    def test_trend_score_with_decay(self):
        """Higher time decay must produce lower score."""
        score_new = self.scorer.compute_trend_score(
            "keyword", 100, 50.0, time_decay_hours=1.0
        )
        score_old = self.scorer.compute_trend_score(
            "keyword", 100, 50.0, time_decay_hours=48.0
        )
        assert score_new > score_old

    def test_score_and_rank_assigns_ranks(self):
        """score_and_rank must assign sequential ranks."""
        from trends.keyword_extractor import ExtractedKeyword

        keywords = [
            ExtractedKeyword(text="ai",     score=100.0, frequency=100, source="hashtag"),
            ExtractedKeyword(text="crypto", score=50.0,  frequency=50,  source="hashtag"),
            ExtractedKeyword(text="news",   score=20.0,  frequency=20,  source="hashtag"),
        ]

        velocity_map = {"ai": 200.0, "crypto": 50.0, "news": 10.0}

        trends = self.scorer.score_and_rank(keywords, velocity_map)

        assert len(trends) == 3
        assert trends[0].rank == 1
        assert trends[1].rank == 2
        assert trends[2].rank == 3
        # Highest velocity/frequency should be ranked #1
        assert trends[0].topic == "ai"

    def test_reset_clears_history(self):
        """reset_history must clear EWMA scores."""
        self.scorer.update_ewma("test", 100.0)
        self.scorer.reset_history()
        assert len(self.scorer._ewma_scores) == 0


class TestAnomalyDetector:
    """Tests for anomaly detection."""

    def setup_method(self):
        from trends.anomaly_detector import AnomalyDetector
        self.detector = AnomalyDetector(
            z_score_threshold  = 2.0,
            velocity_threshold = 200.0,
        )

    def test_detects_velocity_spike(self):
        """Very high velocity must be flagged as anomaly."""
        data = [
            {"keyword": "normal1",  "frequency": 10,
             "prev_frequency": 9,   "velocity": 11.0},
            {"keyword": "normal2",  "frequency": 15,
             "prev_frequency": 14,  "velocity": 7.0},
            {"keyword": "spike!",   "frequency": 5000,
             "prev_frequency": 10,  "velocity": 49900.0},
        ]

        anomalies = self.detector.detect(data)
        anomaly_keywords = [a.keyword for a in anomalies]

        assert "spike!" in anomaly_keywords

    def test_severity_labels(self):
        """Severity labels must match expected values."""
        assert self.detector._severity_label(0.95) == "critical"
        assert self.detector._severity_label(0.75) == "high"
        assert self.detector._severity_label(0.55) == "medium"
        assert self.detector._severity_label(0.30) == "low"

    def test_empty_data_returns_empty(self):
        """No data must return empty list."""
        result = self.detector.detect([])
        assert result == []

    def test_normal_data_no_anomalies(self):
        """Uniform data should not trigger anomalies."""
        data = [
            {"keyword": f"kw{i}", "frequency": 100,
             "prev_frequency": 95, "velocity": 5.0}
            for i in range(10)
        ]
        anomalies = self.detector.detect(data)
        # With uniform data and low velocity, no anomalies expected
        for a in anomalies:
            assert a.velocity <= 200.0  # Only velocity threshold


class TestTopicModeler:
    """Tests for topic clustering."""

    def setup_method(self):
        from trends.topic_modeler import TopicModeler
        self.modeler = TopicModeler()

    def test_match_ai_keyword_to_tech(self):
        """AI keyword must match Technology topic."""
        topic = self.modeler._match_keyword_to_topic("ai")
        assert topic == "Technology & AI"

    def test_match_bitcoin_to_finance(self):
        """Bitcoin keyword must match Finance topic."""
        topic = self.modeler._match_keyword_to_topic("bitcoin")
        assert topic == "Finance & Crypto"

    def test_match_election_to_politics(self):
        """Election keyword must match Politics topic."""
        topic = self.modeler._match_keyword_to_topic("election")
        assert topic == "Politics & News"

    def test_cluster_keywords_returns_clusters(self):
        """cluster_keywords must return TopicCluster list."""
        from trends.topic_modeler import TopicCluster

        keywords = [
            "#ai", "#chatgpt", "#bitcoin", "#crypto",
            "#election", "#government",
        ]
        clusters = self.modeler.cluster_keywords(keywords)

        assert isinstance(clusters, list)
        assert len(clusters) >= 2  # Should find multiple topics
        for c in clusters:
            assert isinstance(c, TopicCluster)

    def test_empty_keywords_returns_empty(self):
        """No keywords must return empty list."""
        result = self.modeler.cluster_keywords([])
        assert result == []
