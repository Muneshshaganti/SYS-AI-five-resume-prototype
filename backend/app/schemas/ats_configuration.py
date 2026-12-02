
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ATSConfigurationBase(BaseModel):
    technical_skills: float = Field(ge=0, le=100)
    experience: float = Field(ge=0, le=100)
    education: float = Field(ge=0, le=100)
    projects: float = Field(ge=0, le=100)
    additional_requirements: float = Field(ge=0, le=100)
    location_suitability: float = Field(ge=0, le=100)
    minimum_threshold: float = Field(default=75, ge=0, le=100)

    @model_validator(mode="after")
    def validate_total_weight(self):
        total = (
            self.technical_skills
            + self.experience
            + self.education
            + self.projects
            + self.additional_requirements
            + self.location_suitability
        )

        if abs(total - 100) > 0.0001:
            raise ValueError(
                f"Total criteria weights must equal 100. Current total: {total}"
            )

        return self


class ATSConfigurationCreate(ATSConfigurationBase):
    role: str = Field(min_length=1, max_length=100)


class ATSConfigurationUpdate(ATSConfigurationBase):
    pass


class ATSConfigurationResponse(ATSConfigurationBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    version_number: int
    status: str
    created_by: int
    approved_by: int | None = None
    created_at: datetime
    approved_at: datetime | None = None
