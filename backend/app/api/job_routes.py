from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import require_role, require_roles
from app.db.session import get_db
from app.models.job import Job
from app.models.recruitment import Application
from app.models.user import User
from app.services.ats_scoring import is_hr_approved_config

router = APIRouter(prefix="/api/v1/jobs", tags=["Job Management"])


class JobCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=2, max_length=100)
    location: str | None = None
    employment_type: str | None = None
    experience_min: int | None = Field(default=None, ge=0)
    experience_max: int | None = Field(default=None, ge=0)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    description: str | None = None
    education: str | None = None
    skills: list[dict] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_ranges(self):
        if self.experience_min is not None and self.experience_max is not None and self.experience_max < self.experience_min:
            raise ValueError("experience_max must be greater than or equal to experience_min")
        if self.salary_min is not None and self.salary_max is not None and self.salary_max < self.salary_min:
            raise ValueError("salary_max must be greater than or equal to salary_min")
        return self


class JobUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=150)
    department: str | None = Field(default=None, min_length=2, max_length=100)


def serialize_job(job: Job, applications_count: int = 0) -> dict:
    return {
        "id": job.id,
        "job_id": job.id,
        "job_code": job.job_code,
        "title": job.title,
        "department": job.department,
        "location": job.location,
        "employment_type": job.employment_type,
        "experience_min": job.experience_min,
        "experience_max": job.experience_max,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "description": job.description,
        "education": job.education,
        "skills": job.skills or [],
        "status": job.status,
        "ats_config_approved": is_hr_approved_config(job.ats_config),
        "applications_count": int(applications_count or 0),
        "created_by": job.created_by,
        "created_at": job.created_at,
    }


@router.post("/")
def create_job(
    request: JobCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    try:
        job = Job(
            title=request.title.strip(),
            department=request.department.strip(),
            location=request.location.strip() if request.location else None,
            employment_type=request.employment_type,
            experience_min=request.experience_min,
            experience_max=request.experience_max,
            salary_min=request.salary_min,
            salary_max=request.salary_max,
            description=request.description.strip() if request.description else None,
            education=request.education.strip() if request.education else None,
            skills=request.skills,
            status="draft",
            created_by=current_user.id,
        )
        db.add(job)
        db.flush()
        job.job_code = f"JOB-{job.id:06d}"
        db.commit()
        db.refresh(job)
        return {"status": "success", "message": "Job created successfully", **serialize_job(job)}
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to create job")


@router.get("/")
def get_all_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter", "Interviewer", "Reviewer")),
):
    rows = (
        db.query(Job, func.count(Application.id).label("applications_count"))
        .outerjoin(Application, Application.job_id == Job.id)
        .group_by(Job.id)
        .order_by(Job.id.desc())
        .all()
    )
    return {
        "status": "success",
        "total_jobs": len(rows),
        "jobs": [
            serialize_job(job, applications_count)
            for job, applications_count in rows
        ],
    }


@router.delete("/{job_id}")
def delete_draft_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    """Delete an unused draft only; never remove published jobs or application history."""
    job = db.query(Job).filter(Job.id == job_id).with_for_update().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if (job.status or "").casefold() != "draft":
        raise HTTPException(status_code=409, detail="Only draft jobs can be deleted")

    application_count = (
        db.query(func.count(Application.id))
        .filter(Application.job_id == job_id)
        .scalar()
        or 0
    )
    if application_count:
        raise HTTPException(
            status_code=409,
            detail="This draft cannot be deleted because it already has applications. Close the job to preserve candidate history.",
        )

    try:
        db.delete(job)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This draft could not be deleted because related recruitment records still exist.",
        ) from exc

    return {
        "status": "success",
        "message": "Draft job deleted successfully",
        "job_id": job_id,
    }


@router.get("/open")
def get_public_open_jobs(db: Session = Depends(get_db)):
    """Return only public openings that have an explicitly HR-approved ATS config."""
    jobs = (
        db.query(Job)
        .filter(Job.status.ilike("open") | Job.status.ilike("published") | Job.status.ilike("active"))
        .order_by(Job.id.desc())
        .all()
    )
    eligible = [
        job for job in jobs
        if is_hr_approved_config(job.ats_config)
    ]
    return {
        "total_jobs": len(eligible),
        "jobs": [
            {
                "id": job.id,
                "job_id": job.id,
                "job_code": job.job_code,
                "title": job.title,
                "department": job.department,
                "location": job.location,
                "employment_type": job.employment_type,
                "description": job.description,
            }
            for job in eligible
        ],
    }


@router.post("/{job_id}/publish")
def publish_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    """Publish a draft only after its ATS configuration has explicit HR approval."""
    job = db.query(Job).filter(Job.id == job_id).with_for_update().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if (job.status or "").casefold() != "draft":
        raise HTTPException(status_code=409, detail="Only draft jobs can be published")
    if not is_hr_approved_config(job.ats_config):
        raise HTTPException(
            status_code=409,
            detail="Save and approve a valid ATS configuration before publishing this job.",
        )

    job.status = "open"
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to publish job") from exc

    db.refresh(job)
    return {
        "status": "success",
        "message": "Job published successfully",
        "job": serialize_job(job),
    }


@router.post("/{job_id}/close")
def close_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    """Close an active job without deleting applications or candidate history."""
    job = db.query(Job).filter(Job.id == job_id).with_for_update().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if (job.status or "").casefold() not in {"open", "active", "published"}:
        raise HTTPException(status_code=409, detail="Only an open job can be closed")
    job.status = "closed"
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to close job") from exc
    db.refresh(job)
    return {"status": "success", "message": "Job closed successfully", "job": serialize_job(job, db.query(func.count(Application.id)).filter(Application.job_id == job.id).scalar() or 0)}


@router.post("/{job_id}/reopen")
def reopen_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    """Reopen a closed job only while its ATS configuration remains approved."""
    job = db.query(Job).filter(Job.id == job_id).with_for_update().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if (job.status or "").casefold() != "closed":
        raise HTTPException(status_code=409, detail="Only a closed job can be reopened")
    if not is_hr_approved_config(job.ats_config):
        raise HTTPException(
            status_code=409,
            detail="Approve a valid ATS configuration before reopening this job.",
        )
    job.status = "open"
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Unable to reopen job") from exc
    db.refresh(job)
    return {"status": "success", "message": "Job reopened successfully", "job": serialize_job(job, db.query(func.count(Application.id)).filter(Application.job_id == job.id).scalar() or 0)}


@router.put("/{job_id}")
def update_job(
    job_id: int,
    request: JobUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "draft":
        raise HTTPException(status_code=400, detail="Only draft jobs can be edited")

    update_data = request.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="Provide at least one field to update")
    for field, value in update_data.items():
        if value is None or not value.strip():
            raise HTTPException(status_code=400, detail=f"{field} cannot be empty")
        setattr(job, field, value.strip())
    db.commit()
    db.refresh(job)
    return {"status": "success", "message": "Job updated successfully", **serialize_job(job)}
