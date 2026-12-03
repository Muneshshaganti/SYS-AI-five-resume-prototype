"""Deterministic ATS scoring. LLM-generated overall scores are never accepted."""

import re
from typing import Any

from app.schemas.ats import ATSJobCriteria, ATSThresholds, ATSWeights, CandidateEvidence


SCORING_VERSION = "1.0.2"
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


def _score_experience(criteria: ATSJobCriteria, evidence: CandidateEvidence, weight: float):
    target, item = criteria.minimum_experience_years, evidence.experience
    if target is None:
        return _empty_category(weight, "NOT_APPLICABLE", "No minimum experience requirement is configured.")
    if item is None or not _has_evidence(item.evidence):
        return _empty_category(weight, "PENDING_EVIDENCE", "Experience evidence is not available.")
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
    if not any(_quotes_contain(item.evidence, item.location) for _ in item.evidence):
        return _empty_category(weight, "INVALID_EVIDENCE", "The candidate location is not present in its cited source.")
    match = normalize(item.location) in {normalize(x) for x in allowed}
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
