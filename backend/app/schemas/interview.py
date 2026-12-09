from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InterviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    application_id: int = Field(gt=0)
    interviewer_id: int = Field(gt=0)
    interview_type: Literal["HR", "TECHNICAL", "MANAGERIAL", "CULTURE"] = "TECHNICAL"
    scheduled_at: datetime
    duration_minutes: int = Field(default=60, ge=15, le=240)
    meeting_url: str | None = Field(default=None, max_length=1000)

    @field_validator("scheduled_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("scheduled_at must include a timezone offset.")
        return value


class InterviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=15, le=240)
    meeting_url: str | None = Field(default=None, max_length=1000)
    status: Literal["SCHEDULED", "CONFIRMED", "CANCELLED"] | None = None

    @field_validator("scheduled_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("scheduled_at must include a timezone offset.")
        return value


class InterviewScorecard(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_score: float = Field(ge=0, le=100)
    recommendation: Literal["SELECT", "HOLD", "REJECT"]
    strengths: list[str] = Field(default_factory=list, max_length=20)
    notes: str = Field(min_length=3, max_length=5000)
