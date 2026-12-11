from __future__ import annotations

import os
import re
from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import case, func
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
def _experience_band(value: str | None) -> str | None:
    """Bucket candidate-reported experience without treating it as verified ATS evidence."""
    raw = (value or "").strip().casefold()
    if not raw:
        return None
    if any(term in raw for term in ("fresher", "no experience", "no work experience")):
        return "0–2 yrs"

    numbers = re.findall(r"\d+(?:\.\d+)?", raw)
    if not numbers:
        return None
    years = float(numbers[0])
    if "month" in raw and "year" not in raw and "yr" not in raw:
        years /= 12
    if years < 2:
        return "0–2 yrs"
    if years < 5:
        return "2–5 yrs"
    if years < 8:
        return "5–8 yrs"
    return "8+ yrs"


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

    # Score bands include only the latest numeric ATS result for each application.
    score_bands = {"0–20": 0, "21–40": 0, "41–60": 0, "61–80": 0, "81–100": 0}
    score_rows = db.query(latest_ats.c.overall_score).filter(latest_ats.c.overall_score.isnot(None)).all()
    for (raw_score,) in score_rows:
        score = float(raw_score)
        if score <= 20:
            score_bands["0–20"] += 1
        elif score <= 40:
            score_bands["21–40"] += 1
        elif score <= 60:
            score_bands["41–60"] += 1
        elif score <= 80:
            score_bands["61–80"] += 1
        else:
            score_bands["81–100"] += 1

    average_ats_score = db.query(func.avg(latest_ats.c.overall_score)).filter(
        latest_ats.c.overall_score.isnot(None)
    ).scalar()

    location_rows = (
        db.query(Candidate.location, func.count(Candidate.id).label("candidate_count"))
        .filter(Candidate.location.isnot(None), Candidate.location != "")
        .group_by(Candidate.location)
        .order_by(func.count(Candidate.id).desc(), Candidate.location.asc())
        .limit(6)
        .all()
    )
    candidate_locations = [
        {"label": str(location), "count": int(count)}
        for location, count in location_rows
    ]

    experience_counts: Counter[str] = Counter()
    experience_rows = db.query(Application.candidate_reported_experience).filter(
        Application.candidate_reported_experience.isnot(None),
        Application.candidate_reported_experience != "",
    ).all()
    for (reported_experience,) in experience_rows:
        band = _experience_band(reported_experience)
        if band:
            experience_counts[band] += 1
    experience_order = ("0–2 yrs", "2–5 yrs", "5–8 yrs", "8+ yrs")
    candidate_experience = {
        label: int(experience_counts.get(label, 0))
        for label in experience_order
        if experience_counts.get(label, 0) > 0
    }

    matched_skill_counts: Counter[str] = Counter()
    matched_skill_rows = db.query(latest_ats.c.matched_skills).all()
    for (skills,) in matched_skill_rows:
        if isinstance(skills, list):
            matched_skill_counts.update({
                str(skill).strip()
                for skill in skills
                if isinstance(skill, str) and skill.strip()
            })
    top_matched_skills = [
        {"label": label, "count": int(count)}
        for label, count in matched_skill_counts.most_common(8)
    ]

    job_rows = (
        db.query(
            Job.id,
            Job.title,
            Job.department,
            Job.status,
            func.count(Application.id).label("applications"),
            func.count(latest_ats.c.id).label("ats_completed"),
            func.sum(
                case((latest_ats.c.screening_status == "STRONG_MATCH", 1), else_=0)
            ).label("strong_matches"),
        )
        .outerjoin(Application, Application.job_id == Job.id)
        .outerjoin(latest_ats, latest_ats.c.application_id == Application.id)
        .group_by(Job.id, Job.title, Job.department, Job.status)
        .order_by(func.count(Application.id).desc(), Job.id.desc())
        .limit(6)
        .all()
    )
    top_jobs = [
        {
            "job_id": int(job_id),
            "title": title,
            "department": department,
            "status": status,
            "applications": int(applications or 0),
            "ats_completed": int(ats_completed or 0),
            "strong_matches": int(strong_matches or 0),
        }
        for job_id, title, department, status, applications, ats_completed, strong_matches in job_rows
    ]

    total_applications = db.query(func.count(Application.id)).scalar() or 0
    completed_assessments = assessment_attempt_status.get("SUBMITTED", 0)
    completed_interviews = interview_status.get("COMPLETED", 0)
    processing_failures = db.query(func.count(Application.id)).filter(
        Application.processing_status == "FAILED"
    ).scalar() or 0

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
            "processing_failures": int(processing_failures),
            "average_ats_score": round(float(average_ats_score), 1) if average_ats_score is not None else None,
        },
        "application_status": application_status,
        "processing_status": processing_status,
        "ats_status": ats_status,
        "assessment_status": assessment_status,
        "assessment_attempt_status": assessment_attempt_status,
        "assessment_review_status": result_review_status,
        "interview_status": interview_status,
        "interview_scorecards": scorecard_status,
        "ats_score_distribution": score_bands,
        "candidate_locations": candidate_locations,
        "candidate_experience": candidate_experience,
        "top_matched_skills": top_matched_skills,
        "top_jobs": top_jobs,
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
