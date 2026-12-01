
from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    EmailStr,
    field_validator
)


# Candidate application input validation
class CandidateApplicationCreate(BaseModel):

    candidate_name: str = Field(
        min_length=2,
        max_length=150
    )

    email: EmailStr

    phone: str = Field(
        min_length=10,
        max_length=16
    )

    role: str = Field(
        min_length=2,
        max_length=100
    )

    consent_obtained: bool

    @field_validator("candidate_name")
    @classmethod
    def validate_candidate_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Candidate name cannot be empty")

        return value

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):
        value = value.strip()

        if not value.replace("+", "").isdigit():
            raise ValueError("Invalid phone number")

        if value.count("+") > 1 or (
            "+" in value and not value.startswith("+")
        ):
            raise ValueError("Invalid phone number format")

        digits = value.replace("+", "")

        if not 10 <= len(digits) <= 15:
            raise ValueError(
                "Phone number must contain 10 to 15 digits"
            )

        return value

    @field_validator("role")
    @classmethod
    def validate_role(cls, value):
        value = value.strip().lower()

        if not value:
            raise ValueError("Role cannot be empty")

        return value

    @field_validator("consent_obtained")
    @classmethod
    def validate_consent(cls, value):
        if value is not True:
            raise ValueError("Candidate consent is required")

        return value


# Candidate application API response
class CandidateApplicationResponse(BaseModel):

    application_reference: str

    candidate_name: str | None = None

    email: str | None = None

    phone: str | None = None

    role: str

    status: str

    created_at: datetime
