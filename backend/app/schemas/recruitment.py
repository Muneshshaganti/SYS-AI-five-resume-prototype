from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CandidateApplicationSubmit(StrictSchema):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = Field(default=None, max_length=255)
    job_id: int = Field(gt=0)
    resume_file_name: str | None = Field(default=None, max_length=255)


class ApplicationDecisionRequest(StrictSchema):
    decision: Literal["SHORTLISTED", "REJECTED", "HOLD", "SELECTED"]
    reason: str | None = Field(default=None, max_length=1000)


class BulkDecisionRequest(StrictSchema):
    application_ids: list[int] = Field(min_length=1, max_length=100)
    decision: Literal["SHORTLISTED", "REJECTED", "HOLD", "SELECTED"]
    reason: str | None = Field(default=None, max_length=1000)
