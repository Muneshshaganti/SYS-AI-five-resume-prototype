"""Deterministic ATS scoring. LLM-generated overall scores are never accepted."""

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from app.schemas.ats import ATSJobCriteria, ATSThresholds, ATSWeights, CandidateEvidence, CandidateWorkPreferences, EvidenceQuote, JobFitAssessment


SCORING_VERSION = "2.9.0"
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
        return configuration_fingerprint(config) == config["fingerprint"]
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


def _location_components(value: str) -> set[str]:
    """Return the full location and explicit comma/slash-delimited components."""
    parts = [value, *re.split(r"[,;/|]+", value or "")]
    return {normalize(part) for part in parts if normalize(part)}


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
    # Check geographic restrictions against the JD only for non-remote
    # roles. Remote roles keep a positive HR location weight, but use the
    # candidate's explicitly supplied location as profile evidence instead.
    if active("location") and not criteria.remote_allowed:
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
    """Validate scoring inputs without rewriting or suppressing HR weights.

    Explicit category criteria are used when HR provides them. Otherwise the
    scoring pipeline uses a source-verified candidate-profile assessment
    against the approved JD. A positive weight is always retained and scored;
    only a category explicitly set to 0% is excluded.
    """
    criteria = ATSJobCriteria.model_validate(criteria)
    weights = ATSWeights.model_validate(weights)
    return criteria


def _quotes_contain(quotes: list[Any] | None, phrase: str) -> bool:
    return any(_phrase_in(item.text, phrase) for item in (quotes or []))


def _score_semantic_requirements(
    expected: list[tuple[str, int]],
    assessments: list[Any],
    weight: float,
    category_label: str,
    basis: str,
):
    """Score Gemini's requirement classifications with fixed Python weights.

    Gemini supplies only MATCH/PARTIAL/NO_MATCH/INSUFFICIENT_EVIDENCE and
    source excerpts. It never supplies category or overall numeric scores.
    """
    expected_by_key = {normalize(label): (label, importance) for label, importance in expected}
    received: dict[str, Any] = {}
    unexpected: list[str] = []
    duplicates: list[str] = []
    for item in assessments:
        key = normalize(item.requirement)
        if key not in expected_by_key:
            unexpected.append(item.requirement)
        elif key in received:
            duplicates.append(item.requirement)
        else:
            received[key] = item

    missing_assessments = [
        label for key, (label, _importance) in expected_by_key.items()
        if key not in received
    ]
    if unexpected or duplicates or missing_assessments:
        issues = []
        if missing_assessments:
            issues.append("missing: " + ", ".join(missing_assessments))
        if unexpected:
            issues.append("unexpected: " + ", ".join(unexpected))
        if duplicates:
            issues.append("duplicated: " + ", ".join(duplicates))
        return (
            _empty_category(
                weight,
                "MANUAL_REVIEW",
                f"Gemini did not return one unambiguous assessment for every configured {category_label.lower()} requirement ({'; '.join(issues)}). HR must verify this category.",
            ),
            [],
            [],
        )

    values = {"MATCH": 1.0, "PARTIAL": 0.5, "NO_MATCH": 0.0}
    total_importance = sum(importance for _label, importance in expected)
    earned = 0.0
    matched: list[str] = []
    missing: list[str] = []
    citations: list[dict[str, Any]] = []
    partial: list[str] = []
    insufficient: list[str] = []
    rationales: list[str] = []

    for key, (label, importance) in expected_by_key.items():
        item = received[key]
        status = item.status
        if status == "INSUFFICIENT_EVIDENCE":
            # Keep the other verified requirement assessments. An uncertain
            # item earns no provisional points, but should not erase matches
            # for the rest of the category.
            insufficient.append(label)
            rationales.append(
                f"{label}: insufficient evidence — {item.rationale}; provisionally assigned zero pending HR verification"
            )
            continue
        earned += values[status] * importance
        if status == "MATCH":
            matched.append(label)
        elif status == "PARTIAL":
            matched.append(label)
            partial.append(label)
        else:
            missing.append(label)

        if status in {"MATCH", "PARTIAL"}:
            for quote in item.evidence:
                citations.append({
                    "requirement": label,
                    "assessment_status": status,
                    "rationale": item.rationale,
                    **quote.model_dump(),
                })
        rationales.append(f"{label}: {status.replace('_', ' ').lower()} — {item.rationale}")

    score = round(earned / total_importance * 100, 2) if total_importance else 0.0
    full_matches = len([item for item in received.values() if item.status == "MATCH"])
    review_note = (
        f" {len(insufficient)} item(s) received zero provisional credit and require HR verification: "
        + ", ".join(insufficient) + "."
        if insufficient else ""
    )
    return (
        {
            "score": score,
            "weight": weight,
            "weighted_points": None,
            "evidence_status": "MANUAL_REVIEW" if insufficient else "SCORED",
            "explanation": (
                f"Gemini assessed {len(expected)} configured {category_label.lower()} requirements against the resume. "
                f"{full_matches} full match(es), {len(partial)} partial match(es), and {len(missing)} no-match(es). "
                f"Python applied the HR importance weights using {basis}."
                + review_note + " " + " ".join(rationales)
            )[:2000],
            "evidence": citations,
        },
        matched,
        missing,
    )


def _score_skills(
    criteria: ATSJobCriteria,
    evidence: CandidateEvidence,
    weight: float,
    job_fit_assessment: JobFitAssessment | None = None,
):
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
    matched_importance = 0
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
            # Evidence must explicitly contain the extracted skill name. This
            # prevents a taxonomy mapping from inventing candidate experience.
            if not _quotes_contain(item.evidence, item.name):
                continue
            supported.setdefault(candidate_key, item)

        if len(supported) >= minimum_matches:
            matched.append(requirement.name)
            matched_importance += requirement.importance
            for found in supported.values():
                citations.extend(
                    {"requirement": requirement.name, "candidate_skill": found.name, **quote.model_dump()}
                    for quote in found.evidence
                    if _phrase_in(quote.text, found.name)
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


def _experience_record_is_relevant(criteria: ATSJobCriteria, position: Any) -> bool:
    """Match cited work to the approved role's skill, project, and role-family terms."""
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
        relevant = [p for p in eligible if _experience_record_is_relevant(criteria, p)]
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

        dated_intervals: list[tuple[int, int]] = []
        explicit_durations: list[float] = []
        incomplete = 0
        relevant_quotes = []
        kinds = set()
        for position in relevant:
            if not experience_position_dates_are_evidence_backed(position):
                return _empty_category(weight, "INVALID_EVIDENCE", "A practical-role date is not supported by that role's cited resume excerpt.")
            start = _parse_experience_month(position.start_date)
            end = _parse_experience_month(position.end_date, is_end=True)
            if start is not None and end is not None:
                if end < start:
                    return _empty_category(weight, "INVALID_EVIDENCE", "A practical-role end date is earlier than its start date; HR verification is required.")
                dated_intervals.append((start, end))
            else:
                duration = _explicit_duration_months(position.evidence)
                if duration is not None:
                    explicit_durations.append(duration)
                else:
                    incomplete += 1
            relevant_quotes.extend(position.evidence)
            kinds.add(_classify_experience_type(position))

        date_months = _merged_experience_months(dated_intervals)
        duration_months = max(explicit_durations) if explicit_durations else 0.0
        if date_months <= 0 and duration_months <= 0:
            return _empty_category(weight, "PENDING_EVIDENCE", "Relevant practical roles were found, but no explicit duration or source-backed month-level dates were available. Year-only dates are not converted into months; HR verification is required.")

        # Combine verified, non-overlapping date intervals. Explicit durations
        # for undated roles use only the largest value to avoid double counting.
        months = max(float(date_months), duration_months)
        score = min(100.0, months / target_months * 100.0) if target_months > 0 else 100.0
        if date_months:
            explanation = (
                f"Verified role-relevant practical experience: {months:g} months from month-level date ranges; "
                f"HR target: {target_months:g} months. Only cited, role-relevant work is counted; overlapping date ranges are counted once."
            )
        else:
            explanation = (
                f"Verified role-relevant practical experience: at least {months:g} months from explicit duration excerpts; "
                f"HR target: {target_months:g} months. Duration ranges use their lower bound to avoid inflating experience."
            )
        if kinds:
            explanation += " Qualifying role types: " + ", ".join(sorted(kinds)) + "."
        if incomplete:
            explanation += f" {incomplete} additional relevant role(s) had incomplete or year-only dates and were not counted."
        return {"score": round(score, 2), "weight": weight, "weighted_points": None, "evidence_status": "SCORED", "explanation": explanation, "evidence": _quote_dicts(relevant_quotes)}

    target_years = criteria.minimum_experience_years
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
    relevant_positions = [p for p in (item.positions or []) if _has_evidence(p.evidence) and _classify_experience_type(p) in allowed_types and _experience_record_is_relevant(criteria, p)]
    intervals: list[tuple[int, int]] = []
    incomplete = 0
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
        intervals.append((start, end))
        position_quotes.extend(position.evidence)
        kind = _classify_experience_type(position)
        kinds[kind] = kinds.get(kind, 0) + 1

    if intervals:
        months = _merged_experience_months(intervals)
        total_years = months / 12.0
        kind_summary = ", ".join(f"{kind}: {count}" for kind, count in sorted(kinds.items()))
        explanation = f"Verified role-relevant experience: {total_years:g} years across {len(intervals)} dated role(s) ({kind_summary}). Overlapping periods are counted once."
        if incomplete:
            explanation += f" {incomplete} additional relevant role(s) had incomplete or year-only dates and were not counted."
        source_quotes = position_quotes
    elif item.years is not None and item.evidence:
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
    (5, "Master's degree", r"\b(?:master(?:'s)?(?: degree)?|postgraduate|m\s*\.?\s*tech\s*\.?|m\s*\.\s*e\s*\.?|m\s*\.?\s*sc\s*\.?|mca|mba|master of (?:science|arts|technology|computer applications|design|fine arts))(?=\W|$)"),
    (4, "Bachelor's degree", r"\b(?:bachelor(?:'s)?(?: degree)?|undergraduate|graduate|b\s*\.?\s*tech\s*\.?|b\s*\.\s*e\s*\.?|b\s*\.?\s*sc\s*\.?|bca|bba|bcom|b\s*\.?\s*com\s*\.?|b\s*\.\s*des\s*\.?|bdes|bfa|b\s*\.\s*arch\s*\.?|bachelor of (?:engineering|design|fine arts|arts|science|commerce|technology)|bachelor of engineering)(?=\W|$)"),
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
        if item is None:
            return _empty_category(
                weight,
                "PENDING_EVIDENCE",
                "Education extraction is unavailable; HR must verify this category.",
            )
        profile_quotes = list(item.evidence or [])
        for record in item.records or []:
            profile_quotes.extend(record.evidence or [])
        if not _has_evidence(profile_quotes):
            return _empty_category(
                weight,
                "MANUAL_REVIEW",
                "Education details were extracted but no source excerpt was attached. HR must verify this profile information.",
            )
        supported_qualifications = []
        if item.qualification and _quotes_contain(profile_quotes, item.qualification):
            supported_qualifications.append(item.qualification)
        for record in item.records or []:
            if record.qualification and _has_evidence(record.evidence) and _quotes_contain(record.evidence, record.qualification):
                supported_qualifications.append(record.qualification)
        if supported_qualifications:
            return {
                "score": 100.0,
                "weight": weight,
                "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": (
                    "Profile-based education score: source-verified education was found. "
                    "No minimum qualification or field was configured, so this measures the presence of verifiable education evidence, not degree-level suitability."
                ),
                "evidence": _quote_dicts(profile_quotes),
            }
        return _empty_category(
            weight,
            "MANUAL_REVIEW",
            "Education excerpts exist, but the extracted qualification could not be matched to its supporting source text. HR must verify this category.",
        )
    if item is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Education evidence is not available.")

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
        if criteria.project_keywords:
            semantic_requirements = [(term, 1) for term in criteria.project_keywords]
            semantic_basis = "the configured project-relevance requirements"
        else:
            # Skills and projects are separate scoring dimensions. When HR
            # has not named project criteria, Gemini evaluates the candidate's
            # actual project portfolio against the approved JD, including
            # contribution, methods, depth, completion and evidenced outcomes.
            semantic_requirements = [("role-relevant project work", 1)]
            semantic_basis = "Gemini's holistic, evidence-backed assessment of actual project relevance, candidate contribution, execution depth and outcomes against the approved JD"
        return _score_semantic_requirements(
            semantic_requirements,
            job_fit_assessment.projects,
            weight,
            "Project relevance",
            semantic_basis,
        )

    if criteria.project_keywords:
        requirements = [(term, [term], 1) for term in criteria.project_keywords]
        basis = "configured project keywords"
    elif criteria.required_skills:
        requirements = [
            (skill.name, [skill.name, *skill.aliases], skill.importance)
            for skill in criteria.required_skills
        ]
        basis = "required job skills because no separate project keywords were configured"
    else:
        if evidence.projects is None:
            return _empty_category(weight, "PENDING_EVIDENCE", "Project extraction is unavailable."), [], []
        if not evidence.projects:
            return {
                "score": 0.0, "weight": weight, "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": "Profile-based project score: no source-backed project work was identified in the readable resume.",
                "evidence": [],
            }, [], []
        return _empty_category(
            weight,
            "MANUAL_REVIEW",
            "Project evidence was extracted, but no JD-fit assessment was supplied. Project presence alone is not enough; HR must verify project relevance.",
        ), [], []

    usable = [project for project in evidence.projects if _has_evidence(project.evidence)]
    total_importance = sum(importance for _label, _terms, importance in requirements)
    matched, missing, citations = [], [], []
    matched_importance = 0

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
                {
                    "requirement": label,
                    "project": project.title,
                    "matched_term": term,
                    **quote.model_dump(),
                }
                for project, quote, term in supporting
            )
        else:
            missing.append(label)

    score = round(matched_importance / total_importance * 100, 2) if total_importance else 0.0
    return {
        "score": score,
        "weight": weight,
        "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": (
            f"{len(matched)} of {len(requirements)} project relevance requirements are supported "
            f"by cited project excerpts, using {basis}. Project existence without matching evidence "
            "does not earn points."
        ),
        "evidence": citations,
    }, matched, missing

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
    # Remote roles do not have a geographic matching constraint unless HR
    # explicitly configures one. A positive HR location weight still remains
    # active and uses the submitted/resume location as profile evidence.
    allowed = [] if criteria.remote_allowed else (
        criteria.allowed_locations or ([criteria.location] if criteria.location else [])
    )

    preferences = (
        CandidateWorkPreferences.model_validate(candidate_work_preferences)
        if candidate_work_preferences is not None
        else CandidateWorkPreferences()
    )
    resume_location = evidence.location.location if evidence.location and _quotes_contain(evidence.location.evidence, evidence.location.location) else None
    candidate_location = preferences.current_location or resume_location
    preferred_locations = preferences.preferred_locations or []
    allowed_parts = set().union(*(_location_components(value) for value in allowed))
    candidate_parts = _location_components(candidate_location or "")
    preferred_parts = set().union(*(_location_components(value) for value in preferred_locations)) if preferred_locations else set()

    if not allowed:
        if candidate_location or preferred_locations:
            return {
                "score": 100.0,
                "weight": weight,
                "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": (
                    "Profile-based location score: the candidate supplied a current or preferred work location. "
                    "No job-specific location restriction was configured, so this measures profile availability rather than geographic match."
                ),
                "evidence": _quote_dicts(evidence.location.evidence if evidence.location else []),
            }
        return _empty_category(
            weight,
            "PENDING_EVIDENCE",
            "No candidate work-location preference is available for this weighted profile category.",
        )

    if candidate_parts.intersection(allowed_parts) or preferred_parts.intersection(allowed_parts):
        return {
            "score": 100.0, "weight": weight, "weighted_points": None,
            "evidence_status": "SCORED",
            "explanation": "The candidate's current or preferred location matches an allowed work location based on the application preferences.",
            "evidence": _quote_dicts(evidence.location.evidence if evidence.location else []),
        }

    if candidate_location and preferences.willing_to_relocate is True:
        return {
            "score": 100.0, "weight": weight, "weighted_points": None,
            "evidence_status": "SCORED",
            "explanation": (
                f"The candidate's current location is {candidate_location!r}, outside the listed locations, "
                "but the application confirms willingness to relocate."
            ),
            "evidence": _quote_dicts(evidence.location.evidence if evidence.location else []),
        }

    if not candidate_location and not preferred_locations:
        return _empty_category(weight, "PENDING_EVIDENCE", "Candidate work-location preferences are unavailable; HR must confirm location suitability.")

    if preferences.willing_to_relocate is None:
        return _empty_category(
            weight, "PENDING_EVIDENCE",
            f"Candidate location does not currently match {', '.join(allowed)} and relocation preference was not provided. This must be confirmed by HR; it is not scored as a zero.",
        )

    return {
        "score": 0.0, "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": (
            f"Candidate location and preferred locations do not match {', '.join(allowed)}, "
            "and the application states that the candidate is not willing to relocate."
        ),
        "evidence": _quote_dicts(evidence.location.evidence if evidence.location else []),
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
    invalid = [name for name, item in categories.items() if item["evidence_status"] in {"INVALID_EVIDENCE", "MANUAL_REVIEW"}]
    applicable_weight = sum(
        category["weight"] for category in categories.values()
        if category["evidence_status"] != "NOT_APPLICABLE"
    )
    assessed_weight = sum(
        category["weight"] for category in categories.values()
        if category["score"] is not None
    )
    coverage = round((assessed_weight / applicable_weight) * 100.0, 2) if applicable_weight else 0.0
    for category in categories.values():
        if category["score"] is not None:
            category["weighted_points"] = round(category["score"] * category["weight"] / 100.0, 2)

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

    if applicable_weight == 0:
        overall, status = None, "MANUAL_REVIEW"
        explanation = "No job-specific ATS criteria are configured. HR must configure at least one scoring criterion before screening."
    elif coverage < thresholds.minimum_evidence_coverage or assessed_weight == 0:
        overall = None
        if invalid:
            status = "MANUAL_REVIEW"
            explanation = (
                "Manual review is required because some resume evidence could not be verified: "
                + "; ".join(invalid_details)
                + f" A provisional score is withheld because only {coverage:g}% of the configured applicable weight "
                + f"is supported by verified evidence; {thresholds.minimum_evidence_coverage:g}% is required."
            )
        else:
            status = "PENDING_EVIDENCE"
            explanation = (
                f"Evidence is available for {coverage:g}% of the configured applicable criteria; "
                f"{thresholds.minimum_evidence_coverage:g}% is required before a score is published."
            )
    else:
        points = sum(category["weighted_points"] or 0 for category in categories.values())
        overall = round(points / (assessed_weight / 100.0), 2)

        if invalid:
            # Keep a numeric, explicitly provisional score when the verified
            # categories meet HR's evidence-coverage threshold. Invalid
            # categories remain unscored and excluded from the numerator and
            # denominator; the result still requires human review.
            status = "MANUAL_REVIEW"
            explanation_parts = [
                f"Provisional ATS score: {overall:.2f}/100. It is calculated from {assessed_weight:g}% "
                f"of {applicable_weight:g}% applicable scoring weight ({coverage:g}% evidence coverage).",
                "Manual review is required for the following categories: " + "; ".join(invalid_details) + ".",
                "Invalid categories are excluded from this provisional score. HR must verify them before making a hiring decision.",
            ]
        elif pending_details:
            # The evidence coverage threshold permits a provisional numeric
            # score, but unresolved weighted categories must keep the result
            # in HR review rather than presenting it as a complete strong match.
            status = "REVIEW_REQUIRED"
            score_band = (
                "meets the strong-match threshold"
                if overall >= thresholds.strong_match_score
                else "meets the minimum screening threshold but is below the strong-match threshold"
                if overall >= thresholds.minimum_score
                else "is below the minimum screening threshold"
            )
            explanation_parts = [
                f"Provisional ATS score: {overall:.2f}/100. It is calculated from {assessed_weight:g}% "
                f"of {applicable_weight:g}% applicable scoring weight ({coverage:g}% evidence coverage).",
                f"The score {score_band}, but some weighted evidence is still pending. HR must verify the following before deciding: "
                + "; ".join(pending_details) + ".",
            ]
            if missing_skills:
                explanation_parts.append(
                    "Unmatched configured skills: " + ", ".join(missing_skills) + "."
                )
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
