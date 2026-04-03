from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lifedirector.database import Base

if TYPE_CHECKING:
    from lifedirector.models.narrative_chapter import NarrativeChapter


class PromptVersion(Base):
    __tablename__ = "prompt_versions"

    __table_args__ = (
        Index("ix_prompt_versions_model_active", "model_name", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Which Ollama model this prompt is designed for
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    # Human-readable notes on what changed
    change_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    chapters: Mapped[list["NarrativeChapter"]] = relationship(
        "NarrativeChapter", back_populates="prompt_version"
    )

    def __repr__(self) -> str:
        return f"<PromptVersion id={self.id} model={self.model_name!r} v={self.version} active={self.is_active}>"
