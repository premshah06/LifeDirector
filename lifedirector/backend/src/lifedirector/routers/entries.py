import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from lifedirector.config import Settings, get_settings
from lifedirector.database import AsyncSessionLocal, get_db
from lifedirector.main import limiter
from lifedirector.services.transcription import TranscriptionService
from lifedirector.services.narrative import debounce_manager
from lifedirector.models.journal_entry import JournalEntry
from lifedirector.schemas.journal import (
    ErrorResponse,
    JournalEntryCreate,
    JournalEntryOut,
    JournalEntryPage,
    JournalEntryPatch,
)

router = APIRouter(prefix="/entries", tags=["journal"])

_transcription_service = TranscriptionService()


async def _transcribe_in_background(entry_id: int) -> None:
    """Background task: opens its own DB session (request session is already closed)."""
    async with AsyncSessionLocal() as session:
        await _transcription_service.transcribe_entry(entry_id, session)

# Stub: replaced in Phase 7 with real JWT dependency
async def get_current_user_id() -> int:
    return 1  # hardcoded until auth is wired in Phase 7


def _entry_query(user_id: int):
    """Base query: load entry with relations, exclude deleted."""
    return (
        select(JournalEntry)
        .where(JournalEntry.user_id == user_id, JournalEntry.deleted_at.is_(None))
        .options(
            selectinload(JournalEntry.audio_transcript),
            selectinload(JournalEntry.emotion_tags),
        )
    )


# ── POST /entries ─────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=JournalEntryOut,
    status_code=201,
    responses={413: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
@limiter.limit("10/minute")
async def create_entry(
    request: Request,
    background_tasks: BackgroundTasks,
    body: JournalEntryCreate = Depends(),
    audio: UploadFile | None = File(default=None),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user_id: int = Depends(get_current_user_id),
) -> JournalEntryOut:
    # Validate: at least text or audio must be provided
    if not body.raw_text and audio is None:
        raise HTTPException(
            status_code=422,
            detail={"error": "Provide raw_text or an audio file", "code": "MISSING_CONTENT"},
        )

    audio_path: str | None = None

    if audio is not None:
        # Enforce size limit before reading full file
        contents = await audio.read(settings.max_audio_size_bytes + 1)
        if len(contents) > settings.max_audio_size_bytes:
            raise HTTPException(
                status_code=413,
                detail={"error": f"Audio exceeds {settings.max_audio_size_mb}MB limit", "code": "AUDIO_TOO_LARGE"},
            )

        # Validate MIME type
        allowed = {"audio/mpeg", "audio/wav", "audio/x-wav", "audio/mp4", "audio/webm", "audio/x-m4a"}
        content_type = audio.content_type or ""
        if content_type not in allowed:
            raise HTTPException(
                status_code=415,
                detail={"error": f"Unsupported audio type: {content_type}", "code": "UNSUPPORTED_MEDIA"},
            )

        # Save to relative path: {user_id}/{uuid}.ext
        ext = os.path.splitext(audio.filename or "audio.bin")[1] or ".bin"
        rel_path = f"{user_id}/{uuid.uuid4().hex}{ext}"
        abs_path = os.path.join(settings.audio_dir, rel_path)
        os.makedirs(os.path.dirname(abs_path), exist_ok=True)

        with open(abs_path, "wb") as f:
            f.write(contents)

        audio_path = rel_path

    entry = JournalEntry(
        user_id=user_id,
        raw_text=body.raw_text,
        audio_path=audio_path,
        mood_score=body.mood_score,
        tags=body.tags,
    )
    db.add(entry)
    await db.flush()
    await db.refresh(entry)

    # Phase 3: enqueue transcription if audio was uploaded
    if audio_path is not None:
        background_tasks.add_task(_transcribe_in_background, entry.id)

    # Phase 4: schedule debounced narrative generation
    debounce_manager.schedule(user_id)

    return JournalEntryOut.model_validate(entry)


# ── GET /entries ──────────────────────────────────────────────────────────────

@router.get("", response_model=JournalEntryPage)
async def list_entries(
    cursor: str | None = Query(default=None, description="Opaque pagination cursor"),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> JournalEntryPage:
    stmt = _entry_query(user_id).order_by(
        JournalEntry.created_at.desc(), JournalEntry.id.desc()
    )

    if cursor:
        try:
            cursor_id, cursor_ts = JournalEntryPage.decode_cursor(cursor)
        except Exception:
            raise HTTPException(status_code=400, detail={"error": "Invalid cursor", "code": "BAD_CURSOR"})

        # Keyset pagination: rows strictly before the cursor position
        stmt = stmt.where(
            (JournalEntry.created_at < cursor_ts)
            | ((JournalEntry.created_at == cursor_ts) & (JournalEntry.id < cursor_id))
        )

    stmt = stmt.limit(limit + 1)  # fetch one extra to detect next page
    result = await db.execute(stmt)
    rows = result.scalars().all()

    has_next = len(rows) > limit
    items = rows[:limit]

    next_cursor: str | None = None
    if has_next and items:
        last = items[-1]
        next_cursor = JournalEntryPage.encode_cursor(last.id, last.created_at)

    return JournalEntryPage(
        items=[JournalEntryOut.model_validate(e) for e in items],
        next_cursor=next_cursor,
    )


# ── GET /entries/{id} ─────────────────────────────────────────────────────────

@router.get(
    "/{entry_id}",
    response_model=JournalEntryOut,
    responses={404: {"model": ErrorResponse}, 410: {"model": ErrorResponse}},
)
async def get_entry(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> JournalEntryOut:
    result = await db.execute(
        select(JournalEntry)
        .where(JournalEntry.id == entry_id, JournalEntry.user_id == user_id)
        .options(
            selectinload(JournalEntry.audio_transcript),
            selectinload(JournalEntry.emotion_tags),
        )
    )
    entry = result.scalar_one_or_none()

    if entry is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "Entry not found", "code": "NOT_FOUND"},
        )

    if entry.is_deleted:
        raise HTTPException(
            status_code=410,
            detail={"error": "Entry has been deleted", "code": "GONE"},
        )

    return JournalEntryOut.model_validate(entry)


# ── PATCH /entries/{id} ───────────────────────────────────────────────────────

@router.patch(
    "/{entry_id}",
    response_model=JournalEntryOut,
    responses={404: {"model": ErrorResponse}, 410: {"model": ErrorResponse}},
)
async def patch_entry(
    entry_id: int,
    body: JournalEntryPatch,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> JournalEntryOut:
    result = await db.execute(
        select(JournalEntry)
        .where(JournalEntry.id == entry_id, JournalEntry.user_id == user_id)
        .options(
            selectinload(JournalEntry.audio_transcript),
            selectinload(JournalEntry.emotion_tags),
        )
    )
    entry = result.scalar_one_or_none()

    if entry is None:
        raise HTTPException(status_code=404, detail={"error": "Entry not found", "code": "NOT_FOUND"})
    if entry.is_deleted:
        raise HTTPException(status_code=410, detail={"error": "Entry has been deleted", "code": "GONE"})

    if body.raw_text is not None:
        entry.raw_text = body.raw_text
    if body.tags is not None:
        entry.tags = body.tags
    if body.mood_score is not None:
        entry.mood_score = body.mood_score

    await db.flush()
    await db.refresh(entry)
    return JournalEntryOut.model_validate(entry)


# ── DELETE /entries/{id} ──────────────────────────────────────────────────────

@router.delete(
    "/{entry_id}",
    status_code=204,
    responses={404: {"model": ErrorResponse}},
)
async def delete_entry(
    entry_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    result = await db.execute(
        select(JournalEntry).where(
            JournalEntry.id == entry_id,
            JournalEntry.user_id == user_id,
            JournalEntry.deleted_at.is_(None),
        )
    )
    entry = result.scalar_one_or_none()

    if entry is None:
        raise HTTPException(status_code=404, detail={"error": "Entry not found", "code": "NOT_FOUND"})

    entry.deleted_at = datetime.now(timezone.utc)
    await db.flush()
