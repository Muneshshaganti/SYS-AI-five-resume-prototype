
from pydantic import BaseModel, Field, ConfigDict


class CandidateProject(BaseModel):
    name: str = ""
    technologies: list[str] = Field(default_factory=list)
    description: str = ""


class CandidateProfile(BaseModel):
    skills: list[str] = Field(default_factory=list)
    experience_years: float | None = None
    education: list[str] = Field(default_factory=list)
    projects: list[CandidateProject] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    location: str | None = None
    evidence: dict[str, str] = Field(default_factory=dict)


class JobRequirements(BaseModel):
    required_skills: list[str] = Field(default_factory=list)
    required_experience_years: float | None = None
    required_education: list[str] = Field(default_factory=list)
    required_certifications: list[str] = Field(default_factory=list)
    required_location: str | None = None
    work_mode: str | None = None
    responsibilities: list[str] = Field(default_factory=list)


class ATSScoringRequest(BaseModel):
    resume_s3_key: str
    role: str
    candidate: CandidateProfile
    job_requirements: JobRequirements


class ATSScoringResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    screening_result_id: str
    application_id: int
    role: str
    final_score: float | None
    minimum_threshold: float
    screening_status: str
    requires_hr_review: bool
    score_breakdown: dict
    matched_skills: list[str]
    missing_skills: list[str]
