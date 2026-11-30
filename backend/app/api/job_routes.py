
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.db.session import get_db
from app.models.job import Job
from app.models.user import User
from app.core.auth import require_role


router = APIRouter(
    prefix="/api/v1/jobs",
    tags=["Job Management"]
)


class JobCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=2, max_length=100)


@router.post("/")
def create_job(
    request: JobCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    try:
        job = Job(
            title=request.title.strip(),
            department=request.department.strip(),
            status="draft",
            created_by=current_user.id
        )

        db.add(job)
        db.flush()

        job.job_code = f"JOB-{job.id:06d}"

        db.commit()
        db.refresh(job)

        return {
            "status": "success",
            "message": "Job created successfully",
            "job_id": job.id,
            "job_code": job.job_code,
            "title": job.title,
            "department": job.department,
            "status": job.status
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create job"
        )


@router.get("/")
def get_all_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    jobs = db.query(Job).order_by(Job.id.desc()).all()

    return {
        "status": "success",
        "total_jobs": len(jobs),
        "jobs": [
            {
                "job_id": job.id,
                "job_code": job.job_code,
                "title": job.title,
                "department": job.department,
                "status": job.status,
                "created_by": job.created_by,
                "created_at": job.created_at
            }
            for job in jobs
        ]
    }



class JobUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=150)
    department: str | None = Field(default=None, min_length=2, max_length=100)


@router.put("/{job_id}")
def update_job(
    job_id: int,
    request: JobUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    if job.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft jobs can be edited"
        )

    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update"
        )

    for field, value in update_data.items():
        if value is None or not value.strip():
            raise HTTPException(
                status_code=400,
                detail=f"{field} cannot be empty"
            )

        setattr(job, field, value.strip())

    db.commit()
    db.refresh(job)

    return {
        "status": "success",
        "message": "Job updated successfully",
        "job_id": job.id,
        "job_code": job.job_code,
        "title": job.title,
        "department": job.department,
        "status": job.status
    }
