import csv
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.job import Job
from app.models.recruitment import Application, ApplicationEvent, ATSResult, Candidate
from app.models.user import User
from app.schemas.recruitment import ApplicationDecisionRequest, BulkDecisionRequest, CandidateApplicationSubmit


router = APIRouter(prefix="/api/v1/candidates", tags=["Candidate Management"])
HR_ROLES = ("HR Admin", "Recruiter", "Interviewer", "Reviewer")


def _latest_result_subquery():
    return (
        db_query_placeholder
    )


def _latest_result(db: Session, application_id: int):
    return (
        db.query(ATSResult)
        .filter(ATSResult.application_id == application_id)
        .order_by(ATSResult.id.desc())
        .first()
    )


def _serialize_result(result: ATSResult | None):
    if result is None:
        return None
    return {
        "id": result.id,
        "total_score": result.overall_score,
        "screening_status": result.screening_status,
        "coverage_weight_pct": result.coverage_weight_pct,
        "breakdown": result.category_scores,
        "matched_skills": result.matched_skills,
        "missing_skills": result.missing_skills,
        "evidence": result.evidence,
        "explanation": result.explanation,
        "scoring_version": result.scoring_version,
        "config_version": result.config_version,
        "created_at": result.created_at,
    }


def _serialize_application(application: Application, job: Job, include_history: bool = False, db: Session | None = None):
    result = _latest_result(db, application.id) if db is not None else None
    payload = {
        "id": application.id,
        "job_id": job.id,
        "job_title": job.title,
        "job_code": job.job_code,
        "job_status": job.status,
        "status": application.status,
        "processing_status": application.processing_status,
        "resume_file_name": application.resume_file_name,
        "resume_preview_available": False,
        "created_at": application.created_at,
        "updated_at": application.updated_at,
        "ats_score": _serialize_result(result),
    }
    if include_history and db is not None:
        payload["ats_history"] = [
            _serialize_result(item)
            for item in db.query(ATSResult)
            .filter(ATSResult.application_id == application.id)
            .order_by(ATSResult.created_at.desc(), ATSResult.id.desc())
            .all()
        ]
        payload["processing_history"] = [
            {
                "id": event.id,
                "event_type": event.event_type,
                "status": event.status,
                "message": event.message,
                "details": event.details,
                "created_at": event.created_at,
            }
            for event in db.query(ApplicationEvent)
            .filter(ApplicationEvent.application_id == application.id)
            .order_by(ApplicationEvent.created_at.asc(), ApplicationEvent.id.asc())
            .all()
        ]
    return payload


def _candidate_query(db: Session, search: str | None, job_id: int | None, status: str | None, screening_status: str | None):
    latest = (
        db.query(ATSResult.application_id, func.max(ATSResult.id).label("latest_id"))
        .group_by(ATSResult.application_id)
        .subquery()
    )
    query = (
        db.query(Application, Candidate, Job, ATSResult)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(Job, Job.id == Application.job_id)
        .outerjoin(latest, latest.c.application_id == Application.id)
        .outerjoin(ATSResult, ATSResult.id == latest.c.latest_id)
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(or_(
            Candidate.full_name.ilike(term),
            Candidate.email.ilike(term),
            Candidate.phone.ilike(term),
            Candidate.location.ilike(term),
            Job.title.ilike(term),
            Job.job_code.ilike(term),
        ))
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)
    if status:
        query = query.filter(Application.status == status.upper())
    if screening_status:
        query = query.filter(ATSResult.screening_status == screening_status.upper())
    return query


@router.post("/applications/submit", status_code=201)
def submit_application(payload: CandidateApplicationSubmit, db: Session = Depends(get_db)):
    """Public intake of application metadata; the actual resume upload uses the storage upload flow."""
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status.casefold() not in {"open", "published", "active"}:
        raise HTTPException(status_code=409, detail="This job is not accepting applications")

    email = str(payload.email).casefold()
    candidate = db.query(Candidate).filter(Candidate.email == email).first()
    if candidate is None:
        candidate = Candidate(
            full_name=payload.full_name.strip(),
            email=email,
            phone=payload.phone,
            location=payload.location,
        )
        db.add(candidate)
        db.flush()
    else:
        candidate.full_name = payload.full_name.strip()
        if payload.phone is not None:
            candidate.phone = payload.phone
        if payload.location is not None:
            candidate.location = payload.location

    existing = db.query(Application).filter(
        Application.candidate_id == candidate.id,
        Application.job_id == job.id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="An application for this job already exists")

    application = Application(
        candidate_id=candidate.id,
        job_id=job.id,
        resume_file_name=payload.resume_file_name,
    )
    db.add(application)
    db.flush()
    db.add(ApplicationEvent(
        application_id=application.id,
        event_type="APPLICATION_SUBMITTED",
        status=application.status,
        message="Candidate application received.",
        details={"resume_file_name_present": bool(payload.resume_file_name)},
    ))
    db.commit()
    db.refresh(application)
    return {
        "message": "Application received. Resume storage upload and screening run as separate steps.",
        "candidate_id": candidate.id,
        "application_id": application.id,
        "status": application.status,
        "processing_status": application.processing_status,
    }


@router.get("/applications")
def list_applications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    total = db.query(func.count(Application.id)).scalar() or 0
    rows = (
        db.query(Application, Candidate, Job)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(Job, Job.id == Application.job_id)
        .order_by(Application.created_at.desc(), Application.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "applications": [
            {
                **_serialize_application(application, job, db=db),
                "candidate": {
                    "id": candidate.id,
                    "full_name": candidate.full_name,
                    "email": candidate.email,
                    "phone": candidate.phone,
                    "location": candidate.location,
                },
            }
            for application, candidate, job in rows
        ],
    }


@router.get("/export.csv")
def export_candidates(
    search: str | None = None,
    job_id: int | None = Query(default=None, gt=0),
    status: str | None = None,
    screening_status: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    rows = _candidate_query(db, search, job_id, status, screening_status).order_by(Application.created_at.desc()).all()
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow([
        "Application ID", "Candidate ID", "Name", "Email", "Phone", "Location",
        "Job ID", "Job Title", "ATS Score", "Screening Status", "Application Status",
        "Processing Status", "Matched Skills", "Missing Skills",
    ])
    for application, candidate, job, result in rows:
        writer.writerow([
            application.id,
            candidate.id,
            candidate.full_name,
            candidate.email,
            candidate.phone or "",
            candidate.location or "",
            job.id,
            job.title,
            "" if result is None or result.overall_score is None else result.overall_score,
            "" if result is None else result.screening_status,
            application.status,
            application.processing_status,
            "; ".join(result.matched_skills or []) if result else "",
            "; ".join(result.missing_skills or []) if result else "",
        ])
    stream.seek(0)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="candidate-pipeline.csv"'},
    )


@router.get("/")
def list_candidates(
    search: str | None = None,
    job_id: int | None = Query(default=None, gt=0),
    status: str | None = None,
    screening_status: str | None = None,
    sort_by: str = Query(default="created_at", pattern="^(created_at|name|score)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    query = _candidate_query(db, search, job_id, status, screening_status)
    order_column = Candidate.full_name if sort_by == "name" else ATSResult.overall_score if sort_by == "score" else Application.created_at
    ordering = order_column.asc().nullslast() if sort_order == "asc" else order_column.desc().nullslast()
    query = query.order_by(ordering, Application.id.desc())
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "candidates": [
            {
                "id": candidate.id,
                "application_id": application.id,
                "job_id": job.id,
                "job_title": job.title,
                "job_code": job.job_code,
                "full_name": candidate.full_name,
                "email": candidate.email,
                "phone": candidate.phone,
                "location": candidate.location,
                "status": application.status,
                "processing_status": application.processing_status,
                "resume_file_name": application.resume_file_name,
                "resume_preview_available": False,
                "created_at": application.created_at,
                "ats_score": _serialize_result(result),
            }
            for application, candidate, job, result in rows
        ],
    }


@router.get("/{candidate_id}")
def get_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    applications = (
        db.query(Application, Job)
        .join(Job, Job.id == Application.job_id)
        .filter(Application.candidate_id == candidate_id)
        .order_by(Application.created_at.desc(), Application.id.desc())
        .all()
    )
    return {
        "id": candidate.id,
        "full_name": candidate.full_name,
        "email": candidate.email,
        "phone": candidate.phone,
        "location": candidate.location,
        "created_at": candidate.created_at,
        "applications": [
            _serialize_application(application, job, include_history=True, db=db)
            for application, job in applications
        ],
        "unavailable_sections": {
            "resume_preview": "A private S3 preview URL is not yet exposed by this API.",
            "assessment": "Assessment results are not yet persisted in the recruitment database.",
            "interviews": "Interview records are not yet persisted in the recruitment database.",
            "proctoring": "Proctoring review records are not yet connected to this candidate API.",
        },
    }


@router.post("/applications/{application_id}/decision")
def update_application_decision(
    application_id: int,
    payload: ApplicationDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter")),
):
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    previous_status = application.status
    application.status = payload.decision
    db.add(ApplicationEvent(
        application_id=application.id,
        event_type="HR_DECISION",
        status=payload.decision,
        message=f"Application status changed from {previous_status} to {payload.decision}.",
        actor_user_id=current_user.id,
        details={"previous_status": previous_status, "reason": payload.reason},
    ))
    db.commit()
    return {
        "application_id": application.id,
        "status": application.status,
        "reason": payload.reason,
        "updated_by": current_user.id,
    }


@router.post("/applications/bulk-decision")
def bulk_update_application_decision(
    payload: BulkDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter")),
):
    ids = list(set(payload.application_ids))
    rows = db.query(Application).filter(Application.id.in_(ids)).all()
    if len(rows) != len(ids):
        raise HTTPException(status_code=404, detail="One or more applications were not found")
    for application in rows:
        previous_status = application.status
        application.status = payload.decision
        db.add(ApplicationEvent(
            application_id=application.id,
            event_type="HR_DECISION",
            status=payload.decision,
            message=f"Application status changed from {previous_status} to {payload.decision}.",
            actor_user_id=current_user.id,
            details={"previous_status": previous_status, "reason": payload.reason},
        ))
    db.commit()
    return {"updated_count": len(rows), "status": payload.decision, "updated_by": current_user.id}
