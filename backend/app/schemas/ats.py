import re
import unicodedata
from typing import Literal
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ATSWeights(StrictSchema):
    # Balanced default for general technical recruitment. HR can select a
    # fresher, junior, or experienced preset and customize it per job.
    skills: float = Field(default=35, ge=0, le=100)
    experience: float = Field(default=25, ge=0, le=100)
    education: float = Field(default=10, ge=0, le=100)
    projects: float = Field(default=20, ge=0, le=100)
    certifications: float = Field(default=5, ge=0, le=100)
    location: float = Field(default=5, ge=0, le=100)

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


class EvidenceValidationDiagnostic(StrictSchema):
    category: Literal["skills", "experience", "education", "projects", "certifications", "location"]
    evidence_kind: Literal["candidate_evidence", "job_fit_assessment"]
    requirement: str = Field(min_length=1, max_length=160)
    quote_index: int | None = Field(default=None, ge=0)
    reason_code: Literal[
        "SOURCE_NOT_RESUME",
        "QUOTE_NOT_FOUND_IN_RESUME",
        "PAGE_OUT_OF_RANGE",
        "PAGE_REQUIRED_FOR_PDF",
        "PAGE_NOT_ALLOWED_FOR_DOCX",
        "QUOTE_NOT_FOUND_ON_CITED_PAGE",
        "PDF_PAGE_CITATION_RECOVERED",
        "PDF_PAGE_MATCH_AMBIGUOUS",
        "UNEXPECTED_EVIDENCE_FOR_NON_POSITIVE_ASSESSMENT",
        "PROJECT_QUOTE_NOT_LINKED_TO_EXTRACTED_PROJECT",
        "CERTIFICATION_QUOTE_NOT_LINKED_TO_EXTRACTED_CREDENTIAL",
        "NO_VALID_SOURCE_CITATION",
        "ROLE_DATES_NOT_SUPPORTED_BY_CITATION",
    ]
    action: Literal["QUOTE_DROPPED", "ASSESSMENT_DOWNGRADED", "DATE_VALUE_CLEARED"]




class SkillRequirement(StrictSchema):
    name: str = Field(min_length=1, max_length=120)
    aliases: list[str] = Field(default_factory=list)
    importance: int = Field(default=1, ge=1, le=5)


class SkillEvidence(StrictSchema):
    name: str = Field(min_length=1, max_length=120)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class ExperienceRecord(StrictSchema):
    role_title: str = Field(min_length=1, max_length=160)
    experience_type: Literal[
        "employment", "internship", "apprenticeship", "trainee",
        "freelance", "contract", "volunteer", "training", "unknown",
    ] = "unknown"
    company: str | None = Field(default=None, max_length=160)
    start_date: str | None = Field(default=None, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)
    summary: str = Field(default="", max_length=1500)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class ExperienceEvidence(StrictSchema):
    # Total years are scored only when the resume explicitly supports a number.
    # Role history remains available even when the total duration is not stated.
    years: float | None = Field(default=None, ge=0, le=60)
    evidence: list[EvidenceQuote] = Field(default_factory=list)
    positions: list[ExperienceRecord] = Field(default_factory=list)


class EducationRecord(StrictSchema):
    qualification: str = Field(min_length=1, max_length=120)
    field_of_study: str | None = Field(default=None, max_length=160)
    institution: str | None = Field(default=None, max_length=180)
    graduation_year: int | None = Field(default=None, ge=1900, le=2100)
    evidence: list[EvidenceQuote] = Field(default_factory=list)


class EducationEvidence(StrictSchema):
    qualification: str = Field(min_length=1, max_length=120)
    field_of_study: str | None = Field(default=None, max_length=160)
    evidence: list[EvidenceQuote] = Field(default_factory=list)
    records: list[EducationRecord] = Field(default_factory=list)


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


class CandidateWorkPreferences(StrictSchema):
    current_location: str | None = Field(default=None, max_length=255)
    willing_to_relocate: bool | None = None
    preferred_locations: list[str] = Field(default_factory=list, max_length=20)


class RequirementAssessment(StrictSchema):
    """Gemini's qualitative JD-to-resume assessment; Python owns all numeric scoring."""
    category: Literal["skills", "projects", "experience"]
    requirement: str = Field(min_length=1, max_length=160)
    match_level: Literal["MATCH", "PARTIAL", "NO_MATCH", "INSUFFICIENT_EVIDENCE"]
    subject: str | None = Field(default=None, max_length=200)
    reason: str = Field(min_length=1, max_length=800)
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
    # Qualitative Gemini assessments are tied to exact HR criteria and source
    # excerpts. The scoring engine converts them to deterministic category scores.
    relevance_assessments: list[RequirementAssessment] = Field(default_factory=list, max_length=300)
    # Set by the trusted parser for the live Gemini pipeline; not supplied by Gemini.
    semantic_assessments_required: bool = False


class JobRequirementAssessment(StrictSchema):
    requirement: str = Field(min_length=1, max_length=160)
    status: Literal["MATCH", "PARTIAL", "NO_MATCH", "INSUFFICIENT_EVIDENCE"]
    rationale: str = Field(min_length=1, max_length=1000)
    evidence: list[EvidenceQuote] = Field(default_factory=list)

    @model_validator(mode="after")
    def positive_matches_need_source_evidence(self):
        if self.status in {"MATCH", "PARTIAL"} and not self.evidence:
            raise ValueError("MATCH and PARTIAL assessments require at least one resume excerpt.")
        return self


class JobFitAssessment(StrictSchema):
    # These are semantic classifications, not numeric scores. Python applies
    # HR-configured weights and keeps the final score deterministic.
    # When HR has not named category-level criteria, Gemini assesses the
    # candidate's evidence against the approved JD using fixed fallback labels.
    skills: list[JobRequirementAssessment] = Field(default_factory=list)
    projects: list[JobRequirementAssessment] = Field(default_factory=list)
    certifications: list[JobRequirementAssessment] = Field(default_factory=list)


class ATSJobCriteria(StrictSchema):
    jd_role: Literal[
        "devops_engineer_intern",
        "manual_automation_testing_intern",
        "java_developer",
        "java_developer_intern",
        "ui_ux_designer_intern",
        "ai_tester_intern",
    ] | None = None
    required_skills: list[SkillRequirement] = Field(default_factory=list)
    minimum_experience_years: float | None = Field(default=None, ge=0, le=60)
    minimum_relevant_experience_months: float | None = Field(default=None, ge=0, le=720)
    experience_required: bool = False
    counted_experience_types: list[Literal[
        "employment", "internship", "apprenticeship", "trainee",
        "freelance", "contract", "volunteer", "training",
    ]] = Field(default_factory=lambda: [
        "employment", "internship", "apprenticeship", "trainee", "freelance", "contract",
    ])
    minimum_education_level: str | None = Field(default=None, max_length=120)
    relevant_education_fields: list[str] = Field(default_factory=list)
    project_keywords: list[str] = Field(default_factory=list)
    required_certifications: list[str] = Field(default_factory=list)
    location: str | None = Field(default=None, max_length=255)
    allowed_locations: list[str] = Field(default_factory=list)
    remote_allowed: bool = False


class ATSConfigUpdate(StrictSchema):
    recruitment_profile: Literal[
        "general_technical",
        "fresher_internship",
        "junior_developer",
        "experienced_developer",
        "custom",
    ] = "general_technical"
    weights: ATSWeights = Field(default_factory=ATSWeights)
    thresholds: ATSThresholds = Field(default_factory=ATSThresholds)
    criteria: ATSJobCriteria = Field(default_factory=ATSJobCriteria)

    @model_validator(mode="after")
    def validate_optional_category_rules(self):
        criteria = self.criteria
        if (
            criteria.minimum_experience_years is not None
            and criteria.minimum_relevant_experience_months is not None
        ):
            raise ValueError("Choose either professional experience in years or practical experience in months.")
        if criteria.minimum_relevant_experience_months is not None and not criteria.counted_experience_types:
            raise ValueError("Select at least one experience type when practical-experience scoring is configured.")
        if criteria.experience_required and criteria.minimum_relevant_experience_months is None:
            raise ValueError("Mandatory practical experience requires a minimum experience duration in months.")

        weighted_criteria = (
            ("Technical Skills", bool(criteria.required_skills), self.weights.skills),
            (
                "Relevant Experience",
                criteria.minimum_experience_years is not None
                or criteria.minimum_relevant_experience_months is not None,
                self.weights.experience,
            ),
            (
                "Education",
                bool(criteria.minimum_education_level or criteria.relevant_education_fields),
                self.weights.education,
            ),
            (
                "Projects",
                bool(criteria.project_keywords or criteria.required_skills),
                self.weights.projects,
            ),
            ("Certifications", bool(criteria.required_certifications), self.weights.certifications),
            (
                "Location",
                bool(criteria.location or criteria.allowed_locations) and not criteria.remote_allowed,
                self.weights.location,
            ),
        )
        missing_weighted_categories = [
            f"{label} has {weight:g}% weight but no active job requirement."
            for label, configured, weight in weighted_criteria
            if weight > 0 and not configured
        ]
        if missing_weighted_categories:
            raise ValueError(
                "Every ATS category with a positive weight must have an active requirement. "
                + " ".join(missing_weighted_categories)
                + " Add the requirement or explicitly set that category's weight to 0% and reallocate it."
            )
        return self


def _normalize_source(value: str) -> str:
    """Normalize Unicode typography, PDF wrapping and line-end hyphenation."""
    normalized = unicodedata.normalize("NFKC", value or "").casefold()
    normalized = normalized.replace("\u00ad", "")
    normalized = re.sub(r"[\u2010-\u2015\u2212]", "-", normalized)
    normalized = re.sub(r"[\u2018\u2019\u02bc]", "'", normalized)
    normalized = re.sub(r"[\u201c\u201d]", '"', normalized)
    normalized = normalized.replace("\u2022", " ")
    # PDF extractors often split a word at a visual line boundary and retain
    # the line-end hyphen (for example "micro-\nservices"). Remove only
    # that line-break hyphen; preserve meaningful in-line hyphens.
    normalized = re.sub(r"(?<=[a-z0-9])-\s*(?:\r\n|\r|\n)\s*(?=[a-z0-9])", "", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _source_contains_excerpt(normalized_source: str, excerpt: str) -> bool:
    """Match a normalized source excerpt without accepting partial-word hits.

    Both sides are case/Unicode/whitespace normalized. Word boundaries prevent
    a citation such as "Java" from being accepted from "JavaScript", while
    still allowing technical tokens such as C#, C++, .NET and Node.js.
    """
    normalized_excerpt = _normalize_source(excerpt)
    if not normalized_excerpt:
        return False
    pattern = r"(?<!\w)" + re.escape(normalized_excerpt) + r"(?!\w)"
    return re.search(pattern, normalized_source, flags=re.UNICODE) is not None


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
            for position in self.evidence.experience.positions:
                quotes.extend(position.evidence)
        if self.evidence.education:
            quotes.extend(self.evidence.education.evidence)
            for record in self.evidence.education.records:
                quotes.extend(record.evidence)
        if self.evidence.location:
            quotes.extend(self.evidence.location.evidence)

        for quote in quotes:
            if not _source_contains_excerpt(source, quote.text):
                raise ValueError(
                    "Every evidence quote must be an exact excerpt from resume_text "
                    "(whitespace and letter case may differ)."
                )
        return self


EVIDENCE_STATUSES = {
    "SCORED",
    "PENDING_EVIDENCE",
    "INVALID_EVIDENCE",
    "MANUAL_REVIEW",
    "NOT_APPLICABLE",
}


class ATSCategoryEvaluation(StrictSchema):
    score: float | None = Field(default=None, ge=0, le=100)
    weight: float = Field(ge=0, le=100)
    weighted_points: float | None = Field(default=None, ge=0, le=100)
    # A category can have some independently verified requirements while
    # remaining incomplete. These fields report that share without pretending
    # it is a complete category score or an overall ATS score.
    verified_weight_pct: float = Field(default=0, ge=0, le=100)
    verified_weighted_points: float = Field(default=0, ge=0, le=100)
    verified_requirement_count: int = Field(default=0, ge=0)
    total_requirement_count: int = Field(default=0, ge=0)
    evidence_status: Literal[
        "SCORED",
        "PENDING_EVIDENCE",
        "INVALID_EVIDENCE",
        "MANUAL_REVIEW",
        "NOT_APPLICABLE",
    ]
    explanation: str = Field(min_length=1, max_length=2000)
    evidence: list[EvidenceQuote] = Field(default_factory=list)

    @model_validator(mode="after")
    def score_matches_evidence_status(self):
        if self.evidence_status == "SCORED" and self.score is None:
            raise ValueError("SCORED categories must include a score.")
        if self.evidence_status != "SCORED" and self.score is not None:
            raise ValueError(
                "Only fully evidence-verified categories may publish a category score. "
                "Unresolved categories must report verified contribution separately."
            )
        if self.verified_weight_pct > self.weight + 0.0001:
            raise ValueError("Verified category weight cannot exceed the configured category weight.")
        if self.verified_weighted_points > self.verified_weight_pct + 0.0001:
            raise ValueError("Verified weighted contribution cannot exceed its verified category weight.")
        if self.verified_requirement_count > self.total_requirement_count:
            raise ValueError("Verified requirement count cannot exceed the total requirement count.")
        if self.evidence_status == "NOT_APPLICABLE" and (
            self.verified_weight_pct or self.verified_weighted_points
        ):
            raise ValueError("A non-applicable category cannot contribute verified weight or points.")
        return self


class ATSResultSyncRequest(StrictSchema):
    result_identity: str = Field(pattern=r"^[a-f0-9]{64}$")
    application_id: int = Field(gt=0)
    job_id: int = Field(gt=0)
    candidate_id: int = Field(gt=0)
    resume_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    scoring_version: str = Field(min_length=1, max_length=40)
    config_version: int = Field(ge=1)
    config_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    jd_role: str = Field(min_length=1, max_length=80)
    jd_version_number: int = Field(ge=1)
    jd_content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    overall_score: float | None = Field(default=None, ge=0, le=100)
    screening_status: Literal[
        "STRONG_MATCH",
        "REVIEW_REQUIRED",
        "BELOW_THRESHOLD",
        "PENDING_EVIDENCE",
        "MANUAL_REVIEW",
    ]
    coverage_weight_pct: float = Field(ge=0, le=100)
    applicable_weight_pct: float = Field(ge=0, le=100)
    category_scores: dict[str, ATSCategoryEvaluation]
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    explanation: str = Field(min_length=1, max_length=4000)
    evidence_based_reasoning: str = Field(min_length=1, max_length=4000)
    candidate_evidence: CandidateEvidence | None = None
    job_fit_assessment: JobFitAssessment | None = None
    evidence_validation_diagnostics: list[EvidenceValidationDiagnostic] = Field(default_factory=list, max_length=250)
    # Rolling-deployment compatibility only. ATS no longer emits, stores, or
    # exposes recommendations; any legacy Lambda value is deliberately ignored.
    recommendation: Literal[
        "Strong match; HR review required",
        "Review required by HR",
        "Below threshold; HR review required",
        "Evidence pending; HR review required",
        "Manual review required",
    ] | None = None
    human_review_required: Literal[True] = True
    result_s3_key: str = Field(min_length=1, max_length=1024)
    created_at: str = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def result_contract_is_consistent(self):
        if self.scoring_version in {"2.7.0", "2.8.0", "2.9.0", "2.11.0", "2.12.0", "2.13.0", "2.14.0"} and (
            self.candidate_evidence is None or self.job_fit_assessment is None
        ):
            raise ValueError(
                "Scored ATS results must include the full Gemini candidate profile and job-fit assessment."
            )
        required = {"skills", "experience", "education", "projects", "certifications", "location"}
        if set(self.category_scores) != required:
            raise ValueError("Exactly six canonical ATS categories are required.")
        if abs(sum(item.weight for item in self.category_scores.values()) - 100) > 0.0001:
            raise ValueError("Category weights must total 100.")
        for item in self.category_scores.values():
            if item.score is not None:
                expected_points = round(item.score * item.weight / 100, 2)
                if item.weighted_points is None or abs(item.weighted_points - expected_points) > 0.02:
                    raise ValueError("Weighted points must match the deterministic category score and weight.")
            elif item.weighted_points is not None:
                raise ValueError("Only categories with a numeric score may include weighted points.")
        if self.overall_score is not None and self.screening_status == "PENDING_EVIDENCE":
            raise ValueError("Pending-evidence results cannot publish an overall score.")
        if self.overall_score is not None and self.screening_status == "MANUAL_REVIEW":
            has_invalid_category = any(
                item.evidence_status in {"INVALID_EVIDENCE", "MANUAL_REVIEW"}
                for item in self.category_scores.values()
            )
            if not has_invalid_category:
                raise ValueError("A provisional manual-review score requires at least one invalid evidence category.")
        if self.overall_score is None and self.screening_status not in {"PENDING_EVIDENCE", "MANUAL_REVIEW"}:
            raise ValueError("Scored screening outcomes must include an overall score.")
        try:
            datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("created_at must be an ISO 8601 timestamp.") from exc
        return self


class ATSProcessingFailureRequest(StrictSchema):
    application_id: int = Field(gt=0)
    resume_fingerprint: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    # Failures raised after a validated context is available must be fenced to
    # that exact run. Context-fetch failures may omit these fields.
    scoring_version: str | None = Field(default=None, min_length=1, max_length=40)
    config_version: int | None = Field(default=None, ge=1)
    config_fingerprint: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    jd_role: str | None = Field(default=None, min_length=1, max_length=80)
    jd_version_number: int | None = Field(default=None, ge=1)
    jd_content_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    failure_stage: Literal[
        "CONTEXT", "CONFIGURATION", "RESUME_DOWNLOAD", "RESUME_EXTRACTION",
        "MODEL", "MODEL_RESPONSE", "SCORING", "PERSISTENCE", "SYNCHRONIZATION",
    ]
    failure_code: Literal[
        "CONTEXT_UNAVAILABLE", "INVALID_CONFIGURATION", "RESUME_DOWNLOAD_FAILED",
        "RESUME_FINGERPRINT_MISMATCH", "RESUME_EMPTY", "PDF_PASSWORD_PROTECTED",
        "PDF_INVALID_OR_DAMAGED", "PDF_HAS_NO_PAGES", "PDF_PAGE_LIMIT_EXCEEDED",
        "PDF_PAGE_EXTRACTION_FAILED", "PDF_SCANNED_PAGES", "RESUME_NO_SELECTABLE_TEXT",
        "RESUME_TEXT_LIMIT_EXCEEDED", "DOCX_INVALID_OR_DAMAGED",
        "UNSUPPORTED_RESUME_TYPE", "MODEL_UNAVAILABLE", "MODEL_REQUEST_FAILED",
        "MODEL_RESPONSE_INVALID", "SCORING_FAILED", "RESULT_PERSISTENCE_FAILED",
        "RESULT_SYNC_FAILED", "PROCESSING_FAILED",
    ]
    retryable: bool = True

    @model_validator(mode="after")
    def failure_run_identity_is_complete(self):
        identity_fields = (
            self.scoring_version,
            self.config_version,
            self.config_fingerprint,
            self.jd_role,
            self.jd_version_number,
            self.jd_content_sha256,
        )
        if any(value is not None for value in identity_fields) and not all(
            value is not None for value in identity_fields
        ):
            raise ValueError("A screening failure must include the complete run identity or omit it entirely.")
        if all(value is not None for value in identity_fields) and self.resume_fingerprint is None:
            raise ValueError("A screening failure run identity requires its resume fingerprint.")
        return self
