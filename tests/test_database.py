"""
tests/test_database.py
-----------------------
Tests database models and SQLite CRUD operations.
"""

from database.models import RawPostDB, UserProfileDB
from shared.security import generate_record_id, hash_user_id
from datetime import datetime


def test_create_and_query_raw_post(db_session):
    """Verify storing and querying a RawPostDB model."""
    rec_id = generate_record_id()
    user_hash = hash_user_id("test_user_db_crud")

    post = RawPostDB(
        record_id=rec_id,
        platform="twitter",
        collected_at=datetime.utcnow(),
        post_id="p_test_db_99",
        user_id_hashed=user_hash,
        content="Test database insertion",
        language="en",
        hashtags=["#Test"],
        mentions=[],
        likes=10,
        shares=1,
        replies=0,
    )

    db_session.add(post)
    db_session.flush()

    queried = db_session.query(RawPostDB).filter_by(record_id=rec_id).first()
    assert queried is not None
    assert queried.user_id_hashed == user_hash
    assert queried.content == "Test database insertion"


def test_create_and_query_user_profile(db_session):
    """Verify storing and querying a UserProfileDB model."""
    user_hash = hash_user_id("user_db_profile_test")

    user = UserProfileDB(
        user_id_hashed=user_hash,
        platform="reddit",
        username="reddit_tester",
        bio="Test bio",
        follower_count=50,
        following_count=10,
        post_count=5,
    )

    db_session.add(user)
    db_session.flush()

    queried_user = db_session.query(UserProfileDB).filter_by(user_id_hashed=user_hash).first()
    assert queried_user is not None
    assert queried_user.username == "reddit_tester"
