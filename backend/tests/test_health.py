from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.core.cache import CacheClient, get_cache
from app.main import app


@pytest.mark.asyncio
async def test_root_endpoint(client: AsyncClient):
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "Jawhar" in data["name"]
    assert "docs_url" in data
    # Check headers added by middleware
    assert "X-Request-ID" in response.headers
    assert "X-Process-Time" in response.headers


@pytest.mark.asyncio
async def test_full_health_endpoint(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["database"]["status"] == "up"
    assert data["database"]["latency_ms"] is not None
    assert "version" in data
    assert "uptime_seconds" in data
    assert "python_version" in data


@pytest.mark.asyncio
async def test_readiness_probe(client: AsyncClient):
    response = await client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_liveness_probe(client: AsyncClient):
    response = await client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"


class StubCache(CacheClient):
    def __init__(self, *, enabled: bool, ping_result: bool) -> None:
        super().__init__(
            enabled=enabled,
            url="redis://localhost:6379/0",
            key_prefix="jawhar:",
            ttl_seconds=60,
        )
        self.ping_result = ping_result

    async def ping(self) -> bool:
        return self.ping_result


@pytest.mark.asyncio
async def test_health_reports_disabled_cache(client: AsyncClient):
    app.dependency_overrides[get_cache] = lambda: StubCache(enabled=False, ping_result=True)

    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["cache"]["status"] == "disabled"


@pytest.mark.asyncio
async def test_health_reports_ok_cache(client: AsyncClient):
    app.dependency_overrides[get_cache] = lambda: StubCache(enabled=True, ping_result=True)

    response = await client.get("/health")
    assert response.status_code == 200
    cache = response.json()["cache"]
    assert cache["status"] == "ok"
    assert cache["latency_ms"] is not None


@pytest.mark.asyncio
async def test_health_reports_degraded_cache(client: AsyncClient):
    app.dependency_overrides[get_cache] = lambda: StubCache(enabled=True, ping_result=False)

    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["cache"]["status"] == "degraded"
