
import uuid
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form
)
from pydantic import ValidationError
from sqlalchemy.orm import Session
from sqlalchemy import or_

from boto3.dynamodb.conditions import Key

from app.db.session import get_db
from app.models.user import User
from app.models.resume_batch import ResumeBatch
from app.models.candidate_application import CandidateApplication
from app.core.auth import require_role

from app.services.s3_service import (
    validate_resume,
    upload_resume_to_s3,
    s3_client,
    S3_BUCKET_NAME
)

from app.schemas.candidate_application import CandidateApplicationCreate

from jd_routes import jd_table, SUPPORTED_ROLES


router = APIRouter(
    prefix="/api/v1/resume-intake",
    tags=["Resume Intake"]
)


# --------------------------------------------------
# 1. Validate role and approved JD
# --------------------------------------------------

def validate_approved_role(role: str):

    print("DEBUG - Received role:", repr(role))
    print("DEBUG - Supported roles:", sorted(SUPPORTED_ROLES))

    role = role.strip().lower()

    print("DEBUG - Normalized role:", repr(role))
    print("DEBUG - Role matches:", role in SUPPORTED_ROLES)

    if role not in SUPPORTED_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported recruitment role: {repr(role)}"
        )

    try:
        response = jd_table.query(
            KeyConditionExpression=Key("PK").eq(f"ROLE#{role}")
        )

        items = response.get("Items", [])

        while "LastEvaluatedKey" in response:
            response = jd_table.query(
                KeyConditionExpression=Key("PK").eq(f"ROLE#{role}"),
                ExclusiveStartKey=response["LastEvaluatedKey"]
            )

            items.extend(response.get("Items", []))

        approved = [
            item for item in items
            if item.get("status") == "approved"
            and item.get("content")
        ]

        if not approved:
            raise HTTPException(
                status_code=400,
                detail="No approved JD exists for this role"
            )

        return role

    except HTTPException:
        raise

    except Exception as exc:
        print("DEBUG - JD validation error:", repr(exc))

        raise HTTPException(
            status_code=503,
            detail="Unable to verify approved JD"
        )


# --------------------------------------------------
# 2. Create resume batch
# --------------------------------------------------

def create_batch(
    db: Session,
    role: str,
    user_id: int,
    total: int
):

    batch = ResumeBatch(
        batch_reference=f"BATCH-{uuid.uuid4().hex[:12].upper()}",
        role=role,
        total_files=total,
        status="uploaded",
        created_by=user_id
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
    file_hash: str
):

    existing = db.query(CandidateApplication).filter(
        CandidateApplication.role == role,
        or_(
            CandidateApplication.email == email,
            CandidateApplication.resume_sha256 == file_hash
        )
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
    consent: bool
):

    try:
        return CandidateApplicationCreate(
            candidate_name=candidate_name,
            email=email,
            phone=phone,
            role=role,
            consent_obtained=consent
        )

    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors()
        )


# --------------------------------------------------
# 6. Save candidate and upload resume
# --------------------------------------------------

async def save_candidate(
    db: Session,
    batch_id: int,
    role: str,
    candidate_name: str,
    email: str,
    phone: str,
    consent: bool,
    file: UploadFile,
    uploaded_keys: list
):

    # Validate PDF/DOCX, MIME type, size and hash
    validated = await validate_resume(file)

    normalized_email = email.strip().lower()

    # Check duplicate before uploading to S3
    duplicate = check_duplicate(
        db,
        normalized_email,
        role,
        validated["file_hash"]
    )

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="Duplicate application or resume detected"
        )

    # Upload resume to S3
    s3_key = upload_resume_to_s3(
        content=validated["content"],
        role=role,
        extension=validated["extension"],
        mime_type=validated["mime_type"]
    )

    # Track immediately for cleanup if DB fails
    uploaded_keys.append(s3_key)

    now = datetime.utcnow()

    application = CandidateApplication(
        application_reference=generate_application_reference(),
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
        status="uploaded"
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
                Key=key
            )

        except Exception:
            # Cleanup failure should not hide original error
            pass


# --------------------------------------------------
# 8. Single resume upload
# --------------------------------------------------

@router.post("/single")
async def upload_single_resume(

    candidate_name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    role: str = Form(...),
    consent_obtained: bool = Form(...),
    resume: UploadFile = File(...),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_role("HR Admin"))
):

    role = validate_approved_role(role)

    candidate_data = validate_candidate_details(
        candidate_name,
        email,
        phone,
        role,
        consent_obtained
    )

    uploaded_keys = []

    try:

        batch = create_batch(
            db,
            role,
            current_user.id,
            1
        )

        application = await save_candidate(
            db=db,
            batch_id=batch.id,
            role=role,
            candidate_name=candidate_data.candidate_name,
            email=str(candidate_data.email),
            phone=candidate_data.phone,
            consent=candidate_data.consent_obtained,
            file=resume,
            uploaded_keys=uploaded_keys
        )

        db.commit()

        return {
            "status": "success",
            "message": "Resume uploaded successfully",
            "batch_reference": batch.batch_reference,
            "application_reference": application.application_reference,
            "role": role,
            "candidate_name": application.candidate_name,
            "status_of_application": application.status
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

    role: str = Form(...),

    candidate_names: list[str] = Form(...),
    emails: list[str] = Form(...),
    phones: list[str] = Form(...),

    # One consent value for each candidate
    consents: list[bool] = Form(...),

    resumes: list[UploadFile] = File(...),

    db: Session = Depends(get_db),

    current_user: User = Depends(require_role("HR Admin"))
):

    role = validate_approved_role(role)

    total = len(resumes)

    if total == 0:
        raise HTTPException(
            status_code=400,
            detail="Upload at least one resume"
        )

    if total > 25:
        raise HTTPException(
            status_code=400,
            detail="Maximum 25 resumes allowed per batch"
        )

    if not (
        len(candidate_names) == total
        and len(emails) == total
        and len(phones) == total
        and len(consents) == total
    ):
        raise HTTPException(
            status_code=400,
            detail="Candidate details and consent count must match resume count"
        )

    # Validate all candidate details before uploading
    candidates = []

    for index in range(total):

        candidate_data = validate_candidate_details(
            candidate_names[index],
            emails[index],
            phones[index],
            role,
            consents[index]
        )

        candidates.append(candidate_data)

    uploaded_keys = []
    applications = []

    try:

        batch = create_batch(
            db,
            role,
            current_user.id,
            total
        )

        for index, resume in enumerate(resumes):

            candidate_data = candidates[index]

            application = await save_candidate(
                db=db,
                batch_id=batch.id,
                role=role,
                candidate_name=candidate_data.candidate_name,
                email=str(candidate_data.email),
                phone=candidate_data.phone,
                consent=candidate_data.consent_obtained,
                file=resume,
                uploaded_keys=uploaded_keys
            )

            applications.append(application)

        db.commit()

        return {
            "status": "success",
            "message": "Bulk resume upload completed",
            "batch_reference": batch.batch_reference,
            "role": role,
            "total_uploaded": len(applications),
            "applications": [
                {
                    "application_reference": item.application_reference,
                    "candidate_name": item.candidate_name,
                    "email": item.email,
                    "status": item.status
                }
                for item in applications
            ]
        }

    except Exception:
        db.rollback()
        cleanup_uploaded_files(uploaded_keys)
        raise
