"""
Async PostgreSQL client using asyncpg with connection pooling and retry management.
"""

import os
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any, AsyncIterator
import asyncpg
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_fixed, before_sleep_log
from shared.logger import logger

load_dotenv()


class PostgreSQLClient:
    """
    Asynchronous client for interacting with PostgreSQL / TimescaleDB databases
    using connection pooling.
    """

    def __init__(self) -> None:
        self.host: str = os.getenv("POSTGRES_HOST", "localhost")
        self.port: int = int(os.getenv("POSTGRES_PORT", 5432))
        self.database: str = os.getenv("POSTGRES_DB", "socialpulse")
        self.user: str = os.getenv("POSTGRES_USER", "postgres")
        self.password: str = os.getenv("POSTGRES_PASSWORD", "postgres")
        self.min_size: int = int(os.getenv("POSTGRES_MIN_POOL", 2))
        self.max_size: int = int(os.getenv("POSTGRES_MAX_POOL", 10))
        self.timeout: int = 60
        self._pool: Optional[asyncpg.Pool] = None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_fixed(2),
        reraise=True,
    )
    async def connect(self) -> None:
        """
        Initialize the asyncpg connection pool with retry mechanism.

        Raises:
            Exception: If connection cannot be established after 3 attempts.
        """
        if self._pool is not None and not self._pool.is_closing():
            logger.info("PostgreSQL connection pool is already initialized.")
            return

        try:
            logger.info(
                f"Connecting to PostgreSQL at {self.host}:{self.port}/{self.database}..."
            )
            self._pool = await asyncpg.create_pool(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password,
                min_size=self.min_size,
                max_size=self.max_size,
                command_timeout=self.timeout,
            )
            logger.info("✅ PostgreSQL connection pool established successfully.")
        except Exception as exc:
            logger.error(f"Failed to connect to PostgreSQL: {exc}")
            raise

    async def disconnect(self) -> None:
        """Gracefully close the PostgreSQL connection pool."""
        if self._pool:
            logger.info("Closing PostgreSQL connection pool...")
            await self._pool.close()
            self._pool = None
            logger.info("PostgreSQL connection pool closed.")

    async def is_connected(self) -> bool:
        """
        Check if the connection pool is alive by executing a quick query.

        Returns:
            True if connection is healthy, False otherwise.
        """
        if self._pool is None:
            return False
        try:
            async with self._pool.acquire() as conn:
                val = await conn.fetchval("SELECT 1;")
                return val == 1
        except Exception as exc:
            logger.warning(f"PostgreSQL health check ping failed: {exc}")
            return False

    async def execute(self, query: str, *args: Any) -> str:
        """
        Execute an INSERT, UPDATE, DELETE, or DDL statement.

        Args:
            query: SQL query string.
            *args: Positional query parameters.

        Returns:
            Command status string (e.g., 'INSERT 0 1').
        """
        if self._pool is None:
            raise RuntimeError("Database client is not connected. Call connect() first.")

        try:
            async with self._pool.acquire() as conn:
                status: str = await conn.execute(query, *args)
                return status
        except Exception as exc:
            logger.error(f"SQL execution error on query '{query[:100]}...': {exc}")
            raise

    async def fetch(self, query: str, *args: Any) -> List[Dict[str, Any]]:
        """
        Execute a query and return all resulting rows as dictionaries.

        Args:
            query: SQL query string.
            *args: Positional query parameters.

        Returns:
            List of dictionaries representing retrieved rows.
        """
        if self._pool is None:
            raise RuntimeError("Database client is not connected. Call connect() first.")

        try:
            async with self._pool.acquire() as conn:
                records = await conn.fetch(query, *args)
                return [dict(record) for record in records]
        except Exception as exc:
            logger.error(f"SQL fetch error on query '{query[:100]}...': {exc}")
            raise

    async def fetchrow(self, query: str, *args: Any) -> Optional[Dict[str, Any]]:
        """
        Execute a query and return a single record as a dictionary, or None.

        Args:
            query: SQL query string.
            *args: Positional query parameters.

        Returns:
            Dictionary representing the row, or None if no result.
        """
        if self._pool is None:
            raise RuntimeError("Database client is not connected. Call connect() first.")

        try:
            async with self._pool.acquire() as conn:
                record = await conn.fetchrow(query, *args)
                return dict(record) if record else None
        except Exception as exc:
            logger.error(f"SQL fetchrow error on query '{query[:100]}...': {exc}")
            raise

    async def fetchval(self, query: str, *args: Any) -> Any:
        """
        Execute a query and return a single scalar value.

        Args:
            query: SQL query string.
            *args: Positional query parameters.

        Returns:
            Single scalar value returned by query.
        """
        if self._pool is None:
            raise RuntimeError("Database client is not connected. Call connect() first.")

        try:
            async with self._pool.acquire() as conn:
                return await conn.fetchval(query, *args)
        except Exception as exc:
            logger.error(f"SQL fetchval error on query '{query[:100]}...': {exc}")
            raise

    async def execute_many(self, query: str, args_list: List[tuple]) -> None:
        """
        Batch execute a parameterized command against a list of tuples.

        Args:
            query: SQL statement with parameter placeholders.
            args_list: List of tuples containing row parameters.
        """
        if self._pool is None:
            raise RuntimeError("Database client is not connected. Call connect() first.")

        try:
            async with self._pool.acquire() as conn:
                await conn.executemany(query, args_list)
        except Exception as exc:
            logger.error(f"SQL execute_many error on query '{query[:100]}...': {exc}")
            raise

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[asyncpg.Connection]:
        """
        Async context manager providing transaction management with rollback on error.

        Yields:
            An active asyncpg.Connection bound to an active transaction.
        """
        if self._pool is None:
            raise RuntimeError("Database client is not connected. Call connect() first.")

        async with self._pool.acquire() as conn:
            async with conn.transaction():
                yield conn


# Module-level singleton instance
db = PostgreSQLClient()

__all__ = ["PostgreSQLClient", "db"]
