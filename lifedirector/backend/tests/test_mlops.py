"""Test Suite — MLOps: Prompt Registry, Quality Scorer, Drift Detector, Feedback."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.models import NarrativeChapter, NarrativeQualityScore, User
from lifedirector.models.narrative_feedback import NarrativeFeedback
from lifedirector.models.prompt_version import PromptVersion
from lifedirector.services.drift_detector import DRIFT_THRESHOLD, DriftDetector
from lifedirector.services.prompt_registry import DEFAULT_SYSTEM_PROMPT, PromptRegistry
from lifedirector.services.quality_scorer import QualityScorer, ScoringError


# ── Helpers ───────────────────────────────────────────────────────────────────

def _uid() -> str:
    return uuid.uuid4().hex[:8]


async def _make_user(db: AsyncSession) -> User:
    user = User(name="T", email=f"{_uid()}@t.com", hashed_password="h", preferences={})
    db.add(user)
    await db.flush()
    return user


async def _make_chapter(db: AsyncSession, user_id: int, content: str = "x" * 200) -> NarrativeChapter:
    chapter = NarrativeChapter(
        user_id=user_id, title="T", content=content,
        cinematic_style="drama", arc_position="beginning",
    )
    db.add(chapter)
    await db.flush()
    return chapter


VALID_SCORER_RESPONSE = '{"coherence": 8.0, "vividness": 7.5, "emotional_resonance": 9.0, "rationale": "Strong"}'


# ── Prompt Registry ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_active_prompt_seeds_default(db_session: AsyncSession) -> None:
    registry = PromptRegistry()
    prompt = await registry.get_active(db_session, model_name=f"model-{_uid()}")
    assert prompt.version == 1
    assert prompt.is_active is True
    assert DEFAULT_SYSTEM_PROMPT in prompt.system_prompt


@pytest.mark.asyncio
async def test_create_new_version_deactivates_previous(db_session: AsyncSession) -> None:
    model = f"model-{_uid()}"
    registry = PromptRegistry()

    v1 = await registry.create_version(db_session, model, "Prompt v1", activate=True)
    v2 = await registry.create_version(db_session, model, "Prompt v2", activate=True)

    await db_session.refresh(v1)
    assert v1.is_active is False
    assert v2.is_active is True
    assert v2.version == 2


@pytest.mark.asyncio
async def test_activate_specific_version(db_session: AsyncSession) -> None:
    model = f"model-{_uid()}"
    registry = PromptRegistry()

    v1 = await registry.create_version(db_session, model, "v1", activate=True)
    v2 = await registry.create_version(db_session, model, "v2", activate=True)

    # Roll back to v1
    await registry.activate(db_session, v1.id)
    await db_session.refresh(v1)
    await db_session.refresh(v2)

    assert v1.is_active is True
    assert v2.is_active is False


@pytest.mark.asyncio
async def test_list_versions_returns_all(db_session: AsyncSession) -> None:
    model = f"model-{_uid()}"
    registry = PromptRegistry()
    for i in range(3):
        await registry.create_version(db_session, model, f"v{i}", activate=(i == 2))

    versions = await registry.list_versions(db_session, model)
    assert len(versions) == 3


@pytest.mark.asyncio
async def test_only_one_active_per_model(db_session: AsyncSession) -> None:
    model = f"model-{_uid()}"
    registry = PromptRegistry()
    for _ in range(4):
        await registry.create_version(db_session, model, "prompt", activate=True)

    versions = await registry.list_versions(db_session, model)
    active = [v for v in versions if v.is_active]
    assert len(active) == 1, f"Expected exactly 1 active prompt, got {len(active)}"


# ── Quality Scorer ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_quality_scorer_stores_scores(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    chapter = await _make_chapter(db_session, user.id)

    scorer = QualityScorer()
    with patch.object(scorer, "_call_scorer", return_value={
        "coherence": 8.0, "vividness": 7.5, "emotional_resonance": 9.0
    }):
        score = await scorer.score_chapter(chapter.id, db_session)

    assert score.coherence == 8.0
    assert score.vividness == 7.5
    assert score.emotional_resonance == 9.0
    assert score.composite_score == pytest.approx(8.17, abs=0.1)


@pytest.mark.asyncio
async def test_quality_scorer_composite_score_formula(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    chapter = await _make_chapter(db_session, user.id)

    scorer = QualityScorer()
    with patch.object(scorer, "_call_scorer", return_value={
        "coherence": 6.0, "vividness": 9.0, "emotional_resonance": 3.0
    }):
        score = await scorer.score_chapter(chapter.id, db_session)

    expected = round((6.0 + 9.0 + 3.0) / 3, 2)
    assert score.composite_score == expected


@pytest.mark.asyncio
async def test_quality_scorer_clamps_out_of_range(db_session: AsyncSession) -> None:
    """Model returning scores > 10 should be clamped, not fail."""
    user = await _make_user(db_session)
    chapter = await _make_chapter(db_session, user.id)

    scorer = QualityScorer()
    # Simulate model returning 11.0 — should clamp to 10.0
    original_call = scorer._call_scorer

    async def clamping_call(content):
        return {"coherence": 11.0, "vividness": -1.0, "emotional_resonance": 8.0}

    scorer._call_scorer = clamping_call
    score = await scorer.score_chapter(chapter.id, db_session)
    assert score.coherence == 10.0
    assert score.vividness == 0.0


@pytest.mark.asyncio
async def test_quality_scorer_upserts_on_rescore(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    chapter = await _make_chapter(db_session, user.id)

    scorer = QualityScorer()
    for coherence in [5.0, 8.0]:
        with patch.object(scorer, "_call_scorer", return_value={
            "coherence": coherence, "vividness": 7.0, "emotional_resonance": 6.0
        }):
            score = await scorer.score_chapter(chapter.id, db_session)

    # Only one record should exist, with the latest score
    from sqlalchemy import select
    result = await db_session.execute(
        select(NarrativeQualityScore).where(NarrativeQualityScore.chapter_id == chapter.id)
    )
    scores = result.scalars().all()
    assert len(scores) == 1
    assert scores[0].coherence == 8.0


@pytest.mark.asyncio
async def test_quality_scorer_records_iso_week(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    chapter = await _make_chapter(db_session, user.id)

    scorer = QualityScorer()
    with patch.object(scorer, "_call_scorer", return_value={
        "coherence": 7.0, "vividness": 7.0, "emotional_resonance": 7.0
    }):
        score = await scorer.score_chapter(chapter.id, db_session)

    # ISO week format: "YYYY-WNN"
    import re
    assert re.match(r"^\d{4}-W\d{2}$", score.iso_week), f"Bad iso_week: {score.iso_week}"


# ── Drift Detector ────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_drift_no_data_returns_no_alert(db_session: AsyncSession) -> None:
    detector = DriftDetector()
    report = await detector.get_report(db_session, model_version=f"no-model-{_uid()}")
    assert report.drift_detected is False
    assert report.current_avg is None


@pytest.mark.asyncio
async def test_drift_detected_when_score_drops(db_session: AsyncSession) -> None:
    """Insert 4 weeks of high scores then 1 week of low scores → drift detected."""
    user = await _make_user(db_session)
    model = f"drift-model-{_uid()}"

    async def _insert_week_scores(week: str, avg_score: float, n: int = 3) -> None:
        for _ in range(n):
            chapter = await _make_chapter(db_session, user.id)
            score = NarrativeQualityScore(
                chapter_id=chapter.id,
                coherence=avg_score,
                vividness=avg_score,
                emotional_resonance=avg_score,
                model_version=model,
                iso_week=week,
            )
            db_session.add(score)
        await db_session.flush()

    # 4 baseline weeks with high scores (~8.0)
    await _insert_week_scores("2025-W08", 8.0)
    await _insert_week_scores("2025-W09", 8.2)
    await _insert_week_scores("2025-W10", 7.8)
    await _insert_week_scores("2025-W11", 8.1)
    # Current week — significant drop (~5.0, ~37.5% below rolling avg)
    await _insert_week_scores("2025-W12", 5.0)

    detector = DriftDetector()
    report = await detector.get_report(db_session, model_version=model)

    assert report.drift_detected is True
    assert report.pct_change is not None
    assert report.pct_change < -DRIFT_THRESHOLD


@pytest.mark.asyncio
async def test_drift_not_detected_on_stable_scores(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    model = f"stable-model-{_uid()}"

    for week in ["2025-W08", "2025-W09", "2025-W10", "2025-W11", "2025-W12"]:
        chapter = await _make_chapter(db_session, user.id)
        score = NarrativeQualityScore(
            chapter_id=chapter.id,
            coherence=8.0, vividness=8.0, emotional_resonance=8.0,
            model_version=model, iso_week=week,
        )
        db_session.add(score)
    await db_session.flush()

    detector = DriftDetector()
    report = await detector.get_report(db_session, model_version=model)
    assert report.drift_detected is False


# ── Feedback ──────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_submit_feedback_thumbs_up(client: AsyncClient, db_session: AsyncSession) -> None:
    from sqlalchemy import text
    await db_session.execute(
        text("INSERT OR IGNORE INTO users (id,name,email,hashed_password,preferences) VALUES (1,'T','t@t.com','h','{}')")
    )
    chapter = await _make_chapter(db_session, user_id=1)
    await db_session.flush()

    r = await client.post(
        f"/chapters/{chapter.id}/feedback",
        json={"rating": "up", "comment": "Loved it!"},
    )
    assert r.status_code == 201
    assert r.json()["rating"] == "up"


@pytest.mark.asyncio
async def test_submit_feedback_invalid_rating(client: AsyncClient, db_session: AsyncSession) -> None:
    from sqlalchemy import text
    await db_session.execute(
        text("INSERT OR IGNORE INTO users (id,name,email,hashed_password,preferences) VALUES (1,'T','t@t.com','h','{}')")
    )
    chapter = await _make_chapter(db_session, user_id=1)
    await db_session.flush()

    r = await client.post(
        f"/chapters/{chapter.id}/feedback",
        json={"rating": "meh"},
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_feedback_upserts_on_resubmit(client: AsyncClient, db_session: AsyncSession) -> None:
    from sqlalchemy import select, text
    await db_session.execute(
        text("INSERT OR IGNORE INTO users (id,name,email,hashed_password,preferences) VALUES (1,'T','t@t.com','h','{}')")
    )
    chapter = await _make_chapter(db_session, user_id=1)
    await db_session.flush()

    await client.post(f"/chapters/{chapter.id}/feedback", json={"rating": "up"})
    await client.post(f"/chapters/{chapter.id}/feedback", json={"rating": "down", "comment": "Changed mind"})

    result = await db_session.execute(
        select(NarrativeFeedback).where(
            NarrativeFeedback.chapter_id == chapter.id,
            NarrativeFeedback.user_id == 1,
        )
    )
    records = result.scalars().all()
    assert len(records) == 1
    assert records[0].rating == "down"
