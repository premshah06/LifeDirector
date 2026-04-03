from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from lifedirector.database import Base

if TYPE_CHECKING:
    from lifedirector.models.audio_transcript import AudioTranscript
    from lifedirector.models.emotion_tag import EmotionTag
    from lifedirector.models.user import User


class JournalEntry(Base):
    __tablename__ = "journal_entries"

    __table_args__ = (
        # Composite index for paginated feed queries: user → time descending
        Index("ix_journal_entries_user_created", "user_id", "created_at"),
        # Enforce mood_score stays within [0.0, 1.0]
        CheckConstraint("mood_score IS NULL OR (mood_score >= 0.0 AND mood_score <= 1.0)", name="ck_mood_score_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Stored as relative path: {user_id}/{filename} — never absolute
    audio_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    mood_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    tags: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    # Soft delete
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="journal_entries")
    audio_transcript: Mapped["AudioTranscript | None"] = relationship(
        "AudioTranscript", back_populates="journal_entry", cascade="all, delete-orphan", uselist=False
    )
    emotion_tags: Mapped[list["EmotionTag"]] = relationship(
        "EmotionTag", back_populates="journal_entry", cascade="all, delete-orphan"
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def __repr__(self) -> str:
        return f"<JournalEntry id={self.id} user_id={self.user_id}>"
