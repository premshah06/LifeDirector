from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from lifedirector.models.narrative_chapter import ARC_POSITIONS


class NarrativeChapterOut(BaseModel):
    id: int
    user_id: int
    title: str
    content: str
    cinematic_style: str
    arc_position: str
    emotion_summary: str | None
    created_at: datetime
    image_url: str | None = None  # populated by image service in Phase 5

    model_config = {"from_attributes": True}


class NarrativeChapterPage(BaseModel):
    items: list[NarrativeChapterOut]
    next_cursor: str | None


# Internal: shape the model MUST return (validated on parse + retry)
class NarrativeModelOutput(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    content: str = Field(..., min_length=50)
    cinematic_style: str = Field(..., min_length=1, max_length=128)
    arc_position: str
    emotion_summary: str = Field(..., min_length=1)

    @field_validator("arc_position")
    @classmethod
    def validate_arc_position(cls, v: str) -> str:
        if v not in ARC_POSITIONS:
            raise ValueError(f"arc_position must be one of {ARC_POSITIONS}, got {v!r}")
        return v
