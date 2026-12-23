from datetime import datetime, timezone
import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.job import Job
from app.models.recruitment import Application, ATSResult
from app.models.user import User
from app.schemas.ats import ATSConfigUpdate, ATSJobCriteria, ATSWeights, ATSThresholds
from app.services.ats_scoring import (
    configuration_fingerprint,
    is_hr_approved_config,
    validate_weighted_criteria_defined,
)


router = APIRouter(prefix="/api/v1", tags=["ATS Scoring"])


def validate_jd_role_matches_job(job: Job, jd_role: str) -> None:
    """Prevent a Java internship JD from being used for a non-intern Java opening."""
    title = str(job.title or "")
    if not re.search(r"\bjava\b", title, flags=re.IGNORECASE):
        return

    descriptor = " ".join((title, str(job.employment_type or "")))
    job_is_internship = bool(
        re.search(r"\b(intern|internship)\b", descriptor, flags=re.IGNORECASE)
    )
    if jd_role not in {"java_developer", "java_developer_intern"}:
        raise ValueError(
            "This job is a Java role, but the selected JD belongs to a different role family. "
            "Select Java Developer (General) or Java Developer Intern as appropriate."
        )
    if job_is_internship and jd_role != "java_developer_intern":
        raise ValueError(
            "This Java job is marked as an internship, but the selected JD is Java Developer (General). "
            "Select Java Developer Intern."
        )
    if not job_is_internship and jd_role == "java_developer_intern":
        raise ValueError(
            "This Java job is not marked as an internship, but the selected JD is Java Developer Intern. "
            "Select Java Developer (General), or correct the job title/employment type if this is an internship."
        )


def _default_config(job: Job) -> dict:
    skills = []
    for item in (job.skills or []):
        if isinstance(item, str):
            skills.append({"name": item, "importance": 1, "aliases": []})
        elif isinstance(item, dict) and item.get("name"):
            skills.append({"name": str(item["name"]), "importance": int(item.get("importance", 1)), "aliases": item.get("aliases", [])})
    remote = bool(job.employment_type and "remote" in job.employment_type.casefold())
    criteria = ATSJobCriteria(
        required_skills=skills,
        minimum_experience_years=job.experience_min,
        minimum_education_level=job.education.strip() if job.education else None,
        location=job.location if not remote else None,
        allowed_locations=[job.location] if job.location and not remote else [],
        remote_allowed=remote,
    )
    return {
        "version": 0,
        "configured": False,
        "approval_status": "PROPOSED_DEFAULTS",
        "recruitment_profile": "general_technical",
        "weights": ATSWeights().model_dump(),
        "thresholds": ATSThresholds().model_dump(),
        "criteria": criteria.model_dump(),
    }


@router.get("/jobs/{job_id}/ats-config")
def get_ats_config(job_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("HR Admin", "Recruiter"))):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    config = job.ats_config
    if not config:
        return _default_config(job)
    return {
        **config,
        "configured": is_hr_approved_config(config),
    }


@router.put("/jobs/{job_id}/ats-config")
def update_ats_config(
    job_id: int,
    payload: ATSConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin")),
):
    job = db.query(Job).filter(Job.id == job_id).with_for_update().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not payload.criteria.jd_role:
        raise HTTPException(status_code=422, detail="Select the approved JD role before saving ATS configuration.")

    try:
        validate_jd_role_matches_job(job, payload.criteria.jd_role)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # A remote role must not retain a stale office location as a hidden ATS
    # requirement. The UI disables location input, and the API enforces it too.
    effective_payload = payload
    if payload.criteria.remote_allowed:
        effective_payload = payload.model_copy(update={
            "criteria": payload.criteria.model_copy(update={
                "location": None,
                "allowed_locations": [],
            })
        })

    try:
        from jd_routes import get_latest_approved_jd

        jd = get_latest_approved_jd(effective_payload.criteria.jd_role)
        from app.services.ats_scoring import validate_criteria_against_jd

        validate_weighted_criteria_defined(
            effective_payload.criteria,
            effective_payload.weights,
        )
        validate_criteria_against_jd(
            effective_payload.criteria,
            jd["content"],
            effective_payload.weights,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="The approved JD could not be verified.") from exc

    from jd_versioning import calculate_content_hash

    version = int((job.ats_config or {}).get("version", 0)) + 1
    config = {
        "version": version,
        **effective_payload.model_dump(),
        "jd_version_number": int(jd["version_number"]),
        "jd_content_sha256": jd.get("content_sha256") or calculate_content_hash(jd["content"]),
        "configured": True,
        "approval_status": "HR_APPROVED",
        "approved_by": current_user.id,
        "approved_at": datetime.now(timezone.utc).isoformat(),
    }
    config["fingerprint"] = configuration_fingerprint(config)
    job.ats_config = config
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(job)
    return job.ats_config


@router.post("/ats/applications/{application_id}/evaluate")
def evaluate_application(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter")),
):
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    raise HTTPException(
        status_code=409,
        detail="Evaluations are created by the validated resume-processing pipeline. Manual evidence submissions are disabled.",
    )


@router.get("/ats/applications/{application_id}/result")
def get_application_ats_result(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter", "Interviewer", "Reviewer")),
):
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    result = db.query(ATSResult).filter(ATSResult.application_id == application_id).order_by(ATSResult.id.desc()).first()
    if not result:
        return {"application_id": application_id, "overall_score": None, "screening_status": "PENDING", "message": "ATS screening result is not available."}
    return {
        "id": result.id, "application_id": application_id,
        "overall_score": result.overall_score, "screening_status": result.screening_status,
        "coverage_weight_pct": result.coverage_weight_pct, "category_scores": result.category_scores,
        "matched_skills": result.matched_skills, "missing_skills": result.missing_skills,
        "evidence": result.evidence, "explanation": result.explanation,
        "scoring_version": result.scoring_version, "config_version": result.config_version,
        "created_at": result.created_at,
    }
