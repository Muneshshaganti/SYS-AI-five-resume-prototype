
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.ats_configuration import ATSConfiguration
from app.models.job import Job
from app.models.user import User
from app.schemas.ats_configuration import (
    ATSConfigurationCreate,
    ATSConfigurationUpdate,
    ATSConfigurationResponse,
)
from app.core.auth import require_role, require_roles
from app.models.recruitment import Application, ATSResult
from app.schemas.ats import (
    ATSConfigUpdate,
    ATSJobCriteria,
    ATSWeights,
    ATSThresholds,
)
from app.services.ats_scoring import (
    configuration_fingerprint,
    is_hr_approved_config,
)

router = APIRouter(tags=["ATS Configuration and Scoring"])


# ============================================================
# YOUR EXISTING ATS CONFIGURATION WORKFLOW
# ============================================================

def validate_role(db: Session, role: str):
    job = db.query(Job).filter(Job.role_code == role).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"No job found for role: {role}",
        )

    return job


def get_next_version(db: Session, role: str) -> int:
    latest = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.role == role)
        .order_by(ATSConfiguration.version_number.desc())
        .first()
    )

    return latest.version_number + 1 if latest else 1


@router.post(
    "/api/v1/ats-configurations/",
    response_model=ATSConfigurationResponse,
)
def create_ats_configuration(
    config_data: ATSConfigurationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    validate_role(db, config_data.role)

    new_config = ATSConfiguration(
        role=config_data.role,
        version_number=get_next_version(db, config_data.role),
        technical_skills=config_data.technical_skills,
        experience=config_data.experience,
        education=config_data.education,
        projects=config_data.projects,
        additional_requirements=config_data.additional_requirements,
        location_suitability=config_data.location_suitability,
        minimum_threshold=config_data.minimum_threshold,
        status="draft",
        created_by=current_user.id,
    )

    db.add(new_config)
    db.commit()
    db.refresh(new_config)
    return new_config


@router.get(
    "/api/v1/ats-configurations/{role}",
    response_model=ATSConfigurationResponse,
)
def get_ats_configuration(
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    validate_role(db, role)

    config = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.role == role)
        .order_by(ATSConfiguration.version_number.desc())
        .first()
    )

    if not config:
        raise HTTPException(
            status_code=404,
            detail="No ATS configuration found for this role",
        )

    return config


@router.get(
    "/api/v1/ats-configurations/{role}/versions",
    response_model=list[ATSConfigurationResponse],
)
def get_ats_configuration_versions(
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    validate_role(db, role)

    return (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.role == role)
        .order_by(ATSConfiguration.version_number.desc())
        .all()
    )


@router.put(
    "/api/v1/ats-configurations/{config_id}",
    response_model=ATSConfigurationResponse,
)
def update_ats_configuration(
    config_id: int,
    config_data: ATSConfigurationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    config = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.id == config_id)
        .first()
    )

    if not config:
        raise HTTPException(
            status_code=404,
            detail="ATS configuration not found",
        )

    if config.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft configurations can be edited",
        )

    for field, value in config_data.model_dump().items():
        setattr(config, field, value)

    db.commit()
    db.refresh(config)
    return config


@router.post(
    "/api/v1/ats-configurations/{config_id}/submit",
    response_model=ATSConfigurationResponse,
)
def submit_ats_configuration(
    config_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    config = db.query(ATSConfiguration).filter(
        ATSConfiguration.id == config_id
    ).first()

    if not config:
        raise HTTPException(
            status_code=404,
            detail="ATS configuration not found",
        )

    if config.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft configurations can be submitted",
        )

    config.status = "pending_approval"
    db.commit()
    db.refresh(config)
    return config


@router.post(
    "/api/v1/ats-configurations/{config_id}/approve",
    response_model=ATSConfigurationResponse,
)
def approve_ats_configuration(
    config_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    config = db.query(ATSConfiguration).filter(
        ATSConfiguration.id == config_id
    ).first()

    if not config:
        raise HTTPException(
            status_code=404,
            detail="ATS configuration not found",
        )

    if config.status != "pending_approval":
        raise HTTPException(
            status_code=400,
            detail="Only pending configurations can be approved",
        )

    config.status = "approved"
    config.approved_by = current_user.id
    config.approved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(config)
    return config


@router.post(
    "/api/v1/ats-configurations/{role}/reset",
    response_model=ATSConfigurationResponse,
)
def reset_ats_configuration(
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    validate_role(db, role)

    approved_config = (
        db.query(ATSConfiguration)
        .filter(
            ATSConfiguration.role == role,
            ATSConfiguration.status == "approved",
        )
        .order_by(ATSConfiguration.version_number.desc())
        .first()
    )

    if not approved_config:
        raise HTTPException(
            status_code=404,
            detail="No approved configuration exists to reset to",
        )

    new_config = ATSConfiguration(
        role=role,
        version_number=get_next_version(db, role),
        technical_skills=approved_config.technical_skills,
        experience=approved_config.experience,
        education=approved_config.education,
        projects=approved_config.projects,
        additional_requirements=approved_config.additional_requirements,
        location_suitability=approved_config.location_suitability,
        minimum_threshold=approved_config.minimum_threshold,
        status="draft",
        created_by=current_user.id,
    )

    db.add(new_config)
    db.commit()
    db.refresh(new_config)
    return new_config


# ============================================================
# FRIEND'S JOB-LEVEL ATS CONFIGURATION WORKFLOW
# ============================================================

def _default_config(job: Job) -> dict:
    skills = []

    for item in (job.skills or []):
        if isinstance(item, str):
            skills.append({
                "name": item,
                "importance": 1,
                "aliases": [],
            })
        elif isinstance(item, dict) and item.get("name"):
            skills.append({
                "name": str(item["name"]),
                "importance": int(item.get("importance", 1)),
                "aliases": item.get("aliases", []),
            })

    remote = bool(
        job.employment_type
        and "remote" in job.employment_type.casefold()
    )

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
        "weights": ATSWeights().model_dump(),
        "thresholds": ATSThresholds().model_dump(),
        "criteria": criteria.model_dump(),
    }


@router.get("/api/v1/jobs/{job_id}/ats-config")
def get_ats_config(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter")),
):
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


@router.put("/api/v1/jobs/{job_id}/ats-config")
def update_ats_config(
    job_id: int,
    payload: ATSConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin")),
):
    job = (
        db.query(Job)
        .filter(Job.id == job_id)
        .with_for_update()
        .first()
    )

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if not payload.criteria.jd_role:
        raise HTTPException(
            status_code=422,
            detail="Select the approved JD role before saving ATS configuration.",
        )

    effective_payload = payload

    if payload.criteria.remote_allowed:
        effective_payload = payload.model_copy(
            update={
                "criteria": payload.criteria.model_copy(
                    update={
                        "location": None,
                        "allowed_locations": [],
                    }
                )
            }
        )

    try:
        from jd_routes import get_latest_approved_jd
        from app.services.ats_scoring import validate_criteria_against_jd

        jd = get_latest_approved_jd(effective_payload.criteria.jd_role)

        validate_criteria_against_jd(
            effective_payload.criteria,
            jd["content"],
            effective_payload.weights,
        )

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="The approved JD could not be verified.",
        ) from exc

    from jd_versioning import calculate_content_hash

    version = int((job.ats_config or {}).get("version", 0)) + 1

    config = {
        "version": version,
        **effective_payload.model_dump(),
        "jd_version_number": int(jd["version_number"]),
        "jd_content_sha256": jd.get("content_sha256")
        or calculate_content_hash(jd["content"]),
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


@router.post("/api/v1/ats/applications/{application_id}/evaluate")
def evaluate_application(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter")),
):
    application = (
        db.query(Application)
        .filter(Application.id == application_id)
        .first()
    )

    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    raise HTTPException(
        status_code=409,
        detail="Evaluations are created by the validated resume-processing pipeline. Manual evidence submissions are disabled.",
    )


@router.get("/api/v1/ats/applications/{application_id}/result")
def get_application_ats_result(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("HR Admin", "Recruiter", "Interviewer", "Reviewer")
    ),
):
    application = (
        db.query(Application)
        .filter(Application.id == application_id)
        .first()
    )

    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    result = (
        db.query(ATSResult)
        .filter(ATSResult.application_id == application_id)
        .order_by(ATSResult.id.desc())
        .first()
    )

    if not result:
        return {
            "application_id": application_id,
            "overall_score": None,
            "screening_status": "PENDING",
            "message": "ATS screening result is not available.",
        }

    return {
        "id": result.id,
        "application_id": application_id,
        "overall_score": result.overall_score,
        "screening_status": result.screening_status,
        "coverage_weight_pct": result.coverage_weight_pct,
        "category_scores": result.category_scores,
        "matched_skills": result.matched_skills,
        "missing_skills": result.missing_skills,
        "evidence": result.evidence,
        "explanation": result.explanation,
        "scoring_version": result.scoring_version,
        "config_version": result.config_version,
        "created_at": result.created_at,
    }
