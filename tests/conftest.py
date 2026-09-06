"""
tests/conftest.py
------------------
Shared fixtures and test configuration for pytest.
Uses an in-memory or test SQLite database so testing never touches production data.
"""

import pytest
from datetime import datetime
from typing import Generator
from fastapi.testclient import TestClient

from database.db import Base, engine, SessionLocal
from gateway.main import app
from shared.schemas import RawPost, EngagementMetrics


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """Ensure database schema is created for the tests."""
    Base.metadata.create_all(bind=engine)
    yield
    # Tables can be preserved or dropped depending on test policy


@pytest.fixture
def db_session():
    """Provide a clean transactional database session for tests."""
    connection = engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client() -> Generator:
    """FastAPI TestClient for API endpoints testing."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sample_raw_posts():
    """Provides a list of sample RawPost objects for pipeline testing."""
    return [
        RawPost(
            record_id="rec_test_1",
            platform="twitter",
            collected_at=datetime.utcnow(),
            post_id="post_1001",
            user_id_hashed="hash_user_alpha",
            content="Loving the new breakthroughs in #AI and #Python! Absolutely incredible work @user_beta",
            language="en",
            location_raw="San Francisco, CA",
            hashtags=["#AI", "#Python"],
            mentions=["@user_beta"],
            engagement=EngagementMetrics(likes=150, shares=35, replies=12),
        ),
        RawPost(
            record_id="rec_test_2",
            platform="twitter",
            collected_at=datetime.utcnow(),
            post_id="post_1002",
            user_id_hashed="hash_user_beta",
            content="Thanks @user_alpha! Climate change and #GreenEnergy need serious computational power #AI",
            language="en",
            location_raw="London, UK",
            hashtags=["#GreenEnergy", "#AI"],
            mentions=["@user_alpha"],
            parent_post_id="post_1001",
            engagement=EngagementMetrics(likes=90, shares=18, replies=5),
        ),
        RawPost(
            record_id="rec_test_3",
            platform="reddit",
            collected_at=datetime.utcnow(),
            post_id="post_1003",
            user_id_hashed="hash_user_gamma",
            content="I am deeply worried about the risks of uncontrolled automation and data privacy.",
            language="en",
            location_raw=None,
            hashtags=[],
            mentions=[],
            engagement=EngagementMetrics(likes=24, shares=2, replies=40),
        ),
    ]
