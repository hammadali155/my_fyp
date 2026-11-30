from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

import pytest

from app.core.cache import CacheClient, cached_json


class FakeBackend:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.store: dict[str, str] = {}
        self.calls: list[tuple[Any, ...]] = []

    async def get(self, name: str) -> str | None:
        self.calls.append(("get", name))
        if self.fail:
            raise RuntimeError("redis down")
        return self.store.get(name)

    async def set(self, name: str, value: str, ex: int | None = None) -> None:
        self.calls.append(("set", name, value, ex))
        if self.fail:
            raise RuntimeError("redis down")
        self.store[name] = value

    async def delete(self, name: str) -> None:
        self.calls.append(("delete", name))
        if self.fail:
            raise RuntimeError("redis down")
        self.store.pop(name, None)

    async def scan_iter(self, match: str) -> AsyncIterator[str]:
        self.calls.append(("scan_iter", match))
        if self.fail:
            raise RuntimeError("redis down")
        for key in list(self.store):
            if key.startswith(match.removesuffix("*")):
                yield key

    async def ping(self) -> bool:
        self.calls.append(("ping",))
        if self.fail:
            raise RuntimeError("redis down")
        return True


def make_cache(backend: FakeBackend, *, enabled: bool = True) -> CacheClient:
    return CacheClient(
        enabled=enabled,
        url="redis://localhost:6379/0",
        key_prefix="jawhar:",
        ttl_seconds=60,
        backend=backend,
    )


def test_disabled_cache_never_calls_backend() -> None:
    backend = FakeBackend()
    cache = make_cache(backend, enabled=False)

    assert cache.enabled is False
    assert cache.make_key("anything") == "jawhar:anything"


async def test_disabled_cache_is_noop() -> None:
    backend = FakeBackend()
    cache = make_cache(backend, enabled=False)

    assert await cache.get("quran:surahs") is None
    await cache.set("quran:surahs", "{}")
    await cache.delete("quran:surahs")
    await cache.clear_prefix("quran:")

    assert backend.calls == []


async def test_cache_uses_exact_prefix_and_ttl() -> None:
    backend = FakeBackend()
    cache = make_cache(backend)

    await cache.set("quran:surahs", '{"items": []}')
    assert backend.calls == [("set", "jawhar:quran:surahs", '{"items": []}', 60)]

    assert await cache.get("quran:surahs") == '{"items": []}'
    assert backend.calls[-1] == ("get", "jawhar:quran:surahs")

    await cache.delete("quran:surahs")
    assert backend.calls[-1] == ("delete", "jawhar:quran:surahs")

    await cache.set("quran:verses:1", "1")
    await cache.clear_prefix("quran:")
    assert ("scan_iter", "jawhar:quran:*") in backend.calls
    assert ("delete", "jawhar:quran:verses:1") in backend.calls


async def test_cache_failure_degrades_to_noop_and_logs_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    backend = FakeBackend(fail=True)
    cache = make_cache(backend)

    with caplog.at_level(logging.WARNING, logger="jawhar.core.cache"):
        assert await cache.get("quran:surahs") is None
        await cache.set("quran:surahs", "{}")
        await cache.delete("quran:surahs")
        await cache.clear_prefix("quran:")
        assert await cache.ping() is False

    failures = [r for r in caplog.records if "Redis cache" in r.message]
    assert len(failures) == 1
    assert backend.calls == [("get", "jawhar:quran:surahs")]


async def test_cached_json_reuses_serialized_result() -> None:
    backend = FakeBackend()
    cache = make_cache(backend)
    calls = 0

    async def producer() -> dict[str, Any]:
        nonlocal calls
        calls += 1
        return {"items": [" Faith "], "total": 1}

    first = await cached_json(cache, "quran:roots", producer)
    second = await cached_json(cache, "quran:roots", producer)

    assert first == second == {"items": [" Faith "], "total": 1}
    assert calls == 1
    assert backend.store == {"jawhar:quran:roots": '{"items": [" Faith "], "total": 1}'}
