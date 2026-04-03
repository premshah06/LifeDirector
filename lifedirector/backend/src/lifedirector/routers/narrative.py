"""
Routes for narrative chapters.

GET  /chapters          — paginated list of chapters for the current user
GET  /chapters/{id}     — single chapter
POST /chapters/generate — manually trigger generation (bypasses debounce)
"""
import base64
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from lifedirector.database import get_db
from lifedirector.models.narrative_chapter import NarrativeChapter
from lifedirector.routers.entries import get_current_user_id
from lifedirector.schemas.narrative import NarrativeChapterOut, NarrativeChapterPage
from lifedirector.services.narrative import NarrativeService

router = APIRouter(prefix="/chapters", tags=["narrative"])


def _encode_cursor(chapter_id: int, created_at: datetime) -> str:
    payload = json.dumps({"id": chapter_id, "ts": created_at.isoformat()})
    return base64.urlsafe_b64encode(payload.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[int, datetime]:
    payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
    return payload["id"], datetime.fromisoformat(payload["ts"])


@router.get("", response_model=NarrativeChapterPage)
async def list_chapters(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> NarrativeChapterPage:
    stmt = (
        select(NarrativeChapter)
        .where(NarrativeChapter.user_id == user_id)
        .order_by(NarrativeChapter.created_at.desc(), NarrativeChapter.id.desc())
    )

    if cursor:
        try:
            cursor_id, cursor_ts = _decode_cursor(cursor)
        except Exception:
            raise HTTPException(status_code=400, detail={"error": "Invalid cursor", "code": "BAD_CURSOR"})
        stmt = stmt.where(
            (NarrativeChapter.created_at < cursor_ts)
            | ((NarrativeChapter.created_at == cursor_ts) & (NarrativeChapter.id < cursor_id))
        )

    stmt = stmt.limit(limit + 1)
    result = await db.execute(stmt)
    rows = result.scalars().all()

    has_next = len(rows) > limit
    items = rows[:limit]
    next_cursor = _encode_cursor(items[-1].id, items[-1].created_at) if has_next and items else None

    return NarrativeChapterPage(
        items=[NarrativeChapterOut.model_validate(c) for c in items],
        next_cursor=next_cursor,
    )


@router.get("/{chapter_id}", response_model=NarrativeChapterOut)
async def get_chapter(
    chapter_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> NarrativeChapterOut:
    result = await db.execute(
        select(NarrativeChapter).where(
            NarrativeChapter.id == chapter_id,
            NarrativeChapter.user_id == user_id,
        )
    )
    chapter = result.scalar_one_or_none()
    if chapter is None:
        raise HTTPException(status_code=404, detail={"error": "Chapter not found", "code": "NOT_FOUND"})
    return NarrativeChapterOut.model_validate(chapter)


@router.post("/generate", response_model=NarrativeChapterOut, status_code=201)
async def trigger_generation(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> NarrativeChapterOut:
    """Manually trigger narrative generation, bypassing the debounce delay."""
    svc = NarrativeService()
    chapter = await svc.generate_for_user(user_id, db)
    if chapter is None:
        raise HTTPException(
            status_code=422,
            detail={"error": "No journal entries found to generate narrative", "code": "NO_ENTRIES"},
        )
    return NarrativeChapterOut.model_validate(chapter)
