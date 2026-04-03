from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lifedirector.database import Base

if TYPE_CHECKING:
    from lifedirector.models.narrative_chapter import NarrativeChapter

# Allowed rating values
RATING_VALUES = ("up", "down")


class NarrativeFeedback(Base):
    __tablename__ = "narrative_feedback"

    __table_args__ = (
        Index("ix_narrative_feedback_chapter", "chapter_id"),
        Index("ix_narrative_feedback_user_chapter", "user_id", "chapter_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chapter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("narrative_chapters.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # "up" or "down"
    rating: Mapped[str] = mapped_column(String(8), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    chapter: Mapped["NarrativeChapter"] = relationship(
        "NarrativeChapter", back_populates="feedback"
    )

    def __repr__(self) -> str:
        return f"<NarrativeFeedback chapter={self.chapter_id} rating={self.rating!r}>"
