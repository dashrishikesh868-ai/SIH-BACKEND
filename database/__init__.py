"""
database/__init__.py
--------------------
Database models and SQLAlchemy session utilities.
"""

from database.db import (
    engine,
    SessionLocal,
    Base,
    get_db,
    create_all_tables,
    drop_all_tables,
    get_db_info,
)
from database.models import (
    RawPostDB,
    UserProfileDB,
    SentimentResultDB,
    DemographicProfileDB,
    TrendSnapshotDB,
    NetworkEdgeDB,
)
from database.supabase_client import (
    supabase_manager,
    get_supabase_client,
)

__all__ = [
    "engine",
    "SessionLocal",
    "Base",
    "get_db",
    "create_all_tables",
    "drop_all_tables",
    "get_db_info",
    "supabase_manager",
    "get_supabase_client",
    "RawPostDB",
    "UserProfileDB",
    "SentimentResultDB",
    "DemographicProfileDB",
    "TrendSnapshotDB",
    "NetworkEdgeDB",
]
