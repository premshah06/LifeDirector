"""Test Suite 1 — Database layer (Phase 1)."""
import time
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.models import EmotionTag, JournalEntry, User


# ── Helpers ───────────────────────────────────────────────────────────────────

def make_user(**kwargs) -> User:
    """Each call generates a unique email to avoid UNIQUE constraint collisions."""
    defaults = dict(
        name="Test User",
        email=f"user-{uuid.uuid4().hex[:8]}@example.com",
        hashed_password="hashed_pw",
        preferences={},
    )
    return User(**{**defaults, **kwargs})


def make_entry(user_id: int, **kwargs) -> JournalEntry:
    defaults = dict(raw_text="Today was a good day.", tags=[])
    return JournalEntry(user_id=user_id, **{**defaults, **kwargs})


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_user(db_session: AsyncSession) -> None:
    user = make_user()
    db_session.add(user)
    await db_session.flush()
    assert user.id is not None
    assert user.preferences == {}


@pytest.mark.asyncio
async def test_create_journal_entry_with_user(db_session: AsyncSession) -> None:
    user = make_user()
    db_session.add(user)
    await db_session.flush()

    entry = make_entry(user_id=user.id)
    db_session.add(entry)
    await db_session.flush()

    assert entry.id is not None
    assert entry.user_id == user.id
    assert entry.deleted_at is None
    assert entry.audio_path is None


@pytest.mark.asyncio
async def test_cascade_delete_entries_on_user_delete(db_session: AsyncSession) -> None:
    """Requires PRAGMA foreign_keys=ON — set in conftest test_engine fixture."""
    user = make_user()
    db_session.add(user)
    await db_session.flush()

    entry = make_entry(user_id=user.id)
    db_session.add(entry)
    await db_session.flush()
    entry_id = entry.id

    await db_session.delete(user)
    await db_session.flush()

    # Expire cache so SQLAlchemy re-queries
    db_session.expire_all()
    result = await db_session.get(JournalEntry, entry_id)
    assert result is None, "Entry should be cascade-deleted with user"


@pytest.mark.asyncio
async def test_mood_score_validation_rejects_out_of_range(db_session: AsyncSession) -> None:
    """SQLite CHECK constraint on mood_score must reject values outside [0.0, 1.0]."""
    user = make_user()
    db_session.add(user)
    await db_session.flush()

    entry = make_entry(user_id=user.id, mood_score=1.5)
    db_session.add(entry)

    with pytest.raises(Exception):
        # SQLite fires the CHECK constraint on the actual INSERT
        await db_session.flush()
        await db_session.execute(text("SELECT 1"))


@pytest.mark.asyncio
async def test_null_audio_path_allowed(db_session: AsyncSession) -> None:
    user = make_user()
    db_session.add(user)
    await db_session.flush()

    entry = make_entry(user_id=user.id, audio_path=None)
    db_session.add(entry)
    await db_session.flush()

    assert entry.audio_path is None


@pytest.mark.asyncio
async def test_preferences_default_empty_dict(db_session: AsyncSession) -> None:
    user = make_user()
    db_session.add(user)
    await db_session.flush()
    assert user.preferences == {}
    assert user.preferences is not None


@pytest.mark.asyncio
async def test_soft_delete_sets_deleted_at(db_session: AsyncSession) -> None:
    user = make_user()
    db_session.add(user)
    await db_session.flush()

    entry = make_entry(user_id=user.id)
    db_session.add(entry)
    await db_session.flush()

    entry.deleted_at = datetime.now(timezone.utc)
    await db_session.flush()

    assert entry.is_deleted is True


@pytest.mark.asyncio
async def test_composite_index_query_performance(db_session: AsyncSession) -> None:
    """
    Feed query on (user_id, created_at) must complete in < 50ms on 10k rows.

    We assign distinct created_at values via raw SQL to ensure the index is
    actually exercised — server_default assigns the same timestamp to all rows
    flushed in one transaction, which would make ORDER BY degenerate.
    """
    user = make_user()
    db_session.add(user)
    await db_session.flush()

    # Insert 10k rows with distinct timestamps using executemany
    await db_session.execute(
        text(
            "INSERT INTO journal_entries (user_id, raw_text, tags, created_at, updated_at) "
            "SELECT :uid, 'Entry ' || value, '[]', "
            "  datetime('2024-01-01', '+' || value || ' seconds'), "
            "  datetime('2024-01-01', '+' || value || ' seconds') "
            "FROM generate_series(0, 9999)"
        ),
        {"uid": user.id},
    )
    await db_session.flush()

    start = time.perf_counter()
    result = await db_session.execute(
        text(
            "SELECT id FROM journal_entries "
            "WHERE user_id = :uid AND deleted_at IS NULL "
            "ORDER BY created_at DESC LIMIT 20"
        ),
        {"uid": user.id},
    )
    result.fetchall()
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert elapsed_ms < 50, f"Feed query took {elapsed_ms:.1f}ms — exceeds 50ms budget"


@pytest.mark.asyncio
async def test_emotion_tag_intensity_range(db_session: AsyncSession) -> None:
    user = make_user()
    db_session.add(user)
    await db_session.flush()

    entry = make_entry(user_id=user.id)
    db_session.add(entry)
    await db_session.flush()

    bad_tag = EmotionTag(entry_id=entry.id, emotion="joy", intensity=2.0, model_detected=True)
    db_session.add(bad_tag)

    with pytest.raises(Exception):
        await db_session.flush()
        await db_session.execute(text("SELECT 1"))
