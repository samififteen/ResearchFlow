"""Cache layer: Redis when configured, in-process TTL cache otherwise."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from app.core.config import settings


class _MemoryCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[float, str]] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> str | None:
        async with self._lock:
            item = self._store.get(key)
            if not item:
                return None
            expires_at, value = item
            if expires_at < time.time():
                self._store.pop(key, None)
                return None
            return value

    async def set(self, key: str, value: str, ttl: int) -> None:
        async with self._lock:
            self._store[key] = (time.time() + ttl, value)

    async def incr(self, key: str, ttl: int) -> int:
        async with self._lock:
            item = self._store.get(key)
            now = time.time()
            if item and item[0] > now:
                count = int(json.loads(item[1])) + 1
                self._store[key] = (item[0], json.dumps(count))
                return count
            self._store[key] = (now + ttl, json.dumps(1))
            return 1

    async def delete(self, key: str) -> None:
        async with self._lock:
            self._store.pop(key, None)


class Cache:
    """Small async cache facade used for search results and rate limiting."""

    def __init__(self) -> None:
        self._memory = _MemoryCache()
        self._redis: Any = None
        self._redis_checked = False

    async def _client(self) -> Any:
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        if not settings.redis_url:
            return None
        try:  # pragma: no cover - depends on deployment
            import redis.asyncio as redis

            client = redis.from_url(settings.redis_url, decode_responses=True)
            await client.ping()
            self._redis = client
        except Exception:  # noqa: BLE001 - cache is best effort
            self._redis = None
        return self._redis

    async def get_json(self, key: str) -> Any | None:
        client = await self._client()
        try:
            raw = await client.get(key) if client else await self._memory.get(key)
        except Exception:  # noqa: BLE001
            raw = await self._memory.get(key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    async def set_json(self, key: str, value: Any, ttl: int | None = None) -> None:
        payload = json.dumps(value, default=str)
        ttl = ttl or settings.cache_ttl_seconds
        client = await self._client()
        try:
            if client:
                await client.set(key, payload, ex=ttl)
            else:
                await self._memory.set(key, payload, ttl)
        except Exception:  # noqa: BLE001
            await self._memory.set(key, payload, ttl)

    async def increment(self, key: str, ttl: int) -> int:
        client = await self._client()
        try:
            if client:
                count = await client.incr(key)
                if count == 1:
                    await client.expire(key, ttl)
                return int(count)
        except Exception:  # noqa: BLE001
            pass
        return await self._memory.incr(key, ttl)

    async def close(self) -> None:
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except Exception:  # noqa: BLE001
                pass


cache = Cache()
