"""Deterministic ATS scoring. LLM-generated overall scores are never accepted."""

import hashlib
import json
import re
from typing import Any

from app.schemas.ats import ATSJobCriteria, ATSThresholds, ATSWeights, CandidateEvidence, CandidateWorkPreferences


SCORING_VERSION = "2.3.0"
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
        years = criteria.minimum_experience_years
        number = re.escape(f"{years:g}")
        pattern = rf"(?<!\d){number}\s*\+?\s*(?:years?|yrs?)\b"
        if not re.search(pattern, jd_text, flags=re.IGNORECASE):
            issues.append("Configured minimum experience is not supported by a years requirement in the approved JD.")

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
        (
            "experience",
            criteria.minimum_experience_years is not None
            or criteria.minimum_relevant_experience_months is not None,
            "a minimum professional experience in years or a relevant practical-experience target in months",
        ),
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
    source = " ".join(quote.text for quote in (position.evidence or []))
    if not source.strip():
        return False
    terms = [
        term
        for requirement in criteria.required_skills
        for term in [requirement.name, *requirement.aliases]
    ]
    if not terms:
        role = (criteria.jd_role or "").casefold()
        if "java" in role:
            terms = ["Java"]
        elif "devops" in role:
            terms = ["DevOps", "cloud", "CI/CD"]
        elif "testing" in role or "tester" in role:
            terms = ["testing", "automation", "QA"]
        elif "ui_ux" in role:
            terms = ["UI", "UX", "design"]
    return any(_phrase_in(source, term) for term in terms)


def _score_experience(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    item = evidence.experience

    # Early-career profiles score practical work records separately from
    # professional-years totals. Internships, apprenticeships and trainee
    # roles are eligible when HR includes their type in the approved policy.
    target_months = criteria.minimum_relevant_experience_months
    if target_months is not None:
        if item is None:
            return _empty_category(weight, "PENDING_EVIDENCE", "Experience extraction is not available; HR review is required.")
        positions = item.positions or []
        if not positions:
            if criteria.experience_required:
                return {
                    "score": 0.0, "weight": weight, "weighted_points": None,
                    "evidence_status": "SCORED",
                    "explanation": "No relevant practical experience record was found; this category is required for this job.",
                    "evidence": _quote_dicts(item.evidence),
                }
            return _empty_category(weight, "NOT_APPLICABLE", "No internship, trainee, apprenticeship or other qualifying practical experience was listed. Experience is optional for this profile, so its weight is excluded rather than scored as zero.")

        allowed_types = set(criteria.counted_experience_types)
        eligible = [
            position for position in positions
            if _has_evidence(position.evidence)
            and _classify_experience_type(position) in allowed_types
        ]
        if not eligible:
            if criteria.experience_required:
                return {
                    "score": 0.0, "weight": weight, "weighted_points": None,
                    "evidence_status": "SCORED",
                    "explanation": "Resume entries were found, but none are in the experience types HR configured for this role.",
                    "evidence": _quote_dicts(item.evidence),
                }
            return _empty_category(weight, "NOT_APPLICABLE", "No qualifying practical experience type was evidenced. This optional category is excluded from the score.")

        relevant = [position for position in eligible if _experience_record_is_relevant(criteria, position)]
        if not relevant:
            return {
                "score": 0.0, "weight": weight, "weighted_points": None,
                "evidence_status": "SCORED",
                "explanation": "Qualifying work records were found, but their cited excerpts did not show the configured role skills; no unrelated experience was credited.",
                "evidence": [quote.model_dump() for position in eligible for quote in position.evidence],
            }

        durations = [
            duration for position in relevant
            if (duration := _explicit_duration_months(position.evidence)) is not None
        ]
        if not durations:
            return _empty_category(
                weight, "PENDING_EVIDENCE",
                "Relevant internships or practical roles were found, but no explicit duration is cited. HR must verify duration; date ranges are not guessed.",
            )
        # Use the longest individually evidenced relevant role rather than
        # adding potentially overlapping employment/internship periods.
        months = max(durations)
        score = min(100.0, months / target_months * 100.0) if target_months > 0 else 100.0
        relevant_quotes = [quote for position in relevant for quote in position.evidence]
        types = sorted({_classify_experience_type(position) for position in relevant})
        return {
            "score": round(score, 2), "weight": weight, "weighted_points": None,
            "evidence_status": "SCORED",
            "explanation": (
                f"Verified relevant practical experience: at least {months:g} months "
                f"({', '.join(types)}); HR target: {target_months:g} months. "
                "Only explicit duration excerpts are counted; overlapping roles are not added together."
            ),
            "evidence": _quote_dicts(relevant_quotes),
        }

    target = criteria.minimum_experience_years
    if target is None:
        return _empty_category(weight, "NOT_APPLICABLE", "No experience scoring target is configured.")
    if item is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Experience evidence is not available.")
    if item.years is None:
        return _empty_category(
            weight,
            "PENDING_EVIDENCE",
            "Employment history was extracted, but the resume does not state a verifiable total-years figure for deterministic scoring.",
        )
    if not _has_evidence(item.evidence):
        return _empty_category(weight, "PENDING_EVIDENCE", "A total-years figure was extracted but no supporting resume excerpt was supplied.")
    numeric_evidence = False
    for quote in item.evidence:
        numbers = re.findall(r"(?<!\d)(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b", quote.text, flags=re.IGNORECASE)
        if any(abs(float(number) - item.years) < 0.01 for number in numbers):
            numeric_evidence = True
            break
    if not numeric_evidence:
        return _empty_category(weight, "INVALID_EVIDENCE", "The extracted experience value is not supported by a matching years figure in the cited resume text.")
    score = 100.0 if target == 0 else min(100.0, item.years / target * 100.0)
    return {
        "score": round(score, 2), "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED",
        "explanation": f"Extracted experience: {item.years:g} years; job minimum: {target:g} years.",
        "evidence": _quote_dicts(item.evidence),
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
    if item is None:
        return _empty_category(weight, "PENDING_EVIDENCE", "Education evidence is not available.")

    # Gemini stores evidence both at the education-summary level and on each
    # education record. Use both; do not discard a valid degree because its
    # verbatim excerpt was attached only to the nested B.Tech/HSC/SSC record.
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
    if item.qualification in supported_qualifications:
        candidate_qualification = item.qualification
    elif supported_qualifications:
        candidate_qualification = max(
            supported_qualifications,
            key=lambda value: _rank(value) if _rank(value) is not None else -1,
        )

    parts, explanations = [], []
    if minimum:
        if not candidate_qualification:
            return _empty_category(weight, "INVALID_EVIDENCE", "No qualification value could be verified against its cited education record.")
        candidate_rank, required_rank = _rank(candidate_qualification), _rank(minimum)
        if candidate_rank is None or required_rank is None:
            return _empty_category(weight, "MANUAL_REVIEW", "The qualification could not be mapped safely; manual review is required.")
        level_score = 100.0 if candidate_rank >= required_rank else candidate_rank / required_rank * 100.0
        parts.append((level_score, 0.7 if fields else 1.0))
        explanations.append(f"Verified qualification: {candidate_qualification}; minimum: {minimum}.")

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

    score = sum(value * factor for value, factor in parts) / sum(factor for _, factor in parts)
    return {
        "score": round(score, 2), "weight": weight, "weighted_points": None,
        "evidence_status": "SCORED", "explanation": " ".join(explanations),
        "evidence": _quote_dicts(all_quotes),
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
        "weight": weight, "weighted_points": None, "evidence_status": "SCORED",
        "explanation": f"{len(matched)} of {len(requirements)} required certifications are supported by verified resume excerpts.",
        "evidence": citations,
    }, matched, missing

def _score_location(
    criteria: ATSJobCriteria,
    evidence: CandidateEvidence,
    weight: float,
    candidate_work_preferences: CandidateWorkPreferences | dict[str, Any] | None = None,
):
    if criteria.remote_allowed:
        return _empty_category(weight, "NOT_APPLICABLE", "The role is remote; candidate location is not scored.")
    allowed = criteria.allowed_locations or ([criteria.location] if criteria.location else [])
    if not allowed:
        return _empty_category(weight, "NOT_APPLICABLE", "No location requirement is configured.")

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

        category_labels = {
            "skills": "Technical skills",
            "experience": "Relevant experience",
            "education": "Education",
            "projects": "Projects",
            "certifications": "Certifications",
            "location": "Location",
        }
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
