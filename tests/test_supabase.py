"""
tests/test_supabase.py
----------------------
Unit and integration tests for Supabase router, connection testing,
schema sync, and table metrics.
"""

import pytest
from fastapi.testclient import TestClient
from gateway.main import app
from database.db import get_db_info, create_all_tables


@pytest.fixture(scope="module")
def client():
    create_all_tables()
    with TestClient(app) as c:
        yield c


class TestSupabaseIntegration:
    """Tests for Supabase router endpoints and DB info."""

    def test_db_info_returns_dict(self):
        info = get_db_info()
        assert isinstance(info, dict)
        assert "is_supabase" in info
        assert "dialect" in info
        assert "connected" in info
        assert "target" in info
        assert info["connected"] is True

    def test_supabase_status_endpoint(self, client):
        response = client.get("/api/v1/supabase/status")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "database" in data["data"]
        assert "supabase_sdk" in data["data"]

    def test_supabase_test_connection_endpoint(self, client):
        response = client.post("/api/v1/supabase/test-connection")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["alive"] is True
        assert "dialect" in data["data"]

    def test_supabase_sync_schema_endpoint(self, client):
        response = client.post("/api/v1/supabase/sync-schema")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert len(data["data"]["tables_created"]) == 6

    def test_supabase_tables_count_endpoint(self, client):
        response = client.get("/api/v1/supabase/tables")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "counts" in data["data"]
        assert "raw_posts" in data["data"]["counts"]
        assert "sentiment_results" in data["data"]["counts"]
        assert "total_records" in data["data"]
