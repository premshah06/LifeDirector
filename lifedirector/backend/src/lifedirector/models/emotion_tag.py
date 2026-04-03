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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lifedirector.database import Base

if TYPE_CHECKING:
    from lifedirector.models.journal_entry import JournalEntry


class EmotionTag(Base):
    __tablename__ = "emotion_tags"

    __table_args__ = (
        Index("ix_emotion_tags_entry_id", "entry_id"),
        CheckConstraint(
            "intensity >= 0.0 AND intensity <= 1.0", name="ck_emotion_intensity_range"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False
    )
    emotion: Mapped[str] = mapped_column(String(64), nullable=False)
    intensity: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    # True = detected by AI model, False = manually added by user
    model_detected: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    journal_entry: Mapped["JournalEntry"] = relationship(
        "JournalEntry", back_populates="emotion_tags"
    )

    def __repr__(self) -> str:
        return f"<EmotionTag id={self.id} emotion={self.emotion!r} intensity={self.intensity}>"
