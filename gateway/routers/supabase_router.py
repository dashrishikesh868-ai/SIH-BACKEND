"""
gateway/routers/supabase_router.py
----------------------------------
Dedicated FastAPI router for Supabase integration, table synchronization,
and connection health monitoring.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Dict, Any
from loguru import logger

from shared.schemas import APIResponse
from database.db import get_db, get_db_info, create_all_tables
from database.supabase_client import supabase_manager
from database.models import (
    RawPostDB,
    UserProfileDB,
    SentimentResultDB,
    DemographicProfileDB,
    TrendSnapshotDB,
    NetworkEdgeDB,
)

router = APIRouter()


@router.get(
    "/status",
    response_model=APIResponse,
    summary="Get Supabase connection status",
)
def get_supabase_status():
    """
    Returns the current operational status of the Supabase PostgreSQL connection
    and the Supabase Python SDK.
    """
    db_info = get_db_info()
    sdk_status = supabase_manager.get_status()

    return APIResponse(
        success=True,
        message="Supabase status retrieved",
        data={
            "database": db_info,
            "supabase_sdk": sdk_status,
        },
    )


@router.post(
    "/test-connection",
    response_model=APIResponse,
    summary="Test Supabase / database connection",
)
def test_supabase_connection(db: Session = Depends(get_db)):
    """
    Executes a live query to verify database connectivity, dialect, and latency.
    """
    try:
        result = db.execute(text("SELECT 1 AS alive")).scalar()
        db_info = get_db_info()
        return APIResponse(
            success=True,
            message="Database connection verified successfully",
            data={
                "alive": bool(result == 1),
                "dialect": db_info.get("dialect"),
                "is_supabase": db_info.get("is_supabase"),
                "target": db_info.get("target"),
            },
        )
    except Exception as e:
        logger.error(f"Database connection test failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Database connection error: {str(e)}",
        )


@router.post(
    "/sync-schema",
    response_model=APIResponse,
    summary="Sync tables with Supabase",
)
def sync_schema():
    """
    Ensures all 6 SocialPulse tables exist in Supabase PostgreSQL:
      - raw_posts
      - user_profiles
      - sentiment_results
      - demographic_profiles
      - trend_snapshots
      - network_edges
    Safe to run repeatedly; existing tables and data are preserved.
    """
    try:
        create_all_tables()
        db_info = get_db_info()
        return APIResponse(
            success=True,
            message=f"Schema synchronized successfully on {db_info.get('target')}",
            data={
                "tables_created": [
                    "raw_posts",
                    "user_profiles",
                    "sentiment_results",
                    "demographic_profiles",
                    "trend_snapshots",
                    "network_edges",
                ],
                "database_target": db_info.get("target"),
            },
        )
    except Exception as e:
        logger.error(f"Schema synchronization failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to synchronize schema: {str(e)}",
        )


@router.get(
    "/tables",
    response_model=APIResponse,
    summary="Get row counts for all database tables",
)
def get_table_counts(db: Session = Depends(get_db)):
    """
    Returns the current row counts across all analytical tables in Supabase/database.
    """
    try:
        counts = {
            "raw_posts": db.query(RawPostDB).count(),
            "user_profiles": db.query(UserProfileDB).count(),
            "sentiment_results": db.query(SentimentResultDB).count(),
            "demographic_profiles": db.query(DemographicProfileDB).count(),
            "trend_snapshots": db.query(TrendSnapshotDB).count(),
            "network_edges": db.query(NetworkEdgeDB).count(),
        }
        db_info = get_db_info()
        return APIResponse(
            success=True,
            message="Table counts retrieved",
            data={
                "counts": counts,
                "total_records": sum(counts.values()),
                "database": db_info.get("target"),
            },
        )
    except Exception as e:
        logger.error(f"Failed to fetch table counts: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch table counts: {str(e)}",
        )
