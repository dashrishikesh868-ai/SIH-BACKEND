"""
database/db.py
--------------
Sets up our database using SQLAlchemy.
By default, SQLite creates a single file (socialpulse.db) — zero configuration needed!
Can also seamlessly connect to Supabase PostgreSQL via DATABASE_URL.
"""

import os
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from dotenv import load_dotenv
from loguru import logger

# Load environment variables from .env file
load_dotenv()

# Check for Supabase / PostgreSQL URL or fallback to SQLite
DATABASE_URL = os.getenv("DATABASE_URL")
DB_PATH = os.getenv("SQLITE_DB_PATH", "./socialpulse.db")

if DATABASE_URL:
    # Handle Supabase / Postgres connection
    # Note: postgres:// is converted to postgresql:// if needed by SQLAlchemy
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    logger.info("Connecting to remote PostgreSQL / Supabase database...")
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, echo=False)
else:
    # Standard local SQLite setup — connects to local file
    # check_same_thread=False is needed for FastAPI multi-threaded requests
    engine = create_engine(
        f"sqlite:///{DB_PATH}",
        connect_args={"check_same_thread": False},
        echo=False,  # Set True if you want to inspect SQL queries in the terminal
    )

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
    target = DATABASE_URL if DATABASE_URL else DB_PATH
    logger.info(f"✅ Database tables verified/created at: {target}")


def drop_all_tables() -> None:
    """
    WARNING: Deletes all data and drops all tables.
    Only use during development reset.
    """
    Base.metadata.drop_all(bind=engine)
    logger.warning("⚠️ All database tables dropped!")
