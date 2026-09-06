"""
Asynchronous MongoDB client using Motor with index management and CRUD helpers.
"""

import os
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_fixed
from shared.logger import logger

load_dotenv()

# Check whether motor and pymongo are installed
try:
    from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
    import pymongo
    MOTOR_AVAILABLE = True
except ImportError:
    AsyncIOMotorClient = Any  # type: ignore
    AsyncIOMotorDatabase = Any  # type: ignore
    pymongo = Any  # type: ignore
    MOTOR_AVAILABLE = False
    logger.debug("Motor / PyMongo not installed. MongoDB features will operate in inactive mode.")

# Predefined collection names
COLLECTION_RAW_POSTS: str = "raw_posts_archive"
COLLECTION_USER_PROFILES: str = "user_profiles_raw"
COLLECTION_NETWORK_CACHE: str = "network_cache"


class MongoDBClient:
    """
    Asynchronous MongoDB client wrapping Motor with automatic index creation
    and robust error handling. Operates gracefully when Motor is not installed.
    """

    def __init__(self) -> None:
        self.uri: str = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        self.db_name: str = os.getenv("MONGO_DB", "socialpulse_raw")
        self._client: Optional[AsyncIOMotorClient] = None
        self._db: Optional[AsyncIOMotorDatabase] = None

    @property
    def db(self) -> AsyncIOMotorDatabase:
        """Return the active MongoDB database reference."""
        if self._db is None:
            raise RuntimeError("MongoDB client is not connected. Call connect() first.")
        return self._db

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_fixed(2),
        reraise=True,
    )
    async def connect(self) -> None:
        """
        Establish connection to MongoDB, ping the server, and setup indexes.

        Raises:
            Exception: If connection cannot be established after 3 attempts.
        """
        if not MOTOR_AVAILABLE:
            logger.warning("MongoDB connect skipped: motor is not installed.")
            return

        if self._client is not None:
            logger.info("MongoDB client is already connected.")
            return

        try:
            logger.info(f"Connecting to MongoDB at {self.uri} (database: {self.db_name})...")
            self._client = AsyncIOMotorClient(
                self.uri,
                serverSelectionTimeoutMS=5000,
            )
            # Verify connectivity
            await self._client.admin.command("ping")
            self._db = self._client[self.db_name]

            # 1. TTL Index: Expire archived posts after 90 days (7,776,000 seconds)
            await self._db[COLLECTION_RAW_POSTS].create_index(
                [("collected_at", pymongo.ASCENDING)],
                expireAfterSeconds=7776000,
                background=True,
            )

            # 2. Unique Index on user_id_hashed for user profiles
            await self._db[COLLECTION_USER_PROFILES].create_index(
                [("user_id_hashed", pymongo.ASCENDING)],
                unique=True,
                background=True,
            )

            logger.info("✅ MongoDB connected and indexes verified successfully.")
        except Exception as exc:
            logger.error(f"Failed to connect to MongoDB: {exc}")
            raise

    async def disconnect(self) -> None:
        """Close the MongoDB client connection."""
        if self._client:
            logger.info("Closing MongoDB connection...")
            self._client.close()
            self._client = None
            self._db = None
            logger.info("MongoDB connection closed.")

    async def is_connected(self) -> bool:
        """
        Check if MongoDB is currently reachable.

        Returns:
            True if ping succeeds, False otherwise.
        """
        if not MOTOR_AVAILABLE or self._client is None:
            return False
        try:
            await self._client.admin.command("ping")
            return True
        except Exception as exc:
            logger.warning(f"MongoDB health check ping failed: {exc}")
            return False

    async def insert_one(self, collection: str, document: Dict[str, Any]) -> str:
        """
        Insert a single document into a collection.

        Args:
            collection: Name of the target collection.
            document: Document payload dictionary.

        Returns:
            Inserted document's string ID.
        """
        try:
            result = await self.db[collection].insert_one(document)
            return str(result.inserted_id)
        except Exception as exc:
            logger.error(f"Error inserting into {collection}: {exc}")
            raise

    async def insert_many(
        self, collection: str, documents: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Insert multiple documents into a collection in batch.

        Args:
            collection: Name of the target collection.
            documents: List of document dictionaries.

        Returns:
            List of inserted document string IDs.
        """
        if not documents:
            return []
        try:
            result = await self.db[collection].insert_many(documents, ordered=False)
            return [str(_id) for _id in result.inserted_ids]
        except Exception as exc:
            logger.error(f"Error inserting many into {collection}: {exc}")
            raise

    async def find_one(
        self, collection: str, query: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Find a single document matching a query.

        Args:
            collection: Name of the target collection.
            query: MongoDB filter query dictionary.

        Returns:
            Matched document or None if not found.
        """
        try:
            return await self.db[collection].find_one(query)
        except Exception as exc:
            logger.error(f"Error querying {collection}: {exc}")
            raise

    async def find_many(
        self,
        collection: str,
        query: Optional[Dict[str, Any]] = None,
        limit: int = 100,
        sort: Optional[List[tuple]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Find multiple documents matching a query.

        Args:
            collection: Name of the target collection.
            query: MongoDB filter query dictionary.
            limit: Maximum documents to return.
            sort: Optional sorting criteria.

        Returns:
            List of matching documents.
        """
        query_filter = query if query is not None else {}
        try:
            cursor = self.db[collection].find(query_filter)
            if sort:
                cursor = cursor.sort(sort)
            return await cursor.to_list(length=limit)
        except Exception as exc:
            logger.error(f"Error querying many in {collection}: {exc}")
            raise

    async def update_one(
        self,
        collection: str,
        query: Dict[str, Any],
        update: Dict[str, Any],
        upsert: bool = False,
    ) -> int:
        """
        Update a single document matching query.

        Args:
            collection: Name of the target collection.
            query: Filter query.
            update: Update instructions.
            upsert: Whether to insert if no match.

        Returns:
            Number of modified documents.
        """
        try:
            result = await self.db[collection].update_one(query, update, upsert=upsert)
            return result.modified_count
        except Exception as exc:
            logger.error(f"Error updating in {collection}: {exc}")
            raise

    async def count(
        self, collection: str, query: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Count the number of documents matching a query in a collection.

        Args:
            collection: Name of the target collection.
            query: Optional query filter (defaults to empty filter).

        Returns:
            Total count of matching documents.
        """
        query_filter = query if query is not None else {}
        try:
            return await self.db[collection].count_documents(query_filter)
        except Exception as exc:
            logger.error(f"Error counting documents in {collection}: {exc}")
            raise


# Module-level singleton instance
mongo = MongoDBClient()

__all__ = [
    "COLLECTION_RAW_POSTS",
    "COLLECTION_USER_PROFILES",
    "COLLECTION_NETWORK_CACHE",
    "MongoDBClient",
    "mongo",
]
