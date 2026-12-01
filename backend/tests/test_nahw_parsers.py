from __future__ import annotations

from httpx import AsyncClient

from app.services import nahw_service


async def test_parser_availability_reports_both_sidecars(
    client: AsyncClient, monkeypatch
) -> None:
    nahw_service._PROBE_CACHE.clear()

    async def fake_probe(url: str) -> tuple[bool, str | None]:
        if "8765" in url:
            return True, None
        return False, "Farasa parser artifacts are not installed"

    monkeypatch.setattr(nahw_service, "_probe_sidecar", fake_probe)

    response = await client.get("/api/v1/nahw/parsers")

    assert response.status_code == 200
    parsers = {item["id"]: item for item in response.json()["parsers"]}
    assert set(parsers) == {"camelparser2.0", "farasa"}
    assert parsers["camelparser2.0"]["available"] is True
    assert parsers["camelparser2.0"]["detail"] is None
    assert parsers["farasa"]["available"] is False
    assert "not installed" in parsers["farasa"]["detail"]
