from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.job import Job
from app.models.recruitment import Application, ATSResult, Candidate
from app.models.user import User
from app.schemas.recruitment import ApplicationDecisionRequest, BulkDecisionRequest, CandidateApplicationSubmit


router = APIRouter(prefix="/api/v1/candidates", tags=["Candidate Management"])
HR_ROLES = ("HR Admin", "Recruiter", "Interviewer", "Reviewer")


def _latest_result_subquery(db: Session):
    return db.query(ATSResult.application_id, func.max(ATSResult.id).label("latest_id")).group_by(ATSResult.application_id).subquery()


def _latest_result(db: Session, application_id: int):
    return db.query(ATSResult).filter(ATSResult.application_id == application_id).order_by(ATSResult.id.desc()).first()


def _serialize_application(application: Application, job: Job, result: ATSResult | None):
    score = None if result is None else {
        "total_score": result.overall_score,
        "screening_status": result.screening_status,
        "coverage_weight_pct": result.coverage_weight_pct,
        "breakdown": result.category_scores,
        "matched_skills": result.matched_skills,
        "missing_skills": result.missing_skills,
        "evidence": result.evidence,
        "explanation": result.explanation,
    }
    return {
        "id": application.id,
        "job_id": job.id,
        "job_title": job.title,
        "job_code": job.job_code,
        "status": application.status,
        "processing_status": application.processing_status,
        "created_at": application.created_at,
        "ats_score": score,
    }


@router.post("/applications/submit", status_code=201)
def submit_application(payload: CandidateApplicationSubmit, db: Session = Depends(get_db)):
    """Public application intake. Resume file transfer is handled by the approved storage upload flow."""
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status.casefold() not in {"open", "published", "active"}:
        raise HTTPException(status_code=409, detail="This job is not accepting applications")

    email = str(payload.email).casefold()
    candidate = db.query(Candidate).filter(Candidate.email == email).first()
    if candidate is None:
        candidate = Candidate(full_name=payload.full_name.strip(), email=email, phone=payload.phone, location=payload.location)
        db.add(candidate)
        db.flush()
    else:
        candidate.full_name = payload.full_name.strip()
        if payload.phone is not None:
            candidate.phone = payload.phone
        if payload.location is not None:
            candidate.location = payload.location

    if db.query(Application).filter(Application.candidate_id == candidate.id, Application.job_id == job.id).first():
        raise HTTPException(status_code=409, detail="An application for this job already exists")
    application = Application(candidate_id=candidate.id, job_id=job.id, resume_file_name=payload.resume_file_name)
    db.add(application)
    db.commit()
    db.refresh(application)
    return {
        "message": "Application received. Resume upload and screening are separate processing steps.",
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
        .offset((page - 1) * page_size).limit(page_size).all()
    )
    return {
        "total": total, "page": page, "page_size": page_size,
        "applications": [
            {
                **_serialize_application(app, job, _latest_result(db, app.id)),
                "candidate": {"id": candidate.id, "full_name": candidate.full_name, "email": candidate.email, "phone": candidate.phone, "location": candidate.location},
            }
            for app, candidate, job in rows
        ],
    }


@router.get("/")
def list_candidates(
    search: str | None = None,
    job_id: int | None = Query(default=None, gt=0),
    status: str | None = None,
    sort_by: str = Query(default="created_at", pattern="^(created_at|name|score)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    latest = _latest_result_subquery(db)
    query = (
        db.query(Application, Candidate, Job, ATSResult)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(Job, Job.id == Application.job_id)
        .outerjoin(latest, latest.c.application_id == Application.id)
        .outerjoin(ATSResult, ATSResult.id == latest.c.latest_id)
    )
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(Candidate.full_name.ilike(term), Candidate.email.ilike(term), Candidate.phone.ilike(term), Candidate.location.ilike(term), Job.title.ilike(term)))
    if job_id is not None:
        query = query.filter(Application.job_id == job_id)
    if status:
        query = query.filter(Application.status == status.upper())
    order_column = Candidate.full_name if sort_by == "name" else ATSResult.overall_score if sort_by == "score" else Application.created_at
    order = order_column.asc().nullslast() if sort_order == "asc" else order_column.desc().nullslast()
    query = query.order_by(order, Application.id.desc())
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total, "page": page, "page_size": page_size,
        "candidates": [
            {
                "id": candidate.id, "application_id": application.id, "job_id": job.id,
                "job_title": job.title, "full_name": candidate.full_name, "email": candidate.email,
                "phone": candidate.phone, "location": candidate.location,
                "status": application.status, "processing_status": application.processing_status,
                "created_at": application.created_at,
                "ats_score": None if result is None else {
                    "total_score": result.overall_score, "screening_status": result.screening_status,
                    "coverage_weight_pct": result.coverage_weight_pct, "breakdown": result.category_scores,
                    "matched_skills": result.matched_skills, "missing_skills": result.missing_skills,
                    "evidence": result.evidence, "explanation": result.explanation,
                },
            }
            for application, candidate, job, result in rows
        ],
    }


@router.get("/{candidate_id}")
def get_candidate(candidate_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_roles(*HR_ROLES))):
    candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    applications = db.query(Application, Job).join(Job, Job.id == Application.job_id).filter(Application.candidate_id == candidate_id).order_by(Application.created_at.desc()).all()
    return {
        "id": candidate.id, "full_name": candidate.full_name, "email": candidate.email,
        "phone": candidate.phone, "location": candidate.location, "created_at": candidate.created_at,
        "applications": [_serialize_application(app, job, _latest_result(db, app.id)) for app, job in applications],
    }


@router.post("/applications/{application_id}/decision")
def update_application_decision(application_id: int, payload: ApplicationDecisionRequest, db: Session = Depends(get_db), current_user: User = Depends(require_roles("HR Admin", "Recruiter"))):
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    application.status = payload.decision
    db.commit()
    return {"application_id": application.id, "status": application.status, "reason": payload.reason, "updated_by": current_user.id}


@router.post("/applications/bulk-decision")
def bulk_update_application_decision(payload: BulkDecisionRequest, db: Session = Depends(get_db), current_user: User = Depends(require_roles("HR Admin", "Recruiter"))):
    rows = db.query(Application).filter(Application.id.in_(payload.application_ids)).all()
    if len(rows) != len(set(payload.application_ids)):
        raise HTTPException(status_code=404, detail="One or more applications were not found")
    for application in rows:
        application.status = payload.decision
    db.commit()
    return {"updated_count": len(rows), "status": payload.decision, "updated_by": current_user.id}
