from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.job import Job
from app.models.recruitment import Application, ATSResult, Candidate
from app.models.user import User


router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("/stats")
def dashboard_stats(db: Session = Depends(get_db), current_user: User = Depends(require_roles("HR Admin", "Recruiter", "Interviewer", "Reviewer"))):
    latest = db.query(ATSResult.application_id, func.max(ATSResult.id).label("latest_id")).group_by(ATSResult.application_id).subquery()
    latest_results = db.query(ATSResult).join(latest, ATSResult.id == latest.c.latest_id).subquery()
    return {
        "total_candidates": db.query(func.count(Candidate.id)).scalar() or 0,
        "open_jobs": db.query(func.count(Job.id)).filter(func.lower(Job.status).in_(["open", "published", "active"])).scalar() or 0,
        "applications": db.query(func.count(Application.id)).scalar() or 0,
        "ats_completed": db.query(func.count(latest_results.c.id)).filter(latest_results.c.overall_score.isnot(None)).scalar() or 0,
        "strong_matches": db.query(func.count(latest_results.c.id)).filter(latest_results.c.screening_status == "STRONG_MATCH").scalar() or 0,
        "processing_failures": db.query(func.count(Application.id)).filter(Application.processing_status == "FAILED").scalar() or 0,
        "assessments_pending": None,
        "interviews_scheduled": None,
        "final_decisions": db.query(func.count(Application.id)).filter(
            func.upper(Application.status).in_(["SELECTED", "REJECTED"])
        ).scalar() or 0,
        "unavailable_metrics": {
            "assessments_pending": "Assessment persistence/reporting is not connected yet.",
            "interviews_scheduled": "Interview persistence/reporting is not connected yet.",
        },
    }
