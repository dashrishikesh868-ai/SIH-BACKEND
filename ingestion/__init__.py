"""
ingestion/__init__.py
---------------------
Ingestion pipeline modules, normalization routines, and recurring schedulers.
"""

from ingestion.normalizer import normalize
from ingestion.scheduler import (
    start_scheduler,
    stop_scheduler,
    get_recent_posts,
    save_posts_to_db,
    save_posts_to_memory,
)

__all__ = [
    "normalize",
    "start_scheduler",
    "stop_scheduler",
    "get_recent_posts",
    "save_posts_to_db",
    "save_posts_to_memory",
]
