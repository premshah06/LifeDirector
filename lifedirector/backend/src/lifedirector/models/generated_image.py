from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lifedirector.database import Base

if TYPE_CHECKING:
    from lifedirector.models.narrative_chapter import NarrativeChapter


class GeneratedImage(Base):
    __tablename__ = "generated_images"

    __table_args__ = (
        Index("ix_generated_images_chapter_id", "chapter_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chapter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("narrative_chapters.id", ondelete="CASCADE"), nullable=False
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    negative_prompt: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="ugly, deformed, blurry, low quality, watermark, text, nsfw",
    )
    # Relative path only: images/{user_id}/{chapter_id}.png — never absolute
    image_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # fal.ai request ID for traceability
    fal_request_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False, default="fal-ai/fast-sdxl")
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=1024)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=576)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    chapter: Mapped["NarrativeChapter"] = relationship(
        "NarrativeChapter", back_populates="generated_images"
    )

    def __repr__(self) -> str:
        return f"<GeneratedImage id={self.id} chapter_id={self.chapter_id}>"
