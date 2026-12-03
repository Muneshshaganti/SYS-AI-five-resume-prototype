"""Validation for evidence-only model extraction responses.

This module deliberately rejects historical model-scored payloads. Callers with
the source resume must also use ``ats_scoring_core.parse_evidence_response`` to
verify every excerpt against that source text.
"""

from typing import Any

from app.schemas.ats import CandidateEvidence


def validate_screening_result(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Gemini extraction response must be a JSON object.")
    if set(data) != {"candidate_evidence", "evidence_based_reasoning"}:
        raise ValueError("Legacy or unexpected model-scored result fields are not accepted.")
    categories = {"skills", "experience", "education", "projects", "certifications", "location"}
    if not isinstance(data["candidate_evidence"], dict) or set(data["candidate_evidence"]) != categories:
        raise ValueError("All six candidate evidence categories must be supplied explicitly.")
    if not isinstance(data["evidence_based_reasoning"], str) or not data["evidence_based_reasoning"].strip():
        raise ValueError("Evidence-based reasoning must be a non-empty string.")
    data["candidate_evidence"] = CandidateEvidence.model_validate(data["candidate_evidence"])
    return data
