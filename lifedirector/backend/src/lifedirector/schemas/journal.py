from __future__ import annotations

import base64
import json
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


# ── Shared ────────────────────────────────────────────────────────────────────

class EmotionTagOut(BaseModel):
    id: int
    emotion: str
    intensity: float
    model_detected: bool

    model_config = {"from_attributes": True}


class AudioTranscriptOut(BaseModel):
    id: int
    transcript: str
    confidence: float
    duration_seconds: float | None
    is_silent: bool

    model_config = {"from_attributes": True}


# ── Request bodies ────────────────────────────────────────────────────────────

class JournalEntryCreate(BaseModel):
    raw_text: str | None = Field(None, max_length=50_000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    mood_score: float | None = Field(None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def require_text_or_audio(self) -> JournalEntryCreate:
        # Audio path is set server-side after upload; text can be empty if audio present.
        # Validation that at least one exists happens in the router after file handling.
        return self


class JournalEntryPatch(BaseModel):
    raw_text: str | None = Field(None, max_length=50_000)
    tags: list[str] | None = Field(None, max_length=20)
    mood_score: float | None = Field(None, ge=0.0, le=1.0)


# ── Response bodies ───────────────────────────────────────────────────────────

class JournalEntryOut(BaseModel):
    id: int
    user_id: int
    raw_text: str | None
    audio_path: str | None  # relative path only — never absolute filesystem path
    mood_score: float | None
    tags: list[str]
    created_at: datetime
    updated_at: datetime
    is_deleted: bool
    audio_transcript: AudioTranscriptOut | None = None
    emotion_tags: list[EmotionTagOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class JournalEntryPage(BaseModel):
    """Cursor-paginated response. next_cursor is opaque — pass back as ?cursor=..."""

    items: list[JournalEntryOut]
    next_cursor: str | None
    total_count: int | None = None  # omitted on deep pages for performance

    @staticmethod
    def encode_cursor(entry_id: int, created_at: datetime) -> str:
        payload = json.dumps({"id": entry_id, "ts": created_at.isoformat()})
        return base64.urlsafe_b64encode(payload.encode()).decode()

    @staticmethod
    def decode_cursor(cursor: str) -> tuple[int, datetime]:
        payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        return payload["id"], datetime.fromisoformat(payload["ts"])


# ── Error shape (consistent across all routes) ───────────────────────────────

class ErrorResponse(BaseModel):
    error: str
    code: str
