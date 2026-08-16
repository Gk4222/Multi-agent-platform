from __future__ import annotations
import json
from typing import Any
import redis.asyncio as aioredis
from app.core.config import get_settings


class RedisCache:
    name = "redis"

    def __init__(self) -> None:
        self._client = aioredis.from_url(get_settings().redis_url, decode_responses=True)

    async def get(self, key: str) -> Any | None:
        raw = await self._client.get(key)
        return json.loads(raw) if raw else None

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        await self._client.set(key, json.dumps(value), ex=ttl)

    async def healthcheck(self) -> dict:
        try:
            await self._client.ping()
            return {"available": True, "detail": "redis connected"}
        except Exception as exc:  # noqa: BLE001
            return {"available": False, "detail": f"{type(exc).__name__}: {exc}"}
