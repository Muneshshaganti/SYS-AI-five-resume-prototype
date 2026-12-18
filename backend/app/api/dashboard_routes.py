from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.assessment import AssessmentInvitation
from app.models.interview import Interview
from app.models.job import Job
from app.models.recruitment import Application, ATSResult, Candidate
from app.models.user import User
from app.services.ats_scoring import SCORING_VERSION


router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])
HR_ROLES = ("HR Admin", "Recruiter", "Interviewer", "Reviewer")


@router.get("/stats")
def dashboard_stats(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*HR_ROLES)),
):
    latest = (
        db.query(ATSResult.application_id, func.max(ATSResult.id).label("latest_id"))
        .join(Application, Application.id == ATSResult.application_id)
        .join(Job, Job.id == Application.job_id)
        .filter(
            ATSResult.resume_fingerprint == Application.resume_sha256,
            ATSResult.scoring_version == SCORING_VERSION,
            Job.ats_config["approval_status"].as_string() == "HR_APPROVED",
            ATSResult.config_version == Job.ats_config["version"].as_integer(),
            ATSResult.config_fingerprint == Job.ats_config["fingerprint"].as_string(),
            ATSResult.jd_role == Job.ats_config["criteria"]["jd_role"].as_string(),
            ATSResult.jd_version_number == Job.ats_config["jd_version_number"].as_integer(),
            ATSResult.jd_content_sha256 == Job.ats_config["jd_content_sha256"].as_string(),
        )
        .group_by(ATSResult.application_id)
        .subquery()
    )
    latest_results = db.query(ATSResult).join(latest, ATSResult.id == latest.c.latest_id).subquery()
    return {
        "total_candidates": db.query(func.count(Candidate.id)).scalar() or 0,
        "open_jobs": db.query(func.count(Job.id)).filter(
            func.lower(Job.status).in_(("open", "published", "active"))
        ).scalar() or 0,
        "applications": db.query(func.count(Application.id)).scalar() or 0,
        "ats_completed": db.query(func.count(latest_results.c.id)).scalar() or 0,
        "strong_matches": db.query(func.count(latest_results.c.id)).filter(
            latest_results.c.screening_status == "STRONG_MATCH"
        ).scalar() or 0,
        "processing_failures": db.query(func.count(Application.id)).filter(
            Application.processing_status == "FAILED"
        ).scalar() or 0,
        "assessments_pending": db.query(func.count(AssessmentInvitation.id)).filter(
            func.upper(AssessmentInvitation.status).in_(("PENDING", "SENT", "INVITED"))
        ).scalar() or 0,
        "interviews_scheduled": db.query(func.count(Interview.id)).filter(
            Interview.status.in_(("SCHEDULED", "CONFIRMED"))
        ).scalar() or 0,
        "final_decisions": db.query(func.count(Application.id)).filter(
            func.upper(Application.status).in_(("SELECTED", "REJECTED"))
        ).scalar() or 0,
    }
