"""
Asynchronous Redis client using redis.asyncio with graceful in-memory fallback support.
"""

import os
import json
import asyncio
from typing import Optional, List, Dict, Any
import redis.asyncio as aioredis
from dotenv import load_dotenv
from shared.logger import logger

load_dotenv()


class MockPubSub:
    """
    Lightweight in-memory PubSub fallback when Redis is omitted for prototyping.
    """

    def __init__(self) -> None:
        self.channel: Optional[str] = None
        self._queue: asyncio.Queue = asyncio.Queue()

    async def subscribe(self, channel: str) -> None:
        """Subscribe to an in-memory channel."""
        self.channel = channel
        logger.debug(f"[Fallback PubSub] Subscribed to {channel}")

    async def unsubscribe(self, channel: Optional[str] = None) -> None:
        """Unsubscribe from channel."""
        self.channel = None

    async def get_message(
        self, ignore_subscribe_messages: bool = False, timeout: float = 1.0
    ) -> Optional[Dict[str, Any]]:
        """Retrieve queued message with timeout."""
        try:
            msg = await asyncio.wait_for(self._queue.get(), timeout=timeout)
            return {"type": "message", "channel": self.channel, "data": msg}
        except asyncio.TimeoutError:
            return None

    async def close(self) -> None:
        """Close mock pubsub."""
        self.channel = None


class RedisClient:
    """
    Async Redis client supporting caching, rate-limiting hashes, sorted sets,
    and pub/sub messaging with seamless in-memory fallback for local prototyping.
    """

    def __init__(self) -> None:
        self.redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self._client: Optional[aioredis.Redis] = None
        self._fallback_mode: bool = False
        # In-memory storage for fallback mode
        self._mem_store: Dict[str, Any] = {}
        self._mem_zsets: Dict[str, Dict[str, float]] = {}
        self._mem_hashes: Dict[str, Dict[str, str]] = {}
        self._mock_subscribers: List[MockPubSub] = []

    async def connect(self) -> None:
        """
        Connect to Redis via redis.asyncio. If Redis is unavailable,
        gracefully activates in-memory prototype fallback.
        """
        try:
            logger.info(f"Connecting to Redis at {self.redis_url}...")
            client = aioredis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=2.0,
            )
            # Ping to verify reachability
            await client.ping()
            self._client = client
            self._fallback_mode = False
            logger.info("✅ Redis connected successfully.")
        except Exception as exc:
            logger.warning(
                f"⚠️ Redis is not available ({exc}). Operating in graceful in-memory fallback mode for local prototype."
            )
            self._client = None
            self._fallback_mode = True

    async def disconnect(self) -> None:
        """Close connection to Redis."""
        if self._client:
            logger.info("Closing Redis connection...")
            await self._client.aclose()
            self._client = None
            logger.info("Redis connection closed.")
        self._mem_store.clear()
        self._mem_zsets.clear()
        self._mem_hashes.clear()

    async def ping(self) -> bool:
        """
        Check if Redis or fallback is operational.

        Returns:
            True if connected to Redis or functioning in fallback mode.
        """
        if self._client is not None:
            try:
                return bool(await self._client.ping())
            except Exception:
                return False
        return self._fallback_mode

    async def set(
        self, key: str, value: Any, ttl: Optional[int] = None
    ) -> None:
        """
        JSON-serialize value and store key with optional TTL in seconds.

        Args:
            key: Cache key.
            value: Any JSON-serializable Python object.
            ttl: Optional time-to-live in seconds.
        """
        serialized = json.dumps(value, default=str)
        if self._client:
            try:
                await self._client.set(key, serialized, ex=ttl)
                return
            except Exception as exc:
                logger.error(f"Redis SET error on key '{key}': {exc}")

        # In-memory fallback
        self._mem_store[key] = serialized

    async def get(self, key: str) -> Optional[Any]:
        """
        Retrieve and JSON-deserialize value for a given key.

        Args:
            key: Cache key.

        Returns:
            Deserialized Python data or None if missing.
        """
        raw: Optional[str] = None
        if self._client:
            try:
                raw = await self._client.get(key)
            except Exception as exc:
                logger.error(f"Redis GET error on key '{key}': {exc}")

        if raw is None and self._fallback_mode:
            raw = self._mem_store.get(key)

        if raw is None:
            return None

        try:
            return json.loads(raw)
        except Exception:
            return raw

    async def delete(self, key: str) -> int:
        """Delete a key from storage."""
        if self._client:
            try:
                return await self._client.delete(key)
            except Exception as exc:
                logger.error(f"Redis DELETE error on key '{key}': {exc}")

        existed = key in self._mem_store
        self._mem_store.pop(key, None)
        self._mem_zsets.pop(key, None)
        self._mem_hashes.pop(key, None)
        return 1 if existed else 0

    async def exists(self, key: str) -> bool:
        """Check if key exists."""
        if self._client:
            try:
                return bool(await self._client.exists(key))
            except Exception as exc:
                logger.error(f"Redis EXISTS error on key '{key}': {exc}")

        return (
            key in self._mem_store
            or key in self._mem_zsets
            or key in self._mem_hashes
        )

    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration timer on key."""
        if self._client:
            try:
                return bool(await self._client.expire(key, seconds))
            except Exception as exc:
                logger.error(f"Redis EXPIRE error on key '{key}': {exc}")
        return self.exists(key)

    async def incr(self, key: str) -> int:
        """Increment integer value of key by 1."""
        return await self.incrby(key, 1)

    async def incrby(self, key: str, amount: int) -> int:
        """Increment integer value of key by specified amount."""
        if self._client:
            try:
                return await self._client.incrby(key, amount)
            except Exception as exc:
                logger.error(f"Redis INCRBY error on key '{key}': {exc}")

        current = int(self._mem_store.get(key, 0))
        new_val = current + amount
        self._mem_store[key] = str(new_val)
        return new_val

    # ── Sorted Set operations ───────────────────────────────────

    async def zadd(self, key: str, mapping: Dict[str, float]) -> int:
        """Add elements with scores into a sorted set."""
        if self._client:
            try:
                return await self._client.zadd(key, mapping)
            except Exception as exc:
                logger.error(f"Redis ZADD error on key '{key}': {exc}")

        zset = self._mem_zsets.setdefault(key, {})
        added = 0
        for member, score in mapping.items():
            if member not in zset:
                added += 1
            zset[member] = float(score)
        return added

    async def zrangebyscore(
        self, key: str, min_score: float, max_score: float
    ) -> List[str]:
        """Retrieve members with score between min_score and max_score."""
        if self._client:
            try:
                return await self._client.zrangebyscore(key, min_score, max_score)
            except Exception as exc:
                logger.error(f"Redis ZRANGEBYSCORE error on key '{key}': {exc}")

        zset = self._mem_zsets.get(key, {})
        filtered = [
            m for m, s in zset.items() if min_score <= s <= max_score
        ]
        filtered.sort(key=lambda m: zset[m])
        return filtered

    async def zcard(self, key: str) -> int:
        """Get cardinality of sorted set."""
        if self._client:
            try:
                return await self._client.zcard(key)
            except Exception as exc:
                logger.error(f"Redis ZCARD error on key '{key}': {exc}")

        return len(self._mem_zsets.get(key, {}))

    async def zremrangebyscore(
        self, key: str, min_score: float, max_score: float
    ) -> int:
        """Remove members whose scores fall within range."""
        if self._client:
            try:
                return await self._client.zremrangebyscore(key, min_score, max_score)
            except Exception as exc:
                logger.error(f"Redis ZREMRANGEBYSCORE error on key '{key}': {exc}")

        zset = self._mem_zsets.get(key, {})
        to_remove = [
            m for m, s in zset.items() if min_score <= s <= max_score
        ]
        for m in to_remove:
            del zset[m]
        return len(to_remove)

    # ── Pub/Sub operations ──────────────────────────────────────

    async def publish(self, channel: str, message: Any) -> int:
        """JSON-serialize message and publish to channel."""
        payload = json.dumps(message, default=str)
        if self._client:
            try:
                return await self._client.publish(channel, payload)
            except Exception as exc:
                logger.error(f"Redis PUBLISH error on channel '{channel}': {exc}")

        # In-memory distribution to mock subscribers
        count = 0
        for sub in list(self._mock_subscribers):
            if sub.channel == channel:
                await sub._queue.put(payload)
                count += 1
        return count

    async def get_pubsub(self) -> Any:
        """Return pubsub subscriber object."""
        if self._client:
            try:
                return self._client.pubsub()
            except Exception as exc:
                logger.error(f"Redis get_pubsub error: {exc}")

        mock_sub = MockPubSub()
        self._mock_subscribers.append(mock_sub)
        return mock_sub

    # ── Hash operations ─────────────────────────────────────────

    async def hset(self, name: str, mapping: Dict[str, Any]) -> int:
        """Set multiple hash fields."""
        str_mapping = {str(k): str(v) for k, v in mapping.items()}
        if self._client:
            try:
                return await self._client.hset(name, mapping=str_mapping)
            except Exception as exc:
                logger.error(f"Redis HSET error on name '{name}': {exc}")

        h = self._mem_hashes.setdefault(name, {})
        new_keys = sum(1 for k in str_mapping if k not in h)
        h.update(str_mapping)
        return new_keys

    async def hget(self, name: str, key: str) -> Optional[str]:
        """Get single hash field value."""
        if self._client:
            try:
                return await self._client.hget(name, key)
            except Exception as exc:
                logger.error(f"Redis HGET error on name '{name}', key '{key}': {exc}")

        return self._mem_hashes.get(name, {}).get(key)

    async def hgetall(self, name: str) -> Dict[str, str]:
        """Retrieve all fields and values in hash."""
        if self._client:
            try:
                return await self._client.hgetall(name)
            except Exception as exc:
                logger.error(f"Redis HGETALL error on name '{name}': {exc}")

        return dict(self._mem_hashes.get(name, {}))


# Module-level singleton instance
redis_client = RedisClient()

__all__ = ["RedisClient", "redis_client"]
