"""Checkpoint 0 — health endpoint smoke test."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_returns_200(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_health_response_shape(client: AsyncClient) -> None:
    response = await client.get("/health")
    body = response.json()
    assert "status" in body
    assert "checks" in body
    assert "version" in body
    assert "database" in body["checks"]


@pytest.mark.asyncio
async def test_health_database_ok(client: AsyncClient) -> None:
    response = await client.get("/health")
    body = response.json()
    assert body["checks"]["database"] == "ok"
