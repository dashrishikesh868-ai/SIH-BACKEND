"""
tests/test_api.py
------------------
Integration tests for the FastAPI endpoints.
Uses TestClient to make real HTTP calls to the app.

These tests start the actual app (with SQLite DB)
and make HTTP requests just like a real client would.
"""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    """
    Creates a test client for the FastAPI app.
    This starts the app in test mode.
    """
    # Set up test database before importing app
    import os
    os.environ["SQLITE_DB_PATH"] = "./test_socialpulse.db"
    os.environ["APP_ENV"]        = "test"
    os.environ["HASH_SALT"]      = "test_salt_123"

    from database.db import create_all_tables
    create_all_tables()

    from gateway.main import app
    with TestClient(app) as c:
        yield c

    # Cleanup: remove test database
    try:
        os.remove("./test_socialpulse.db")
    except FileNotFoundError:
        pass


class TestHealthEndpoint:
    """Tests for the /health endpoint."""

    def test_health_returns_200(self, client):
        """Health endpoint must return 200 OK."""
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_response_format(self, client):
        """Health response must have required fields."""
        response = client.get("/health")
        data     = response.json()

        assert "status"    in data
        assert "app"       in data
        assert "version"   in data
        assert "database"  in data
        assert "timestamp" in data

    def test_root_returns_welcome(self, client):
        """Root endpoint must return welcome message."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message"   in data
        assert "endpoints" in data


class TestIngestionAPI:
    """Tests for /api/v1/ingestion/ endpoints."""

    def test_get_stats_returns_200(self, client):
        """Stats endpoint must return 200."""
        response = client.get("/api/v1/ingestion/stats")
        assert response.status_code == 200

    def test_stats_response_format(self, client):
        """Stats response must have correct format."""
        response = client.get("/api/v1/ingestion/stats")
        data     = response.json()

        assert data["success"] == True
        assert "data"          in data
        assert "total_posts"   in data["data"]

    def test_get_recent_posts_empty(self, client):
        """Recent posts endpoint must work on empty DB."""
        response = client.get("/api/v1/ingestion/recent")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True

    def test_collect_triggers_task(self, client):
        """Collect endpoint must return task ID."""
        response = client.post(
            "/api/v1/ingestion/collect",
            json={
                "platform":    "reddit",
                "query":       "test_query",
                "max_results": 10,
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"]        == True
        assert "task_id"              in data["data"]
        assert data["data"]["status"] == "queued"

    def test_invalid_platform_rejected(self, client):
        """Invalid platform must return validation error."""
        response = client.post(
            "/api/v1/ingestion/collect",
            json={
                "platform":    "invalid_platform_xyz",
                "query":       "test",
                "max_results": 10,
            }
        )
        # Should return 422 Unprocessable Entity
        assert response.status_code == 422


class TestSentimentAPI:
    """Tests for /api/v1/sentiment/ endpoints."""

    def test_analyze_text_endpoint(self, client):
        """Single text analysis must return valid result."""
        response = client.post(
            "/api/v1/sentiment/analyze",
            json={
                "text":     "I love this amazing product!",
                "platform": "twitter",
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True
        assert "data"          in data

        result = data["data"]
        assert "polarity"        in result
        assert "polarity_score"  in result
        assert "primary_emotion" in result
        assert "is_sarcastic"    in result
        assert result["polarity"] in ["positive", "negative", "neutral"]

    def test_analyze_empty_text_fails_gracefully(self, client):
        """Empty text must not crash the API."""
        response = client.post(
            "/api/v1/sentiment/analyze",
            json={"text": "   ", "platform": "twitter"}
        )
        # Should return 200 with neutral result or 422
        assert response.status_code in [200, 422]

    def test_get_summary_endpoint(self, client):
        """Summary endpoint must return 200."""
        response = client.get("/api/v1/sentiment/summary")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True
        assert "positive"      in data["data"]
        assert "negative"      in data["data"]
        assert "total"         in data["data"]

    def test_get_timeline_endpoint(self, client):
        """Timeline endpoint must return list."""
        response = client.get(
            "/api/v1/sentiment/timeline",
            params={"hours_back": 24, "granularity": "hour"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True
        assert isinstance(data["data"], list)

    def test_get_emotions_endpoint(self, client):
        """Emotions endpoint must return dict."""
        response = client.get("/api/v1/sentiment/emotions")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True


class TestDemographicsAPI:
    """Tests for /api/v1/demographics/ endpoints."""

    def test_audience_endpoint_returns_200(self, client):
        """Audience stats must return 200."""
        response = client.get("/api/v1/demographics/audience")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True

    def test_bio_test_endpoint(self, client):
        """Bio test endpoint must parse bio correctly."""
        response = client.get(
            "/api/v1/demographics/bio-test",
            params={"bio": "Software Engineer | he/him | NYC | born 1992"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True
        parsed = data["data"]
        assert "pronouns_detected"   in parsed
        assert "occupation_keywords" in parsed

    def test_location_test_endpoint(self, client):
        """Location test must resolve known cities."""
        response = client.get(
            "/api/v1/demographics/location-test",
            params={"location": "NYC"}
        )
        assert response.status_code == 200
        data = response.json()
        resolved = data["data"]["resolved"]
        assert resolved["country"] == "United States"
        assert resolved["city"]    == "New York"

    def test_distribution_endpoint(self, client):
        """Distribution endpoint must return metric data."""
        for metric in ["age", "gender", "location"]:
            response = client.get(
                "/api/v1/demographics/distribution",
                params={"metric": metric}
            )
            assert response.status_code == 200


class TestTrendsAPI:
    """Tests for /api/v1/trends/ endpoints."""

    def test_current_trends_endpoint(self, client):
        """Current trends must return 200."""
        response = client.get("/api/v1/trends/current")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True

    def test_anomalies_endpoint(self, client):
        """Anomalies endpoint must return 200."""
        response = client.get("/api/v1/trends/anomalies")
        assert response.status_code == 200

    def test_keyword_test_endpoint(self, client):
        """Keyword test must extract hashtags."""
        response = client.get(
            "/api/v1/trends/keyword-test",
            params={"text": "I love #AI and #Python! Amazing."}
        )
        assert response.status_code == 200
        data     = response.json()
        hashtags = data["data"]["hashtags_found"]
        assert "#AI"     in hashtags
        assert "#Python" in hashtags

    def test_detect_endpoint_starts_background(self, client):
        """Detect endpoint must return queued status."""
        response = client.post(
            "/api/v1/trends/detect",
            json={
                "platform":   None,
                "days_back":  1,
                "top_n":      10,
                "save_to_db": False,
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True


class TestNetworkAPI:
    """Tests for /api/v1/network/ endpoints."""

    def test_graph_endpoint_returns_200(self, client):
        """Graph endpoint must return 200."""
        response = client.get("/api/v1/network/graph")
        assert response.status_code == 200
        data   = response.json()
        graph  = data["data"]
        assert "nodes" in graph
        assert "edges" in graph
        assert isinstance(graph["nodes"], list)
        assert isinstance(graph["edges"], list)

    def test_stats_endpoint(self, client):
        """Stats endpoint must return network statistics."""
        response = client.get("/api/v1/network/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_edges"  in data["data"]
        assert "unique_users" in data["data"]

    def test_top_connectors_endpoint(self, client):
        """Top connectors must return list."""
        response = client.get("/api/v1/network/top-connectors")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data["data"]["connectors"], list)

    def test_clear_cache_endpoint(self, client):
        """Cache clear must return success."""
        response = client.delete("/api/v1/network/cache")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True
