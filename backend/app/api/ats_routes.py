from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.job import Job
from app.models.recruitment import Application, ApplicationEvent, ATSResult
from app.models.user import User
from app.schemas.ats import ATSConfigUpdate, ATSEvaluateApplicationRequest, ATSJobCriteria, ATSWeights, ATSThresholds
from app.services.ats_scoring import calculate_ats_score


router = APIRouter(prefix="/api/v1", tags=["ATS Scoring"])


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
        location=job.location,
        allowed_locations=[job.location] if job.location and not remote else [],
        remote_allowed=remote,
    )
    return {"version": 0, "weights": ATSWeights().model_dump(), "thresholds": ATSThresholds().model_dump(), "criteria": criteria.model_dump()}


@router.get("/jobs/{job_id}/ats-config")
def get_ats_config(job_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles("HR Admin", "Recruiter"))):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.ats_config or _default_config(job)


@router.put("/jobs/{job_id}/ats-config")
def update_ats_config(
    job_id: int,
    payload: ATSConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin")),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    version = int((job.ats_config or {}).get("version", 0)) + 1
    job.ats_config = {"version": version, **payload.model_dump(), "updated_by": current_user.id}
    db.commit()
    db.refresh(job)
    return job.ats_config


@router.post("/ats/applications/{application_id}/evaluate")
def evaluate_application(
    application_id: int,
    payload: ATSEvaluateApplicationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter")),
):
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    config = application.job.ats_config or _default_config(application.job)
    default = _default_config(application.job)
    criteria = ATSJobCriteria.model_validate(config.get("criteria", default["criteria"]))
    weights = ATSWeights.model_validate(config.get("weights", ATSWeights().model_dump()))
    thresholds = ATSThresholds.model_validate(config.get("thresholds", ATSThresholds().model_dump()))
    result = calculate_ats_score(criteria, payload.evidence, weights, thresholds)

    record = ATSResult(
        application_id=application.id,
        overall_score=result["overall_score"],
        screening_status=result["screening_status"],
        coverage_weight_pct=result["coverage_weight_pct"],
        scoring_version=result["scoring_version"],
        config_version=int(config.get("version", 0)),
        category_scores=result["category_scores"],
        matched_skills=result["matched_skills"],
        missing_skills=result["missing_skills"],
        evidence={
            "categories": {key: value["evidence"] for key, value in result["category_scores"].items()},
            "matched_project_requirements": result["matched_project_requirements"],
            "missing_project_requirements": result["missing_project_requirements"],
            "matched_certifications": result["matched_certifications"],
            "missing_certifications": result["missing_certifications"],
        },
        explanation=result["explanation"],
    )
    db.add(record)
    application.processing_status = (
        "COMPLETED" if result["overall_score"] is not None
        else "MANUAL_REVIEW" if result["screening_status"] == "MANUAL_REVIEW"
        else "PENDING_EVIDENCE"
    )
    db.add(ApplicationEvent(
        application_id=application.id,
        event_type="ATS_EVALUATED",
        status=result["screening_status"],
        message="Deterministic ATS evaluation completed.",
        actor_user_id=current_user.id,
        details={
            "score_available": result["overall_score"] is not None,
            "scoring_version": result["scoring_version"],
            "config_version": int(config.get("version", 0)),
        },
    ))
    db.commit()
    db.refresh(record)
    return {"id": record.id, "application_id": application.id, **result}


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
