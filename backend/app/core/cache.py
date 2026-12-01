from __future__ import annotations

import importlib
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, Protocol, TypeVar, cast
from urllib.parse import urlencode

from fastapi import Request
from fastapi.encoders import jsonable_encoder

from app.core.logging import get_logger

logger = get_logger("core.cache")

T = TypeVar("T")


class CacheBackend(Protocol):
    async def get(self, name: str) -> str | None: ...

    async def set(self, name: str, value: str, ex: int | None = None) -> None: ...

    async def delete(self, name: str) -> None: ...

    async def ping(self) -> bool: ...

    def scan_iter(self, match: str) -> AsyncIterator[str]: ...


class CacheClient:
    def __init__(
        self,
        *,
        enabled: bool,
        url: str,
        key_prefix: str,
        ttl_seconds: int,
        backend: CacheBackend | None = None,
    ) -> None:
        self.enabled = enabled
        self.url = url
        self.key_prefix = key_prefix
        self.ttl_seconds = ttl_seconds
        self._backend = backend
        self._failed = False

    def make_key(self, key: str) -> str:
        return f"{self.key_prefix}{key}"

    def _degrade(self, error: Exception) -> None:
        if not self._failed:
            logger.warning("Redis cache unavailable; disabling cache: %s", error)
        self._failed = True

    def _get_backend(self) -> CacheBackend | None:
        if not self.enabled or self._failed:
            return None
        if self._backend is None:
            try:
                redis_asyncio = importlib.import_module("redis.asyncio")
                self._backend = cast(
                    CacheBackend,
                    redis_asyncio.from_url(self.url, decode_responses=True),
                )
            except Exception as exc:
                self._degrade(exc)
                return None
        return self._backend

    async def _call(self, operation: Callable[[CacheBackend], Awaitable[T]]) -> T | None:
        backend = self._get_backend()
        if backend is None:
            return None
        try:
            return await operation(backend)
        except Exception as exc:
            self._degrade(exc)
            return None

    async def get(self, key: str) -> str | None:
        return await self._call(lambda backend: backend.get(self.make_key(key)))

    async def set(self, key: str, value: str) -> None:
        await self._call(
            lambda backend: backend.set(self.make_key(key), value, ex=self.ttl_seconds)
        )

    async def delete(self, key: str) -> None:
        await self._call(lambda backend: backend.delete(self.make_key(key)))

    async def clear_prefix(self, namespace: str) -> None:
        pattern = self.make_key(f"{namespace}*")

        async def clear(backend: CacheBackend) -> None:
            keys = [str(key) async for key in backend.scan_iter(match=pattern)]
            for key in keys:
                await backend.delete(key)

        await self._call(clear)

    async def ping(self) -> bool:
        result = await self._call(lambda backend: backend.ping())
        return result is True


def get_cache(request: Request) -> CacheClient:
    cache: CacheClient = request.app.state.cache
    return cache


def make_request_cache_key(name: str, request: Request) -> str:
    query_items = sorted(request.query_params.multi_items())
    if not query_items:
        return name
    return f"{name}?{urlencode(query_items, doseq=True)}"


async def cached_json(
    cache: CacheClient,
    key: str,
    producer: Callable[[], Awaitable[T]],
) -> T:
    if cache.enabled:
        raw = await cache.get(key)
        if raw is not None:
            try:
                return cast(T, json.loads(raw))
            except (TypeError, ValueError):
                logger.warning("Ignoring invalid cached JSON for %s", key)
    value = await producer()
    if cache.enabled:
        payload: Any = jsonable_encoder(value)
        await cache.set(key, json.dumps(payload, ensure_ascii=False))
    return value
