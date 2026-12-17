"""Safely repair an existing Java fresher ATS configuration through the HR API.

Run from backend/ with the local API and PostgreSQL running:
    APP_ENV=development python scripts/apply_fresher_ats_profile.py 8
    APP_ENV=development python scripts/apply_fresher_ats_profile.py 8 --apply

The default mode is a dry run. --apply authenticates as an HR Admin and uses
the existing PUT /jobs/{job_id}/ats-config endpoint, so the normal JD,
criteria, role, and approval validations still apply. The script never edits
DynamoDB, S3, or AWS deployment resources.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


FRESHER_WEIGHTS = {
    "skills": 30.0,
    "experience": 10.0,
    "education": 15.0,
    "projects": 25.0,
    "certifications": 10.0,
    "location": 10.0,
}
COUNTED_EXPERIENCE_TYPES = [
    "employment",
    "internship",
    "apprenticeship",
    "trainee",
    "freelance",
    "contract",
]
PRACTICAL_EXPERIENCE_MONTHS = 3


def infer_java_jd_role(job_title: str, employment_type: str | None) -> str:
    """Choose the JD role from the actual job title/employment type."""
    descriptor = f"{job_title or ''} {employment_type or ''}".casefold()
    if not re.search(r"\bjava\b", descriptor):
        raise ValueError(
            "This repair command is only for Java Developer jobs. "
            f"Received job title: {job_title!r}."
        )
    if re.search(r"\b(intern|internship)\b", descriptor):
        return "java_developer_intern"
    return "java_developer"


def build_fresher_payload(
    *,
    job_title: str,
    employment_type: str | None,
    job_location: str | None,
    current_config: dict[str, Any],
    approved_jd: dict[str, Any],
) -> dict[str, Any]:
    """Build and validate the requested fresher profile without writing data."""
    jd_role = infer_java_jd_role(job_title, employment_type)
    if approved_jd.get("status") != "approved":
        raise ValueError("The selected Java JD is not HR-approved.")
    if approved_jd.get("role") != jd_role:
        raise ValueError(
            f"The approved JD role is {approved_jd.get('role')!r}, but this job "
            f"requires {jd_role!r}. Create and approve the matching JD first."
        )

    criteria = dict(current_config.get("criteria") or {})
    criteria["jd_role"] = jd_role
    criteria["minimum_experience_years"] = None
    criteria["minimum_relevant_experience_months"] = PRACTICAL_EXPERIENCE_MONTHS
    criteria["experience_required"] = False
    criteria["counted_experience_types"] = list(COUNTED_EXPERIENCE_TYPES)

    employment_descriptor = (employment_type or "").casefold()
    is_remote = bool(criteria.get("remote_allowed")) or "remote" in employment_descriptor

    if is_remote:
        criteria["allowed_locations"] = []
        criteria["location"] = None
        criteria["remote_allowed"] = True
    else:
        locations = criteria.get("allowed_locations")
        if not isinstance(locations, list):
            locations = []
        locations = [str(item).strip() for item in locations if str(item).strip()]
        if not locations:
            fallback_location = criteria.get("location") or job_location
            if fallback_location:
                locations = [str(fallback_location).strip()]
        if not locations:
            raise ValueError(
                "No job location is configured. Set the Java job's location before "
                "applying the fresher profile."
            )
        criteria["allowed_locations"] = locations
        criteria["location"] = locations[0]
        criteria["remote_allowed"] = False

    payload = {
        "recruitment_profile": "fresher_internship",
        "weights": dict(FRESHER_WEIGHTS),
        "thresholds": current_config.get("thresholds") or {
            "minimum_score": 60,
            "strong_match_score": 80,
            "minimum_evidence_coverage": 80,
        },
        "criteria": criteria,
    }

    # Use the same schemas and JD validators as the production ATS API.
    from app.schemas.ats import ATSConfigUpdate
    from app.services.ats_scoring import (
        validate_criteria_against_jd,
        validate_weighted_criteria_defined,
    )

    parsed = ATSConfigUpdate.model_validate(payload)
    validate_weighted_criteria_defined(parsed.criteria, parsed.weights)
    validate_criteria_against_jd(
        parsed.criteria,
        str(approved_jd.get("content") or ""),
        parsed.weights,
    )
    return parsed.model_dump()


def request_json(
    *,
    base_url: str,
    path: str,
    method: str = "GET",
    token: str | None = None,
    form_data: dict[str, str] | None = None,
    json_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    body = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if form_data is not None:
        body = urlencode(form_data).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif json_data is not None:
        body = json.dumps(json_data).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = Request(
        base_url.rstrip("/") + path,
        data=body,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=20) as response:
            raw = response.read().decode("utf-8")
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            error_data = json.loads(raw)
            detail = error_data.get("detail", raw)
        except (ValueError, AttributeError):
            detail = raw
        raise RuntimeError(f"{method} {path} failed ({exc.code}): {detail}") from exc
    except URLError as exc:
        raise RuntimeError(
            f"Cannot reach the local API at {base_url}. Start the backend on "
            "127.0.0.1:8001 and try again."
        ) from exc

    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise RuntimeError(f"{method} {path} returned invalid JSON.") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"{method} {path} returned an unexpected response.")
    return data


def load_application_job(application_id: int) -> dict[str, Any]:
    """Resolve an application to its job using only the local development DB."""
    from sqlalchemy.engine import make_url

    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env != "development":
        raise RuntimeError(
            "This repair utility is restricted to APP_ENV=development. "
            "It will not modify test or production databases."
        )
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    try:
        database_host = make_url(database_url).host
    except Exception as exc:
        raise RuntimeError("DATABASE_URL is invalid.") from exc
    if database_host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError(
            "Refusing to update a non-local database. DATABASE_URL must point "
            "to localhost or 127.0.0.1."
        )

    from app.db.session import SessionLocal
    from app.models.job import Job  # noqa: F401 - register relationship target
    from app.models.recruitment import Application

    db = SessionLocal()
    try:
        application = (
            db.query(Application)
            .filter(Application.id == application_id)
            .first()
        )
        if application is None:
            raise ValueError(f"Application {application_id} was not found.")
        job = application.job
        return {
            "job_id": int(job.id),
            "job_title": str(job.title or ""),
            "employment_type": job.employment_type,
            "job_location": job.location,
        }
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Preview or apply the fresher Java ATS profile to an application's job."
    )
    parser.add_argument("application_id", type=int, help="Existing application ID in local PostgreSQL")
    parser.add_argument(
        "--api-url",
        default=os.getenv("LOCAL_API_URL", "http://127.0.0.1:8001/api/v1"),
        help="Local API base URL (default: http://127.0.0.1:8001/api/v1)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the configuration using the HR Admin ATS API. Without this flag, only preview.",
    )
    args = parser.parse_args()

    parsed_url = urlparse(args.api_url)
    if parsed_url.scheme != "http" or parsed_url.hostname not in {"127.0.0.1", "localhost"}:
        raise RuntimeError(
            "--api-url must point to the local HTTP API (127.0.0.1 or localhost)."
        )

    job = load_application_job(args.application_id)
    base_url = args.api_url.rstrip("/")
    print("Application ID:", args.application_id)
    print("Job ID:", job["job_id"])
    print("Job:", job["job_title"])
    print("Employment type:", job["employment_type"] or "Not specified")
    print("Job location:", job["job_location"] or "Not specified")

    email = input("HR Admin email: ").strip()
    password = getpass.getpass("HR Admin password: ")
    if not email or not password:
        raise ValueError("HR Admin email and password are required.")

    login = request_json(
        base_url=base_url,
        path="/auth/login",
        method="POST",
        form_data={"username": email, "password": password},
    )
    token = login.get("access_token")
    if not token:
        raise RuntimeError("Login succeeded without an access token.")

    current = request_json(
        base_url=base_url,
        path=f"/jobs/{job['job_id']}/ats-config",
        token=token,
    )
    if current.get("approval_status") != "HR_APPROVED":
        raise RuntimeError(
            "The current configuration is not HR-approved. Review and approve it "
            "in ATS Configuration before using this repair command."
        )
    from app.services.ats_scoring import is_hr_approved_config
    if not is_hr_approved_config(current):
        raise RuntimeError(
            "The saved ATS configuration fingerprint is invalid. Do not overwrite "
            "it; inspect the existing configuration first."
        )

    jd_role = infer_java_jd_role(job["job_title"], job["employment_type"])
    try:
        approved_jd = request_json(
            base_url=base_url,
            path=f"/jds/{jd_role}/latest-approved",
            token=token,
        )
    except RuntimeError as exc:
        if "(404)" in str(exc):
            raise RuntimeError(
                f"No approved JD exists for {jd_role}. Open ATS Configuration, "
                "create a matching Java Developer JD draft, review it, and approve "
                "that JD before running this repair command again."
            ) from exc
        raise
    payload = build_fresher_payload(
        job_title=job["job_title"],
        employment_type=job["employment_type"],
        job_location=job["job_location"],
        current_config=current,
        approved_jd=approved_jd,
    )

    print("\nPROPOSED ATS CONFIGURATION")
    print("Profile: fresher_internship")
    print("JD role:", jd_role)
    print("Weights:", payload["weights"])
    print("Minimum practical experience: 3 months")
    print("Experience mandatory: No")
    print("Counted types:", ", ".join(payload["criteria"]["counted_experience_types"]))
    print("Location:", ", ".join(payload["criteria"]["allowed_locations"]))
    print("Approved JD version:", approved_jd.get("version_number"))
    print("Current config version:", current.get("version", 0))

    if not args.apply:
        print("\nDRY RUN ONLY — no configuration was changed.")
        print("Re-run with --apply to save and approve this configuration as the HR Admin.")
        return 0

    saved = request_json(
        base_url=base_url,
        path=f"/jobs/{job['job_id']}/ats-config",
        method="PUT",
        token=token,
        json_data=payload,
    )
    if not is_hr_approved_config(saved):
        raise RuntimeError(
            "The API response did not contain a valid HR-approved configuration. "
            "Re-read the job configuration before processing applications."
        )

    verified = request_json(
        base_url=base_url,
        path=f"/jobs/{job['job_id']}/ats-config",
        token=token,
    )
    if not is_hr_approved_config(verified):
        raise RuntimeError("The saved configuration did not pass the read-after-write verification.")
    if verified.get("weights") != FRESHER_WEIGHTS:
        raise RuntimeError("Saved weights differ from the requested fresher preset.")
    verified_criteria = verified.get("criteria") or {}
    if (
        verified.get("recruitment_profile") != "fresher_internship"
        or verified_criteria.get("jd_role") != jd_role
        or verified_criteria.get("minimum_relevant_experience_months") != PRACTICAL_EXPERIENCE_MONTHS
        or verified_criteria.get("experience_required") is not False
    ):
        raise RuntimeError("The saved profile or practical-experience criteria did not match the requested values.")

    print("\nATS CONFIGURATION UPDATED AND VERIFIED")
    print("Configuration version:", verified.get("version"))
    print("Approval status:", verified.get("approval_status"))
    print("Saved weights:", verified.get("weights"))
    print("Saved JD role:", verified_criteria.get("jd_role"))
    print("Saved practical experience months:", verified_criteria.get("minimum_relevant_experience_months"))
    print("Saved experience mandatory:", verified_criteria.get("experience_required"))
    print("The local PostgreSQL job configuration was updated through the HR API.")
    print("No S3/DynamoDB writes, resume processing, or AWS deployment were performed.")
    print(f"Next local test: APP_ENV=development python scripts/process_pending_application.py {args.application_id}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("\nATS CONFIGURATION REPAIR FAILED", file=sys.stderr)
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
