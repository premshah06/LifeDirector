from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lifedirector.database import Base


class NarrativeQualityScore(Base):
    __tablename__ = "narrative_quality_scores"

    __table_args__ = (
        CheckConstraint("coherence >= 0.0 AND coherence <= 10.0", name="ck_coherence_range"),
        CheckConstraint("vividness >= 0.0 AND vividness <= 10.0", name="ck_vividness_range"),
        CheckConstraint("emotional_resonance >= 0.0 AND emotional_resonance <= 10.0", name="ck_emotional_resonance_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chapter_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("narrative_chapters.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    # Scores 0–10 from secondary Ollama call
    coherence: Mapped[float] = mapped_column(Float, nullable=False)
    vividness: Mapped[float] = mapped_column(Float, nullable=False)
    emotional_resonance: Mapped[float] = mapped_column(Float, nullable=False)
    # Which model produced this chapter (for drift tracking)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    # ISO week string: "2025-W12"
    iso_week: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    chapter: Mapped["NarrativeChapter"] = relationship(  # type: ignore[name-defined]
        "NarrativeChapter", back_populates="quality_score"
    )

    @property
    def composite_score(self) -> float:
        return round((self.coherence + self.vividness + self.emotional_resonance) / 3, 2)

    def __repr__(self) -> str:
        return (
            f"<NarrativeQualityScore chapter={self.chapter_id} "
            f"composite={self.composite_score}>"
        )
