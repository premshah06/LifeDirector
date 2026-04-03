from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lifedirector.database import Base

if TYPE_CHECKING:
    from lifedirector.models.generated_image import GeneratedImage
    from lifedirector.models.narrative_feedback import NarrativeFeedback
    from lifedirector.models.narrative_quality_score import NarrativeQualityScore
    from lifedirector.models.prompt_version import PromptVersion
    from lifedirector.models.user import User

# Valid positions in a story arc
ARC_POSITIONS = ("beginning", "rising_action", "climax", "falling_action", "resolution")


class NarrativeChapter(Base):
    __tablename__ = "narrative_chapters"

    __table_args__ = (
        Index("ix_narrative_chapters_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Which prompt version generated this chapter — nullable for pre-registry chapters
    prompt_version_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("prompt_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    cinematic_style: Mapped[str] = mapped_column(String(128), nullable=False, default="drama")
    arc_position: Mapped[str] = mapped_column(String(32), nullable=False, default="beginning")
    emotion_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="narrative_chapters")
    prompt_version: Mapped["PromptVersion | None"] = relationship(
        "PromptVersion", back_populates="chapters"
    )
    generated_images: Mapped[list["GeneratedImage"]] = relationship(
        "GeneratedImage", back_populates="chapter", cascade="all, delete-orphan"
    )
    quality_score: Mapped["NarrativeQualityScore | None"] = relationship(
        "NarrativeQualityScore", back_populates="chapter",
        cascade="all, delete-orphan", uselist=False
    )
    feedback: Mapped[list["NarrativeFeedback"]] = relationship(
        "NarrativeFeedback", back_populates="chapter", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<NarrativeChapter id={self.id} arc={self.arc_position!r} title={self.title!r}>"
