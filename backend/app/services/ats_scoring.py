"""Deterministic ATS scoring. LLM-generated overall scores are never accepted."""

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

from app.schemas.ats import ATSJobCriteria, ATSThresholds, ATSWeights, CandidateEvidence


SCORING_VERSION = "2.2.0"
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
    # Remote roles explicitly exclude location from both scoring and JD checks.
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
            issues.append(
                "Configured experience target is not supported by a years/months requirement or an entry-level statement in the approved JD."
            )

    if criteria.remote_allowed and not _phrase_in(jd_text, "remote"):
        issues.append("Remote eligibility is not explicitly stated in the approved JD.")
    if issues:
        raise ValueError(" ".join(issues))
    return criteria


def validate_weighted_criteria_defined(
    criteria: ATSJobCriteria | dict[str, Any],
    weights: ATSWeights | dict[str, Any],
) -> ATSJobCriteria:
    """Require a real requirement for every category with positive weight.

    The six saved percentages must all be usable by the deterministic scorer.
    Requirements can remain stored for zero-weight categories, but cannot be
    silently ignored while their positive weight is normalized away.
    """
    criteria = ATSJobCriteria.model_validate(criteria)
    weights = ATSWeights.model_validate(weights)
    missing: list[str] = []

    checks = (
        ("skills", bool(criteria.required_skills), "at least one required skill"),
        ("experience", criteria.minimum_experience_years is not None, "a minimum experience in years"),
        (
            "education",
            bool(criteria.minimum_education_level or criteria.relevant_education_fields),
            "a minimum qualification or relevant education field",
        ),
        ("projects", bool(criteria.project_keywords), "at least one project keyword"),
        ("certifications", bool(criteria.required_certifications), "at least one required certification"),
        (
            "location",
            not criteria.remote_allowed and bool(criteria.allowed_locations or criteria.location),
            "at least one allowed work location (or set Location weight to 0 for remote roles)",
        ),
    )
    for category, configured, requirement in checks:
        weight = getattr(weights, category)
        if weight > 0 and not configured:
            label = category.replace("_", " ").title()
            missing.append(f"{label} has {weight:g}% weight but is missing {requirement}.")

    if missing:
        raise ValueError(
            "Every positive ATS weight must have an active requirement. "
            + " ".join(missing)
            + " Add the requirement to this job and its approved JD, or set that category's weight to 0 and redistribute the percentage."
        )
    return criteria


def _quotes_contain(quotes: list[Any] | None, phrase: str) -> bool:
    return any(_phrase_in(item.text, phrase) for item in (quotes or []))


def _score_skills(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    requirements = criteria.required_skills
    if not requirements:
        return _empty_category(weight, "NOT_APPLICABLE", "No skill requirements are configured."), [], []
    if evidence.skills is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Skill extraction has not supplied evidence."), [], [x.name for x in requirements]

    matched, missing, citations = [], [], []
    total_importance = sum(x.importance for x in requirements)
    matched_importance = 0
    for requirement in requirements:
        accepted = [requirement.name, *requirement.aliases]
        found = next(
            (
                item for item in evidence.skills
                if _has_evidence(item.evidence)
                and any(_quotes_contain(item.evidence, term) for term in accepted)
                and any(normalize(item.name) == normalize(term) for term in accepted)
            ),
            None,
        )
        if found:
            matched.append(requirement.name)
            matched_importance += requirement.importance
            citations.extend(
                {"requirement": requirement.name, "candidate_skill": found.name, **quote.model_dump()}
                for quote in found.evidence
            )
        else:
            missing.append(requirement.name)
    score = round(matched_importance / total_importance * 100, 2) if total_importance else None
    return {
        "score": score, "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": f"{len(matched)} of {len(requirements)} required skills are explicitly supported by resume excerpts.",
        "evidence": citations,
    }, matched, missing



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


def _experience_relevance_terms(criteria: ATSJobCriteria) -> list[str]:
    terms: list[str] = []
    for requirement in criteria.required_skills:
        terms.extend([requirement.name, *requirement.aliases])
    terms.extend(criteria.project_keywords)
    terms.extend(ROLE_FAMILY_TERMS.get(criteria.jd_role or "", ()))
    return [term.strip() for term in terms if isinstance(term, str) and term.strip()]


def _experience_record_is_relevant(criteria: ATSJobCriteria, position: Any) -> bool:
    source = " ".join(getattr(quote, "text", "") for quote in (position.evidence or []))
    terms = _experience_relevance_terms(criteria)
    return bool(source.strip()) and (not terms or any(_phrase_in(source, term) for term in terms))


def _experience_kind(position: Any) -> str:
    source = " ".join(
        [getattr(position, "role_title", "") or ""]
        + [getattr(quote, "text", "") for quote in (position.evidence or [])]
    ).casefold()
    patterns = (
        (r"\b(intern|internship)\b", "internship"),
        (r"\b(apprentice|apprenticeship)\b", "apprenticeship"),
        (r"\bpart[\s-]?time\b", "part-time"),
        (r"\b(freelance|self[\s-]?employed|independent consultant)\b", "freelance"),
        (r"\b(contract|contractor)\b", "contract"),
        (r"\b(volunteer|volunteering)\b", "volunteer"),
        (r"\b(trainee|industrial training)\b", "trainee"),
    )
    for pattern, label in patterns:
        if re.search(pattern, source):
            return label
    return "professional role"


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
    target, item = criteria.minimum_experience_years, evidence.experience
    if target is None:
        return _empty_category(weight, "NOT_APPLICABLE", "No minimum experience target is configured.")
    if item is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Experience extraction is not available.")
    if item.years is not None and item.evidence:
        numeric_evidence = any(
            abs(float(number) - item.years) < 0.01
            for quote in item.evidence
            for number in re.findall(r"(?<!\d)(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b", quote.text, re.I)
        )
        if not numeric_evidence:
            return _empty_category(weight, "INVALID_EVIDENCE", "The extracted total experience is not supported by a matching years figure in the cited resume text.")
    elif item.years is not None and not item.positions:
        return _empty_category(weight, "PENDING_EVIDENCE", "A total-years figure was extracted without a supporting resume excerpt.")

    relevant_positions = [p for p in item.positions if _experience_record_is_relevant(criteria, p)]
    intervals: list[tuple[int, int]] = []
    incomplete = 0
    position_quotes: list[Any] = []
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
        kind = _experience_kind(position)
        kinds[kind] = kinds.get(kind, 0) + 1

    if intervals:
        months = _merged_experience_months(intervals)
        total_years = months / 12.0
        kind_summary = ", ".join("{}: {}".format(kind, count) for kind, count in sorted(kinds.items()))
        explanation = (
            "Verified role-relevant experience: {} years across {} dated role(s) ({}). "
            "Overlapping periods are counted once.".format(total_years, len(intervals), kind_summary)
        )
        if incomplete:
            explanation += " {} additional relevant role(s) had incomplete or year-only dates and were not counted.".format(incomplete)
        source_quotes = position_quotes
    elif item.years is not None:
        terms = _experience_relevance_terms(criteria)
        aggregate_source = " ".join(q.text for q in item.evidence)
        if terms and not any(_phrase_in(aggregate_source, term) for term in terms):
            total_years = 0.0
            source_quotes = []
            explanation = "The stated total could not be linked to the target role requirements, so it was not treated as relevant experience."
        else:
            total_years = item.years
            source_quotes = list(item.evidence)
            explanation = "The resume explicitly states {} years of experience supported by a cited excerpt.".format(total_years)
    elif not relevant_positions:
        total_years = 0.0
        source_quotes = []
        if item.positions:
            explanation = "Experience entries were found, but none matched the role requirements. They remain visible to HR and do not add role-relevant experience."
        else:
            explanation = "No employment, internship, apprenticeship, contract, freelance, or trainee history was found. Experience is scored as 0; this does not disqualify a fresher."
    else:
        return _empty_category(weight, "PENDING_EVIDENCE", "Relevant roles were found, but their dates are missing or only year-level. HR review is required before assigning duration points.")

    score = (100.0 if total_years > 0 else 0.0) if target == 0 else min(100.0, total_years / target * 100.0)
    target_text = "any relevant experience" if target == 0 else "{} years".format(target)
    return {
        "score": round(score, 2),
        "weight": weight,
        "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": "{} Experience target: {}.".format(explanation, target_text),
        "evidence": _quote_dicts(source_quotes),
    }


def _rank(value: str | None) -> int | None:
    key = normalize(value)
    for label, rank in QUALIFICATION_RANKS.items():
        if key == normalize(label) or (len(normalize(label)) >= 4 and key.startswith(normalize(label))):
            return rank
    return None


def _score_education(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    minimum, fields = criteria.minimum_education_level, criteria.relevant_education_fields
    if not minimum and not fields:
        return _empty_category(weight, "NOT_APPLICABLE", "No education requirement is configured.")
    item = evidence.education
    if item is None or not _has_evidence(item.evidence):
        return _empty_category(weight, "PENDING_EVIDENCE", "Education evidence is not available.")
    if not _quotes_contain(item.evidence, item.qualification):
        return _empty_category(weight, "INVALID_EVIDENCE", "The extracted qualification is not present in its cited resume excerpt.")

    parts, explanations = [], []
    if minimum:
        candidate_rank, required_rank = _rank(item.qualification), _rank(minimum)
        if candidate_rank is None or required_rank is None:
            return _empty_category(weight, "MANUAL_REVIEW", "The qualification could not be mapped safely; manual review is required.")
        level_score = 100.0 if candidate_rank >= required_rank else candidate_rank / required_rank * 100.0
        parts.append((level_score, 0.7 if fields else 1.0))
        explanations.append(f"Qualification: {item.qualification}; minimum: {minimum}.")
    if fields:
        candidate_field = normalize(item.field_of_study)
        if item.field_of_study and not _quotes_contain(item.evidence, item.field_of_study):
            return _empty_category(weight, "INVALID_EVIDENCE", "The extracted field of study is not present in its cited resume excerpt.")
        match = any(normalize(field) in candidate_field or candidate_field in normalize(field) for field in fields if candidate_field)
        parts.append((100.0 if match else 0.0, 0.3 if minimum else 1.0))
        explanations.append("Relevant field matched." if match else "Relevant field did not match.")
    score = sum(value * factor for value, factor in parts) / sum(factor for _, factor in parts)
    return {
        "score": round(score, 2), "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED", "explanation": " ".join(explanations),
        "evidence": _quote_dicts(item.evidence),
    }


def _score_projects(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    requirements = criteria.project_keywords
    if not requirements:
        return _empty_category(weight, "NOT_APPLICABLE", "No project requirements are configured."), [], []
    if evidence.projects is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Project extraction has not supplied evidence."), [], list(requirements)
    usable = [p for p in evidence.projects if _has_evidence(p.evidence)]
    matched = [
        term for term in requirements
        if any(_quotes_contain(project.evidence, term) for project in usable)
    ]
    missing = [term for term in requirements if term not in matched]
    citations = [
        {"requirement": term, "project": project.title, **quote.model_dump()}
        for term in matched for project in usable
        for quote in project.evidence if _phrase_in(quote.text, term)
    ]
    return {
        "score": round(len(matched) / len(requirements) * 100, 2),
        "weight": weight, "weighted_points": None, "evidence_status": "SCORED",
        "explanation": f"{len(matched)} of {len(requirements)} project requirements appear in cited resume excerpts.",
        "evidence": citations,
    }, matched, missing


def _score_certifications(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    requirements = criteria.required_certifications
    if not requirements:
        return _empty_category(weight, "NOT_APPLICABLE", "No certification requirements are configured."), [], []
    if evidence.certifications is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Certification extraction has not supplied evidence."), [], list(requirements)
    matched, missing, citations = [], [], []
    for requirement in requirements:
        found = next(
            (item for item in evidence.certifications if normalize(item.name) == normalize(requirement)
             and _quotes_contain(item.evidence, requirement)),
            None,
        )
        if found:
            matched.append(requirement)
            citations.extend({"certification": found.name, **q.model_dump()} for q in found.evidence)
        else:
            missing.append(requirement)
    return {
        "score": round(len(matched) / len(requirements) * 100, 2),
        "weight": weight, "weighted_points": None, "evidence_status": "SCORED",
        "explanation": f"{len(matched)} of {len(requirements)} required certifications appear in cited resume excerpts.",
        "evidence": citations,
    }, matched, missing


def _score_location(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    if criteria.remote_allowed:
        return _empty_category(weight, "NOT_APPLICABLE", "The role is remote; candidate location is not scored.")
    allowed = criteria.allowed_locations or ([criteria.location] if criteria.location else [])
    if not allowed:
        return _empty_category(weight, "NOT_APPLICABLE", "No location requirement is configured.")
    item = evidence.location
    if item is None or not _has_evidence(item.evidence):
        return _empty_category(weight, "PENDING_EVIDENCE", "Candidate location evidence is not available.")
    if not _quotes_contain(item.evidence, item.location):
        return _empty_category(weight, "INVALID_EVIDENCE", "The candidate location is not present in its cited source.")
    match = any(
        _phrase_in(item.location, allowed_location) or _phrase_in(allowed_location, item.location)
        for allowed_location in allowed
    )
    return {
        "score": 100.0 if match else 0.0, "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": f"Candidate location {'matches' if match else 'does not match'} the configured location.",
        "evidence": _quote_dicts(item.evidence),
    }


def calculate_ats_score(
    criteria: ATSJobCriteria,
    evidence: CandidateEvidence,
    weights: ATSWeights | None = None,
    thresholds: ATSThresholds | None = None,
    invalid_categories: list[str] | tuple[str, ...] | set[str] | None = None,
) -> dict[str, Any]:
    """Calculate a deterministic, evidence-backed score using HR-configured weights."""
    weights, thresholds = weights or ATSWeights(), thresholds or ATSThresholds()
    skill, matched_skills, missing_skills = _score_skills(criteria, evidence, weights.skills)
    projects, matched_projects, missing_projects = _score_projects(criteria, evidence, weights.projects)
    certs, matched_certs, missing_certs = _score_certifications(criteria, evidence, weights.certifications)
    categories = {
        "skills": skill,
        "experience": _score_experience(criteria, evidence, weights.experience),
        "education": _score_education(criteria, evidence, weights.education),
        "projects": projects,
        "certifications": certs,
        "location": _score_location(criteria, evidence, weights.location),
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

    if invalid:
        overall, status = None, "MANUAL_REVIEW"
        explanation = "One or more extracted values need review because the cited evidence does not support a deterministic match: " + ", ".join(invalid) + "."
    elif applicable_weight == 0:
        overall, status = None, "MANUAL_REVIEW"
        explanation = "No job-specific ATS criteria are configured. HR must configure at least one scoring criterion before screening."
    elif coverage < thresholds.minimum_evidence_coverage or assessed_weight == 0:
        overall, status = None, "PENDING_EVIDENCE"
        explanation = (
            f"Evidence is available for {coverage:g}% of the configured applicable criteria; "
            f"{thresholds.minimum_evidence_coverage:g}% is required before a score is published."
        )
    else:
        points = sum(category["weighted_points"] or 0 for category in categories.values())
        overall = round(points / (assessed_weight / 100.0), 2)
        status = (
            "STRONG_MATCH" if overall >= thresholds.strong_match_score
            else "REVIEW_REQUIRED" if overall >= thresholds.minimum_score
            else "BELOW_THRESHOLD"
        )
        explanation = f"Score calculated from the configured applicable criteria with {coverage:g}% evidence coverage. Human review is required."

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
