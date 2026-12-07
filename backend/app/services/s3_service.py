
import os
import uuid
import hashlib
import json
import boto3

from botocore.exceptions import ClientError
from fastapi import UploadFile, HTTPException


# AWS configuration
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "sys-ai-resumes")
MAX_RESUME_SIZE = int(os.getenv("MAX_RESUME_SIZE_MB", "5")) * 1024 * 1024

# Candidate profile storage
PROFILE_PREFIX = "candidate-profiles/"

# Allowed file formats
ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
}

# S3 client uses the configured AWS credentials
s3_client = boto3.client(
    "s3",
    region_name=AWS_REGION
)


async def validate_resume(file: UploadFile):
    """Validate resume extension, MIME type, size and file signature."""

    filename = file.filename or ""
    extension = os.path.splitext(filename)[1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are allowed"
        )

    expected_mime = ALLOWED_EXTENSIONS[extension]

    if file.content_type != expected_mime:
        raise HTTPException(
            status_code=400,
            detail="Invalid MIME type"
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(content) > MAX_RESUME_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Resume size must not exceed 5 MB"
        )

    # Basic file signature validation
    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file"
        )

    if extension == ".docx" and not content.startswith(b"PK"):
        raise HTTPException(
            status_code=400,
            detail="Invalid DOCX file"
        )

    # SHA-256 fingerprint for duplicate detection
    file_hash = hashlib.sha256(content).hexdigest()

    await file.seek(0)

    return {
        "content": content,
        "file_hash": file_hash,
        "file_size": len(content),
        "mime_type": expected_mime,
        "extension": extension
    }


def upload_resume_to_s3(
    content: bytes,
    role: str,
    extension: str,
    mime_type: str
):
    """Upload resume to private S3 storage."""

    safe_role = role.strip().lower()

    if not safe_role or not all(
        char.isalnum() or char in "_-" for char in safe_role
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid role format"
        )

    file_name = f"{uuid.uuid4()}{extension}"
    s3_key = f"resumes/{safe_role}/{file_name}"

    try:
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=s3_key,
            Body=content,
            ContentType=mime_type,
            ServerSideEncryption="AES256"
        )

        return s3_key

    except ClientError:
        raise HTTPException(
            status_code=500,
            detail="Unable to upload resume to S3"
        )


def get_candidate_profile_from_s3(resume_s3_key: str):
    """
    Retrieve Gemini-extracted candidate profile from S3.

    The profile filename uses the same SHA-256 calculation
    implemented in Lambda.
    """

    if not resume_s3_key:
        raise HTTPException(
            status_code=400,
            detail="Resume S3 key is required"
        )

    # Must match Lambda's exact calculation:
    # identity = f"{bucket}/{resume_key}"
    identity = f"{S3_BUCKET_NAME}/{resume_s3_key}"

    profile_id = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()

    profile_s3_key = f"{PROFILE_PREFIX}{profile_id}.json"

    try:
        response = s3_client.get_object(
            Bucket=S3_BUCKET_NAME,
            Key=profile_s3_key
        )

        try:
            profile_data = json.loads(
                response["Body"].read().decode("utf-8")
            )
        finally:
            response["Body"].close()

        if profile_data.get("status") != "SUCCESS":
            raise HTTPException(
                status_code=422,
                detail="Candidate profile extraction was not successful"
            )

        if profile_data.get("source_key") != resume_s3_key:
            raise HTTPException(
                status_code=422,
                detail="Candidate profile does not match the resume"
            )

        candidate_profile = profile_data.get("profile")

        if not isinstance(candidate_profile, dict):
            raise HTTPException(
                status_code=422,
                detail="Invalid candidate profile structure"
            )

        print(
            f"Candidate profile retrieved successfully: {profile_s3_key}"
        )

        return candidate_profile

    except ClientError as exc:

        error_code = exc.response.get(
            "Error", {}
        ).get("Code", "")

        if error_code in ("NoSuchKey", "404", "NotFound"):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Candidate profile is not available yet. "
                    "Resume extraction may still be processing."
                )
            )

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve candidate profile from S3"
        )

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=422,
            detail="Candidate profile JSON is invalid"
        )
