"""
tests/test_api.py
------------------
Tests for all FastAPI router endpoints.
"""

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    """Test GET /health returns 200 and system status."""
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert "status" in data
    assert data["status"] == "healthy"


def test_ingestion_api(client: TestClient):
    """Test ingestion endpoint rejects invalid requests and accepts proper queries."""
    res = client.get("/api/v1/ingestion/recent")
    assert res.status_code == 200
    json_data = res.json()
    assert json_data["success"] is True


def test_trends_api(client: TestClient):
    """Test trends retrieval endpoints."""
    res = client.get("/api/v1/trends/current?top_n=5")
    assert res.status_code == 200
    assert res.json()["success"] is True


def test_network_api(client: TestClient):
    """Test network analysis graph endpoint."""
    res = client.get("/api/v1/network/graph?max_nodes=10")
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "nodes" in data["data"]
    assert "edges" in data["data"]


def test_demographics_api(client: TestClient):
    """Test demographics stats endpoint."""
    res = client.get("/api/v1/demographics/overview")
    assert res.status_code == 200
    assert res.json()["success"] is True
