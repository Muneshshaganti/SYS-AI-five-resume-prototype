"""HMAC authentication for the Lambda-to-API ATS integration."""

from __future__ import annotations

import hashlib
import hmac
import os
import time

from fastapi import Header, HTTPException, Request, status


MAX_CLOCK_SKEW_SECONDS = 300


def signature_for(secret: str, timestamp: str, method: str, path: str, body: bytes) -> str:
    body_hash = hashlib.sha256(body).hexdigest()
    message = "\n".join((timestamp, method.upper(), path, body_hash)).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


async def verify_internal_signature(
    request: Request,
    x_ats_timestamp: str | None = Header(default=None, alias="X-ATS-Timestamp"),
    x_ats_signature: str | None = Header(default=None, alias="X-ATS-Signature"),
) -> None:
    secret = os.getenv("ATS_SYNC_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Internal ATS synchronization is not configured.",
        )
    if not x_ats_timestamp or not x_ats_signature:
        raise HTTPException(status_code=401, detail="ATS integration signature is required.")
    try:
        request_time = int(x_ats_timestamp)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Invalid ATS signature timestamp.") from exc
    if abs(int(time.time()) - request_time) > MAX_CLOCK_SKEW_SECONDS:
        raise HTTPException(status_code=401, detail="ATS signature timestamp has expired.")

    body = await request.body()
    expected = signature_for(secret, x_ats_timestamp, request.method, request.url.path, body)
    if not hmac.compare_digest(expected, x_ats_signature):
        raise HTTPException(status_code=401, detail="Invalid ATS integration signature.")
