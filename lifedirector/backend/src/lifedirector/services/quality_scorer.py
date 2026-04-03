"""
QualityScorer — uses a secondary Ollama call to score narrative chapters.

Scores three dimensions 0–10:
  - coherence:           logical flow, consistent voice, no contradictions
  - vividness:           sensory detail, imagery, show-don't-tell
  - emotional_resonance: emotional depth, relatability, impact

Results stored in narrative_quality_scores and used by DriftDetector.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

import ollama
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.config import get_settings
from lifedirector.database import AsyncSessionLocal
from lifedirector.models.narrative_chapter import NarrativeChapter
from lifedirector.models.narrative_quality_score import NarrativeQualityScore
from lifedirector.services.sse import sse_manager

log = structlog.get_logger()
settings = get_settings()

SCORER_PROMPT = """\
You are a literary quality evaluator. Rate the following narrative chapter on three dimensions.
Return ONLY a JSON object — no markdown, no explanation:

{
  "coherence": <float 0-10>,
  "vividness": <float 0-10>,
  "emotional_resonance": <float 0-10>,
  "rationale": "<one sentence explaining the scores>"
}

Scoring guide:
- coherence: Does the narrative flow logically? Is the voice consistent?
- vividness: Is sensory language used? Does it show rather than tell?
- emotional_resonance: Does it evoke genuine emotion? Is it relatable?

Chapter to evaluate:
---
{content}
---
"""


class ScoringError(Exception):
    pass


class QualityScorer:
    def __init__(self, ollama_host: str | None = None) -> None:
        self._client = ollama.AsyncClient(
            host=ollama_host or settings.ollama_host,
            timeout=60,  # scoring is faster than generation
        )

    async def score_chapter(self, chapter_id: int, db: AsyncSession) -> NarrativeQualityScore:
        result = await db.execute(
            select(NarrativeChapter).where(NarrativeChapter.id == chapter_id)
        )
        chapter = result.scalar_one_or_none()
        if chapter is None:
            raise ScoringError(f"Chapter {chapter_id} not found")

        scores = await self._call_scorer(chapter.content)

        iso_week = datetime.now(timezone.utc).strftime("%G-W%V")

        # Upsert: re-score replaces previous score
        existing = await db.execute(
            select(NarrativeQualityScore).where(NarrativeQualityScore.chapter_id == chapter_id)
        )
        record = existing.scalar_one_or_none()
        if record is None:
            record = NarrativeQualityScore(chapter_id=chapter_id)
            db.add(record)

        record.coherence = scores["coherence"]
        record.vividness = scores["vividness"]
        record.emotional_resonance = scores["emotional_resonance"]
        record.model_version = settings.ollama_narrative_model
        record.iso_week = iso_week

        await db.flush()
        await db.refresh(record)

        log.info(
            "quality_scored",
            chapter_id=chapter_id,
            composite=record.composite_score,
            week=iso_week,
        )

        await sse_manager.emit(
            user_id=chapter.user_id,
            event="quality.scored",
            data={
                "chapter_id": chapter_id,
                "coherence": record.coherence,
                "vividness": record.vividness,
                "emotional_resonance": record.emotional_resonance,
                "composite": record.composite_score,
            },
        )

        return record

    async def _call_scorer(self, content: str) -> dict[str, float]:
        prompt = SCORER_PROMPT.format(content=content[:3000])  # cap input length

        response = await self._client.chat(
            model=settings.ollama_narrative_model,
            messages=[{"role": "user", "content": prompt}],
            stream=False,
        )
        raw = response["message"]["content"]

        try:
            cleaned = self._extract_json(raw)
            data = json.loads(cleaned)
            return {
                "coherence": float(max(0.0, min(10.0, data["coherence"]))),
                "vividness": float(max(0.0, min(10.0, data["vividness"]))),
                "emotional_resonance": float(max(0.0, min(10.0, data["emotional_resonance"]))),
            }
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            raise ScoringError(f"Failed to parse scorer output: {exc}. Raw: {raw[:200]}") from exc

    @staticmethod
    def _extract_json(text: str) -> str:
        text = re.sub(r"```(?:json)?\s*", "", text).strip()
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("No JSON in scorer response")
        return text[start : end + 1]


async def score_chapter_background(chapter_id: int) -> None:
    """Background task entry point — opens its own DB session."""
    async with AsyncSessionLocal() as db:
        try:
            scorer = QualityScorer()
            await scorer.score_chapter(chapter_id, db)
            await db.commit()

            # Run drift check after every new score
            from lifedirector.services.drift_detector import DriftDetector
            async with AsyncSessionLocal() as drift_db:
                await DriftDetector().check(drift_db, model_version=settings.ollama_narrative_model)
        except Exception as exc:
            log.error("quality_score_background_failed", chapter_id=chapter_id, error=str(exc))
