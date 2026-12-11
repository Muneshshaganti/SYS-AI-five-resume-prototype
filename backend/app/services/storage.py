"""Private S3 operations for candidate application documents."""

from __future__ import annotations

import os
from typing import Any

import boto3


def get_s3_client():
    """Create the SDK client lazily so API import and tests never resolve AWS credentials."""
    return boto3.client("s3", region_name=os.getenv("AWS_REGION", "ap-south-1"))


def get_candidate_bucket() -> str:
    bucket = os.getenv("S3_BUCKET_NAME", "").strip()
    if not bucket:
        raise RuntimeError("S3_BUCKET_NAME is not configured.")
    return bucket


def put_private_object(key: str, content: bytes, content_type: str, metadata: dict[str, str]) -> None:
    get_s3_client().put_object(
        Bucket=get_candidate_bucket(),
        Key=key,
        Body=content,
        ContentType=content_type,
        Metadata=metadata,
    )


def delete_private_object(key: str) -> None:
    get_s3_client().delete_object(Bucket=get_candidate_bucket(), Key=key)


def presigned_resume_url(key: str, filename: str, expires_in: int = 300) -> str:
    safe_name = filename.replace("\r", "").replace("\n", "").replace('"', "")
    return get_s3_client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": get_candidate_bucket(),
            "Key": key,
            "ResponseContentDisposition": f'inline; filename="{safe_name}"',
        },
        ExpiresIn=expires_in,
    )


def head_private_object(key: str) -> dict[str, Any]:
    return get_s3_client().head_object(Bucket=get_candidate_bucket(), Key=key)
