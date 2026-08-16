from __future__ import annotations
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class CacheProvider(Protocol):
    name: str
    async def get(self, key: str) -> Any | None: ...
    async def set(self, key: str, value: Any, ttl: int | None = None) -> None: ...
    async def healthcheck(self) -> dict: ...
