"""Process one previously submitted application with the real ATS pipeline.

Local development helper. It reads the private resume from S3 and the exact
approved JD version from DynamoDB, calls Gemini for evidence extraction, uses
the shared deterministic Python scorer, and persists the result in local
PostgreSQL. It does not write to S3 or DynamoDB and does not call the public
Lambda-to-API synchronization endpoint.

Usage (from backend/ with its virtualenv active):
    python scripts/process_pending_application.py 3
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
for root in (REPO_ROOT, BACKEND_DIR):
    value = str(root)
    if value not in sys.path:
        sys.path.insert(0, value)

# Importing lambda_function reuses the exact production prompt, extractor,
# Gemini client lifecycle, and strict evidence citation validator.
from lambda_function import (  # noqa: E402
    build_evidence_extraction_prompt,
    extract_text,
    generate_evidence_content,
    parse_response,
)
from jd_routes import get_approved_jd_version  # noqa: E402
from jd_versioning import calculate_content_hash  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.job import Job  # noqa: E402,F401 - register relationship target
from app.models.recruitment import Candidate, Application, ATSResult, ApplicationEvent  # noqa: E402,F401
from app.schemas.ats import ATSJobCriteria, ATSWeights, ATSThresholds  # noqa: E402
from app.services import storage  # noqa: E402
from app.services.ats_scoring import (  # noqa: E402
    SCORING_VERSION,
    build_result_identity,
    calculate_ats_score,
    configuration_fingerprint,
    is_hr_approved_config,
    validate_criteria_against_jd,
)

class ApplicationAlreadyProcessing(RuntimeError):
    """Raised when another worker already owns this application."""


RECOMMENDATIONS = {
    "STRONG_MATCH": "Strong match; HR review required",
    "REVIEW_REQUIRED": "Review required by HR",
    "BELOW_THRESHOLD": "Below threshold; HR review required",
    "PENDING_EVIDENCE": "Evidence pending; HR review required",
    "MANUAL_REVIEW": "Manual review required",
}


def _record_failure(db, application_id: int, stage: str, error: Exception) -> None:
    """Record a safe failure event without storing resume text or credentials."""
    try:
        db.rollback()
        application = (
            db.query(Application)
            .filter(Application.id == application_id)
            .with_for_update()
            .first()
        )
        if application is None:
            return
        # Do not overwrite a completed result if a later non-persistence step failed.
        completed = (
            db.query(ATSResult)
            .filter(
                ATSResult.application_id == application_id,
                ATSResult.resume_fingerprint == application.resume_sha256,
            )
            .first()
        )
        if completed:
            return
        application.processing_status = "FAILED"
        db.add(
            ApplicationEvent(
                application_id=application_id,
                event_type="LOCAL_ATS_PROCESSING_FAILED",
                status="FAILED",
                message="Local resume screening failed.",
                details={
                    "source": "local_development_worker",
                    "stage": stage,
                    "error_type": type(error).__name__,
                },
            )
        )
        db.commit()
    except Exception:
        db.rollback()


def process_application(application_id: int) -> int:
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env not in {"development", "test"}:
        raise RuntimeError("This helper is restricted to APP_ENV=development or test.")
    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    db_host = make_url(database_url).host
    if db_host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("This helper only writes to a local PostgreSQL database (localhost or 127.0.0.1).")

    db = SessionLocal()
    stage = "LOAD_APPLICATION"
    try:
        application = (
            db.query(Application)
            .filter(Application.id == application_id)
            .with_for_update()
            .first()
        )
        if application is None:
            raise ValueError(f"Application {application_id} was not found.")

        if not application.resume_s3_key or not application.resume_sha256:
            raise ValueError("The application does not have a linked, fingerprinted resume.")
        expected_prefix = f"applications/{application.id}/resumes/"
        if not application.resume_s3_key.startswith(expected_prefix):
            raise ValueError("The linked S3 object is not in this application's resume path.")

        job = application.job
        config = job.ats_config or {}
        if not is_hr_approved_config(config):
            raise ValueError("This job does not have a valid HR-approved ATS configuration.")

        if application.processing_status == "PROCESSING":
            raise ApplicationAlreadyProcessing("This application is already marked PROCESSING. Check for another running worker before retrying.")

        stage = "LOAD_APPROVED_JD"
        criteria_data = config.get("criteria") or {}
        jd_role = criteria_data.get("jd_role")
        jd_version_number = int(config.get("jd_version_number") or 0)
        if not jd_role or jd_version_number < 1:
            raise ValueError("The saved ATS configuration is not bound to an approved JD version.")

        jd = get_approved_jd_version(jd_role, jd_version_number)
        jd_text = str(jd.get("content") or "").strip()
        if not jd_text:
            raise ValueError("The configured approved JD has no content.")
        jd_hash = jd.get("content_sha256") or calculate_content_hash(jd_text)
        if jd_hash != config.get("jd_content_sha256"):
            raise ValueError("The approved JD version no longer matches the saved ATS configuration fingerprint.")

        if config.get("scoring_version", SCORING_VERSION) not in (None, SCORING_VERSION):
            raise ValueError("The saved ATS configuration uses an unsupported scoring version.")
        if configuration_fingerprint(config) != config.get("fingerprint"):
            raise ValueError("The saved ATS configuration fingerprint is invalid.")

        criteria = ATSJobCriteria.model_validate(criteria_data)
        weights = ATSWeights.model_validate(config.get("weights") or {})
        thresholds = ATSThresholds.model_validate(config.get("thresholds") or {})
        criteria = validate_criteria_against_jd(criteria, jd_text, weights)

        result_identity = build_result_identity(
            application_id=application.id,
            resume_fingerprint=application.resume_sha256,
            jd_role=jd_role,
            jd_version_number=jd_version_number,
            jd_content_sha256=jd_hash,
            scoring_version=SCORING_VERSION,
            config_version=int(config["version"]),
            config_fingerprint=config["fingerprint"],
            candidate_work_preferences=application.work_preferences or {
                "current_location": application.candidate.location if application.candidate else None,
                "willing_to_relocate": None,
                "preferred_locations": [],
            },
        )
        existing = (
            db.query(ATSResult)
            .filter(ATSResult.result_identity == result_identity)
            .first()
        )
        if existing:
            application.processing_status = (
                "COMPLETED" if existing.overall_score is not None
                else "PENDING_EVIDENCE" if existing.screening_status == "PENDING_EVIDENCE"
                else "MANUAL_REVIEW"
            )
            db.commit()
            print(f"Application {application_id} already has this ATS result (result ID {existing.id}).")
            return existing.id

        application.processing_status = "PROCESSING"
        db.add(
            ApplicationEvent(
                application_id=application.id,
                event_type="LOCAL_ATS_PROCESSING_STARTED",
                status="PROCESSING",
                message="Local Gemini and deterministic ATS processing started.",
                details={
                    "source": "local_development_worker",
                    "jd_role": jd_role,
                    "jd_version_number": jd_version_number,
                    "config_version": int(config["version"]),
                },
            )
        )
        db.commit()

        stage = "DOWNLOAD_RESUME"
        s3_client = storage.get_s3_client()
        response = s3_client.get_object(
            Bucket=storage.get_candidate_bucket(),
            Key=application.resume_s3_key,
        )
        body = response["Body"]
        try:
            resume_bytes = body.read()
        finally:
            body.close()

        actual_fingerprint = hashlib.sha256(resume_bytes).hexdigest()
        if actual_fingerprint != application.resume_sha256:
            raise ValueError("The downloaded resume does not match the fingerprint stored with the application.")

        stage = "EXTRACT_RESUME_TEXT"
        max_chars = int(os.getenv("MAX_TEXT_CHARS", "30000"))
        resume_text = extract_text(application.resume_file_name or application.resume_s3_key, resume_bytes)[:max_chars]
        if not resume_text.strip():
            raise ValueError("No selectable text was extracted. This resume may be scanned and require OCR.")

        stage = "GEMINI_EXTRACTION"
        prompt = build_evidence_extraction_prompt(criteria, jd_text, resume_text)
        model_response = generate_evidence_content(prompt)
        response_text = getattr(model_response, "text", None)
        if not response_text:
            raise ValueError("Gemini returned an empty evidence extraction.")

        stage = "VALIDATE_EVIDENCE_AND_SCORE"
        extracted = parse_response(response_text, resume_text, jd_text)
        scored = calculate_ats_score(
            criteria,
            extracted["candidate_evidence"],
            weights,
            thresholds,
            invalid_categories=extracted["invalid_categories"],
            candidate_work_preferences=application.work_preferences or {
                "current_location": application.candidate.location if application.candidate else None,
                "willing_to_relocate": None,
                "preferred_locations": [],
            },
        )
        created_at = datetime.now(timezone.utc)
        candidate_evidence = extracted["candidate_evidence"].model_dump()
        category_scores = scored["category_scores"]
        evidence = {
            "categories": {
                name: item.get("evidence", [])
                for name, item in category_scores.items()
            },
            "category_evaluations": category_scores,
            "candidate_evidence": candidate_evidence,
            "evidence_based_reasoning": scored["explanation"],
            "recommendation": RECOMMENDATIONS[scored["screening_status"]],
            "jd_role": jd_role,
            "jd_version_number": jd_version_number,
            "jd_content_sha256": jd_hash,
            "result_storage": "local_postgresql",
        }

        stage = "PERSIST_POSTGRESQL_RESULT"
        result = ATSResult(
            application_id=application.id,
            overall_score=scored["overall_score"],
            screening_status=scored["screening_status"],
            coverage_weight_pct=scored["coverage_weight_pct"],
            applicable_weight_pct=scored["applicable_weight_pct"],
            scoring_version=scored["scoring_version"],
            config_version=int(config["version"]),
            result_identity=result_identity,
            resume_fingerprint=actual_fingerprint,
            config_fingerprint=config["fingerprint"],
            jd_role=jd_role,
            jd_version_number=jd_version_number,
            jd_content_sha256=jd_hash,
            human_review_required=True,
            recommendation=RECOMMENDATIONS[scored["screening_status"]],
            result_s3_key=None,
            category_scores=category_scores,
            matched_skills=scored["matched_skills"],
            missing_skills=scored["missing_skills"],
            evidence=evidence,
            explanation=scored["explanation"],
            created_at=created_at.replace(tzinfo=None),
        )
        db.add(result)
        application.processing_status = (
            "COMPLETED" if scored["overall_score"] is not None
            else "MANUAL_REVIEW" if scored["screening_status"] == "MANUAL_REVIEW"
            else "PENDING_EVIDENCE"
        )
        db.add(
            ApplicationEvent(
                application_id=application.id,
                event_type="LOCAL_ATS_RESULT_SAVED",
                status=scored["screening_status"],
                message="Gemini evidence extraction and deterministic Python ATS result saved to PostgreSQL.",
                details={
                    "source": "local_development_worker",
                    "result_identity": result_identity,
                    "scoring_version": scored["scoring_version"],
                    "config_version": int(config["version"]),
                    "jd_role": jd_role,
                    "jd_version_number": jd_version_number,
                    "coverage_weight_pct": scored["coverage_weight_pct"],
                    "applicable_weight_pct": scored["applicable_weight_pct"],
                },
            )
        )
        db.commit()
        db.refresh(result)

        print("\nLOCAL ATS PROCESSING COMPLETED")
        print("Application ID:", application_id)
        print("ATS result ID:", result.id)
        print("Screening status:", scored["screening_status"])
        print("Overall score:", scored["overall_score"] if scored["overall_score"] is not None else "Not published")
        print("Evidence coverage:", f'{scored["coverage_weight_pct"]}%')
        print("Applicable weight:", f'{scored["applicable_weight_pct"]}%')
        print("Scoring version:", scored["scoring_version"])
        print("Result persisted in local PostgreSQL.")
        print("No S3/DynamoDB writes or Lambda-to-public-API sync were performed.")
        return result.id

    except Exception as exc:
        if not isinstance(exc, ApplicationAlreadyProcessing):
            _record_failure(db, application_id, stage, exc)
        print("\nLOCAL ATS PROCESSING FAILED")
        print("Application ID:", application_id)
        print("Stage:", stage)
        print("Error type:", type(exc).__name__)
        print("Error:", str(exc))
        if not isinstance(exc, ApplicationAlreadyProcessing):
            print("A failure event was recorded when the application was available.")
        else:
            print("No application status was changed because another worker may own it.")
        raise
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local ATS screening for one submitted application.")
    parser.add_argument("application_id", type=int, help="Existing application ID in local PostgreSQL")
    args = parser.parse_args()
    process_application(args.application_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
