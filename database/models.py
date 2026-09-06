"""
database/models.py
------------------
Defines all database tables using SQLAlchemy ORM.
Each class represents one table in our SQLite / Supabase database.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    Text,
    JSON,
)
from database.db import Base


def generate_uuid() -> str:
    """Generates a unique string ID for each record."""
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Returns the current UTC timestamp."""
    return datetime.now(timezone.utc)


class RawPostDB(Base):
    """
    Table: raw_posts
    Stores every collected social media post from Twitter, Telegram, Reddit, and YouTube.
    """
    __tablename__ = "raw_posts"

    # Primary key - unique ID for each post record
    record_id = Column(String, primary_key=True, default=generate_uuid)
    platform = Column(String(20), nullable=False, index=True)

    # When we collected this post
    collected_at = Column(DateTime, default=utc_now, index=True)
    post_id = Column(String(255), nullable=False)

    # Hashed user ID (protects user privacy — never store real user IDs)
    user_id_hashed = Column(String(64), nullable=False, index=True)
    content = Column(Text, nullable=False)
    language = Column(String(10))
    location_raw = Column(Text)

    # JSON lists stored as native JSON in SQLite / Postgres
    hashtags = Column(JSON, default=list)
    mentions = Column(JSON, default=list)
    topic_tags = Column(JSON, default=list)

    # Engagement numbers
    likes = Column(Integer, default=0)
    shares = Column(Integer, default=0)
    replies = Column(Integer, default=0)
    views = Column(Integer, nullable=True)
    media_type = Column(String(20), default="text")
    parent_post_id = Column(String(255), nullable=True)

    # Extra platform-specific data as JSON
    raw_metadata = Column(JSON, nullable=True)


class UserProfileDB(Base):
    """
    Table: user_profiles
    Stores anonymized public profile data.
    NO real names, emails, or phone numbers are stored here.
    """
    __tablename__ = "user_profiles"

    user_id_hashed = Column(String(64), primary_key=True)
    platform = Column(String(20), nullable=False)
    username = Column(String(255), nullable=True)
    bio = Column(Text, nullable=True)
    location_raw = Column(Text, nullable=True)
    follower_count = Column(Integer, nullable=True)
    following_count = Column(Integer, nullable=True)
    post_count = Column(Integer, nullable=True)
    verified = Column(Boolean, default=False)
    collected_at = Column(DateTime, default=utc_now)


class SentimentResultDB(Base):
    """
    Table: sentiment_results
    Stores AI sentiment, emotion, and stance analysis output for each post.
    """
    __tablename__ = "sentiment_results"

    record_id = Column(String, primary_key=True, default=generate_uuid)
    post_id = Column(String(255), nullable=False, index=True)
    platform = Column(String(20), nullable=False, index=True)
    polarity = Column(String(10), nullable=False, index=True)

    # Score from -1.0 (very negative) to +1.0 (very positive)
    polarity_score = Column(Float, nullable=False)

    # Dictionary of emotion name -> score (stored as JSON)
    emotions = Column(JSON, default=dict)
    primary_emotion = Column(String(50), index=True)
    stance = Column(String(20), nullable=False)
    stance_score = Column(Float, default=0.0)
    is_sarcastic = Column(Boolean, default=False)
    sarcasm_confidence = Column(Float, default=0.0)
    analyzed_at = Column(DateTime, default=utc_now, index=True)
    model_version = Column(String(10), default="1.0")


class DemographicProfileDB(Base):
    """
    Table: demographic_profiles
    Stores inferred demographic attributes.
    All values are AI approximations — never verified personal data.
    """
    __tablename__ = "demographic_profiles"

    record_id = Column(String, primary_key=True, default=generate_uuid)
    user_id_hashed = Column(String(64), unique=True, nullable=False, index=True)
    platform = Column(String(20), nullable=False)
    age_group = Column(String(10), default="unknown")
    age_confidence = Column(Float, default=0.0)
    gender = Column(String(20), default="unknown")
    gender_confidence = Column(Float, default=0.0)
    country = Column(String(100), index=True)
    city = Column(String(100))
    country_code = Column(String(5))
    primary_language = Column(String(50))
    interest_cluster_id = Column(Integer, nullable=True)
    interest_cluster_label = Column(String(100), nullable=True)
    profiled_at = Column(DateTime, default=utc_now)


class TrendSnapshotDB(Base):
    """
    Table: trend_snapshots
    Stores detected trending topics and keywords over time.
    """
    __tablename__ = "trend_snapshots"

    record_id = Column(String, primary_key=True, default=generate_uuid)
    rank = Column(Integer, nullable=False)
    topic = Column(Text, nullable=False, index=True)
    keywords = Column(JSON, default=list)
    trend_score = Column(Float, nullable=False, index=True)
    velocity_percent = Column(Float, default=0.0)
    sentiment_lean = Column(String(50), default="neutral")
    platform_breakdown = Column(JSON, default=dict)
    first_seen = Column(DateTime, nullable=True)
    peak_at = Column(DateTime, nullable=True)
    is_anomaly = Column(Boolean, default=False)
    post_count = Column(Integer, default=0)
    snapshot_time = Column(DateTime, default=utc_now, index=True)


class NetworkEdgeDB(Base):
    """
    Table: network_edges
    Stores connections between users (who mentions or replies to whom).
    Used to construct social network graphs and analyze influence.
    """
    __tablename__ = "network_edges"

    record_id = Column(String, primary_key=True, default=generate_uuid)
    source_user = Column(String(64), nullable=False, index=True)
    target_user = Column(String(64), nullable=False, index=True)
    interaction_type = Column(String(30), nullable=False)

    # How many times source mentioned or replied to target
    weight = Column(Integer, default=1)
    platform = Column(String(20), nullable=False)
    sentiment_score = Column(Float, nullable=True)
    timestamp = Column(DateTime, default=utc_now)
