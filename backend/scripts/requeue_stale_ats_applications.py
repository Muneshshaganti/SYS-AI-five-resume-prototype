"""Requeue applications whose latest ATS result was produced by an older scorer.

Run from an environment with network access to the production PostgreSQL database
and AWS SQS permissions. This utility never reads or modifies resume objects.
It sends the existing S3 object key through the normal S3-shaped SQS event so
the deployed Lambda worker performs extraction, deterministic scoring, S3 /
DynamoDB persistence and API synchronization.

Dry-run is the default. Pass --apply only after the API and Lambda have both
been deployed with the same SCORING_VERSION.

Example:
    APP_ENV=production python scripts/requeue_stale_ats_applications.py
    APP_ENV=production python scripts/requeue_stale_ats_applications.py --apply
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

import boto3
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
for root in (REPO_ROOT, BACKEND_DIR):
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

from app.db.session import SessionLocal  # noqa: E402
from app.models.recruitment import Application, ATSResult  # noqa: E402
from app.services.ats_scoring import SCORING_VERSION, is_hr_approved_config  # noqa: E402


def _find_stale_applications(db, application_ids: list[int] | None, limit: int):
    query = db.query(Application).order_by(Application.id.asc())
    if application_ids:
        query = query.filter(Application.id.in_(application_ids))
    applications = query.limit(limit).all()
    stale = []

    for application in applications:
        if (
            not application.resume_s3_key
            or not application.resume_sha256
            or application.processing_status == "PROCESSING"
            or application.job is None
        ):
            continue

        config = application.job.ats_config or {}
        if not is_hr_approved_config(config):
            continue

        try:
            config_version = int(config.get("version") or 0)
        except (TypeError, ValueError):
            continue
        if config_version < 1:
            continue

        identity_filter = (
            ATSResult.application_id == application.id,
            ATSResult.resume_fingerprint == application.resume_sha256,
            ATSResult.config_version == config_version,
            ATSResult.config_fingerprint == config.get("fingerprint"),
        )
        current_result = (
            db.query(ATSResult.id)
            .filter(*identity_filter, ATSResult.scoring_version == SCORING_VERSION)
            .first()
        )
        if current_result is not None:
            continue

        previous_result = (
            db.query(ATSResult)
            .filter(*identity_filter)
            .order_by(ATSResult.id.desc())
            .first()
        )
        # This is a version-upgrade backfill, not a replacement for the normal
        # new-application trigger. Only replay apps that already have a result
        # for this exact resume and approved configuration.
        if previous_result is None:
            continue

        stale.append({
            "application_id": application.id,
            "resume_s3_key": application.resume_s3_key,
            "previous_scoring_version": previous_result.scoring_version,
            "current_scoring_version": SCORING_VERSION,
        })

    return stale


def _s3_event_message(bucket: str, key: str) -> str:
    event = {
        "Records": [{
            "eventSource": "aws:s3",
            "eventName": "ObjectCreated:Reprocess",
            "eventTime": "2000-01-01T00:00:00.000Z",
            "s3": {
                "bucket": {"name": bucket},
                "object": {"key": quote_plus(key, safe="/")},
            },
        }],
    }
    return json.dumps(event, separators=(",", ":"), ensure_ascii=False)


def _enqueue_stale_applications(stale, queue_url: str, bucket: str, region: str) -> int:
    sqs = boto3.client("sqs", region_name=region)
    attributes = sqs.get_queue_attributes(
        QueueUrl=queue_url,
        AttributeNames=["FifoQueue"],
    ).get("Attributes", {})
    is_fifo = attributes.get("FifoQueue", "false").lower() == "true"
    sent = 0

    for item in stale:
        application_id = item["application_id"]
        resume_key = item["resume_s3_key"]
        kwargs = {
            "QueueUrl": queue_url,
            "MessageBody": _s3_event_message(bucket, resume_key),
        }
        if is_fifo:
            deduplication_id = hashlib.sha256(
                f"{application_id}:{resume_key}:{SCORING_VERSION}".encode("utf-8")
            ).hexdigest()
            kwargs["MessageGroupId"] = f"application-{application_id}"
            kwargs["MessageDeduplicationId"] = deduplication_id

        sqs.send_message(**kwargs)
        sent += 1
        print(f"Queued application {application_id} (previous scorer: {item['previous_scoring_version']}).")

    return sent


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Identify and safely requeue stale ATS results through the production SQS/Lambda pipeline."
    )
    parser.add_argument("--apply", action="store_true", help="Actually enqueue messages. Default is dry-run.")
    parser.add_argument("--application-id", type=int, action="append", dest="application_ids")
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--queue-url", default=os.getenv("RESUME_QUEUE_URL", ""))
    parser.add_argument("--bucket", default=os.getenv("S3_BUCKET_NAME", "sys-ai-resumes"))
    parser.add_argument("--region", default=os.getenv("AWS_REGION", "ap-south-1"))
    args = parser.parse_args()

    if not 1 <= args.limit <= 10000:
        parser.error("--limit must be between 1 and 10000.")
    if args.apply and not args.queue_url:
        parser.error("--queue-url or RESUME_QUEUE_URL is required with --apply.")

    environment = os.getenv("APP_ENV", "").strip().lower()
    if args.apply and environment != "production":
        parser.error("--apply is restricted to APP_ENV=production. Use the local reprocessor for development.")

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        parser.error("DATABASE_URL must be configured.")
    database_host = make_url(database_url).host
    if args.apply and database_host in {"localhost", "127.0.0.1"}:
        parser.error("Production SQS replay cannot be run against a local database.")

    db = SessionLocal()
    try:
        stale = _find_stale_applications(db, args.application_ids, args.limit)
    finally:
        db.close()

    print(f"Current scorer: {SCORING_VERSION}")
    print(f"Eligible stale applications: {len(stale)}")
    for item in stale:
        print(
            f"Application {item['application_id']}: "
            f"{item['previous_scoring_version']} -> {item['current_scoring_version']}"
        )

    if not stale:
        print("No applications require a scorer-version backfill.")
        return 0

    if not args.apply:
        print("DRY RUN ONLY. No SQS messages were sent and no resume files were modified.")
        print("After deploying the same scorer version to FastAPI and Lambda, rerun with --apply.")
        return 0

    sent = _enqueue_stale_applications(stale, args.queue_url, args.bucket, args.region)
    print(f"Successfully queued {sent} application(s) for normal Lambda screening.")
    print("Existing ATS result history is preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
