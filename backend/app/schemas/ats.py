import re

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ATSWeights(StrictSchema):
    skills: float = Field(default=35, ge=0, le=100)
    experience: float = Field(default=20, ge=0, le=100)
    education: float = Field(default=15, ge=0, le=100)
    projects: float = Field(default=10, ge=0, le=100)
    certifications: float = Field(default=10, ge=0, le=100)
    location: float = Field(default=10, ge=0, le=100)

    @model_validator(mode="after")
    def weights_must_total_100(self):
        total = self.skills + self.experience + self.education + self.projects + self.certifications + self.location
        if abs(total - 100.0) > 0.0001:
            raise ValueError(f"ATS weights must total 100; received {total:g}")
        return self


class ATSThresholds(StrictSchema):
    minimum_score: float = Field(default=60, ge=0, le=100)
    strong_match_score: float = Field(default=80, ge=0, le=100)
    minimum_evidence_coverage: float = Field(default=80, ge=0, le=100)

    @model_validator(mode="after")
    def thresholds_are_ordered(self):
        if self.strong_match_score < self.minimum_score:
            raise ValueError("strong_match_score must be greater than or equal to minimum_score")
        return self


class EvidenceQuote(StrictSchema):
    source: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=2000)
    page: int | None = Field(default=None, ge=1)
    section: str | None = Field(default=None, max_length=120)


class SkillRequirement(StrictSchema):
    name: str = Field(min_length=1, max_length=120)
    aliases: list[str] = Field(default_factory=list)
    importance: int = Field(default=1, ge=1, le=5)


class SkillEvidence(StrictSchema):
    name: str = Field(min_length=1, max_length=120)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class ExperienceEvidence(StrictSchema):
    years: float = Field(ge=0, le=60)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class EducationEvidence(StrictSchema):
    qualification: str = Field(min_length=1, max_length=120)
    field_of_study: str | None = Field(default=None, max_length=160)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class ProjectEvidence(StrictSchema):
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(default="", max_length=3000)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class CertificationEvidence(StrictSchema):
    name: str = Field(min_length=1, max_length=160)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class LocationEvidence(StrictSchema):
    location: str = Field(min_length=1, max_length=255)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class CandidateEvidence(StrictSchema):
    # None means extraction has not supplied the category. [] means extraction
    # completed but found no relevant evidence in the resume.
    skills: list[SkillEvidence] | None = None
    experience: ExperienceEvidence | None = None
    education: EducationEvidence | None = None
    projects: list[ProjectEvidence] | None = None
    certifications: list[CertificationEvidence] | None = None
    location: LocationEvidence | None = None


class ATSJobCriteria(StrictSchema):
    required_skills: list[SkillRequirement] = Field(default_factory=list)
    minimum_experience_years: float | None = Field(default=None, ge=0, le=60)
    minimum_education_level: str | None = Field(default=None, max_length=120)
    relevant_education_fields: list[str] = Field(default_factory=list)
    project_keywords: list[str] = Field(default_factory=list)
    required_certifications: list[str] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=255)
    allowed_locations: list[str] = Field(default_factory=list)
    remote_allowed: bool = False


class ATSConfigUpdate(StrictSchema):
    weights: ATSWeights = Field(default_factory=ATSWeights)
    thresholds: ATSThresholds = Field(default_factory=ATSThresholds)
    criteria: ATSJobCriteria = Field(default_factory=ATSJobCriteria)


def _normalize_source(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


class ATSEvaluateApplicationRequest(StrictSchema):
    resume_text: str = Field(min_length=20, max_length=100_000)
    evidence: CandidateEvidence

    @model_validator(mode="after")
    def evidence_quotes_must_exist_in_resume(self):
        source = _normalize_source(self.resume_text)
        quotes: list[EvidenceQuote] = []
        for category in (self.evidence.skills or [], self.evidence.projects or [], self.evidence.certifications or []):
            for item in category:
                quotes.extend(item.evidence)
        if self.evidence.experience:
            quotes.extend(self.evidence.experience.evidence)
        if self.evidence.education:
            quotes.extend(self.evidence.education.evidence)
        if self.evidence.location:
            quotes.extend(self.evidence.location.evidence)

        for quote in quotes:
            if _normalize_source(quote.text) not in source:
                raise ValueError(
                    "Every evidence quote must be an exact excerpt from resume_text "
                    "(whitespace and letter case may differ)."
                )
        return self
