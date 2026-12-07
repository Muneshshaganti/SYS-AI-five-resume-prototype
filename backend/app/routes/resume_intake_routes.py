
import uuid
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db.session import get_db
from app.models.user import User
from app.models.job import Job
from app.models.resume_batch import ResumeBatch
from app.models.candidate_application import CandidateApplication
from app.models.ats_screening_result import ATSScreeningResult
from app.core.auth import require_role

from app.services.s3_service import (
    validate_resume,
    upload_resume_to_s3,
    s3_client,
    S3_BUCKET_NAME,
)

from app.schemas.candidate_application import CandidateApplicationCreate


router = APIRouter(
    prefix="/api/v1/resume-intake",
    tags=["Resume Intake"],
)


# --------------------------------------------------
# 1. Get approved Job from PostgreSQL
# --------------------------------------------------

def get_approved_job(db: Session, job_id: int) -> Job:

    job = db.query(Job).filter(
        Job.id == job_id
    ).first()

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    if (job.status or "").strip().lower() != "approved":
        raise HTTPException(
            status_code=400,
            detail="This job is not approved for resume screening",
        )

    if not job.role_code or not job.role_code.strip():
        raise HTTPException(
            status_code=400,
            detail="Role code is missing for this job",
        )

    return job


# --------------------------------------------------
# 2. Create resume batch
# --------------------------------------------------

def create_batch(
    db: Session,
    role: str,
    user_id: int | None,
    total: int,
):

    batch = ResumeBatch(
        batch_reference=f"BATCH-{uuid.uuid4().hex[:12].upper()}",
        role=role,
        total_files=total,
        status="uploaded",
        created_by=user_id,
    )

    db.add(batch)
    db.flush()

    return batch


# --------------------------------------------------
# 3. Duplicate application check
# --------------------------------------------------

def check_duplicate(
    db: Session,
    email: str,
    role: str,
    file_hash: str,
):

    existing = db.query(CandidateApplication).filter(
        CandidateApplication.role == role,
        or_(
            CandidateApplication.email == email,
            CandidateApplication.resume_sha256 == file_hash,
        ),
    ).first()

    return existing


# --------------------------------------------------
# 4. Generate application reference
# --------------------------------------------------

def generate_application_reference():

    return f"APP-{uuid.uuid4().hex[:12].upper()}"


# --------------------------------------------------
# 5. Validate candidate details
# --------------------------------------------------

def validate_candidate_details(
    candidate_name: str,
    email: str,
    phone: str,
    role: str,
    consent: bool,
):

    try:
        return CandidateApplicationCreate(
            candidate_name=candidate_name,
            email=email,
            phone=phone,
            role=role,
            consent_obtained=consent,
        )

    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(),
        )


# --------------------------------------------------
# 6. Save candidate and upload resume
# --------------------------------------------------

async def save_candidate(
    db: Session,
    batch_id: int,
    job_id: int,
    role: str,
    candidate_name: str,
    email: str,
    phone: str,
    consent: bool,
    file: UploadFile,
    uploaded_keys: list,
):

    validated = await validate_resume(file)

    normalized_email = email.strip().lower()

    # Check duplicate before uploading to S3
    duplicate = check_duplicate(
        db,
        normalized_email,
        role,
        validated["file_hash"],
    )

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="Duplicate application or resume detected",
        )

    # Upload resume to S3
    # Format: resumes/{role_code}/{filename}
    s3_key = upload_resume_to_s3(
        content=validated["content"],
        role=role,
        extension=validated["extension"],
        mime_type=validated["mime_type"],
    )

    uploaded_keys.append(s3_key)

    now = datetime.utcnow()

    application = CandidateApplication(
        application_reference=generate_application_reference(),
        job_id=job_id,
        batch_id=batch_id,
        role=role,
        candidate_name=candidate_name.strip(),
        email=normalized_email,
        phone=phone.strip(),
        resume_s3_key=s3_key,
        resume_file_name=file.filename,
        resume_mime_type=validated["mime_type"],
        resume_file_size=validated["file_size"],
        resume_sha256=validated["file_hash"],
        consent_obtained=consent,
        consent_at=now if consent else None,
        status="uploaded",
    )

    db.add(application)
    db.flush()

    return application


# --------------------------------------------------
# 7. S3 cleanup helper
# --------------------------------------------------

def cleanup_uploaded_files(uploaded_keys: list):

    for key in uploaded_keys:

        try:
            s3_client.delete_object(
                Bucket=S3_BUCKET_NAME,
                Key=key,
            )

        except Exception:
            # Cleanup failure should not hide original error
            pass


# --------------------------------------------------
# 8. Single resume upload
# --------------------------------------------------

@router.post("/single")
async def upload_single_resume(

    job_id: int = Form(...),
    candidate_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    consent_obtained: bool = Form(...),
    resume: UploadFile = File(...),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_role("HR Admin")),
):

    # Fetch selected Job from PostgreSQL
    job = get_approved_job(db, job_id)

    # Automatically get role code
    role = job.role_code.strip().lower()

    candidate_data = validate_candidate_details(
        candidate_name,
        email,
        phone,
        role,
        consent_obtained,
    )

    uploaded_keys = []

    try:

        batch = create_batch(
            db,
            role,
            current_user.id,
            1,
        )

        application = await save_candidate(
            db=db,
            batch_id=batch.id,
            job_id=job.id,
            role=role,
            candidate_name=candidate_data.candidate_name,
            email=str(candidate_data.email),
            phone=candidate_data.phone,
            consent=candidate_data.consent_obtained,
            file=resume,
            uploaded_keys=uploaded_keys,
        )

        db.commit()

        return {
            "status": "success",
            "message": "Resume uploaded successfully",
            "job_id": job.id,
            "job_title": job.title,
            "batch_reference": batch.batch_reference,
            "application_reference": application.application_reference,
            "role": role,
            "candidate_name": application.candidate_name,
            "status_of_application": application.status,
            "resume_s3_key": application.resume_s3_key,
        }

    except Exception:
        db.rollback()
        cleanup_uploaded_files(uploaded_keys)
        raise


# --------------------------------------------------
# 9. Bulk resume upload
# --------------------------------------------------

@router.post("/bulk")
async def upload_bulk_resumes(

    job_id: int = Form(...),

    candidate_names: list[str] = Form(...),
    emails: list[str] = Form(...),
    phones: list[str] = Form(...),

    consents: list[bool] = Form(...),

    resumes: list[UploadFile] = File(...),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_role("HR Admin")),
):

    # Fetch selected approved Job
    job = get_approved_job(db, job_id)

    # Automatically get role code
    role = job.role_code.strip().lower()

    total = len(resumes)

    if total == 0:
        raise HTTPException(
            status_code=400,
            detail="Upload at least one resume",
        )

    if total > 25:
        raise HTTPException(
            status_code=400,
            detail="Maximum 25 resumes allowed per batch",
        )

    if not (
        len(candidate_names) == total
        and len(emails) == total
        and len(phones) == total
        and len(consents) == total
    ):
        raise HTTPException(
            status_code=400,
            detail="Candidate details and consent count must match resume count",
        )

    # Validate candidate details
    candidates = []

    for index in range(total):

        candidate_data = validate_candidate_details(
            candidate_names[index],
            emails[index],
            phones[index],
            role,
            consents[index],
        )

        candidates.append(candidate_data)

    uploaded_keys = []
    applications = []

    try:

        batch = create_batch(
            db,
            role,
            current_user.id,
            total,
        )

        for index, resume in enumerate(resumes):

            candidate_data = candidates[index]

            application = await save_candidate(
                db=db,
                batch_id=batch.id,
                job_id=job.id,
                role=role,
                candidate_name=candidate_data.candidate_name,
                email=str(candidate_data.email),
                phone=candidate_data.phone,
                consent=candidate_data.consent_obtained,
                file=resume,
                uploaded_keys=uploaded_keys,
            )

            applications.append(application)

        db.commit()

        return {
            "status": "success",
            "message": "Bulk resume upload completed",
            "job_id": job.id,
            "job_title": job.title,
            "batch_reference": batch.batch_reference,
            "role": role,
            "total_uploaded": len(applications),
            "applications": [
                {
                    "application_reference": item.application_reference,
                    "candidate_name": item.candidate_name,
                    "email": item.email,
                    "status": item.status,
                    "resume_s3_key": item.resume_s3_key,
                }
                for item in applications
            ],
        }

    except Exception:
        db.rollback()
        cleanup_uploaded_files(uploaded_keys)
        raise


# --------------------------------------------------
# 10. Public Candidate Application
# --------------------------------------------------

@router.post("/public/single")
async def submit_public_candidate_application(
    job_id: int = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    location: str = Form(...),
    experience: str = Form(""),
    identity_verification_consent: bool = Form(...),
    resume: UploadFile = File(...),
    photo: UploadFile = File(...),
    db: Session = Depends(get_db),
):

    # 1. Validate selected approved job
    job = get_approved_job(db, job_id)
    role = job.role_code.strip().lower()

    # 2. Validate consent
    if not identity_verification_consent:
        raise HTTPException(
            status_code=400,
            detail="Identity verification consent is required",
        )

    # 3. Combine first and last name
    full_name = f"{first_name.strip()} {last_name.strip()}"

    candidate_data = validate_candidate_details(
        full_name,
        email,
        phone,
        role,
        identity_verification_consent,
    )

    # 4. Validate photo format
    allowed_photo_types = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
    }

    photo_extension = allowed_photo_types.get(photo.content_type)

    if not photo_extension:
        raise HTTPException(
            status_code=400,
            detail="Photo must be JPG or PNG",
        )

    # 5. Validate photo size (5 MB)
    photo_content = await photo.read(5 * 1024 * 1024 + 1)

    if not photo_content:
        raise HTTPException(
            status_code=400,
            detail="Photo is empty",
        )

    if len(photo_content) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="Photo must not exceed 5 MB",
        )

    uploaded_keys = []

    try:
        # 6. Validate resume
        validated = await validate_resume(resume)

        normalized_email = str(candidate_data.email).strip().lower()

        # 7. Check duplicate
        duplicate = check_duplicate(
            db,
            normalized_email,
            role,
            validated["file_hash"],
        )

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="Duplicate application or resume detected",
            )

        # 8. Create candidate batch
        batch = create_batch(
            db=db,
            role=role,
            user_id=None,
            total=1,
        )

        # 9. Upload resume to S3
        resume_s3_key = upload_resume_to_s3(
            content=validated["content"],
            role=role,
            extension=validated["extension"],
            mime_type=validated["mime_type"],
        )

        uploaded_keys.append(resume_s3_key)

        # 10. Upload photo to S3
        photo_s3_key = (
            f"candidate-photos/{role}/{uuid.uuid4().hex}{photo_extension}"
        )

        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=photo_s3_key,
            Body=photo_content,
            ContentType=photo.content_type,
        )

        uploaded_keys.append(photo_s3_key)

        # 11. Save candidate application
        now = datetime.utcnow()

        application = CandidateApplication(
            application_reference=generate_application_reference(),
            job_id=job.id,
            batch_id=batch.id,
            role=role,

            candidate_name=candidate_data.candidate_name,
            email=normalized_email,
            phone=candidate_data.phone,
            location=location.strip(),
            experience=experience.strip() or None,

            resume_s3_key=resume_s3_key,
            resume_file_name=resume.filename or "resume",
            resume_mime_type=validated["mime_type"],
            resume_file_size=validated["file_size"],
            resume_sha256=validated["file_hash"],

            photo_s3_key=photo_s3_key,
            photo_file_name=photo.filename or "photo",
            photo_mime_type=photo.content_type,
            photo_file_size=len(photo_content),

            consent_obtained=True,
            consent_at=now,
            status="uploaded",
            processing_status="UPLOADED",
        )

        db.add(application)
        db.commit()
        db.refresh(application)

        return {
            "status": "success",
            "message": "Application submitted successfully",
            "job_id": job.id,
            "job_title": job.title,
            "application_reference": application.application_reference,
            "batch_reference": batch.batch_reference,
            "candidate_name": application.candidate_name,
            "email": application.email,
            "role": role,
            "application_status": application.status,
        }

    except Exception:
        db.rollback()
        cleanup_uploaded_files(uploaded_keys)
        raise


# --------------------------------------------------
# 11. Get all candidate applications for HR Dashboard
# --------------------------------------------------

@router.get("/candidates")
def get_all_candidates(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    try:
        candidates = (
            db.query(CandidateApplication)
            .order_by(CandidateApplication.created_at.desc())
            .all()
        )

        # Collect screening result IDs linked to applications
        result_ids = [
            candidate.screening_result_id
            for candidate in candidates
            if candidate.screening_result_id
        ]

        # Fetch all ATS results in one query
        screening_results = []

        if result_ids:
            screening_results = (
                db.query(ATSScreeningResult)
                .filter(ATSScreeningResult.id.in_(result_ids))
                .all()
            )

        # Map results by screening result ID
        results_by_id = {
            result.id: result
            for result in screening_results
        }

        candidate_data = []

        for candidate in candidates:

            screening_result = results_by_id.get(
                candidate.screening_result_id
            )

            candidate_data.append({
                "id": candidate.id,
                "application_id": candidate.id,
                "application_reference": candidate.application_reference,
                "full_name": candidate.candidate_name,
                "email": candidate.email,
                "phone": candidate.phone,
                "role": candidate.role,
                "job_id": candidate.job_id,
                "resume_s3_key": candidate.resume_s3_key,
                "screening_result_id": candidate.screening_result_id,
                "location": candidate.location,
                "experience": candidate.experience,
                "status": candidate.status,
                "processing_status": candidate.processing_status,
                "processing_error": candidate.processing_error,

                # ATS scoring details
                "ats_score": (
                    screening_result.final_score
                    if screening_result else None
                ),
                "screening_status": (
                    screening_result.screening_status
                    if screening_result else None
                ),
                "minimum_threshold": (
                    screening_result.minimum_threshold
                    if screening_result else None
                ),
                "requires_hr_review": (
                    screening_result.requires_hr_review
                    if screening_result else None
                ),
                "score_breakdown": (
                    screening_result.score_breakdown
                    if screening_result else None
                ),
                "matched_skills": (
                    screening_result.matched_skills
                    if screening_result else []
                ),
                "missing_skills": (
                    screening_result.missing_skills
                    if screening_result else []
                ),
                "ats_config_id": (
                    screening_result.ats_config_id
                    if screening_result else None
                ),
                "screening_created_at": (
                    screening_result.created_at.isoformat()
                    if screening_result and screening_result.created_at
                    else None
                ),

                "created_at": (
                    candidate.created_at.isoformat()
                    if candidate.created_at else None
                )
            })

        return {
            "status": "success",
            "total_candidates": len(candidates),
            "candidates": candidate_data
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Unable to retrieve candidates: {str(exc)}"
        )
