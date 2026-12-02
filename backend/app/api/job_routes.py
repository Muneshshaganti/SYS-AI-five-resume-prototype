
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.core.auth import require_role
from app.db.session import get_db
from app.models.job import Job
from app.models.user import User

router = APIRouter(prefix="/api/v1/jobs", tags=["Job Management"])


class JobCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=2, max_length=100)
    location: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None

    experience_min: int | None = Field(default=None, ge=0)
    experience_max: int | None = Field(default=None, ge=0)

    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)

    description: str | None = None
    education: str | None = None

    skills: list[dict] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    required_certifications: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_ranges(self):
        if (
            self.experience_min is not None
            and self.experience_max is not None
            and self.experience_max < self.experience_min
        ):
            raise ValueError("experience_max must be greater than or equal to experience_min")

        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("salary_max must be greater than or equal to salary_min")

        return self


class JobUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=150)
    department: str | None = Field(default=None, min_length=2, max_length=100)
    location: str | None = None
    employment_type: str | None = None
    work_mode: str | None = None

    experience_min: int | None = Field(default=None, ge=0)
    experience_max: int | None = Field(default=None, ge=0)

    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)

    description: str | None = None
    education: str | None = None

    skills: list[dict] | None = None
    preferred_skills: list[str] | None = None
    required_certifications: list[str] | None = None
    responsibilities: list[str] | None = None

    @model_validator(mode="after")
    def validate_ranges(self):
        if (
            self.experience_min is not None
            and self.experience_max is not None
            and self.experience_max < self.experience_min
        ):
            raise ValueError("experience_max must be greater than or equal to experience_min")

        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("salary_max must be greater than or equal to salary_min")

        return self


def serialize_job(job: Job) -> dict:
    return {
        "id": job.id,
        "job_id": job.id,
        "job_code": job.job_code,
        "title": job.title,
        "department": job.department,
        "location": job.location,
        "employment_type": job.employment_type,
        "work_mode": job.work_mode,
        "experience_min": job.experience_min,
        "experience_max": job.experience_max,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "description": job.description,
        "education": job.education,
        "skills": job.skills or [],
        "preferred_skills": job.preferred_skills or [],
        "required_certifications": job.required_certifications or [],
        "responsibilities": job.responsibilities or [],
        "status": job.status,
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
            work_mode=request.work_mode,
            experience_min=request.experience_min,
            experience_max=request.experience_max,
            salary_min=request.salary_min,
            salary_max=request.salary_max,
            description=request.description.strip() if request.description else None,
            education=request.education.strip() if request.education else None,
            skills=request.skills,
            preferred_skills=request.preferred_skills,
            required_certifications=request.required_certifications,
            responsibilities=request.responsibilities,
            status="draft",
            created_by=current_user.id,
        )

        db.add(job)
        db.flush()

        job.job_code = f"JOB-{job.id:06d}"

        db.commit()
        db.refresh(job)

        return {
            "status": "success",
            "message": "Job created successfully",
            **serialize_job(job),
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create job",
        )


@router.get("/")
def get_all_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    jobs = db.query(Job).order_by(Job.id.desc()).all()

    return {
        "status": "success",
        "total_jobs": len(jobs),
        "jobs": [serialize_job(job) for job in jobs],
    }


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
        raise HTTPException(
            status_code=400,
            detail="Only draft jobs can be edited",
        )

    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update",
        )

    for field, value in update_data.items():
        if isinstance(value, str):
            if not value.strip():
                raise HTTPException(
                    status_code=400,
                    detail=f"{field} cannot be empty",
                )
            value = value.strip()

        setattr(job, field, value)

    try:
        db.commit()
        db.refresh(job)

        return {
            "status": "success",
            "message": "Job updated successfully",
            **serialize_job(job),
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update job",
        )
