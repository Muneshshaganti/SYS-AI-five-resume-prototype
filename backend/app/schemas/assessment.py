from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuestionInput(StrictSchema):
    question_text: str = Field(min_length=8, max_length=5000)
    question_type: str = Field(pattern="^(MCQ|CODING|DEBUGGING|SUBJECTIVE|SCENARIO|SITUATIONAL)$")
    difficulty: str = Field(default="Medium", max_length=30)
    marks: float = Field(default=1, gt=0, le=100)
    options: list[str] = Field(default_factory=list, max_length=10)
    answer_key: str | dict | list | None = None
    rubric: dict | None = None
    source: str = Field(default="MANUAL", pattern="^(MANUAL|AI_GENERATED|IMPORTED)$")


class SectionInput(StrictSchema):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int | None = Field(default=None, ge=1, le=240)
    questions: list[QuestionInput] = Field(default_factory=list, max_length=100)


class BlueprintCreate(StrictSchema):
    job_id: int = Field(gt=0)
    title: str = Field(min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    duration_minutes: int = Field(default=60, ge=1, le=600)
    passing_score: float = Field(default=70, ge=0, le=100)
    sections: list[SectionInput] = Field(min_length=1, max_length=30)


class BlueprintUpdate(StrictSchema):
    title: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    passing_score: float | None = Field(default=None, ge=0, le=100)
    sections: list[SectionInput] | None = Field(default=None, min_length=1, max_length=30)


class InvitationCreate(StrictSchema):
    blueprint_id: int = Field(gt=0)
    application_ids: list[int] = Field(min_length=1, max_length=200)
    expires_in_hours: int = Field(default=72, ge=1, le=720)
    channels: list[str] = Field(default_factory=lambda: ["EMAIL"], max_length=2)

    @model_validator(mode="after")
    def validate_channels(self):
        normalized = [value.upper() for value in self.channels]
        if len(set(normalized)) != len(normalized) or any(value not in {"EMAIL", "WHATSAPP"} for value in normalized):
            raise ValueError("Channels must be unique EMAIL and/or WHATSAPP values.")
        self.channels = normalized
        return self


class ConsentRequest(StrictSchema):
    consent: bool
    proctoring_consent: bool = False
    webcam_consent: bool = False


class ProctoringEventRequest(StrictSchema):
    client_event_id: str = Field(min_length=8, max_length=64)
    event_type: str = Field(pattern="^(TAB_HIDDEN|TAB_VISIBLE|FULLSCREEN_EXIT|WINDOW_BLUR|WINDOW_FOCUS|COPY|PASTE|OFFLINE|ONLINE)$")
    occurred_at: datetime


class ProctoringReviewRequest(StrictSchema):
    action: str = Field(pattern="^(FLAG|DISMISS|ESCALATE)$")
    reason: str = Field(min_length=5, max_length=2000)


class CodeExecutionRequest(StrictSchema):
    question_id: int = Field(gt=0)
    language: str = Field(pattern="^(python|bash|java|javascript|cpp)$")
    source_code: str = Field(min_length=1, max_length=20000)
    stdin: str = Field(default="", max_length=4000)


class AnswerSaveRequest(StrictSchema):
    question_id: int = Field(gt=0)
    answer: str | list[str] | dict | int | float | bool | None


class HRReviewRequest(StrictSchema):
    score: float = Field(ge=0, le=100)
    notes: str = Field(min_length=3, max_length=4000)
