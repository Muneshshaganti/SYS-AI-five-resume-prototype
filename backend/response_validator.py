import math
from typing import Any


REQUIRED_FIELDS = {
    "match_score_0_to_100",
    "matched_skills",
    "missing_or_weak_skills",
    "relevant_experience",
    "evidence_based_reasoning",
    "recommendation",
}

SUPPORTED_RECOMMENDATIONS = {
    "Shortlist for human review",
    "Review manually",
    "Low match for this JD - HR review required",
}


def validate_screening_result(data: Any) -> dict[str, Any]:
    """Validate the structure and score of a resume-screening result."""

    if not isinstance(data, dict):
        raise ValueError("Gemini response must be a JSON object.")

    # Keep older test fixtures compatible; new Gemini responses include this field.
    location = data.get("candidate_location")
    if location is None or (isinstance(location, str) and not location.strip()):
        data["candidate_location"] = "Not specified in resume"
    elif not isinstance(location, str):
        raise ValueError("candidate_location must be a string.")

    missing_fields = REQUIRED_FIELDS - data.keys()
    if missing_fields:
        raise ValueError(
            "Gemini response is missing required fields: "
            + ", ".join(sorted(missing_fields))
        )

    score = data["match_score_0_to_100"]

    # Reject booleans, even though Python treats bool as a numeric subtype.
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError("Match score must be a number between 0 and 100.")

    if not math.isfinite(score):
        raise ValueError("Match score must be a finite number.")

    if not 0 <= score <= 100:
        raise ValueError("Match score must be a number between 0 and 100.")

    for field in ("matched_skills", "missing_or_weak_skills"):
        if not isinstance(data[field], list):
            raise ValueError(f"{field} must be a JSON array.")

        if not all(isinstance(item, str) for item in data[field]):
            raise ValueError(f"Every item in {field} must be a string.")

    for field in (
        "relevant_experience",
        "evidence_based_reasoning",
        "recommendation",
    ):
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f"{field} must be a non-empty string.")

    if data["recommendation"] not in SUPPORTED_RECOMMENDATIONS:
        raise ValueError(
            "recommendation must be one of the supported screening outcomes: "
            + ", ".join(sorted(SUPPORTED_RECOMMENDATIONS))
        )

    return data
