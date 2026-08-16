from __future__ import annotations
import importlib.util
from app.core.config import get_settings
from .base import CacheProvider
from .memory_cache import MemoryCache


def make_cache() -> CacheProvider:
    s = get_settings()
    choice = s.cache_provider.lower()
    if choice == "memory":
        return MemoryCache()
    if choice == "redis" or (choice == "auto" and importlib.util.find_spec("redis")):
        try:
            from .redis_cache import RedisCache
            return RedisCache()
        except Exception:  # noqa: BLE001
            return MemoryCache()
    return MemoryCache()
