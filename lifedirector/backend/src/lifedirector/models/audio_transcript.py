from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, ForeignKey, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from lifedirector.database import Base

if TYPE_CHECKING:
    from lifedirector.models.journal_entry import JournalEntry


class AudioTranscript(Base):
    __tablename__ = "audio_transcripts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    transcript: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Word-level timestamps: [{"word": str, "start": float, "end": float}]
    word_timestamps: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # 0.0 = silence / failed, 1.0 = high confidence
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Flag for silence / empty audio
    is_silent: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    journal_entry: Mapped["JournalEntry"] = relationship(
        "JournalEntry", back_populates="audio_transcript"
    )

    def __repr__(self) -> str:
        return f"<AudioTranscript id={self.id} entry_id={self.entry_id} confidence={self.confidence}>"
