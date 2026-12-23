"""Deterministic ATS scoring. LLM-generated overall scores are never accepted."""

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from app.schemas.ats import ATSJobCriteria, ATSThresholds, ATSWeights, CandidateEvidence, CandidateWorkPreferences, EvidenceQuote, JobFitAssessment


SCORING_VERSION = "2.7.0"
QUALIFICATION_RANKS = {
    "secondary": 1, "high school": 1, "12th": 1, "diploma": 2,
    "associate": 3, "bachelor": 4, "bachelors": 4, "undergraduate": 4,
    "btech": 4, "be": 4, "bsc": 4, "bca": 4,
    "master": 5, "masters": 5, "postgraduate": 5, "mba": 5,
    "mtech": 5, "msc": 5, "mca": 5,
    "doctorate": 6, "doctoral": 6, "phd": 6,
}


def normalize(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").casefold())


def configuration_fingerprint(config: dict[str, Any]) -> str:
    """Fingerprint only the scoring inputs, independent of actor/timestamp metadata."""
    canonical = {
        "weights": config["weights"],
        "thresholds": config["thresholds"],
        "criteria": config["criteria"],
    }
    # Older approved configurations do not have this metadata field. Keep
    # their fingerprints valid while binding the profile on newly saved configs.
    if "recruitment_profile" in config:
        canonical["recruitment_profile"] = config["recruitment_profile"]
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def is_hr_approved_config(config: dict[str, Any] | None) -> bool:
    """Accept only fingerprint-valid HR approvals with complete weighted criteria."""
    if not isinstance(config, dict):
        return False
    if (
        config.get("approval_status") != "HR_APPROVED"
        or not config.get("approved_by")
        or not config.get("approved_at")
        or not config.get("fingerprint")
    ):
        return False
    try:
        if configuration_fingerprint(config) != config["fingerprint"]:
            return False
        criteria = ATSJobCriteria.model_validate(config.get("criteria") or {})
        weights = ATSWeights.model_validate(config.get("weights") or {})
        validate_weighted_criteria_defined(criteria, weights)
        return True
    except (KeyError, TypeError, ValueError):
        return False


def build_result_identity(
    *,
    application_id: int,
    resume_fingerprint: str,
    jd_role: str,
    jd_version_number: int,
    jd_content_sha256: str,
    scoring_version: str,
    config_version: int,
    config_fingerprint: str,
    candidate_work_preferences: CandidateWorkPreferences | dict[str, Any] | None = None,
) -> str:
    """Use every input that can change an evaluation in its idempotency key."""
    identity = {
        "application_id": application_id,
        "resume_fingerprint": resume_fingerprint,
        "jd_role": jd_role,
        "jd_version_number": jd_version_number,
        "jd_content_sha256": jd_content_sha256,
        "scoring_version": scoring_version,
        "config_version": config_version,
        "config_fingerprint": config_fingerprint,
    }
    if candidate_work_preferences is not None:
        identity["candidate_work_preferences"] = CandidateWorkPreferences.model_validate(
            candidate_work_preferences
        ).model_dump()
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _has_evidence(quotes: list[Any] | None) -> bool:
    return bool(quotes and any(getattr(item, "text", "").strip() for item in quotes))


def _quote_dicts(quotes: list[Any] | None) -> list[dict[str, Any]]:
    return [item.model_dump() for item in (quotes or []) if item.text.strip()]


def _empty_category(weight: float, status: str, explanation: str) -> dict[str, Any]:
    return {
        "score": None, "weight": weight, "weighted_points": None,
        "evidence_status": status, "explanation": explanation, "evidence": [],
    }


def _phrase_in(text: str, phrase: str) -> bool:
    phrase = phrase.strip()
    if not phrase:
        return False
    pattern = r"(?<![A-Za-z0-9])" + re.escape(phrase) + r"(?![A-Za-z0-9])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


SKILL_CANONICAL_ALIASES = {
    "corejava": "java",
    "javaprogramming": "java",
    "js": "javascript",
    "html5": "html",
    "css3": "css",
    "postgres": "postgresql",
    "servlet": "servlets",
    "javaserverpages": "jsp",
    "reactjs": "react",
}

# These are controlled, one-way mappings for generic HR criteria. A database
# requirement can be supported by a named database engine. A broad web
# development criterion needs at least two separately evidenced technologies.
SKILL_EQUIVALENCE_GROUPS = {
    "database": {
        "mysql", "postgresql", "oracle", "sqlserver", "sqlite", "mongodb",
        "mariadb", "db2", "dynamodb", "cassandra", "redis",
    },
    "webdevelopmentconcepts": {
        "html", "css", "javascript", "typescript", "servlets", "jsp",
        "springboot", "react", "angular", "vue", "nodejs", "php",
        "aspnet", "mvc", "bootstrap",
    },
    "webdevelopment": {
        "html", "css", "javascript", "typescript", "servlets", "jsp",
        "springboot", "react", "angular", "vue", "nodejs", "php",
        "aspnet", "mvc", "bootstrap",
    },
}
SKILL_GROUP_MINIMUM_MATCHES = {
    "database": 1,
    "webdevelopmentconcepts": 2,
    "webdevelopment": 2,
}


def _canonical_skill(value: str) -> str:
    key = normalize(value)
    return SKILL_CANONICAL_ALIASES.get(key, key)


def _certification_title(value: str) -> str:
    """Remove a trailing issuer/location from a title separated by a dash."""
    title = re.split(r"\s+[-–—]\s+", (value or "").strip(), maxsplit=1)[0]
    title = re.sub(r"\s+(certificate|certification|credential)$", "", title, flags=re.IGNORECASE)
    return title.strip()


def _location_components(value: str) -> list[str]:
    """Return ordered, normalized location components from most to least specific."""
    return [normalize(part) for part in re.split(r"[,;/|]+", value or "") if normalize(part)]


def _location_matches(candidate_location: str | None, allowed_location: str) -> bool:
    """Match a candidate's stated geography without treating a broad region as a city match.

    Examples:
    - Hyderabad, India matches an India-eligible role.
    - Hyderabad matches an allowed Hyderabad, Telangana, India region.
    - India alone does not match a Hyderabad-only role.
    """
    candidate = (candidate_location or "").strip()
    allowed = (allowed_location or "").strip()
    if not candidate or not allowed:
        return False
    candidate_key, allowed_key = normalize(candidate), normalize(allowed)
    if not candidate_key or not allowed_key:
        return False
    if candidate_key == allowed_key or _phrase_in(candidate, allowed):
        return True
    candidate_parts = _location_components(candidate)
    allowed_parts = _location_components(allowed)
    # A city-only application answer can match a more detailed HR-approved
    # region when the most-specific named component is identical.
    return bool(candidate_parts and allowed_parts and candidate_parts[0] == allowed_parts[0])


def _jd_supports_experience_target(jd_text: str, years: float) -> bool:
    year_pattern = rf"(?<!\d){re.escape(f'{years:g}')}\s*\+?\s*(?:years?|yrs?)\b"
    if re.search(year_pattern, jd_text, re.I):
        return True
    month_value = years * 12
    month_pattern = rf"(?<!\d){re.escape(f'{month_value:g}')}\s*\+?\s*(?:months?|mos?)\b"
    if re.search(month_pattern, jd_text, re.I):
        return True
    if years == 0:
        return bool(
            re.search(r"(?<!\d)0\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s*(?:months?|mos?)\b", jd_text, re.I)
            or re.search(r"\b(?:fresher|intern|internship|entry[- ]level|no prior experience)\b", jd_text, re.I)
        )
    return False


def validate_criteria_against_jd(
    criteria: ATSJobCriteria | dict[str, Any],
    jd_text: str,
    weights: ATSWeights | dict[str, Any] | None = None,
) -> ATSJobCriteria:
    """Validate only active scoring criteria against the approved JD.

    A category assigned 0% is intentionally disabled. Its saved requirements
    remain available for later use, but do not block approval or affect scores.
    """
    criteria = ATSJobCriteria.model_validate(criteria)
    weights = ATSWeights.model_validate(weights) if weights is not None else None
    active = lambda category: weights is None or getattr(weights, category) > 0
    if not isinstance(jd_text, str) or not jd_text.strip():
        raise ValueError("The approved Job Description is empty.")
    if not criteria.jd_role:
        raise ValueError("ATS configuration must identify its approved JD role.")

    requirements: list[tuple[str, str]] = []
    if active("skills"):
        requirements.extend((item.name, "required skill") for item in criteria.required_skills)
    if active("education"):
        requirements.extend((item, "education field") for item in criteria.relevant_education_fields)
        if criteria.minimum_education_level:
            requirements.append((criteria.minimum_education_level, "minimum education"))
    if active("projects"):
        requirements.extend((item, "project requirement") for item in criteria.project_keywords)
    if active("certifications"):
        requirements.extend((item, "certification requirement") for item in criteria.required_certifications)
    # Location weights always require an explicit HR-approved eligible
    # geography. Remote roles may still be restricted to specified countries
    # or regions; remote eligibility alone is not a location scoring rule.
    if active("location"):
        requirements.extend((item, "allowed location") for item in criteria.allowed_locations)
        if criteria.location:
            requirements.append((criteria.location, "location requirement"))

    issues: list[str] = []
    for phrase, label in requirements:
        if not _phrase_in(jd_text, phrase):
            issues.append(f"Configured {label} is not present in the selected approved JD: {phrase}.")

    if active("experience") and criteria.minimum_experience_years is not None:
        if not _jd_supports_experience_target(jd_text, criteria.minimum_experience_years):
            issues.append("Configured experience target is not supported by a years/months requirement or an entry-level statement in the approved JD.")

    if active("experience") and criteria.minimum_relevant_experience_months is not None:
        practical_terms = r"\b(intern(?:ship)?|trainee|apprentice(?:ship)?|practical experience|relevant experience)\b"
        if not re.search(practical_terms, jd_text, flags=re.IGNORECASE):
            issues.append("Practical-experience scoring requires the approved JD to mention internships, trainee roles, apprenticeships or relevant practical experience.")
        months = re.escape(f"{criteria.minimum_relevant_experience_months:g}")
        duration_pattern = rf"(?<!\d){months}\s*\+?\s*(?:months?|mos?)\b"
        if not re.search(duration_pattern, jd_text, flags=re.IGNORECASE):
            issues.append("The configured minimum practical-experience duration is not supported by a matching months requirement in the approved JD.")

    if criteria.remote_allowed and not _phrase_in(jd_text, "remote"):
        issues.append("Remote eligibility is not explicitly stated in the approved JD.")
    if issues:
        raise ValueError(" ".join(issues))
    return criteria


def validate_weighted_criteria_defined(
    criteria: ATSJobCriteria | dict[str, Any],
    weights: ATSWeights | dict[str, Any],
) -> ATSJobCriteria:
    """Require a real job-specific requirement for every positive ATS weight."""
    criteria = ATSJobCriteria.model_validate(criteria)
    weights = ATSWeights.model_validate(weights)
    checks = (
        ("Technical Skills", "skills", bool(criteria.required_skills), "required skills"),
        (
            "Relevant Experience",
            "experience",
            criteria.minimum_experience_years is not None
            or criteria.minimum_relevant_experience_months is not None,
            "a professional-years or relevant-practical-months target",
        ),
        (
            "Education",
            "education",
            bool(criteria.minimum_education_level or criteria.relevant_education_fields),
            "a minimum qualification or relevant education field",
        ),
        (
            "Projects",
            "projects",
            bool(criteria.project_keywords or criteria.required_skills),
            "project requirements or required skills for relevance assessment",
        ),
        (
            "Certifications",
            "certifications",
            bool(criteria.required_certifications),
            "at least one required certification title",
        ),
        (
            "Location",
            "location",
            not criteria.remote_allowed and bool(criteria.allowed_locations or criteria.location),
            "an allowed work location (remote roles must set this weight to 0%)",
        ),
    )
    missing = [
        f"{label} has {getattr(weights, field):g}% weight but is missing {requirement}."
        for label, field, configured, requirement in checks
        if getattr(weights, field) > 0 and not configured
    ]
    if missing:
        raise ValueError(
            "Every positive ATS weight must have an active requirement. "
            + " ".join(missing)
            + " Add a real job requirement or set that category to 0% and reallocate its weight."
        )
    if weights.education > 0 and not (
        criteria.minimum_education_level or criteria.relevant_education_fields
    ):
        issues.append(
            "Education has a positive weight but no minimum qualification or relevant field is configured. "
            "Configure an education criterion or set its weight to 0%."
        )
    if weights.location > 0 and not (
        criteria.location or criteria.allowed_locations
    ):
        issues.append(
            "Location has a positive weight but no allowed location is configured. "
            "Configure the work location/eligible regions or set its weight to 0%."
        )
    if issues:
        raise ValueError(" ".join(issues))
    return criteria


def _quotes_contain(quotes: list[Any] | None, phrase: str) -> bool:
    return any(_phrase_in(item.text, phrase) for item in (quotes or []))


def _relevance_assessments(evidence: CandidateEvidence, category: str, requirement: str, subject: str | None = None):
    """Return Gemini's source-backed qualitative assessments for one HR criterion."""
    matches = [
        item for item in (evidence.relevance_assessments or [])
        if item.category == category
        and normalize(item.requirement) == normalize(requirement)
        and (
            subject is None
            or normalize(item.subject or "") == normalize(subject)
        )
    ]
    return matches


def _assessment_factor(match_level: str) -> float:
    return {"MATCH": 1.0, "PARTIAL": 0.5, "NO_MATCH": 0.0}.get(match_level, -1.0)


def _score_skills(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    requirements = criteria.required_skills
    if job_fit_assessment is not None:
        if not requirements:
            return _score_semantic_requirements(
                [("role-relevant technical skills", 1)],
                job_fit_assessment.skills,
                weight,
                "Technical skills",
                "Gemini's evidence-backed assessment of the candidate's skills against the approved JD because HR did not enter a separate skills list",
            )
        return _score_semantic_requirements(
            [(item.name, item.importance) for item in requirements],
            job_fit_assessment.skills,
            weight,
            "Technical skills",
            "the importance assigned to each required skill by HR",
        )
    if not requirements:
        if evidence.skills is None:
            return _empty_category(weight, "PENDING_EVIDENCE", "Skill extraction is unavailable."), [], []
        if not evidence.skills:
            return {
                "score": 0.0, "weight": weight, "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": "Profile-based technical-skills score: no source-backed technical skills were identified in the readable resume.",
                "evidence": [],
            }, [], []
        return _empty_category(
            weight,
            "MANUAL_REVIEW",
            "Verified skills were extracted, but no JD-fit assessment was supplied to distinguish role-relevant skills. HR must verify this category.",
        ), [], []
    if evidence.skills is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Skill extraction has not supplied evidence."), [], [x.name for x in requirements]

    matched, missing, citations = [], [], []
    total_importance = sum(x.importance for x in requirements)
    matched_importance = 0.0

    if evidence.semantic_assessments_required or evidence.relevance_assessments:
        unresolved = []
        for requirement in requirements:
            assessments = _relevance_assessments(evidence, "skills", requirement.name)
            if len(assessments) != 1:
                unresolved.append(requirement.name)
                continue
            assessment = assessments[0]
            factor = _assessment_factor(assessment.match_level)
            if factor < 0:
                unresolved.append(requirement.name)
                continue
            if factor > 0 and not _has_evidence(assessment.evidence):
                unresolved.append(requirement.name)
                continue
            matched_importance += requirement.importance * factor
            if assessment.match_level == "MATCH":
                matched.append(requirement.name)
            elif assessment.match_level == "PARTIAL":
                matched.append(f"{requirement.name} (partial)")
            else:
                missing.append(requirement.name)
            citations.extend(
                {"requirement": requirement.name, "match_level": assessment.match_level, **quote.model_dump()}
                for quote in assessment.evidence
            )
        if unresolved:
            return _empty_category(
                weight,
                "PENDING_EVIDENCE",
                "Gemini did not return a complete, source-backed assessment for every required skill: "
                + ", ".join(unresolved)
                + ". No category score is published until the missing assessments are verified.",
            ), [], [item.name for item in requirements]
    else:
        # Backward-compatible path for older saved evidence. New Gemini
        # extraction prompts request semantic criterion assessments.
        for requirement in requirements:
            requirement_key = normalize(requirement.name)
            accepted = {_canonical_skill(term) for term in [requirement.name, *requirement.aliases]}
            group = SKILL_EQUIVALENCE_GROUPS.get(requirement_key)
            minimum_matches = SKILL_GROUP_MINIMUM_MATCHES.get(requirement_key, 1)
            if group:
                accepted.update(group)
            supported: dict[str, Any] = {}
            for item in evidence.skills:
                candidate_key = _canonical_skill(item.name)
                if candidate_key not in accepted or not _has_evidence(item.evidence):
                    continue
                if not _quotes_contain(item.evidence, item.name):
                    continue
                supported.setdefault(candidate_key, item)
            if len(supported) >= minimum_matches:
                matched.append(requirement.name)
                matched_importance += requirement.importance
                for found in supported.values():
                    citations.extend(
                        {"requirement": requirement.name, "candidate_skill": found.name, **quote.model_dump()}
                        for quote in found.evidence if _phrase_in(quote.text, found.name)
                    )
            else:
                missing.append(requirement.name)

    score = round(matched_importance / total_importance * 100, 2) if total_importance else None
    return {
        "score": score, "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": f"{len(matched)} of {len(requirements)} required skills are supported by verified resume excerpts.",
        "evidence": citations,
    }, matched, missing

def _explicit_duration_months(quotes: list[Any] | None) -> float | None:
    """Read only durations explicitly written in a cited resume excerpt.

    For a range such as 4–6 months, use the lower bound so the scorer never
    inflates a candidate's duration. Dates alone are not converted to duration.
    """
    for quote in quotes or []:
        text = str(getattr(quote, "text", "") or "").replace("–", "-").replace("—", "-")
        composite = re.search(
            r"(?<!\d)(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\s*(?:and\s*)?(\d+(?:\.\d+)?)\s*(?:months?|mos?)\b",
            text, flags=re.IGNORECASE,
        )
        if composite:
            return float(composite.group(1)) * 12 + float(composite.group(2))
        ranged = re.search(
            r"(?<!\d)(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*(months?|mos?|years?|yrs?)\b",
            text, flags=re.IGNORECASE,
        )
        if ranged:
            lower = float(ranged.group(1))
            unit = ranged.group(3).casefold()
            return lower * (12 if unit.startswith(("year", "yr")) else 1)
        single = re.search(
            r"(?<![\w.])(\d+(?:\.\d+)?)\s*(months?|mos?|years?|yrs?)\b",
            text, flags=re.IGNORECASE,
        )
        if single:
            value = float(single.group(1))
            unit = single.group(2).casefold()
            return value * (12 if unit.startswith(("year", "yr")) else 1)
    return None


def _classify_experience_type(position: Any) -> str:
    """Classify a role only from terms present in its verified source excerpts."""
    source = " ".join(quote.text for quote in (position.evidence or []))
    patterns = (
        ("internship", r"\bintern(?:ship)?\b"),
        ("apprenticeship", r"\bapprentice(?:ship)?\b"),
        ("trainee", r"\btrainee\b"),
        ("freelance", r"\bfreelanc(?:e|er|ing)\b"),
        ("contract", r"\bcontract(?:or|ual)?\b"),
        ("volunteer", r"\bvolunteer(?:ing)?\b"),
        ("employment", r"\b(?:full[- ]time|permanent|employee|employment)\b"),
    )
    for kind, pattern in patterns:
        if re.search(pattern, source, flags=re.IGNORECASE):
            return kind

    role_context = f"{position.role_title} {position.summary}"
    if re.search(r"\btraining\b", role_context, flags=re.IGNORECASE) and _quotes_contain(position.evidence, "training"):
        return "training"

    # A resume entry in the experience section can be treated as employment
    # when both its role title and employer are independently supported by
    # that record's verbatim citations and no more specific type was found.
    if (
        position.company
        and _quotes_contain(position.evidence, position.role_title)
        and _quotes_contain(position.evidence, position.company)
    ):
        return "employment"
    return "unknown"


def _experience_assessment_for_position(evidence: CandidateEvidence, position: Any):
    """Resolve an assessment to one role using exact cited excerpts, including duplicate titles."""
    assessments = _relevance_assessments(
        evidence, "experience", "role_relevance", position.role_title
    )
    role_quote_texts = {normalize(quote.text) for quote in (position.evidence or [])}
    linked = [
        assessment for assessment in assessments
        if assessment.match_level in {"NO_MATCH", "INSUFFICIENT_EVIDENCE"}
        or (
            _has_evidence(assessment.evidence)
            and all(normalize(quote.text) in role_quote_texts for quote in assessment.evidence)
        )
    ]
    return linked[0] if len(linked) == 1 else None


def _experience_record_is_relevant(
    criteria: ATSJobCriteria,
    position: Any,
    evidence: CandidateEvidence | None = None,
) -> bool:
    """Use Gemini's cited role-to-JD assessment when available, else legacy phrase matching."""
    if evidence is not None and evidence.relevance_assessments:
        assessment = _experience_assessment_for_position(evidence, position)
        return bool(assessment and assessment.match_level in {"MATCH", "PARTIAL"})

    source = " ".join(quote.text for quote in (position.evidence or []))
    if not source.strip():
        return False
    terms = [
        term
        for requirement in criteria.required_skills
        for term in [requirement.name, *requirement.aliases]
    ]
    terms.extend(criteria.project_keywords)
    terms.extend(ROLE_FAMILY_TERMS.get(criteria.jd_role or "", ()))
    terms = [term.strip() for term in terms if isinstance(term, str) and term.strip()]
    # If no role-family, skill or project terms were configured, do not
    # silently discard every resume role as unrelated. The enclosing approved
    # JD/configuration validator still requires a specific role before HR save.
    return not terms or any(_phrase_in(source, term) for term in terms)


EXPERIENCE_MONTH_NAMES = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
EXPERIENCE_MONTH_PATTERN = (
    r"January|February|March|April|May|June|July|August|September|October|November|December|"
    r"Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
)
ROLE_FAMILY_TERMS = {
    "java_developer": ("java", "software developer", "software engineer", "backend", "application developer", "programmer"),
    "java_developer_intern": ("java", "software developer", "software engineer", "backend", "application developer", "programmer"),
    "devops_engineer_intern": ("devops", "site reliability", "cloud engineer", "infrastructure", "platform engineer", "deployment"),
    "manual_automation_testing_intern": ("quality assurance", "qa tester", "software tester", "test engineer", "automation testing", "manual testing"),
    "ui_ux_designer_intern": ("ui/ux", "ui ux", "user experience", "user interface", "product designer", "visual designer"),
    "ai_tester_intern": ("ai testing", "ai tester", "artificial intelligence", "machine learning", "quality assurance", "qa tester"),
}


def _month_ordinal(year: int, month: int) -> int:
    return year * 12 + month - 1


def _parse_experience_month(value: str | None, *, is_end: bool = False) -> int | None:
    """Parse month-precision dates; year-only dates stay unscored to avoid guessed duration."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if is_end and re.search(r"\b(?:present|current|currently|ongoing|to\s+date)\b", text, re.I):
        now = datetime.now(timezone.utc)
        return _month_ordinal(now.year, now.month)
    month_year = re.search(
        rf"\b({EXPERIENCE_MONTH_PATTERN})\.?\s+((?:19|20)\d{{2}})\b",
        text, flags=re.IGNORECASE,
    )
    if month_year:
        month = EXPERIENCE_MONTH_NAMES[month_year.group(1)[:3].lower()]
        return _month_ordinal(int(month_year.group(2)), month)
    numeric = re.search(r"\b((?:19|20)\d{2})[-/.](0?[1-9]|1[0-2])(?:[-/.]\d{1,2})?\b", text)
    if numeric:
        return _month_ordinal(int(numeric.group(1)), int(numeric.group(2)))
    reverse_numeric = re.search(r"\b(0?[1-9]|1[0-2])[-/.]((?:19|20)\d{2})\b", text)
    if reverse_numeric:
        return _month_ordinal(int(reverse_numeric.group(2)), int(reverse_numeric.group(1)))
    return None


def _date_tokens_in_text(value: str) -> set[int]:
    tokens: set[int] = set()
    for match in re.finditer(
        rf"\b({EXPERIENCE_MONTH_PATTERN})\.?\s+((?:19|20)\d{{2}})\b",
        value, flags=re.IGNORECASE,
    ):
        tokens.add(_month_ordinal(int(match.group(2)), EXPERIENCE_MONTH_NAMES[match.group(1)[:3].lower()]))
    patterns = (
        (r"\b((?:19|20)\d{2})[-/.](0?[1-9]|1[0-2])(?:[-/.]\d{1,2})?\b", 1, 2),
        (r"\b(0?[1-9]|1[0-2])[-/.]((?:19|20)\d{2})\b", 2, 1),
    )
    for pattern, year_index, month_index in patterns:
        for match in re.finditer(pattern, value):
            tokens.add(_month_ordinal(int(match.group(year_index)), int(match.group(month_index))))
    if re.search(r"\b(?:present|current|currently|ongoing|to\s+date)\b", value, re.I):
        now = datetime.now(timezone.utc)
        tokens.add(_month_ordinal(now.year, now.month))
    return tokens


def experience_position_dates_are_evidence_backed(position: Any) -> bool:
    """Confirm parsed month-level dates appear in the cited excerpts for that role."""
    source = " ".join(getattr(quote, "text", "") for quote in (getattr(position, "evidence", None) or []))
    tokens = _date_tokens_in_text(source)
    for field, is_end in (("start_date", False), ("end_date", True)):
        value = getattr(position, field, None)
        parsed = _parse_experience_month(value, is_end=is_end)
        if value and parsed is not None and parsed not in tokens:
            return False
    return True

def _merged_experience_months(intervals: list[tuple[int, int]]) -> int:
    """Count the union of experience months so overlapping roles are not double-counted."""
    if not intervals:
        return 0
    ordered = sorted(intervals)
    total = 0
    current_start, current_end = ordered[0]
    for start, end in ordered[1:]:
        if start <= current_end + 1:
            current_end = max(current_end, end)
        else:
            total += current_end - current_start + 1
            current_start, current_end = start, end
    return total + current_end - current_start + 1

def _score_experience(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    item = evidence.experience
    target_months = criteria.minimum_relevant_experience_months

    if target_months is not None:
        if item is None:
            return _empty_category(weight, "PENDING_EVIDENCE", "Experience extraction is not available; HR review is required.")
        positions = item.positions or []
        if not positions:
            return {
                "score": 0.0,
                "weight": weight,
                "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": (
                    "No source-verified employment, internship, apprenticeship or trainee history was found. "
                    + ("This is a mandatory requirement." if criteria.experience_required else "Experience is optional for this job; the candidate receives zero experience points without being automatically disqualified.")
                ),
                "evidence": _quote_dicts(item.evidence),
            }

        allowed_types = set(criteria.counted_experience_types)
        eligible = [p for p in positions if _has_evidence(p.evidence) and _classify_experience_type(p) in allowed_types]
        relevance_factors: dict[int, float] = {}
        if evidence.semantic_assessments_required or evidence.relevance_assessments:
            unresolved = [
                position.role_title for position in eligible
                if _experience_assessment_for_position(evidence, position) is None
            ]
            if unresolved:
                return _empty_category(
                    weight,
                    "PENDING_EVIDENCE",
                    "Gemini did not return one source-linked role-relevance assessment for each qualifying experience entry: "
                    + ", ".join(unresolved)
                    + ". HR must not treat an unassessed role as irrelevant.",
                )
            insufficient = [
                position.role_title for position in eligible
                if _experience_assessment_for_position(evidence, position).match_level == "INSUFFICIENT_EVIDENCE"
            ]
            if insufficient:
                return _empty_category(
                    weight,
                    "PENDING_EVIDENCE",
                    "Gemini could not determine the relevance of these qualifying experience entries from the available resume evidence: "
                    + ", ".join(insufficient)
                    + ". HR should verify the original resume.",
                )
            relevance_factors = {
                id(position): (
                    1.0 if _experience_assessment_for_position(evidence, position).match_level == "MATCH"
                    else 0.5 if _experience_assessment_for_position(evidence, position).match_level == "PARTIAL"
                    else 0.0
                )
                for position in eligible
            }
        relevant = [p for p in eligible if _experience_record_is_relevant(criteria, p, evidence)]
        if not relevant:
            return {
                "score": 0.0,
                "weight": weight,
                "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": (
                    "No role-relevant qualifying practical experience was evidenced. Unrelated work remains visible to HR but earns no experience points. "
                    + ("This is a mandatory requirement." if criteria.experience_required else "Experience is optional; this zero contribution does not automatically disqualify the candidate.")
                ),
                "evidence": [quote.model_dump() for position in eligible for quote in position.evidence],
            }

        month_relevance: dict[int, float] = {}
        explicit_durations: list[float] = []
        incomplete = 0
        relevant_quotes = []
        kinds = set()
        for position in relevant:
            if not experience_position_dates_are_evidence_backed(position):
                return _empty_category(weight, "INVALID_EVIDENCE", "A practical-role date is not supported by that role's cited resume excerpt.")
            start = _parse_experience_month(position.start_date)
            end = _parse_experience_month(position.end_date, is_end=True)
            factor = relevance_factors.get(id(position), 1.0)
            if start is not None and end is not None:
                if end < start:
                    return _empty_category(weight, "INVALID_EVIDENCE", "A practical-role end date is earlier than its start date; HR verification is required.")
                for month in range(start, end + 1):
                    month_relevance[month] = max(month_relevance.get(month, 0.0), factor)
            else:
                duration = _explicit_duration_months(position.evidence)
                if duration is not None:
                    explicit_durations.append(duration * factor)
                else:
                    incomplete += 1
            relevant_quotes.extend(position.evidence)
            kinds.add(_classify_experience_type(position))

        # For overlapping roles, count each calendar month once and use the
        # strongest role-relevance assessment covering that month. Partial
        # matches contribute half credit rather than full duration.
        date_months = sum(month_relevance.values())
        duration_months = max(explicit_durations) if explicit_durations else 0.0
        if date_months <= 0 and duration_months <= 0:
            return _empty_category(weight, "PENDING_EVIDENCE", "Relevant practical roles were found, but no explicit duration or source-backed month-level dates were available. Year-only dates are not converted into months; HR verification is required.")

        # Combine verified, non-overlapping date intervals. Explicit durations
        # for undated roles use only the largest value to avoid double counting.
        months = max(float(date_months), duration_months)
        score = min(100.0, months / target_months * 100.0) if target_months > 0 else 100.0
        if date_months:
            explanation = (
                f"Verified role-relevant practical experience: {months:g} months (relevance-adjusted) from month-level date ranges; "
                f"HR target: {target_months:g} months. Direct matches receive full credit, partial matches half credit, and overlapping months are counted once."
            )
        else:
            explanation = (
                f"Verified role-relevant practical experience: at least {months:g} months (relevance-adjusted) from explicit duration excerpts; "
                f"HR target: {target_months:g} months. Partial relevance receives half credit and duration ranges use their lower bound."
            )
        if kinds:
            explanation += " Qualifying role types: " + ", ".join(sorted(kinds)) + "."
        if incomplete:
            explanation += f" {incomplete} additional relevant role(s) had incomplete or year-only dates and were not counted."
        return {"score": round(score, 2), "weight": weight, "weighted_points": None, "evidence_status": "SCORED", "explanation": explanation, "evidence": _quote_dicts(relevant_quotes)}

    target_years = criteria.minimum_experience_years
    if target_years is None and criteria.minimum_relevant_experience_months is None:
        return _empty_category(
            weight,
            "MANUAL_REVIEW",
            "Experience has a positive HR weight but no minimum years/months target is configured. Verified role presence alone is not enough to award points.",
        )
    if target_years is None:
        if item is None:
            return _empty_category(weight, "PENDING_EVIDENCE", "The resume did not provide an assessable experience profile.")
        allowed_types = set(criteria.counted_experience_types)
        positions = [
            position for position in (item.positions or [])
            if _has_evidence(position.evidence)
            and _classify_experience_type(position) in allowed_types
        ]
        relevant = [position for position in positions if _experience_record_is_relevant(criteria, position)]
        for position in relevant:
            if not experience_position_dates_are_evidence_backed(position):
                return _empty_category(
                    weight,
                    "INVALID_EVIDENCE",
                    "A practical-role date is not supported by that role's cited resume excerpt.",
                )
        if relevant:
            evidence_quotes = [quote for position in relevant for quote in position.evidence]
            role_labels = sorted({
                f"{position.role_title} ({_classify_experience_type(position)})"
                for position in relevant
            })
            return {
                "score": 100.0,
                "weight": weight,
                "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": (
                    "Profile-based experience score: source-verified, role-relevant work or practical experience was found. "
                    "No minimum duration was configured, so this measures verified relevant experience presence rather than a years/months target. "
                    "Counted records: " + "; ".join(role_labels) + "."
                ),
                "evidence": _quote_dicts(evidence_quotes),
            }
        all_quotes = [quote for position in (item.positions or []) for quote in position.evidence]
        all_quotes.extend(item.evidence or [])
        reason = (
            "Resume experience entries were found, but none matched the approved role family or the HR-configured counted experience types."
            if item.positions
            else "No employment, internship, apprenticeship, trainee, freelance or contract history was found. The candidate is treated as having no evidenced experience for this weighted profile category."
        )
        return {
            "score": 0.0,
            "weight": weight,
            "weighted_points": None,
            "evidence_status": "SCORED",
            "explanation": "Profile-based experience score: " + reason + " No minimum duration was configured.",
            "evidence": _quote_dicts(all_quotes),
        }
    if item is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Experience evidence is not available.")

    allowed_types = set(criteria.counted_experience_types)
    eligible_positions = [
        p for p in (item.positions or [])
        if _has_evidence(p.evidence) and _classify_experience_type(p) in allowed_types
    ]
    relevance_factors: dict[int, float] = {}
    if evidence.semantic_assessments_required or evidence.relevance_assessments:
        unresolved = [
            position.role_title for position in eligible_positions
            if _experience_assessment_for_position(evidence, position) is None
        ]
        if unresolved:
            return _empty_category(
                weight,
                "PENDING_EVIDENCE",
                "Gemini did not return one source-linked role-relevance assessment for each qualifying experience entry: "
                + ", ".join(unresolved)
                + ". HR must not treat an unassessed role as irrelevant.",
            )
        insufficient = [
            position.role_title for position in eligible_positions
            if _experience_assessment_for_position(evidence, position).match_level == "INSUFFICIENT_EVIDENCE"
        ]
        if insufficient:
            return _empty_category(
                weight,
                "PENDING_EVIDENCE",
                "Gemini could not determine the relevance of these experience entries: "
                + ", ".join(insufficient)
                + ". HR should verify the original resume.",
            )
        relevance_factors = {
            id(position): (
                1.0 if _experience_assessment_for_position(evidence, position).match_level == "MATCH"
                else 0.5 if _experience_assessment_for_position(evidence, position).match_level == "PARTIAL"
                else 0.0
            )
            for position in eligible_positions
        }
    relevant_positions = [
        p for p in eligible_positions
        if _experience_record_is_relevant(criteria, p, evidence)
    ]
    month_relevance: dict[int, float] = {}
    incomplete = 0
    dated_role_count = 0
    position_quotes = []
    kinds: dict[str, int] = {}
    for position in relevant_positions:
        if not experience_position_dates_are_evidence_backed(position):
            return _empty_category(weight, "INVALID_EVIDENCE", "A role date is not supported by that role's cited resume excerpt.")
        start = _parse_experience_month(position.start_date)
        end = _parse_experience_month(position.end_date, is_end=True)
        if start is None or end is None:
            incomplete += 1
            continue
        if end < start:
            return _empty_category(weight, "INVALID_EVIDENCE", "A role end date is earlier than its start date; HR verification is required.")
        dated_role_count += 1
        factor = relevance_factors.get(id(position), 1.0)
        for month in range(start, end + 1):
            month_relevance[month] = max(month_relevance.get(month, 0.0), factor)
        position_quotes.extend(position.evidence)
        kind = _classify_experience_type(position)
        kinds[kind] = kinds.get(kind, 0) + 1

    if month_relevance:
        months = sum(month_relevance.values())
        total_years = months / 12.0
        kind_summary = ", ".join(f"{kind}: {count}" for kind, count in sorted(kinds.items()))
        explanation = f"Verified role-relevant experience: {total_years:g} years across {dated_role_count} dated role(s) ({kind_summary}). Direct matches receive full credit, partial matches half credit, and overlapping months are counted once."
        if incomplete:
            explanation += f" {incomplete} additional relevant role(s) had incomplete or year-only dates and were not counted."
        source_quotes = position_quotes
    elif item.years is not None and item.evidence:
        if evidence.semantic_assessments_required:
            return _empty_category(
                weight,
                "PENDING_EVIDENCE",
                "The resume states a total experience duration but Gemini did not link it to cited role-level experience entries. HR must verify which work is relevant to this job before duration can be scored.",
            )
        numeric_evidence = any(abs(float(number) - item.years) < 0.01 for quote in item.evidence for number in re.findall(r"(?<!\d)(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b", quote.text, re.I))
        if not numeric_evidence:
            return _empty_category(weight, "INVALID_EVIDENCE", "The extracted total experience is not supported by a matching years figure in the cited resume text.")
        terms = [term for requirement in criteria.required_skills for term in [requirement.name, *requirement.aliases]]
        terms.extend(criteria.project_keywords)
        source = " ".join(quote.text for quote in item.evidence)
        if terms and not any(_phrase_in(source, term) for term in terms):
            total_years, source_quotes = 0.0, []
            explanation = "The stated total could not be linked to the target role requirements, so it was not treated as relevant experience."
        else:
            total_years, source_quotes = item.years, list(item.evidence)
            explanation = f"The resume explicitly states {total_years:g} years of experience supported by a cited excerpt."
    elif not relevant_positions:
        total_years, source_quotes = 0.0, []
        explanation = "Experience entries were found, but none matched the role requirements. They remain visible to HR and do not add role-relevant experience." if item.positions else "No employment, internship, apprenticeship, contract, freelance or trainee history was found. Experience is scored as 0; this does not disqualify a fresher."
    else:
        return _empty_category(weight, "PENDING_EVIDENCE", "Relevant roles were found, but their dates are missing or only year-level and no explicit total-years figure was provided. HR review is required before assigning duration points.")

    score = (100.0 if total_years > 0 else 0.0) if target_years == 0 else min(100.0, total_years / target_years * 100.0)
    target_text = "any relevant experience" if target_years == 0 else f"{target_years:g} years"
    return {"score": round(score, 2), "weight": weight, "weighted_points": None, "evidence_status": "SCORED", "explanation": f"{explanation} Experience target: {target_text}.", "evidence": _quote_dicts(source_quotes)}


def _rank(value: str | None) -> int | None:
    key = normalize(value)
    for label, rank in QUALIFICATION_RANKS.items():
        if key == normalize(label) or (len(normalize(label)) >= 4 and key.startswith(normalize(label))):
            return rank
    return None


EDUCATION_EVIDENCE_PATTERNS: tuple[tuple[int, str, str], ...] = (
    (6, "PhD / Doctorate", r"\b(?:ph\s*\.?\s*d\s*\.?|doctorate|doctoral degree|doctor of philosophy)(?=\W|$)"),
    (5, "Master's degree", r"\b(?:master of (?:computer applications|science|arts|technology|design|fine arts)|master(?:'s)?(?: degree)?|postgraduate|m\s*\.?\s*tech\s*\.?|m\s*\.\s*e\s*\.?|m\s*\.?\s*sc\s*\.?|mca|mba)(?=\W|$)"),
    (4, "Bachelor's degree", r"\b(?:bachelor of (?:engineering|design|fine arts|arts|science|commerce|technology)|bachelor(?:'s)?(?: degree)?|undergraduate|graduate|b\s*\.?\s*tech\s*\.?|b\s*\.\s*e\s*\.?|b\s*\.?\s*sc\s*\.?|bca|bba|bcom|b\s*\.?\s*com\s*\.?|b\s*\.\s*des\s*\.?|bdes|bfa|b\s*\.\s*arch\s*\.?)(?=\W|$)"),
    (3, "Associate degree", r"\b(?:associate(?:'s)?(?: degree)?|associate diploma)(?=\W|$)"),
    (2, "Diploma", r"\b(?:diploma|polytechnic diploma)(?=\W|$)"),
    (1, "Secondary / Higher Secondary", r"\b(?:higher secondary|senior secondary|secondary school|high school|12th(?: grade)?|class xii|intermediate|10\s*\+\s*2)(?=\W|$)"),
)


def _rank_from_education_text(value: str | None) -> int | None:
    """Map only explicit, recognized qualification wording to an education band."""
    text = value or ""
    if not text.strip():
        return None
    direct = _rank(text)
    if direct is not None:
        return direct
    matched = [rank for rank, _label, pattern in EDUCATION_EVIDENCE_PATTERNS if re.search(pattern, text, re.IGNORECASE)]
    return max(matched) if matched else None


def _rank_from_verified_education_quotes(quotes: list[EvidenceQuote]) -> tuple[int | None, str | None]:
    """Recover a degree band only from verbatim resume excerpts already source-validated."""
    candidates: list[tuple[int, str]] = []
    for quote in quotes:
        text = quote.text
        if re.search(r"\b(?:currently pursuing|pursuing|in progress|expected to graduate|expected graduation)\b", text, re.IGNORECASE):
            continue
        for rank, label, pattern in EDUCATION_EVIDENCE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                candidates.append((rank, match.group(0).strip()))
    if not candidates:
        return None, None
    rank, literal = max(candidates, key=lambda item: item[0])
    return rank, literal


def _minimum_education_rank(minimum: str | None) -> tuple[int | None, str | None]:
    """Resolve a simple minimum or the lowest explicitly listed alternative.

    Job descriptions often use wording such as 'Any Graduate / Diploma /
    Degree'. Slash/or-separated qualifications are alternatives, so the
    lowest stated qualification is the acceptance floor rather than an
    inferred requirement for the highest option.
    """
    if not minimum or not minimum.strip():
        return None, None
    direct = _rank(minimum)
    if direct is not None:
        return direct, minimum
    alternatives = re.split(r"\s*(?:/|\bor\b|\bor equivalent\b)\s*", minimum, flags=re.IGNORECASE)
    ranks: list[tuple[int, str]] = []
    for alternative in alternatives:
        rank = _rank_from_education_text(alternative)
        if rank is not None:
            ranks.append((rank, alternative.strip()))
    if ranks:
        rank, label = min(ranks, key=lambda item: item[0])
        return rank, label
    fallback = _rank_from_education_text(minimum)
    return (fallback, minimum) if fallback is not None else (None, None)


def _score_education(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    minimum, fields = criteria.minimum_education_level, criteria.relevant_education_fields
    item = evidence.education
    if not minimum and not fields:
        return _empty_category(
            weight,
            "MANUAL_REVIEW",
            "Education has a positive HR weight but no minimum qualification or relevant field is configured. Education presence alone is not a job-fit criterion.",
        )
    if item is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Education extraction is unavailable; HR must verify this category.")

    # Education may be summarized at the top level or attached only to nested
    # records. Score from the union of source-validated excerpts.
    records = item.records or []
    all_quotes = list(item.evidence or [])
    for record in records:
        all_quotes.extend(record.evidence or [])
    if not _has_evidence(all_quotes):
        return _empty_category(weight, "PENDING_EVIDENCE", "Education records were extracted without a supporting resume excerpt.")

    supported_qualifications: list[str] = []
    if item.qualification and _quotes_contain(all_quotes, item.qualification):
        supported_qualifications.append(item.qualification)
    for record in records:
        if record.qualification and _has_evidence(record.evidence) and _quotes_contain(record.evidence, record.qualification):
            supported_qualifications.append(record.qualification)

    candidate_qualification = None
    candidate_rank = None
    if supported_qualifications:
        candidate_qualification = max(
            supported_qualifications,
            key=lambda value: _rank_from_education_text(value) or -1,
        )
        candidate_rank = _rank_from_education_text(candidate_qualification)

    # Some resumes spell a degree with its abbreviation (for example B.Des),
    # while an extractor may expand the label (Bachelor of Design). If the
    # structured label is not a literal match, map only an explicit degree
    # token found in a verbatim, already source-validated education excerpt.
    if candidate_rank is None:
        candidate_rank, evidence_label = _rank_from_verified_education_quotes(all_quotes)
        if candidate_rank is not None:
            candidate_qualification = evidence_label

    parts, explanations = [], []
    if minimum:
        required_rank, accepted_label = _minimum_education_rank(minimum)
        if candidate_rank is None:
            return _empty_category(
                weight,
                "MANUAL_REVIEW",
                "The education excerpt is source-verified, but it does not contain a qualification that can be mapped safely. HR must verify this category.",
            )
        if required_rank is None:
            return _empty_category(
                weight,
                "MANUAL_REVIEW",
                "The approved minimum qualification could not be mapped to a supported education level. HR must verify the requirement.",
            )
        level_score = 100.0 if candidate_rank >= required_rank else candidate_rank / required_rank * 100.0
        parts.append((level_score, 0.7 if fields else 1.0))
        explanations.append(
            f"Verified qualification evidence: {candidate_qualification} (level {candidate_rank}); "
            f"minimum accepted qualification: {accepted_label} (level {required_rank})."
        )

    candidate_fields: list[str] = []
    if item.field_of_study and _quotes_contain(all_quotes, item.field_of_study):
        candidate_fields.append(item.field_of_study)
    for record in records:
        if record.field_of_study and _has_evidence(record.evidence) and _quotes_contain(record.evidence, record.field_of_study):
            candidate_fields.append(record.field_of_study)

    if fields:
        if not candidate_fields:
            return _empty_category(weight, "PENDING_EVIDENCE", "Education was found, but no field of study has a verifiable source excerpt.")
        field_match = any(
            normalize(expected) in normalize(candidate)
            or normalize(candidate) in normalize(expected)
            for candidate in candidate_fields
            for expected in fields
        )
        parts.append((100.0 if field_match else 0.0, 0.3 if minimum else 1.0))
        explanations.append(
            "At least one verified education field matched the configured relevant fields."
            if field_match
            else "The verified field of study does not match the configured relevant education fields."
        )

    if not parts:
        return _empty_category(weight, "PENDING_EVIDENCE", "No source-backed education criterion could be evaluated.")
    score = sum(value * factor for value, factor in parts) / sum(factor for _, factor in parts)
    return {
        "score": round(score, 2), "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED", "explanation": " ".join(explanations),
        "evidence": _quote_dicts(all_quotes),
    }

def _score_projects(
    criteria: ATSJobCriteria,
    evidence: CandidateEvidence,
    weight: float,
    job_fit_assessment: JobFitAssessment | None = None,
):
    """Score project evidence against job requirements, never project presence alone."""
    if weight <= 0:
        return _empty_category(weight, "NOT_APPLICABLE", "Projects are disabled at 0% weight."), [], []
    if evidence.projects is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Project extraction has not supplied evidence."), [], []

    if job_fit_assessment is not None:
        return _score_semantic_requirements(
            list(PROJECT_ASSESSMENT_DIMENSIONS),
            job_fit_assessment.projects,
            weight,
            "Project assessment",
            (
                "the five-dimension project rubric against the approved JD and any HR-configured "
                "project focus terms; dimensions are weighted internally as role relevance 25%, "
                "individual contribution 25%, technical depth 20%, problem-solving 15%, and "
                "outcomes 15%, independently of the HR-configured project category percentage"
            ),
        )

    usable = [project for project in evidence.projects if _has_evidence(project.evidence)]
    total_importance = sum(importance for _label, _terms, importance in requirements)
    matched, missing, citations = [], [], []
    matched_importance = 0.0
    if evidence.semantic_assessments_required or evidence.relevance_assessments:
        unresolved = []
        project_titles = {normalize(project.title): project for project in usable}
        for label, _accepted_terms, importance in requirements:
            assessments = _relevance_assessments(evidence, "projects", label)
            if not assessments:
                unresolved.append(label)
                continue
            factor = max((_assessment_factor(item.match_level) for item in assessments), default=-1.0)
            if factor < 0:
                unresolved.append(label)
                continue
            supporting = []
            for assessment in assessments:
                item_factor = _assessment_factor(assessment.match_level)
                if item_factor <= 0:
                    continue
                project = project_titles.get(normalize(assessment.subject or ""))
                if project is None or not _has_evidence(assessment.evidence):
                    unresolved.append(label)
                    continue
                project_quote_texts = {normalize(quote.text) for quote in project.evidence}
                for quote in assessment.evidence:
                    if normalize(quote.text) not in project_quote_texts:
                        unresolved.append(label)
                        continue
                    supporting.append((assessment, project, quote))
            if unresolved:
                continue
            matched_importance += importance * factor
            best = max(assessments, key=lambda item: _assessment_factor(item.match_level))
            if best.match_level == "PARTIAL":
                matched.append(f"{label} (partial)")
            elif best.match_level == "MATCH":
                matched.append(label)
            else:
                missing.append(label)
            citations.extend(
                {"requirement": label, "project": project.title, "match_level": assessment.match_level, **quote.model_dump()}
                for assessment, project, quote in supporting
            )
        if unresolved:
            return _empty_category(
                weight,
                "PENDING_EVIDENCE",
                "Gemini did not return complete project relevance assessments tied to verified project excerpts for: "
                + ", ".join(sorted(set(unresolved)))
                + ". Project presence or a title alone never earns points.",
            ), [], [label for label, _terms, _importance in requirements]
    else:
        for label, accepted_terms, importance in requirements:
            supporting = []
            for project in usable:
                for quote in project.evidence:
                    for term in accepted_terms:
                        if _phrase_in(quote.text, term):
                            supporting.append((project, quote, term))
            if supporting:
                matched.append(label)
                matched_importance += importance
                citations.extend(
                    {"requirement": label, "project": project.title, "matched_term": term, **quote.model_dump()}
                    for project, quote, term in supporting
                )
            else:
                missing.append(label)

def _score_certifications(
    criteria: ATSJobCriteria,
    evidence: CandidateEvidence,
    weight: float,
    job_fit_assessment: JobFitAssessment | None = None,
):
    """Score named certification requirements, or use JD relevance when none are named."""
    requirements = criteria.required_certifications
    if weight <= 0:
        return _empty_category(weight, "NOT_APPLICABLE", "Certifications are disabled at 0% weight."), [], []
    if evidence.certifications is None:
        return _empty_category(
            weight,
            "PENDING_EVIDENCE",
            "Certification extraction is unavailable; HR must verify whether the resume contains earned credentials.",
        ), [], list(requirements)

    if not requirements:
        if job_fit_assessment is None or not job_fit_assessment.certifications:
            if not evidence.certifications:
                return {
                    "score": 0.0, "weight": weight, "weighted_points": None,
                    "evidence_status": "SCORED",
                    "explanation": "Profile-based certification score: no source-backed earned certifications were found in the readable resume.",
                    "evidence": [],
                }, [], []
            return {
                "score": 0.0,
                "weight": weight,
                "weighted_points": None,
                "evidence_status": "MANUAL_REVIEW",
                "explanation": (
                    "Earned certification entries are present in the resume, but Gemini did not supply a "
                    "JD-relevance assessment. They receive zero provisional points until HR verifies their "
                    "authenticity and role relevance."
                ),
                "evidence": [
                    {"certification": item.name, **quote.model_dump()}
                    for item in evidence.certifications
                    for quote in item.evidence
                ],
            }, [], []
        return _score_semantic_requirements(
            [("role-relevant certifications", 1)],
            job_fit_assessment.certifications,
            weight,
            "Certifications",
            "Gemini's evidence-backed relevance assessment of earned certifications against the approved JD because HR did not specify mandatory certification titles",
        )

    matched, missing, citations = [], [], []
    for requirement in requirements:
        required_title = normalize(_certification_title(requirement))
        found = next(
            (
                item for item in evidence.certifications
                if normalize(_certification_title(item.name)) == required_title
                and _quotes_contain(item.evidence, _certification_title(requirement))
            ),
            None,
        )
        if found:
            matched.append(requirement)
            citations.extend({"certification": found.name, **quote.model_dump()} for quote in found.evidence)
        else:
            missing.append(requirement)
    return {
        "score": round(len(matched) / len(requirements) * 100, 2),
        "weight": weight,
        "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": f"{len(matched)} of {len(requirements)} HR-specified required certifications are supported by verified resume excerpts.",
        "evidence": citations,
    }, matched, missing


def _score_location(
    criteria: ATSJobCriteria,
    evidence: CandidateEvidence,
    weight: float,
    candidate_work_preferences: CandidateWorkPreferences | dict[str, Any] | None = None,
):
    """Score only explicit candidate location preferences against HR-eligible regions."""
    allowed = criteria.allowed_locations or ([criteria.location] if criteria.location else [])
    preferences = (
        CandidateWorkPreferences.model_validate(candidate_work_preferences)
        if candidate_work_preferences is not None
        else CandidateWorkPreferences()
    )
    resume_location = (
        evidence.location.location
        if evidence.location and _quotes_contain(evidence.location.evidence, evidence.location.location)
        else None
    )
    candidate_location = preferences.current_location or resume_location
    preferred_locations = preferences.preferred_locations or []

    if not allowed:
        return _empty_category(
            weight,
            "MANUAL_REVIEW",
            "Location has a positive HR weight but no eligible work location is configured. Candidate location presence alone cannot earn points.",
        )

    form_citations: list[dict[str, Any]] = []
    if preferences.current_location:
        form_citations.append({
            "source": "Application form",
            "text": f"Current location: {preferences.current_location}",
            "page": None,
            "section": "Work preferences",
        })
    if preferred_locations:
        form_citations.append({
            "source": "Application form",
            "text": "Preferred locations: " + ", ".join(preferred_locations),
            "page": None,
            "section": "Work preferences",
        })
    if preferences.willing_to_relocate is not None:
        form_citations.append({
            "source": "Application form",
            "text": "Willing to relocate: " + ("Yes" if preferences.willing_to_relocate else "No"),
            "page": None,
            "section": "Work preferences",
        })
    location_citations = (
        form_citations
        if form_citations
        else _quote_dicts(evidence.location.evidence if evidence.location else [])
    )

    current_matches = any(_location_matches(candidate_location, item) for item in allowed)
    preferred_matches = (
        (preferences.willing_to_relocate is True or not candidate_location)
        and any(
            _location_matches(candidate, item)
            for candidate in preferred_locations
            for item in allowed
        )
    )
    if current_matches or preferred_matches:
        matched_from = "preferred location" if preferred_matches and not current_matches else "current location"
        return {
            "score": 100.0,
            "weight": weight,
            "weighted_points": None,
            "evidence_status": "SCORED",
            "explanation": (
                f"The candidate's {matched_from} matches an HR-approved eligible work region "
                f"({', '.join(allowed)}), based on the application form or verified resume location."
            ),
            "evidence": location_citations,
        }

    if candidate_location and preferences.willing_to_relocate is True:
        return {
            "score": 50.0,
            "weight": weight,
            "weighted_points": None,
            "evidence_status": "SCORED",
            "explanation": (
                f"The candidate is currently outside the eligible work regions ({', '.join(allowed)}) "
                "but explicitly indicated willingness to relocate. This receives partial location credit; "
                "HR should confirm relocation timing and feasibility."
            ),
            "evidence": location_citations,
        }

    if not candidate_location and not preferred_locations:
        return _empty_category(
            weight,
            "PENDING_EVIDENCE",
            "Candidate work-location preferences are unavailable; HR must confirm location suitability.",
        )

    if preferences.willing_to_relocate is None:
        return _empty_category(
            weight,
            "PENDING_EVIDENCE",
            f"Candidate location does not currently match {', '.join(allowed)} and relocation preference was not provided. This must be confirmed by HR; it is not scored as a zero.",
        )

    return {
        "score": 0.0,
        "weight": weight,
        "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": (
            f"Candidate location and preferred locations do not match {', '.join(allowed)}, "
            "and the application states that the candidate is not willing to relocate."
        ),
        "evidence": location_citations,
    }


def calculate_ats_score(
    criteria: ATSJobCriteria,
    evidence: CandidateEvidence,
    weights: ATSWeights | None = None,
    thresholds: ATSThresholds | None = None,
    invalid_categories: list[str] | tuple[str, ...] | set[str] | None = None,
    candidate_work_preferences: CandidateWorkPreferences | dict[str, Any] | None = None,
    job_fit_assessment: JobFitAssessment | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Calculate a deterministic, evidence-backed score using HR-configured weights."""
    weights, thresholds = weights or ATSWeights(), thresholds or ATSThresholds()
    if job_fit_assessment is not None and not isinstance(job_fit_assessment, JobFitAssessment):
        job_fit_assessment = JobFitAssessment.model_validate(job_fit_assessment)
    skill, matched_skills, missing_skills = _score_skills(
        criteria, evidence, weights.skills, job_fit_assessment
    )
    projects, matched_projects, missing_projects = _score_projects(
        criteria, evidence, weights.projects, job_fit_assessment
    )
    certs, matched_certs, missing_certs = _score_certifications(
        criteria, evidence, weights.certifications, job_fit_assessment
    )
    categories = {
        "skills": skill,
        "experience": _score_experience(criteria, evidence, weights.experience),
        "education": _score_education(criteria, evidence, weights.education),
        "projects": projects,
        "certifications": certs,
        "location": _score_location(criteria, evidence, weights.location, candidate_work_preferences),
    }
    # Gemini still extracts all six categories. A zero-weight category is
    # deliberately inactive for scoring and must not create a false pending
    # or manual-review outcome. Its extracted data remains in CandidateEvidence.
    for name, category in list(categories.items()):
        if category["weight"] == 0:
            categories[name] = _empty_category(
                0,
                "NOT_APPLICABLE",
                "This category is disabled at 0% weight. Resume extraction is retained, but it does not affect screening.",
            )

    invalid_names = set(invalid_categories or ())
    preferences = (
        CandidateWorkPreferences.model_validate(candidate_work_preferences)
        if candidate_work_preferences is not None
        else CandidateWorkPreferences()
    )
    # Application-form work preferences are a separate, explicit source. A
    # bad or unrelated resume-location citation must not invalidate them.
    if "location" in invalid_names and (
        preferences.current_location or preferences.preferred_locations
    ):
        invalid_names.discard("location")
    unknown_invalid_names = invalid_names.difference(categories)
    if unknown_invalid_names:
        raise ValueError("Invalid evidence category names: " + ", ".join(sorted(unknown_invalid_names)))
    for name in invalid_names:
        if categories[name]["weight"] == 0:
            continue
        categories[name] = _empty_category(
            categories[name]["weight"],
            "INVALID_EVIDENCE",
            "One or more cited excerpts could not be verified against the extracted resume text.",
        )
    if "skills" in invalid_names:
        matched_skills, missing_skills = [], []
    if "projects" in invalid_names:
        matched_projects, missing_projects = [], []
    if "certifications" in invalid_names:
        matched_certs, missing_certs = [], []
    # Only resolved requirement weight contributes to evidence coverage. A partial
    # category can contribute its explicitly assessed share, but it never gets
    # a full category score or full-category weighted_points.
    for category in categories.values():
        category.setdefault("verified_weight_pct", 0.0)
        category.setdefault("verified_weighted_points", 0.0)
        category.setdefault("verified_requirement_count", 0)
        category.setdefault("total_requirement_count", 0)
        if category["weight"] == 0:
            category["weighted_points"] = None
            category["verified_weight_pct"] = 0.0
            category["verified_weighted_points"] = 0.0
        elif category["evidence_status"] == "SCORED" and category["score"] is not None:
            category["weighted_points"] = round(category["score"] * category["weight"] / 100.0, 2)
            category["verified_weight_pct"] = round(category["weight"], 2)
            category["verified_weighted_points"] = category["weighted_points"]
        else:
            category["score"] = None
            category["weighted_points"] = None

    invalid = [
        name for name, item in categories.items()
        if item["evidence_status"] in {"INVALID_EVIDENCE", "MANUAL_REVIEW"}
    ]
    applicable_weight = sum(
        category["weight"] for category in categories.values()
        if category["weight"] > 0 and category["evidence_status"] != "NOT_APPLICABLE"
    )
    assessed_weight = sum(
        min(float(category["weight"]), float(category["verified_weight_pct"]))
        for category in categories.values()
        if category["weight"] > 0
    )
    coverage = round((assessed_weight / applicable_weight) * 100.0, 2) if applicable_weight else 0.0
    verified_points = sum(
        float(category["verified_weighted_points"] or 0.0)
        for category in categories.values()
    )

    category_labels = {
        "skills": "Technical skills",
        "experience": "Relevant experience",
        "education": "Education",
        "projects": "Projects",
        "certifications": "Certifications",
        "location": "Location",
    }
    invalid_details = [
        f"{category_labels[name]}: {categories[name]['explanation']}"
        for name in invalid
    ]
    pending_details = [
        f"{category_labels[name]}: {category['explanation']}"
        for name, category in categories.items()
        if category["weight"] > 0 and category["evidence_status"] == "PENDING_EVIDENCE"
    ]

    if applicable_weight <= 0:
        overall, status = None, "MANUAL_REVIEW"
        explanation = "No job-specific ATS criteria are configured. HR must configure at least one scoring criterion before screening."
    elif coverage < thresholds.minimum_evidence_coverage or assessed_weight <= 0:
        overall = None
        if invalid:
            status = "MANUAL_REVIEW"
            explanation = (
                "Manual review is required because some resume evidence could not be verified: "
                + "; ".join(invalid_details)
                + f" The overall ATS score is withheld because only {coverage:g}% of the applicable scoring weight "
                + f"has source-verified evidence; {thresholds.minimum_evidence_coverage:g}% is required. "
                "Verified contribution points are not an overall score and must not be used as a rejection threshold."
            )
        else:
            status = "PENDING_EVIDENCE"
            explanation = (
                f"Evidence is available for {coverage:g}% of the configured applicable criteria; "
                f"{thresholds.minimum_evidence_coverage:g}% is required before an ATS score can be published."
            )
    else:
        overall = round(verified_points / (assessed_weight / 100.0), 2)

        if invalid:
            status = "MANUAL_REVIEW"
            explanation_parts = [
                f"Provisional ATS score: {overall:.2f}/100. It is normalized over {assessed_weight:g}% of "
                f"{applicable_weight:g}% applicable weight ({coverage:g}% evidence coverage).",
                "Manual review is required for unresolved or malformed evidence: " + "; ".join(invalid_details) + ".",
                "Only determinate, source-verified requirements contribute to the provisional score. "
                "Unresolved items remain excluded and must be reviewed by HR before a hiring decision. "
                "This is not an automatic rejection or a substitute for HR judgment.",
            ]
        elif pending_details:
            status = "REVIEW_REQUIRED"
            score_band = (
                "meets the strong-match threshold"
                if overall >= thresholds.strong_match_score
                else "meets the minimum screening threshold but is below the strong-match threshold"
                if overall >= thresholds.minimum_score
                else "is below the minimum screening threshold"
            )
            explanation_parts = [
                f"Provisional ATS score: {overall:.2f}/100. It is normalized over {assessed_weight:g}% of "
                f"{applicable_weight:g}% applicable scoring weight ({coverage:g}% evidence coverage).",
                f"The score {score_band}, but some weighted evidence is still pending. HR must verify: "
                + "; ".join(pending_details) + ".",
            ]
            if missing_skills:
                explanation_parts.append("Unmatched configured skills: " + ", ".join(missing_skills) + ".")
            excluded = [
                category_labels[name]
                for name, category in categories.items()
                if category["weight"] == 0
            ]
            if excluded:
                explanation_parts.append(
                    "Not included in this score because their HR-configured weights are 0%: "
                    + ", ".join(excluded) + "."
                )
        else:
            status = (
                "STRONG_MATCH" if overall >= thresholds.strong_match_score
                else "REVIEW_REQUIRED" if overall >= thresholds.minimum_score
                else "BELOW_THRESHOLD"
            )
            if status == "REVIEW_REQUIRED":
                explanation_parts = [
                    f"HR review required: score {overall:.2f} is at or above the minimum threshold "
                    f"({thresholds.minimum_score:g}) but below the strong-match threshold "
                    f"({thresholds.strong_match_score:g})."
                ]
            elif status == "BELOW_THRESHOLD":
                explanation_parts = [
                    f"Score {overall:.2f} is below the minimum screening threshold "
                    f"({thresholds.minimum_score:g}); HR review is required."
                ]
            else:
                explanation_parts = [
                    f"Score {overall:.2f} meets the strong-match threshold "
                    f"({thresholds.strong_match_score:g}); HR review is still required."
                ]

            if missing_skills:
                explanation_parts.append("Unmatched configured skills: " + ", ".join(missing_skills) + ".")
            for name, category in categories.items():
                needs_explanation = (
                    category["score"] is not None and category["score"] < 100
                ) or category["evidence_status"] in {
                    "PENDING_EVIDENCE", "INVALID_EVIDENCE", "MANUAL_REVIEW",
                }
                if category["weight"] > 0 and needs_explanation:
                    explanation_parts.append(f"{category_labels[name]}: {category['explanation']}")
            excluded = [
                category_labels[name]
                for name, category in categories.items()
                if category["weight"] == 0
            ]
            if excluded:
                explanation_parts.append(
                    "Not included in this score because their HR-configured weights are 0%: "
                    + ", ".join(excluded) + "."
                )
            explanation_parts.append(
                f"Evidence coverage is {coverage:g}%. ATS is advisory; the hiring decision remains with HR."
            )
        explanation = " ".join(explanation_parts)

    return {
        "scoring_version": SCORING_VERSION,
        "overall_score": overall,
        "screening_status": status,
        "coverage_weight_pct": coverage,
        "applicable_weight_pct": round(applicable_weight, 2),
        "assessed_weight_pct": round(assessed_weight, 2),
        "weights_used": weights.model_dump(),
        "thresholds_used": thresholds.model_dump(),
        "category_scores": categories,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "matched_project_requirements": matched_projects,
        "missing_project_requirements": missing_projects,
        "matched_certifications": matched_certs,
        "missing_certifications": missing_certs,
        "explanation": explanation,
        "human_review_required": True,
    }
