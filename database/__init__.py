"""
Database access clients for PostgreSQL, MongoDB, and Redis.
"""

from database.postgres_client import PostgreSQLClient, db
from database.mongo_client import (
    MongoDBClient,
    mongo,
    COLLECTION_RAW_POSTS,
    COLLECTION_USER_PROFILES,
    COLLECTION_NETWORK_CACHE,
)
from database.redis_client import RedisClient, redis_client

__all__ = [
    "PostgreSQLClient",
    "db",
    "MongoDBClient",
    "mongo",
    "COLLECTION_RAW_POSTS",
    "COLLECTION_USER_PROFILES",
    "COLLECTION_NETWORK_CACHE",
    "RedisClient",
    "redis_client",
]
