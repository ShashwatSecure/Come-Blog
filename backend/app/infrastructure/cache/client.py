"""Redis cache client with transparent in-memory fallback for local/test runs."""

from __future__ import annotations

import threading
import time

import redis

from app.core.config import settings


class CacheClient:
    def __init__(self) -> None:
        self._memory: dict[str, tuple[float | None, str]] = {}
        self._lock = threading.Lock()
        self._client: redis.Redis | None = None

    def _redis(self) -> redis.Redis | None:
        if not settings.redis_url:
            return None
        if self._client is None:
            self._client = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=0.5)
        return self._client

    def ping(self) -> dict[str, str | bool]:
        client = self._redis()
        if client is None:
            return {"ok": True, "backend": "memory"}
        try:
            client.ping()
            return {"ok": True, "backend": "redis"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "backend": "memory_fallback", "error": type(exc).__name__}

    def get(self, key: str) -> str | None:
        client = self._redis()
        if client is not None:
            try:
                return client.get(key)
            except Exception:  # noqa: BLE001
                pass
        with self._lock:
            item = self._memory.get(key)
            if item is None:
                return None
            expires_at, value = item
            if expires_at is not None and time.monotonic() > expires_at:
                self._memory.pop(key, None)
                return None
            return value

    def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        client = self._redis()
        if client is not None:
            try:
                client.set(key, value, ex=ttl_seconds)
                return
            except Exception:  # noqa: BLE001
                pass
        expires_at = time.monotonic() + ttl_seconds if ttl_seconds else None
        with self._lock:
            self._memory[key] = (expires_at, value)


cache = CacheClient()
