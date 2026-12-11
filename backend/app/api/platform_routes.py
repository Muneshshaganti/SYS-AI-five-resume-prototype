from __future__ import annotations

import os

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.auth import require_roles
from app.db.session import engine, get_db
from app.models.assessment import AssessmentAttempt, AssessmentInvitation, AssessmentResult
from app.models.interview import Interview
from app.models.job import Job
from app.models.recruitment import Application, ATSResult, Candidate
from app.models.user import User


router = APIRouter(prefix="/api/v1/platform", tags=["Platform Operations"])
REPORT_ROLES = ("HR Admin", "Recruiter", "Interviewer", "Reviewer")


def _latest_ats_subquery(db: Session):
    latest = (
        db.query(ATSResult.application_id, func.max(ATSResult.id).label("latest_id"))
        .group_by(ATSResult.application_id)
        .subquery()
    )
    return db.query(ATSResult).join(latest, ATSResult.id == latest.c.latest_id).subquery()


@router.get("/analytics/overview")
def analytics_overview(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REPORT_ROLES)),
):
    latest_ats = _latest_ats_subquery(db)
    application_status = {
        str(status or "UNKNOWN"): int(count or 0)
        for status, count in db.query(Application.status, func.count(Application.id)).group_by(Application.status).all()
    }
    processing_status = {
        str(status or "UNKNOWN"): int(count or 0)
        for status, count in db.query(Application.processing_status, func.count(Application.id)).group_by(Application.processing_status).all()
    }
    assessment_status = {
        str(status or "UNKNOWN"): int(count or 0)
        for status, count in db.query(AssessmentInvitation.status, func.count(AssessmentInvitation.id)).group_by(AssessmentInvitation.status).all()
    }
    interview_status = {
        str(status or "UNKNOWN"): int(count or 0)
        for status, count in db.query(Interview.status, func.count(Interview.id)).group_by(Interview.status).all()
    }
    scorecard_status = {
        "submitted": db.query(func.count(Interview.id)).filter(Interview.overall_score.isnot(None)).scalar() or 0,
        "pending": db.query(func.count(Interview.id)).filter(
            Interview.status.in_(("COMPLETED", "SCHEDULED", "CONFIRMED")),
            Interview.overall_score.is_(None),
        ).scalar() or 0,
    }
    assessment_attempt_status = {
        str(status or "UNKNOWN"): int(count or 0)
        for status, count in db.query(AssessmentAttempt.status, func.count(AssessmentAttempt.id)).group_by(AssessmentAttempt.status).all()
    }
    result_review_status = {
        str(status or "UNKNOWN"): int(count or 0)
        for status, count in db.query(AssessmentResult.review_status, func.count(AssessmentResult.id)).group_by(AssessmentResult.review_status).all()
    }
    latest_rows = db.query(latest_ats.c.screening_status, func.count(latest_ats.c.id)).group_by(latest_ats.c.screening_status).all()
    ats_status = {str(status or "UNKNOWN"): int(count or 0) for status, count in latest_rows}

    total_applications = db.query(func.count(Application.id)).scalar() or 0
    completed_assessments = assessment_attempt_status.get("SUBMITTED", 0)
    completed_interviews = interview_status.get("COMPLETED", 0)

    return {
        "generated_from": "postgresql",
        "totals": {
            "candidates": db.query(func.count(Candidate.id)).scalar() or 0,
            "jobs": db.query(func.count(Job.id)).scalar() or 0,
            "open_jobs": db.query(func.count(Job.id)).filter(func.lower(Job.status).in_(("open", "published", "active"))).scalar() or 0,
            "applications": total_applications,
            "latest_ats_results": db.query(func.count(latest_ats.c.id)).scalar() or 0,
            "assessment_invitations": db.query(func.count(AssessmentInvitation.id)).scalar() or 0,
            "assessment_submissions": completed_assessments,
            "interviews": db.query(func.count(Interview.id)).scalar() or 0,
            "completed_interviews": completed_interviews,
            "scorecards_submitted": scorecard_status["submitted"],
        },
        "application_status": application_status,
        "processing_status": processing_status,
        "ats_status": ats_status,
        "assessment_status": assessment_status,
        "assessment_attempt_status": assessment_attempt_status,
        "assessment_review_status": result_review_status,
        "interview_status": interview_status,
        "interview_scorecards": scorecard_status,
    }


@router.get("/capabilities")
def platform_capabilities(
    _actor: User = Depends(require_roles(*REPORT_ROLES)),
):
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        database_status = "CONFIGURED"
    except SQLAlchemyError:
        database_status = "DISCONNECTED"

    smtp_configured = bool(os.getenv("SMTP_HOST", "").strip() and os.getenv("SMTP_FROM", "").strip())
    whatsapp_configured = bool(
        os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
        and os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
        and os.getenv("WHATSAPP_TEMPLATE_NAME", "").strip()
    )
    gemini_configured = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    return {
        "services": {
            "database": {"status": database_status, "detail": "Live PostgreSQL connection check."},
            "email": {"status": "CONFIGURED" if smtp_configured else "NOT_CONFIGURED", "detail": "SMTP relay settings."},
            "whatsapp": {"status": "CONFIGURED" if whatsapp_configured else "NOT_CONFIGURED", "detail": "Meta WhatsApp Cloud API settings and approved template."},
            "assessment_ai": {"status": "CONFIGURED" if gemini_configured else "NOT_CONFIGURED", "detail": "Gemini API credentials for question generation."},
            "resume_storage": {"status": "CONFIGURED" if os.getenv("S3_BUCKET_NAME") else "NOT_CONFIGURED", "detail": "S3_BUCKET_NAME is set; IAM credentials and bucket permissions still require runtime verification."},
            "proctoring": {"status": "NOT_IMPLEMENTED", "detail": "Webcam capture, live monitoring, browser telemetry and event review APIs are not implemented."},
            "code_execution": {"status": "NOT_IMPLEMENTED", "detail": "Candidate code is stored as text; no sandboxed execution service is implemented."},
            "calendar": {"status": "NOT_CONFIGURED", "detail": "Interview records are persisted locally; external calendar sync is not connected."},
            "meeting_links": {"status": "MANUAL", "detail": "A meeting URL may be entered manually; automated provider creation is not connected."},
        },
        "features": {
            "candidate_applications": "AVAILABLE",
            "deterministic_ats": "AVAILABLE",
            "assessment_blueprints": "AVAILABLE",
            "assessment_invitations": "AVAILABLE",
            "candidate_assessment_attempts": "AVAILABLE",
            "assessment_hr_review": "AVAILABLE",
            "interview_scheduling": "AVAILABLE",
            "interview_scorecards": "AVAILABLE",
            "proctoring_event_monitor": "UNAVAILABLE",
            "sandboxed_code_execution": "UNAVAILABLE",
            "calendar_sync": "UNAVAILABLE",
        },
    }


@router.get("/interviewers")
def list_interviewers(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles("HR Admin", "Recruiter", "Interviewer", "Reviewer")),
):
    rows = (
        db.query(User)
        .filter(User.is_active.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )
    return {
        "interviewers": [
            {"id": item.id, "full_name": item.full_name, "email": item.email, "role": item.role.name}
            for item in rows
            if item.role.name in REPORT_ROLES
        ]
    }
