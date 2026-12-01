
import os
import uuid
import hashlib
import boto3

from botocore.exceptions import ClientError
from fastapi import UploadFile, HTTPException


# AWS configuration
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "sys-ai-resumes")
MAX_RESUME_SIZE = int(os.getenv("MAX_RESUME_SIZE_MB", "5")) * 1024 * 1024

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
