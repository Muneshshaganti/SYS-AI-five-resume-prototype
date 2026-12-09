from __future__ import annotations

import os
from collections import Counter
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.assessment import (
    AssessmentAttempt,
    AssessmentBlueprint,
    AssessmentInvitation,
    AssessmentResult,
)
from app.models.job import Job
from app.models.recruitment import Application, ATSResult
from app.models.user import User


analytics_router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])
system_router = APIRouter(prefix="/api/v1/system", tags=["System"])


REPORT_ROLES = ("HR Admin", "Recruiter", "Super Admin")


@analytics_router.get("/overview")
def analytics_overview(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REPORT_ROLES)),
):
    """Return aggregates from persisted recruitment and assessment records only."""
    today = date.today()
    first_day = today - timedelta(days=29)
    since = datetime.combine(first_day, datetime.min.time())

    total_jobs = db.query(func.count(Job.id)).scalar() or 0
    open_jobs = (
        db.query(func.count(Job.id))
        .filter(func.lower(Job.status).in_(("open", "published", "active")))
        .scalar()
        or 0
    )
    total_applications = db.query(func.count(Application.id)).scalar() or 0
    total_candidates = (
        db.query(func.count(func.distinct(Application.candidate_id))).scalar() or 0
    )

    status_rows = (
        db.query(Application.status, func.count(Application.id))
        .group_by(Application.status)
        .all()
    )
    application_status = [
        {"status": str(status or "UNKNOWN"), "count": int(count)}
        for status, count in sorted(status_rows, key=lambda item: str(item[0] or ""))
    ]

    application_rows = (
        db.query(Application.created_at)
        .filter(Application.created_at >= since)
        .all()
    )
    daily_counts: Counter[str] = Counter()
    for (created_at,) in application_rows:
        if created_at is not None:
            daily_counts[created_at.date().isoformat()] += 1
    application_trend = [
        {
            "date": (first_day + timedelta(days=offset)).isoformat(),
            "applications": daily_counts[(first_day + timedelta(days=offset)).isoformat()],
        }
        for offset in range(30)
    ]

    job_rows = (
        db.query(Job.id, Job.title, func.count(Application.id))
        .outerjoin(Application, Application.job_id == Job.id)
        .group_by(Job.id, Job.title)
        .order_by(func.count(Application.id).desc(), Job.title.asc())
        .limit(8)
        .all()
    )
    top_jobs = [
        {"job_id": int(job_id), "title": title, "applications": int(count)}
        for job_id, title, count in job_rows
    ]

    ats_total = db.query(func.count(ATSResult.id)).scalar() or 0
    ats_scored = db.query(func.count(ATSResult.id)).filter(
        ATSResult.overall_score.isnot(None)
    ).scalar() or 0
    average_ats = db.query(func.avg(ATSResult.overall_score)).scalar()
    ats_scores = (
        db.query(ATSResult.overall_score)
        .filter(ATSResult.overall_score.isnot(None))
        .all()
    )
    buckets = [
        {"range": "0–20", "count": 0},
        {"range": "21–40", "count": 0},
        {"range": "41–60", "count": 0},
        {"range": "61–80", "count": 0},
        {"range": "81–100", "count": 0},
    ]
    for (score,) in ats_scores:
        numeric_score = float(score)
        bucket_index = min(max(int(numeric_score // 20), 0), 4)
        buckets[bucket_index]["count"] += 1

    blueprint_count = db.query(func.count(AssessmentBlueprint.id)).scalar() or 0
    published_blueprints = (
        db.query(func.count(AssessmentBlueprint.id))
        .filter(AssessmentBlueprint.status == "PUBLISHED")
        .scalar()
        or 0
    )
    invitation_count = db.query(func.count(AssessmentInvitation.id)).scalar() or 0
    submitted_attempts = (
        db.query(func.count(AssessmentAttempt.id))
        .filter(AssessmentAttempt.status == "SUBMITTED")
        .scalar()
        or 0
    )
    pending_reviews = (
        db.query(func.count(AssessmentResult.id))
        .filter(
            AssessmentResult.requires_hr_review.is_(True),
            AssessmentResult.review_status != "REVIEWED",
        )
        .scalar()
        or 0
    )
    reviewed_results = (
        db.query(func.count(AssessmentResult.id))
        .filter(AssessmentResult.review_status == "REVIEWED")
        .scalar()
        or 0
    )

    return {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "summary": {
            "total_jobs": int(total_jobs),
            "open_jobs": int(open_jobs),
            "total_applications": int(total_applications),
            "total_candidates": int(total_candidates),
            "ats_results": int(ats_total),
            "ats_scored": int(ats_scored),
            "average_ats_score": round(float(average_ats), 2) if average_ats is not None else None,
            "assessment_blueprints": int(blueprint_count),
            "published_assessments": int(published_blueprints),
            "assessment_invitations": int(invitation_count),
            "submitted_assessments": int(submitted_attempts),
            "pending_hr_reviews": int(pending_reviews),
            "reviewed_assessments": int(reviewed_results),
        },
        "application_status": application_status,
        "application_trend": application_trend,
        "top_jobs": top_jobs,
        "ats_distribution": buckets,
    }


@system_router.get("/capabilities")
def system_capabilities(
    _actor: User = Depends(require_roles(*REPORT_ROLES)),
):
    """Expose safe configuration state; never return secrets or credential values."""
    smtp_ready = bool(
        os.getenv("SMTP_HOST", "").strip()
        and os.getenv("SMTP_FROM", "").strip()
    )
    whatsapp_ready = all(
        os.getenv(key, "").strip()
        for key in (
            "WHATSAPP_ACCESS_TOKEN",
            "WHATSAPP_PHONE_NUMBER_ID",
            "WHATSAPP_TEMPLATE_NAME",
        )
    )
    gemini_ready = bool(
        os.getenv("GEMINI_API_KEY", "").strip()
        or os.getenv("GOOGLE_API_KEY", "").strip()
    )
    aws_basics_ready = bool(
        os.getenv("AWS_REGION", "").strip()
        and os.getenv("S3_BUCKET_NAME", "").strip()
    )

    features = [
        {
            "key": "recruitment",
            "label": "Jobs and candidate applications",
            "status": "AVAILABLE",
            "details": "Job publishing and public candidate application APIs are registered.",
        },
        {
            "key": "ats_screening",
            "label": "ATS screening integration",
            "status": "CONFIGURED" if aws_basics_ready else "NEEDS_CONFIGURATION",
            "details": "AWS region and resume bucket are configured." if aws_basics_ready else "Set AWS_REGION and S3_BUCKET_NAME. SQS, Lambda, IAM and deployed worker health must be verified separately.",
        },
        {
            "key": "assessment_workflow",
            "label": "Assessment workflow",
            "status": "AVAILABLE",
            "details": "Blueprints, invitations, candidate attempts, answer saving and HR review APIs are registered.",
        },
        {
            "key": "assessment_ai",
            "label": "AI question generation",
            "status": "CONFIGURED" if gemini_ready else "NEEDS_CONFIGURATION",
            "details": "A Gemini API key is available to the backend." if gemini_ready else "Set GEMINI_API_KEY or GOOGLE_API_KEY in the backend environment.",
        },
        {
            "key": "email_notifications",
            "label": "Email invitations",
            "status": "CONFIGURED" if smtp_ready else "NEEDS_CONFIGURATION",
            "details": "SMTP host and sender are configured." if smtp_ready else "Set SMTP_HOST and SMTP_FROM; add SMTP credentials when required by your relay.",
        },
        {
            "key": "whatsapp_notifications",
            "label": "WhatsApp invitations",
            "status": "CONFIGURED" if whatsapp_ready else "NEEDS_CONFIGURATION",
            "details": "WhatsApp credentials and template are configured." if whatsapp_ready else "Set the Meta WhatsApp token, phone number ID and approved template name.",
        },
        {
            "key": "analytics",
            "label": "Recruitment analytics",
            "status": "AVAILABLE",
            "details": "Metrics are calculated from persisted jobs, applications, ATS results and assessment records.",
        },
        {
            "key": "interview_scheduling",
            "label": "Interview scheduling and scorecards",
            "status": "NOT_IMPLEMENTED",
            "details": "No persisted interview scheduling API is currently registered.",
        },
        {
            "key": "proctoring",
            "label": "Live proctoring and event review",
            "status": "NOT_CONFIGURED",
            "details": "Webcam capture, screen monitoring, identity matching and proctoring event APIs are not enabled.",
        },
        {
            "key": "code_execution",
            "label": "Candidate code execution",
            "status": "NOT_CONFIGURED",
            "details": "Candidate code is stored as text; no isolated execution environment is configured.",
        },
    ]
    return {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "features": features,
    }
