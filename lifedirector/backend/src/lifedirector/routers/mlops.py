"""
MLOps routes:

GET  /mlops/prompts                    — list prompt versions for a model
POST /mlops/prompts                    — create new prompt version
POST /mlops/prompts/{id}/activate      — activate a specific version
GET  /mlops/drift                      — drift report for a model
GET  /chapters/{id}/quality            — quality score for a chapter
POST /chapters/{id}/feedback           — submit thumbs-up/down feedback
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lifedirector.config import get_settings
from lifedirector.database import get_db
from lifedirector.models.narrative_feedback import RATING_VALUES, NarrativeFeedback
from lifedirector.models.narrative_quality_score import NarrativeQualityScore
from lifedirector.models.prompt_version import PromptVersion
from lifedirector.routers.entries import get_current_user_id
from lifedirector.services.drift_detector import DriftDetector
from lifedirector.services.prompt_registry import PromptRegistry

settings = get_settings()
router = APIRouter(tags=["mlops"])


# ── Pydantic schemas (inline — small enough not to need a separate file) ──────

class PromptVersionOut(BaseModel):
    id: int
    model_name: str
    version: int
    system_prompt: str
    change_notes: str | None
    is_active: bool

    model_config = {"from_attributes": True}


class PromptVersionCreate(BaseModel):
    model_name: str = Field(default_factory=lambda: settings.ollama_narrative_model)
    system_prompt: str = Field(..., min_length=50)
    change_notes: str | None = None
    activate: bool = True


class FeedbackCreate(BaseModel):
    rating: str = Field(..., pattern="^(up|down)$")
    comment: str | None = Field(None, max_length=2000)


class FeedbackOut(BaseModel):
    id: int
    chapter_id: int
    rating: str
    comment: str | None

    model_config = {"from_attributes": True}


class QualityScoreOut(BaseModel):
    chapter_id: int
    coherence: float
    vividness: float
    emotional_resonance: float
    composite_score: float
    model_version: str
    iso_week: str

    model_config = {"from_attributes": True}


class DriftReportOut(BaseModel):
    model_version: str
    current_week: str
    current_avg: float | None
    rolling_avg: float | None
    drift_detected: bool
    pct_change: float | None
    weeks_analysed: list[dict]


# ── Prompt registry ───────────────────────────────────────────────────────────

@router.get("/mlops/prompts", response_model=list[PromptVersionOut])
async def list_prompts(
    model_name: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[PromptVersionOut]:
    model = model_name or settings.ollama_narrative_model
    registry = PromptRegistry()
    versions = await registry.list_versions(db, model)
    return [PromptVersionOut.model_validate(v) for v in versions]


@router.post("/mlops/prompts", response_model=PromptVersionOut, status_code=201)
async def create_prompt(
    body: PromptVersionCreate,
    db: AsyncSession = Depends(get_db),
) -> PromptVersionOut:
    registry = PromptRegistry()
    version = await registry.create_version(
        db,
        model_name=body.model_name,
        system_prompt=body.system_prompt,
        notes=body.change_notes,
        activate=body.activate,
    )
    await db.commit()
    return PromptVersionOut.model_validate(version)


@router.post("/mlops/prompts/{prompt_id}/activate", response_model=PromptVersionOut)
async def activate_prompt(
    prompt_id: int,
    db: AsyncSession = Depends(get_db),
) -> PromptVersionOut:
    registry = PromptRegistry()
    try:
        version = await registry.activate(db, prompt_id)
        await db.commit()
        return PromptVersionOut.model_validate(version)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail={"error": str(exc), "code": "NOT_FOUND"})


# ── Drift report ──────────────────────────────────────────────────────────────

@router.get("/mlops/drift", response_model=DriftReportOut)
async def drift_report(
    model_version: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> DriftReportOut:
    model = model_version or settings.ollama_narrative_model
    report = await DriftDetector().get_report(db, model_version=model)
    return DriftReportOut(
        model_version=report.model_version,
        current_week=report.current_week,
        current_avg=report.current_avg,
        rolling_avg=report.rolling_avg,
        drift_detected=report.drift_detected,
        pct_change=report.pct_change,
        weeks_analysed=report.weeks_analysed,
    )


# ── Quality scores ────────────────────────────────────────────────────────────

@router.get("/chapters/{chapter_id}/quality", response_model=QualityScoreOut)
async def get_quality_score(
    chapter_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> QualityScoreOut:
    result = await db.execute(
        select(NarrativeQualityScore).where(NarrativeQualityScore.chapter_id == chapter_id)
    )
    score = result.scalar_one_or_none()
    if score is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "Quality score not yet computed", "code": "NOT_SCORED"},
        )
    return QualityScoreOut.model_validate(score)


# ── Feedback ──────────────────────────────────────────────────────────────────

@router.post("/chapters/{chapter_id}/feedback", response_model=FeedbackOut, status_code=201)
async def submit_feedback(
    chapter_id: int,
    body: FeedbackCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> FeedbackOut:
    # Upsert: one feedback record per user per chapter
    result = await db.execute(
        select(NarrativeFeedback).where(
            NarrativeFeedback.chapter_id == chapter_id,
            NarrativeFeedback.user_id == user_id,
        )
    )
    feedback = result.scalar_one_or_none()

    if feedback is None:
        feedback = NarrativeFeedback(chapter_id=chapter_id, user_id=user_id)
        db.add(feedback)

    feedback.rating = body.rating
    feedback.comment = body.comment
    await db.flush()
    await db.refresh(feedback)
    return FeedbackOut.model_validate(feedback)


@router.get("/chapters/{chapter_id}/feedback", response_model=list[FeedbackOut])
async def get_feedback(
    chapter_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[FeedbackOut]:
    result = await db.execute(
        select(NarrativeFeedback).where(NarrativeFeedback.chapter_id == chapter_id)
    )
    return [FeedbackOut.model_validate(f) for f in result.scalars().all()]
