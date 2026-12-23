import csv
import hashlib
import logging
import re
import secrets
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from io import BytesIO, StringIO
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import EmailStr
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.job import Job
from app.models.recruitment import Application, ApplicationEvent, ATSResult, Candidate
from app.models.assessment import AssessmentInvitation
from app.models.user import User
from app.schemas.recruitment import ApplicationDecisionRequest, BulkDecisionRequest
from app.services import storage
from app.services.ats_scoring import SCORING_VERSION, is_hr_approved_config


router = APIRouter(prefix="/api/v1/candidates", tags=["Candidate Management"])
HR_ROLES = ("HR Admin", "Recruiter", "Interviewer", "Reviewer")
logger = logging.getLogger(__name__)


def _read_upload(upload: UploadFile, *, kind: str, maximum_bytes: int) -> tuple[str, str, bytes]:
    filename = Path(upload.filename or "").name
    suffix = Path(filename).suffix.casefold()
    allowed = {
        "resume": {".pdf", ".docx"},
        "photo": {".jpg", ".jpeg", ".png"},
    }[kind]
    if suffix not in allowed:
        raise HTTPException(status_code=415, detail=f"Unsupported {kind} file type.")
    content = upload.file.read(maximum_bytes + 1)
    if not content or len(content) > maximum_bytes:
        raise HTTPException(status_code=413, detail=f"{kind.title()} file is empty or exceeds the upload limit.")

    content_types = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
    }
    content_type = content_types[suffix]
    supplied_type = (upload.content_type or "").split(";", 1)[0].strip().casefold()
    if supplied_type and supplied_type != content_type:
        raise HTTPException(status_code=415, detail=f"The {kind} MIME type does not match its extension.")
    if suffix == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The uploaded resume is not a valid PDF file.")
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(BytesIO(content)) as archive:
                entries = archive.infolist()
                names = [entry.filename for entry in entries]
                if (
                    len(entries) > 500
                    or len(names) != len(set(names))
                    or "[Content_Types].xml" not in names
                    or "word/document.xml" not in names
                ):
                    raise ValueError("Invalid or excessive DOCX archive structure")
                total_uncompressed = 0
                for entry in entries:
                    if entry.flag_bits & 0x1:
                        raise ValueError("Encrypted DOCX archive entries are not supported")
                    if entry.file_size < 0 or entry.compress_size < 0:
                        raise ValueError("Invalid DOCX archive member size")
                    total_uncompressed += entry.file_size
                    if entry.file_size > 30 * 1024 * 1024:
                        raise ValueError("A DOCX archive member exceeds the extraction limit")
                    if (
                        entry.file_size > 1024 * 1024
                        and (entry.compress_size == 0 or entry.file_size / entry.compress_size > 1000)
                    ):
                        raise ValueError("DOCX compression ratio exceeds the safe limit")
                if total_uncompressed > 80 * 1024 * 1024:
                    raise ValueError("DOCX expanded archive size exceeds the extraction limit")
        except zipfile.BadZipFile as exc:
            raise HTTPException(status_code=415, detail="The uploaded resume is not a valid DOCX file.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=413, detail="The DOCX file is structurally invalid or exceeds safe extraction limits.") from exc
    if suffix in {".jpg", ".jpeg"} and not content.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=415, detail="The uploaded reference photo is not a valid JPEG file.")
    if suffix == ".png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=415, detail="The uploaded reference photo is not a valid PNG file.")
    display_name = re.sub(r"[^\w.() -]", "_", filename).strip(" .")[:255] or f"{kind}{suffix}"
    return display_name, content_type, content



def _latest_result(db: Session, application: Application, job: Job):
    """Return only the ATS result for this application's current inputs.

    Older scorer/config/JD/resume results remain available in history but are
    never presented as the active evaluation.
    """
    if job is None:
        return None
    config = job.ats_config or {}
    criteria = config.get("criteria") or {}
    if not application.resume_sha256 or not is_hr_approved_config(config):
        return None
    try:
        config_version = int(config["version"])
        jd_version_number = int(config["jd_version_number"])
        jd_role = criteria["jd_role"]
        jd_content_sha256 = config["jd_content_sha256"]
        if not jd_role or not jd_content_sha256:
            return None
    except (KeyError, TypeError, ValueError):
        return None
    return (
        db.query(ATSResult)
        .filter(
            ATSResult.application_id == application.id,
            ATSResult.resume_fingerprint == application.resume_sha256,
            ATSResult.scoring_version == SCORING_VERSION,
            ATSResult.config_version == config_version,
            ATSResult.config_fingerprint == config["fingerprint"],
            ATSResult.jd_role == jd_role,
            ATSResult.jd_version_number == jd_version_number,
            ATSResult.jd_content_sha256 == jd_content_sha256,
        )
        .order_by(ATSResult.id.desc())
        .first()
    )


def _csv_cell(value: object | None) -> str:
    """Keep untrusted text from being interpreted as a spreadsheet formula."""
    if value is None:
        return ""
    text = str(value)
    first_value = text.lstrip(" \t\r\n\ufeff")
    if first_value.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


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
        "candidate_evidence": result.evidence.get("candidate_evidence"),
        "job_fit_assessment": result.evidence.get("job_fit_assessment"),
        "evidence_validation_diagnostics": result.evidence.get("evidence_validation_diagnostics", []),
        "explanation": result.explanation,
        "scoring_version": result.scoring_version,
        "config_version": result.config_version,
        "applicable_weight_pct": result.applicable_weight_pct,
        "human_review_required": result.human_review_required,
        "evidence_based_reasoning": result.evidence.get("evidence_based_reasoning"),
        "jd_role": result.jd_role,
        "jd_version_number": result.jd_version_number,
        "created_at": result.created_at,
    }


def _serialize_application(application: Application, job: Job, include_history: bool = False, db: Session | None = None):
    result = _latest_result(db, application, job) if db is not None else None
    payload = {
        "id": application.id,
        "job_id": job.id,
        "job_title": job.title,
        "job_code": job.job_code,
        "job_status": job.status,
        "status": application.status,
        "processing_status": application.processing_status,
        "resume_file_name": application.resume_file_name,
        "resume_preview_available": bool(application.resume_s3_key),
        "candidate_reported_experience": application.candidate_reported_experience,
        "work_preferences": application.work_preferences,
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


def _candidate_query(
    db: Session,
    search: str | None,
    job_id: int | None,
    status: str | None,
    screening_status: str | None,
    processing_status: str | None = None,
):
    # Select the newest result matching the current resume and the
    # currently HR-approved scorer/config/JD identity. Stale evaluations stay
    # in history and cannot leak into active filters or score sorting.
    latest = (
        db.query(ATSResult.application_id, func.max(ATSResult.id).label("latest_id"))
        .join(Application, Application.id == ATSResult.application_id)
        .join(Job, Job.id == Application.job_id)
        .filter(
            ATSResult.resume_fingerprint == Application.resume_sha256,
            ATSResult.scoring_version == SCORING_VERSION,
            Job.ats_config["approval_status"].as_string() == "HR_APPROVED",
            ATSResult.config_version == Job.ats_config["version"].as_integer(),
            ATSResult.config_fingerprint == Job.ats_config["fingerprint"].as_string(),
            ATSResult.jd_role == Job.ats_config["criteria"]["jd_role"].as_string(),
            ATSResult.jd_version_number == Job.ats_config["jd_version_number"].as_integer(),
            ATSResult.jd_content_sha256 == Job.ats_config["jd_content_sha256"].as_string(),
        )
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
    if processing_status:
        query = query.filter(Application.processing_status == processing_status.upper())
    return query


@router.post("/applications/submit", status_code=201)
def submit_application(
    job_id: int = Form(gt=0),
    full_name: str = Form(min_length=2, max_length=150),
    email: EmailStr = Form(),
    phone: str = Form(min_length=5, max_length=40),
    location: str = Form(min_length=2, max_length=255),
    experience: str | None = Form(default=None, max_length=120),
    willing_to_relocate: bool | None = Form(default=None),
    preferred_locations: str | None = Form(default=None, max_length=2000),
    identity_verification_consent: bool = Form(),
    resume: UploadFile = File(),
    photo: UploadFile = File(),
    db: Session = Depends(get_db),
):
    """Create an application and store its documents privately before returning success."""
    if not full_name.strip() or not location.strip():
        raise HTTPException(status_code=422, detail="Name and location are required.")
    if not identity_verification_consent:
        raise HTTPException(status_code=422, detail="Identity-verification consent is required for this application flow.")
    resume_name, resume_type, resume_bytes = _read_upload(resume, kind="resume", maximum_bytes=10 * 1024 * 1024)
    photo_name, photo_type, photo_bytes = _read_upload(photo, kind="photo", maximum_bytes=5 * 1024 * 1024)
    resume_hash = hashlib.sha256(resume_bytes).hexdigest()
    uploaded_keys: list[str] = []

    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found.")
        if (job.status or "").casefold() not in {"open", "published", "active"}:
            raise HTTPException(status_code=409, detail="This job is not accepting applications.")
        config = job.ats_config or {}
        if not is_hr_approved_config(config):
            raise HTTPException(status_code=409, detail="This job is not ready to accept applications.")

        normalized_email = str(email).casefold()
        candidate = db.query(Candidate).filter(func.lower(Candidate.email) == normalized_email).first()
        if candidate is None:
            candidate = Candidate(
                full_name=full_name.strip(),
                email=normalized_email,
                phone=phone.strip(),
                location=location.strip(),
            )
            db.add(candidate)
            db.flush()
        # Public intake never overwrites an existing candidate profile.
        existing = db.query(Application).filter(
            Application.candidate_id == candidate.id,
            Application.job_id == job.id,
        ).first()
        if existing:
            raise HTTPException(status_code=409, detail="An application for this job already exists.")

        application = Application(
            candidate_id=candidate.id,
            job_id=job.id,
            resume_file_name=resume_name,
            candidate_reported_experience=experience.strip() if experience and experience.strip() else None,
            work_preferences={
                "current_location": location.strip(),
                "willing_to_relocate": willing_to_relocate,
                "preferred_locations": [
                    value.strip()
                    for value in re.split(r"[,;]", preferred_locations or "")
                    if value.strip()
                ][:20],
            },
            identity_verification_consented=True,
            identity_verification_consent_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db.add(application)
        db.flush()

        resume_key = f"applications/{application.id}/resumes/{uuid.uuid4().hex}{Path(resume_name).suffix.casefold()}"
        photo_key = f"applications/{application.id}/identity-photo/{uuid.uuid4().hex}{Path(photo_name).suffix.casefold()}"
        storage.put_private_object(
            resume_key,
            resume_bytes,
            resume_type,
            {"application-id": str(application.id), "job-id": str(job.id), "sha256": resume_hash, "document-kind": "resume"},
        )
        uploaded_keys.append(resume_key)
        storage.put_private_object(
            photo_key,
            photo_bytes,
            photo_type,
            {"application-id": str(application.id), "document-kind": "identity-reference"},
        )
        uploaded_keys.append(photo_key)
        application.resume_s3_key = resume_key
        application.resume_sha256 = resume_hash
        receipt_token = secrets.token_urlsafe(32)
        application.receipt_token_hash = hashlib.sha256(receipt_token.encode("utf-8")).hexdigest()
        application.receipt_token_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=30)
        application.identity_photo_s3_key = photo_key
        db.add(ApplicationEvent(
            application_id=application.id,
            event_type="APPLICATION_SUBMITTED",
            status=application.status,
            message="Candidate application and resume upload were recorded.",
            details={
                "resume_file_name": resume_name,
                "resume_sha256": resume_hash,
                "identity_verification_consented": True,
                "identity_reference_file_name": photo_name,
            },
        ))
        db.commit()
        db.refresh(application)
        return {
            "message": "Application and resume upload received.",
            "candidate_id": candidate.id,
            "application_id": application.id,
            "status": application.status,
            "processing_status": application.processing_status,
            "receipt_token": receipt_token,
        }
    except HTTPException:
        db.rollback()
        for key in uploaded_keys:
            try:
                storage.delete_private_object(key)
            except Exception:
                logger.warning("Failed to clean up an uncommitted application document.")
        raise
    except IntegrityError as exc:
        db.rollback()
        for key in uploaded_keys:
            try:
                storage.delete_private_object(key)
            except Exception:
                logger.warning("Failed to clean up an uncommitted application document.")
        raise HTTPException(status_code=409, detail="An application for this job already exists.") from exc
    except Exception as exc:
        db.rollback()
        for key in uploaded_keys:
            try:
                storage.delete_private_object(key)
            except Exception:
                logger.warning("Failed to clean up an uncommitted application document.")
        logger.exception("Candidate application upload failed.")
        raise HTTPException(status_code=503, detail="Application submission is temporarily unavailable.") from exc




@router.post("/applications/bulk-submit", status_code=201)
def bulk_submit_applications(
    job_id: int = Form(gt=0),
    full_names: list[str] = Form(...),
    emails: list[EmailStr] = Form(...),
    phones: list[str] = Form(...),
    locations: list[str] = Form(...),
    identity_verification_consents: list[bool] = Form(...),
    resumes: list[UploadFile] = File(...),
    experiences: list[str] | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("HR Admin", "Recruiter")),
):
    """Create HR-assisted applications through the same pipeline as public intake.

    All records are committed together. If any upload fails, database changes
    are rolled back and already-uploaded S3 objects are removed.
    """
    total = len(resumes)
    if total < 1:
        raise HTTPException(status_code=422, detail="Upload at least one resume.")
    if total > 25:
        raise HTTPException(status_code=422, detail="A bulk upload can contain at most 25 resumes.")

    expected_lengths = {
        "candidate names": len(full_names),
        "email addresses": len(emails),
        "phone numbers": len(phones),
        "locations": len(locations),
        "identity-verification consents": len(identity_verification_consents),
    }
    mismatches = [label for label, count in expected_lengths.items() if count != total]
    if mismatches:
        raise HTTPException(
            status_code=422,
            detail=f"Resume count must match the count of: {', '.join(mismatches)}.",
        )
    if experiences is not None and len(experiences) not in {0, total}:
        raise HTTPException(
            status_code=422,
            detail="Provide either no experience values or one experience value per resume.",
        )

    normalized_emails = [str(value).strip().casefold() for value in emails]
    if len(set(normalized_emails)) != total:
        raise HTTPException(status_code=409, detail="A candidate email can appear only once in a bulk upload.")

    candidate_details = []
    for index in range(total):
        full_name = full_names[index].strip()
        phone = phones[index].strip()
        location = locations[index].strip()
        experience = (experiences[index].strip() if experiences else "") or None
        if not 2 <= len(full_name) <= 150:
            raise HTTPException(status_code=422, detail=f"Candidate {index + 1} must have a name between 2 and 150 characters.")
        if not 5 <= len(phone) <= 40:
            raise HTTPException(status_code=422, detail=f"Candidate {index + 1} must have a phone number between 5 and 40 characters.")
        if not 2 <= len(location) <= 255:
            raise HTTPException(status_code=422, detail=f"Candidate {index + 1} must have a location between 2 and 255 characters.")
        if experience and len(experience) > 120:
            raise HTTPException(status_code=422, detail=f"Candidate {index + 1} experience must not exceed 120 characters.")
        if not identity_verification_consents[index]:
            raise HTTPException(
                status_code=422,
                detail=f"Identity-verification consent is required for candidate {index + 1}.",
            )
        candidate_details.append({
            "full_name": full_name,
            "email": normalized_emails[index],
            "phone": phone,
            "location": location,
            "experience": experience,
        })

    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if (job.status or "").casefold() not in {"open", "published", "active"}:
        raise HTTPException(status_code=409, detail="This job is not accepting applications.")
    if not is_hr_approved_config(job.ats_config or {}):
        raise HTTPException(status_code=409, detail="This job is not ready to accept applications.")

    prepared_uploads = []
    total_bytes = 0
    for index, upload in enumerate(resumes):
        filename, content_type, file_bytes = _read_upload(
            upload,
            kind="resume",
            maximum_bytes=10 * 1024 * 1024,
        )
        total_bytes += len(file_bytes)
        if total_bytes > 100 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="The combined bulk resume upload must not exceed 100 MB.")
        prepared_uploads.append({
            "filename": filename,
            "content_type": content_type,
            "content": file_bytes,
            "sha256": hashlib.sha256(file_bytes).hexdigest(),
        })

    uploaded_keys: list[str] = []
    created_applications = []
    try:
        for details, upload in zip(candidate_details, prepared_uploads):
            candidate = (
                db.query(Candidate)
                .filter(func.lower(Candidate.email) == details["email"])
                .first()
            )
            if candidate is None:
                candidate = Candidate(
                    full_name=details["full_name"],
                    email=details["email"],
                    phone=details["phone"],
                    location=details["location"],
                )
                db.add(candidate)
                db.flush()

            existing_application = (
                db.query(Application)
                .filter(
                    Application.candidate_id == candidate.id,
                    Application.job_id == job.id,
                )
                .first()
            )
            if existing_application:
                raise HTTPException(
                    status_code=409,
                    detail=f"An application for this job already exists for {details['email']}.",
                )

            application = Application(
                candidate_id=candidate.id,
                job_id=job.id,
                resume_file_name=upload["filename"],
                candidate_reported_experience=details["experience"],
                work_preferences={"current_location": details["location"]},
                identity_verification_consented=True,
                identity_verification_consent_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            db.add(application)
            db.flush()

            resume_key = (
                f"applications/{application.id}/resumes/"
                f"{uuid.uuid4().hex}{Path(upload['filename']).suffix.casefold()}"
            )
            storage.put_private_object(
                resume_key,
                upload["content"],
                upload["content_type"],
                {
                    "application-id": str(application.id),
                    "job-id": str(job.id),
                    "sha256": upload["sha256"],
                    "document-kind": "resume",
                    "intake-source": "hr-bulk-upload",
                },
            )
            uploaded_keys.append(resume_key)
            application.resume_s3_key = resume_key
            application.resume_sha256 = upload["sha256"]

            db.add(ApplicationEvent(
                application_id=application.id,
                event_type="APPLICATION_SUBMITTED",
                status=application.status,
                actor_user_id=current_user.id,
                message="HR recorded a candidate application and uploaded the resume.",
                details={
                    "resume_file_name": upload["filename"],
                    "resume_sha256": upload["sha256"],
                    "identity_verification_consented": True,
                    "intake_source": "HR_BULK_UPLOAD",
                },
            ))
            created_applications.append({
                "application_id": application.id,
                "candidate_id": candidate.id,
                "candidate_name": candidate.full_name,
                "email": candidate.email,
                "resume_file_name": upload["filename"],
                "processing_status": application.processing_status,
            })

        db.commit()
        return {
            "message": "Bulk candidate applications submitted successfully.",
            "job_id": job.id,
            "job_title": job.title,
            "total_submitted": len(created_applications),
            "applications": created_applications,
        }
    except HTTPException:
        db.rollback()
        for key in uploaded_keys:
            try:
                storage.delete_private_object(key)
            except Exception:
                logger.warning("Failed to clean up an uncommitted bulk resume upload.")
        raise
    except IntegrityError as exc:
        db.rollback()
        for key in uploaded_keys:
            try:
                storage.delete_private_object(key)
            except Exception:
                logger.warning("Failed to clean up an uncommitted bulk resume upload.")
        raise HTTPException(status_code=409, detail="A candidate application already exists.") from exc
    except Exception as exc:
        db.rollback()
        for key in uploaded_keys:
            try:
                storage.delete_private_object(key)
            except Exception:
                logger.warning("Failed to clean up an uncommitted bulk resume upload.")
        logger.exception("Bulk candidate application upload failed.")
        raise HTTPException(status_code=503, detail="Bulk application submission is temporarily unavailable.") from exc


@router.get("/applications/receipt")
def get_application_receipt(
    receipt_token: str = Header(..., alias="X-Application-Receipt"),
    db: Session = Depends(get_db),
):
    """Return only the application stages associated with a one-time receipt capability."""
    if not receipt_token or len(receipt_token) < 24 or len(receipt_token) > 256:
        raise HTTPException(status_code=404, detail="Application receipt not found.")
    token_hash = hashlib.sha256(receipt_token.encode("utf-8")).hexdigest()
    application = (
        db.query(Application)
        .filter(Application.receipt_token_hash == token_hash)
        .first()
    )
    if (
        not application
        or application.receipt_token_expires_at is None
        or application.receipt_token_expires_at <= datetime.now(timezone.utc).replace(tzinfo=None)
    ):
        raise HTTPException(status_code=404, detail="Application receipt not found or expired.")
    candidate = db.query(Candidate).filter(Candidate.id == application.candidate_id).first()
    job = db.query(Job).filter(Job.id == application.job_id).first()
    latest_ats = _latest_result(db, application, job)
    invitation = (
        db.query(AssessmentInvitation)
        .filter(AssessmentInvitation.application_id == application.id)
        .order_by(AssessmentInvitation.created_at.desc(), AssessmentInvitation.id.desc())
        .first()
    )
    attempt = None
    assessment_result_status = None
    if invitation:
        from app.models.assessment import AssessmentAttempt
        attempt = db.query(AssessmentAttempt).filter(AssessmentAttempt.invitation_id == invitation.id).first()
        if attempt and attempt.result:
            assessment_result_status = attempt.result.review_status
    return {
        "application_id": application.id,
        "candidate_name": candidate.full_name if candidate else None,
        "job_title": job.title if job else None,
        "application_status": application.status,
        "application_submitted_at": application.created_at,
        "ats_processing_status": application.processing_status,
        "ats_screening_status": latest_ats.screening_status if latest_ats else None,
        "assessment_invitation_status": invitation.status if invitation else "NOT_ISSUED",
        "assessment_expires_at": invitation.expires_at if invitation else None,
        "exam_attempt_status": attempt.status if attempt else "NOT_STARTED",
        "exam_submitted_at": attempt.submitted_at if attempt else None,
        "assessment_result_status": assessment_result_status,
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
    processing_status: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    rows = _candidate_query(db, search, job_id, status, screening_status, processing_status).order_by(Application.created_at.desc()).all()
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow([
        "Application ID", "Candidate ID", "Name", "Email", "Phone", "Location",
        "Job ID", "Job Title", "ATS Score", "Screening Status", "Application Status",
        "Processing Status", "Matched Skills", "Missing Skills",
    ])
    for application, candidate, job, result in rows:
        writer.writerow([
            _csv_cell(application.id),
            _csv_cell(candidate.id),
            _csv_cell(candidate.full_name),
            _csv_cell(candidate.email),
            _csv_cell(candidate.phone),
            _csv_cell(candidate.location),
            _csv_cell(job.id),
            _csv_cell(job.title),
            _csv_cell(None if result is None else result.overall_score),
            _csv_cell(None if result is None else result.screening_status),
            _csv_cell(application.status),
            _csv_cell(application.processing_status),
            _csv_cell("; ".join(result.matched_skills or []) if result else None),
            _csv_cell("; ".join(result.missing_skills or []) if result else None),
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
    processing_status: str | None = None,
    sort_by: str = Query(default="created_at", pattern="^(created_at|name|score)$"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    query = _candidate_query(db, search, job_id, status, screening_status, processing_status)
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
                "resume_preview_available": bool(application.resume_s3_key),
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
            "resume_preview": "Resume preview is available only through a short-lived HR-authorized link." if any(app.resume_s3_key for app, _ in applications) else "No resume has been uploaded for this candidate.",
            "assessment": "Assessment results are not yet persisted in the recruitment database.",
            "interviews": "Interview records are not yet persisted in the recruitment database.",
            "proctoring": "Proctoring review records are not yet connected to this candidate API.",
        },
    }


@router.get("/applications/{application_id}/resume-preview")
def get_resume_preview(
    application_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*HR_ROLES)),
):
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    expected_prefix = f"applications/{application.id}/resumes/"
    if not application.resume_s3_key or not application.resume_s3_key.startswith(expected_prefix):
        raise HTTPException(status_code=404, detail="No private resume is linked to this application.")
    try:
        url = storage.presigned_resume_url(application.resume_s3_key, application.resume_file_name or "resume")
    except Exception as exc:
        logger.exception("Secure resume preview URL generation failed for application %s", application.id)
        raise HTTPException(status_code=503, detail="Secure resume preview is temporarily unavailable.") from exc
    return {"application_id": application.id, "url": url, "expires_in_seconds": 300}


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
