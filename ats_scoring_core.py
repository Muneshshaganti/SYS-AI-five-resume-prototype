"""Strict, evidence-only Gemini parsing and the shared deterministic ATS scorer.

This module stays at the repository root for the Lambda handler. The canonical
scoring implementation and Pydantic schemas live under backend/app so the API
and Lambda use the same category names, weights, statuses, and calculation.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


BACKEND_ROOT = Path(__file__).resolve().parent / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas.ats import (  # noqa: E402
    ATSJobCriteria,
    ATSThresholds,
    ATSWeights,
    CandidateEvidence,
)
from app.services.ats_scoring import (  # noqa: E402
    SCORING_VERSION,
    build_result_identity,
    calculate_ats_score as _calculate_ats_score,
    configuration_fingerprint,
    validate_criteria_against_jd,
)


WEIGHTS = ATSWeights().model_dump()


def _decode_json(response_text: str) -> dict[str, Any]:
    if not isinstance(response_text, str):
        raise ValueError("Gemini extraction response must be text.")
    raw = response_text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini returned invalid JSON extraction data.") from exc
    if not isinstance(data, dict):
        raise ValueError("Gemini extraction response must be a JSON object.")
    return data


def parse_evidence_response(response_text: str, resume_text: str, jd_text: str | None = None) -> dict[str, Any]:
    """Validate candidate evidence excerpts; unsupported citations require HR review."""
    del jd_text  # The job criteria come from the saved HR configuration, not Gemini.
    data = _decode_json(response_text)
    expected = {"candidate_evidence", "evidence_based_reasoning"}
    if set(data) != expected:
        raise ValueError("Gemini may return candidate_evidence and evidence_based_reasoning only.")
    categories = {"skills", "experience", "education", "projects", "certifications", "location"}
    if not isinstance(data["candidate_evidence"], dict) or set(data["candidate_evidence"]) != categories:
        raise ValueError("Gemini must explicitly return all six candidate evidence categories.")
    reasoning = data["evidence_based_reasoning"]
    if not isinstance(reasoning, str) or not reasoning.strip():
        raise ValueError("Evidence-based reasoning must be a non-empty string.")

    evidence = CandidateEvidence.model_validate(data["candidate_evidence"])
    source = re.sub(r"\s+", " ", resume_text).strip().casefold()
    invalid_categories: list[str] = []
    for category in ("skills", "experience", "education", "projects", "certifications", "location"):
        value = getattr(evidence, category)
        if value is None:
            continue
        items = value if isinstance(value, list) else [value]
        quotes = [quote for item in items for quote in item.evidence]
        if any(re.sub(r"\s+", " ", quote.text).strip().casefold() not in source for quote in quotes):
            invalid_categories.append(category)

    # Do not retain or score unsupported excerpts. The deterministic scorer
    # records these categories as INVALID_EVIDENCE and withholds the total.
    if invalid_categories:
        sanitized = evidence.model_dump()
        for category in invalid_categories:
            sanitized[category] = None
        evidence = CandidateEvidence.model_validate(sanitized)
        reasoning = (
            "Resume evidence validation found unsupported citations in "
            + ", ".join(invalid_categories)
            + "; manual HR review is required."
        )
    else:
        reasoning = reasoning.strip()
    return {
        "candidate_evidence": evidence,
        "evidence_based_reasoning": reasoning,
        "invalid_categories": invalid_categories,
    }


def calculate_ats_score(
    criteria: ATSJobCriteria | dict[str, Any],
    evidence: CandidateEvidence | dict[str, Any],
    weights: ATSWeights | dict[str, Any] | None = None,
    thresholds: ATSThresholds | dict[str, Any] | None = None,
    invalid_categories: list[str] | tuple[str, ...] | set[str] | None = None,
) -> dict[str, Any]:
    """Use the API's canonical scoring function for Lambda and backend results."""
    return _calculate_ats_score(
        ATSJobCriteria.model_validate(criteria),
        CandidateEvidence.model_validate(evidence),
        ATSWeights.model_validate(weights) if weights is not None else None,
        ATSThresholds.model_validate(thresholds) if thresholds is not None else None,
        invalid_categories=invalid_categories,
    )


__all__ = [
    "SCORING_VERSION",
    "build_result_identity",
    "calculate_ats_score",
    "configuration_fingerprint",
    "parse_evidence_response",
    "validate_criteria_against_jd",
]
