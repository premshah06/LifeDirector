"""Test Suite 2 — Journal Entry API (Phase 2)."""
import io

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.models import JournalEntry, User


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
async def seed_user(db_session: AsyncSession):
    """
    Every test gets user id=1 in the DB (matches the stub get_current_user_id).
    Uses INSERT OR IGNORE so the fixture is safe when the session-scoped DB
    already has this user from a previous test.
    """
    from sqlalchemy import text
    await db_session.execute(
        text(
            "INSERT OR IGNORE INTO users (id, name, email, hashed_password, preferences) "
            "VALUES (1, 'Prem', 'prem@example.com', 'hashed', '{}')"
        )
    )
    await db_session.flush()
    yield


# ── Create ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_entry_text_only(client: AsyncClient) -> None:
    r = await client.post("/entries", data={"raw_text": "A cinematic day."})
    assert r.status_code == 201
    body = r.json()
    assert body["raw_text"] == "A cinematic day."
    assert body["audio_path"] is None
    assert body["is_deleted"] is False


@pytest.mark.asyncio
async def test_create_entry_with_audio_upload(client: AsyncClient) -> None:
    audio_bytes = b"RIFF" + b"\x00" * 40  # minimal fake WAV header
    r = await client.post(
        "/entries",
        files={"audio": ("test.wav", io.BytesIO(audio_bytes), "audio/wav")},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["audio_path"] is not None
    assert not body["audio_path"].startswith("/")  # must be relative


@pytest.mark.asyncio
async def test_create_entry_audio_too_large_returns_413(client: AsyncClient) -> None:
    big = b"\x00" * (26 * 1024 * 1024)  # 26MB > 25MB limit
    r = await client.post(
        "/entries",
        files={"audio": ("big.mp3", io.BytesIO(big), "audio/mpeg")},
    )
    assert r.status_code == 413


@pytest.mark.asyncio
async def test_create_entry_unsupported_format_returns_415(client: AsyncClient) -> None:
    r = await client.post(
        "/entries",
        files={"audio": ("clip.txt", io.BytesIO(b"not audio"), "text/plain")},
    )
    assert r.status_code == 415


@pytest.mark.asyncio
async def test_create_entry_no_content_returns_422(client: AsyncClient) -> None:
    r = await client.post("/entries", data={})
    assert r.status_code == 422


# ── List (pagination) ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_entries_paginated_cursor(client: AsyncClient) -> None:
    # Create 5 entries
    for i in range(5):
        await client.post("/entries", data={"raw_text": f"Entry {i}"})

    # First page of 3
    r1 = await client.get("/entries?limit=3")
    assert r1.status_code == 200
    p1 = r1.json()
    assert len(p1["items"]) == 3
    assert p1["next_cursor"] is not None

    # Second page using cursor
    r2 = await client.get(f"/entries?limit=3&cursor={p1['next_cursor']}")
    assert r2.status_code == 200
    p2 = r2.json()
    assert len(p2["items"]) == 2
    assert p2["next_cursor"] is None

    # No overlap between pages
    ids1 = {e["id"] for e in p1["items"]}
    ids2 = {e["id"] for e in p2["items"]}
    assert ids1.isdisjoint(ids2)


@pytest.mark.asyncio
async def test_get_entries_no_leaked_deleted(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    r = await client.post("/entries", data={"raw_text": "Will be deleted"})
    entry_id = r.json()["id"]

    await client.delete(f"/entries/{entry_id}")

    list_r = await client.get("/entries")
    ids = [e["id"] for e in list_r.json()["items"]]
    assert entry_id not in ids


# ── Get single ────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_soft_delete_returns_410_on_get(client: AsyncClient) -> None:
    r = await client.post("/entries", data={"raw_text": "Gone soon"})
    entry_id = r.json()["id"]

    await client.delete(f"/entries/{entry_id}")

    get_r = await client.get(f"/entries/{entry_id}")
    assert get_r.status_code == 410
    assert get_r.json()["code"] == "GONE"


@pytest.mark.asyncio
async def test_get_nonexistent_entry_returns_404(client: AsyncClient) -> None:
    r = await client.get("/entries/99999")
    assert r.status_code == 404


# ── Patch ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_patch_entry_updates_raw_text(client: AsyncClient) -> None:
    r = await client.post("/entries", data={"raw_text": "Original"})
    entry_id = r.json()["id"]

    patch_r = await client.patch(
        f"/entries/{entry_id}", json={"raw_text": "Updated text"}
    )
    assert patch_r.status_code == 200
    assert patch_r.json()["raw_text"] == "Updated text"


# ── Response shape ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_response_shape_matches_pydantic_schema(client: AsyncClient) -> None:
    r = await client.post("/entries", data={"raw_text": "Schema check"})
    body = r.json()
    required_fields = {"id", "user_id", "raw_text", "audio_path", "mood_score",
                       "tags", "created_at", "updated_at", "is_deleted"}
    assert required_fields.issubset(body.keys())


# ── Rate limiting ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_rate_limit_blocks_after_10_requests(
    unique_client: AsyncClient,
) -> None:
    """
    Uses `unique_client` (unique IP per test) so this test has a clean
    rate-limit counter regardless of what other tests ran before it.
    """
    responses = []
    for _ in range(12):
        r = await unique_client.post("/entries", data={"raw_text": "rate test"})
        responses.append(r.status_code)

    assert 429 in responses, "Expected a 429 after 10 requests/minute"


# ── Invalid cursor ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_invalid_cursor_returns_400(client: AsyncClient) -> None:
    r = await client.get("/entries?cursor=not_a_valid_cursor")
    assert r.status_code == 400
    assert r.json()["code"] == "BAD_CURSOR"
