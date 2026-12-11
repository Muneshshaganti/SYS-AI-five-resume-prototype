
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import require_role, require_roles
from app.db.session import get_db
from app.models.candidate_application import CandidateApplication
from app.models.job import Job
from app.models.user import User
from app.services.ats_scoring import is_hr_approved_config


router = APIRouter(prefix="/api/v1/jobs", tags=["Job Management"])


# ============================================================
# ROLE CODE GENERATION
# ============================================================

def generate_role_code(title: str) -> str:
    """Generate role code, e.g. AI Tester Intern -> ai_tester_intern."""
    role_code = re.sub(r"[^a-z0-9]+", "_", title.strip().lower())
    return role_code.strip("_")


# ============================================================
# REQUEST MODELS
# ============================================================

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
            raise ValueError(
                "experience_max must be greater than or equal to experience_min"
            )

        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError(
                "salary_max must be greater than or equal to salary_min"
            )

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
            raise ValueError(
                "experience_max must be greater than or equal to experience_min"
            )

        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError(
                "salary_max must be greater than or equal to salary_min"
            )

        return self


# ============================================================
# SERIALIZE JOB WITH APPLICANT COUNT
# ============================================================

def serialize_job(job: Job, applicant_count: int = 0) -> dict:
    return {
        "id": job.id,
        "job_id": job.id,
        "job_code": job.job_code,
        "role_code": job.role_code,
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
        "ats_config_approved": is_hr_approved_config(job.ats_config),
        "created_by": job.created_by,
        "created_at": job.created_at,
        "applicant_count": applicant_count,
        "applications_count": applicant_count,
    }


# ============================================================
# CREATE JOB
# ============================================================

@router.post("/")
def create_job(
    request: JobCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    try:
        role_code = generate_role_code(request.title)

        existing_job = (
            db.query(Job)
            .filter(Job.role_code == role_code)
            .first()
        )

        if existing_job:
            raise HTTPException(
                status_code=409,
                detail=f"A job already exists for role '{role_code}'.",
            )

        job = Job(
            title=request.title.strip(),
            role_code=role_code,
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

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A job with this role already exists.",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create job",
        )


# ============================================================
# GET ALL JOBS
# ============================================================

@router.get("/")
def get_all_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("HR Admin", "Recruiter", "Interviewer", "Reviewer")
    ),
):
    jobs = (
        db.query(
            Job,
            func.count(CandidateApplication.id).label("applicant_count"),
        )
        .outerjoin(
            CandidateApplication,
            CandidateApplication.job_id == Job.id,
        )
        .group_by(Job.id)
        .order_by(Job.id.desc())
        .all()
    )

    return {
        "status": "success",
        "total_jobs": len(jobs),
        "jobs": [
            serialize_job(job, applicant_count)
            for job, applicant_count in jobs
        ],
    }


# ============================================================
# GET PUBLIC APPROVED JOBS - YOUR EXISTING ENDPOINT
# ============================================================

@router.get("/public")
def get_public_jobs(
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(
            Job,
            func.count(CandidateApplication.id).label("applicant_count"),
        )
        .outerjoin(
            CandidateApplication,
            CandidateApplication.job_id == Job.id,
        )
        .filter(Job.status.ilike("approved"))
        .group_by(Job.id)
        .order_by(Job.id.desc())
        .all()
    )

    return {
        "status": "success",
        "total_jobs": len(jobs),
        "jobs": [
            serialize_job(job, applicant_count)
            for job, applicant_count in jobs
        ],
    }


# ============================================================
# GET PUBLIC OPEN JOBS - FRIEND'S ENDPOINT
# Requires explicitly HR-approved ATS configuration
# ============================================================

@router.get("/open")
def get_public_open_jobs(
    db: Session = Depends(get_db),
):
    """Return public openings with explicitly HR-approved ATS config."""

    jobs = (
        db.query(Job)
        .filter(
            Job.status.ilike("open")
            | Job.status.ilike("published")
            | Job.status.ilike("active")
        )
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


# ============================================================
# GET JOB BY ID
# ============================================================

@router.get("/{job_id}")
def get_job_by_id(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    result = (
        db.query(
            Job,
            func.count(CandidateApplication.id).label("applicant_count"),
        )
        .outerjoin(
            CandidateApplication,
            CandidateApplication.job_id == Job.id,
        )
        .filter(Job.id == job_id)
        .group_by(Job.id)
        .first()
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    job, applicant_count = result

    return {
        "status": "success",
        "job": serialize_job(job, applicant_count),
    }


# ============================================================
# PUBLISH JOB - FRIEND'S ENDPOINT
# ============================================================

@router.post("/{job_id}/publish")
def publish_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    """Publish a draft only after its ATS configuration has HR approval."""

    job = (
        db.query(Job)
        .filter(Job.id == job_id)
        .with_for_update()
        .first()
    )

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if (job.status or "").casefold() != "draft":
        raise HTTPException(
            status_code=409,
            detail="Only draft jobs can be published",
        )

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
        raise HTTPException(
            status_code=500,
            detail="Unable to publish job",
        ) from exc

    db.refresh(job)

    return {
        "status": "success",
        "message": "Job published successfully",
        "job": serialize_job(job),
    }


# ============================================================
# UPDATE JOB
# ============================================================

@router.put("/{job_id}")
def update_job(
    job_id: int,
    request: JobUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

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

    exp_min = update_data.get("experience_min", job.experience_min)
    exp_max = update_data.get("experience_max", job.experience_max)
    sal_min = update_data.get("salary_min", job.salary_min)
    sal_max = update_data.get("salary_max", job.salary_max)

    if exp_min is not None and exp_max is not None and exp_max < exp_min:
        raise HTTPException(
            status_code=400,
            detail="Maximum experience cannot be less than minimum experience",
        )

    if sal_min is not None and sal_max is not None and sal_max < sal_min:
        raise HTTPException(
            status_code=400,
            detail="Maximum salary cannot be less than minimum salary",
        )

    if update_data.get("title") is not None:
        new_role_code = generate_role_code(update_data["title"])

        existing_job = (
            db.query(Job)
            .filter(
                Job.role_code == new_role_code,
                Job.id != job_id,
            )
            .first()
        )

        if existing_job:
            raise HTTPException(
                status_code=409,
                detail="A job with this role already exists.",
            )

        update_data["role_code"] = new_role_code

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

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A job with this role already exists.",
        )

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update job",
        )


# ============================================================
# APPROVE JOB - EXISTING HR APPROVAL ENDPOINT
# ============================================================

@router.post("/{job_id}/approve")
def approve_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin")),
):
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    if job.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft jobs can be approved",
        )

    job.status = "approved"

    db.commit()
    db.refresh(job)

    applicant_count = (
        db.query(func.count(CandidateApplication.id))
        .filter(CandidateApplication.job_id == job.id)
        .scalar()
    )

    return {
        "status": "success",
        "message": "Job approved successfully",
        "job": serialize_job(job, applicant_count),
    }
