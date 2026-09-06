"""
database/db.py
--------------
Sets up our database engine and sessions using SQLAlchemy.
Supports:
  1. Supabase PostgreSQL (via DATABASE_URL or SUPABASE_DB_URL)
  2. Local SQLite fallback (socialpulse.db) — zero configuration needed for local testing!
"""

import os
from typing import Generator, Dict, Any
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from dotenv import load_dotenv
from loguru import logger

# Load environment variables from .env file
load_dotenv()

# Check for Supabase PostgreSQL connection string
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("SUPABASE_DATABASE_URL")
    or os.getenv("SUPABASE_DB_URL")
)
DB_PATH = os.getenv("SQLITE_DB_PATH", "./socialpulse.db")

# Optional: Auto-construct Supabase PostgreSQL URL if credentials provided individually
if not DATABASE_URL:
    db_pass = os.getenv("SUPABASE_DB_PASSWORD")
    project_id = os.getenv("SUPABASE_PROJECT_ID")
    if db_pass and project_id:
        DATABASE_URL = f"postgresql://postgres:{db_pass}@db.{project_id}.supabase.co:5432/postgres"

# Configure Engine based on target database
if DATABASE_URL and "YOUR-PASSWORD" not in DATABASE_URL:
    # Handle Supabase / Postgres connection
    # Note: postgres:// is converted to postgresql:// as required by modern SQLAlchemy
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

    # Auto-strip template brackets around password if present: :[password]@ -> :password@
    import re
    DATABASE_URL = re.sub(r":\[(.*?)\]@", r":\1@", DATABASE_URL)

    logger.info("Connecting to remote Supabase PostgreSQL database...")
    
    # Supabase requires SSL encryption and handles poolers
    connect_args: Dict[str, Any] = {}
    if "sqlite" not in DATABASE_URL:
        connect_args["sslmode"] = "require"

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,      # Tests connection liveness before executing queries
        pool_recycle=300,        # Recycles connections every 5 mins (prevents idle timeouts)
        pool_size=5,             # Default pool size
        max_overflow=10,         # Maximum extra connections under load
        connect_args=connect_args,
        echo=False,
    )
    IS_SUPABASE = True
else:
    # Standard local SQLite setup — connects to local file
    # check_same_thread=False is needed for FastAPI multi-threaded requests
    engine = create_engine(
        f"sqlite:///{DB_PATH}",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    IS_SUPABASE = False

# Session factory — use this to talk to the database
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Base class for all database table models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency — provides a clean database session per request.
    Automatically closes the session when the request completes.

    Usage in router:
        @router.get("/items")
        def read_items(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all_tables() -> None:
    """
    Creates all tables in the SQLite / Supabase database.
    Safe to call multiple times — automatically skips existing tables.
    """
    # Import all models so SQLAlchemy discovers them before create_all
    from database.models import (
        RawPostDB,
        SentimentResultDB,
        DemographicProfileDB,
        TrendSnapshotDB,
        UserProfileDB,
        NetworkEdgeDB,
    )

    Base.metadata.create_all(bind=engine)
    db_type = "Supabase PostgreSQL" if IS_SUPABASE else f"SQLite ({DB_PATH})"
    logger.info(f"✅ Database tables verified/created on {db_type}")


def drop_all_tables() -> None:
    """
    WARNING: Deletes all data and drops all tables.
    Only use during development reset.
    """
    Base.metadata.drop_all(bind=engine)
    logger.warning("⚠️ All database tables dropped!")


def get_db_info() -> Dict[str, Any]:
    """Returns metadata about the active database connection."""
    dialect = engine.dialect.name
    is_live = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            is_live = True
    except Exception as e:
        logger.error(f"Database ping check failed: {e}")

    return {
        "is_supabase": IS_SUPABASE or dialect == "postgresql",
        "dialect": dialect,
        "connected": is_live,
        "target": "Supabase PostgreSQL" if (IS_SUPABASE or dialect == "postgresql") else DB_PATH,
    }
