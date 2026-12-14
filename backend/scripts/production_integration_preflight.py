#!/usr/bin/env python3
"""Read-only production preflight for the S3 -> SQS -> Lambda -> HTTPS API pipeline."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


def valid_https_url(value: str) -> bool:
    parsed = urllib.parse.urlsplit(value or "")
    return parsed.scheme == "https" and bool(parsed.netloc) and not parsed.username and not parsed.password


def event_source_is_ready(mapping: dict) -> tuple[bool, str]:
    if mapping.get("State") != "Enabled":
        return False, "SQS event source mapping is not enabled."
    response_types = mapping.get("FunctionResponseTypes") or []
    if "ReportBatchItemFailures" not in response_types:
        return False, "ReportBatchItemFailures is not enabled."
    return True, "Enabled with partial-batch failure reporting."


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", default=os.getenv("AWS_REGION", "ap-south-1"))
    parser.add_argument("--bucket", default=os.getenv("S3_BUCKET_NAME", ""))
    parser.add_argument("--queue-url", default=os.getenv("SQS_QUEUE_URL", ""))
    parser.add_argument("--function-name", default=os.getenv("LAMBDA_FUNCTION_NAME", "sys-ai-resume-processor"))
    parser.add_argument("--api-url", default=os.getenv("ATS_API_BASE_URL", ""))
    parser.add_argument("--idempotency-table", default=os.getenv("IDEMPOTENCY_TABLE_NAME", "sys-ai-resume-idempotency"))
    parser.add_argument("--gemini-secret", default=os.getenv("GEMINI_SECRET_ID", "sys-ai/gemini-api-key"))
    parser.add_argument("--sync-secret", default=os.getenv("ATS_SYNC_SECRET_ID", "sys-ai/ats-sync-secret"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        import boto3
    except ImportError:
        print("FAIL boto3 is missing; install backend/requirements_s3.txt first.")
        return 2

    checks: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str):
        checks.append((name, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}")

    if not args.bucket or not args.queue_url or not args.api_url:
        record("arguments", False, "Set S3_BUCKET_NAME, SQS_QUEUE_URL and ATS_API_BASE_URL.")
        return 2
    if not valid_https_url(args.api_url):
        record("api_https", False, "ATS_API_BASE_URL must be an HTTPS URL.")
        return 2

    try:
        sts = boto3.client("sts", region_name=args.region)
        identity = sts.get_caller_identity()
        record("aws_identity", True, f"Account {identity.get('Account')}; caller identity verified.")
        s3 = boto3.client("s3", region_name=args.region)
        s3.head_bucket(Bucket=args.bucket)
        record("resume_bucket", True, f"Bucket {args.bucket} is reachable.")
        sqs = boto3.client("sqs", region_name=args.region)
        queue_attrs = sqs.get_queue_attributes(
            QueueUrl=args.queue_url,
            AttributeNames=["VisibilityTimeout", "RedrivePolicy", "QueueArn"],
        )["Attributes"]
        record("sqs_queue", True, f"Queue ARN {queue_attrs.get('QueueArn', 'not returned')}.")
        if not queue_attrs.get("RedrivePolicy"):
            record("sqs_dlq", False, "Queue has no redrive policy / dead-letter queue.")
        else:
            record("sqs_dlq", True, "A redrive policy is configured.")
        lam = boto3.client("lambda", region_name=args.region)
        function = lam.get_function_configuration(FunctionName=args.function_name)
        timeout = int(function.get("Timeout") or 0)
        visibility = int(queue_attrs.get("VisibilityTimeout") or 0)
        record(
            "sqs_visibility",
            visibility >= timeout * 6,
            f"Queue visibility {visibility}s; Lambda timeout {timeout}s; require at least {timeout * 6}s.",
        )
        mappings = lam.list_event_source_mappings(FunctionName=args.function_name).get("EventSourceMappings", [])
        queue_arn = queue_attrs.get("QueueArn")
        matched = [item for item in mappings if item.get("EventSourceArn") == queue_arn]
        if not matched:
            record("lambda_event_source", False, "No event source mapping connects this SQS queue to the Lambda function.")
        else:
            for mapping in matched:
                ok, detail = event_source_is_ready(mapping)
                record("lambda_event_source", ok, detail)
        dynamodb = boto3.client("dynamodb", region_name=args.region)
        table = dynamodb.describe_table(TableName=args.idempotency_table)["Table"]
        record("idempotency_table", table.get("TableStatus") == "ACTIVE", f"Table state is {table.get('TableStatus')}.")
        secrets = boto3.client("secretsmanager", region_name=args.region)
        for label, secret_id in (("gemini_secret", args.gemini_secret), ("ats_sync_secret", args.sync_secret)):
            secret_meta = secrets.describe_secret(SecretId=secret_id)
            record(label, not secret_meta.get("DeletedDate"), "Secret metadata is accessible; secret value was not read or displayed.")
    except Exception as exc:
        record("aws_resource_checks", False, f"AWS read-only verification failed: {type(exc).__name__}.")
        return 2

    for path in ("/api/v1/health", "/api/v1/health/ready"):
        url = args.api_url.rstrip("/") + path
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                content = json.loads(response.read().decode("utf-8"))
                ready = response.status == 200 and content.get("status") == "success"
                if path.endswith("/ready"):
                    ready = ready and content.get("database") == "connected"
                record(f"api_{path.rsplit('/', 1)[-1]}", ready, f"HTTP {response.status}; readiness response checked.")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            record(f"api_{path.rsplit('/', 1)[-1]}", False, f"API probe failed: {type(exc).__name__}.")

    print(f"\n{sum(1 for _, ok, _ in checks if ok)}/{len(checks)} checks passed.")
    print("This validates reachability from the machine running this script, not Lambda-to-API network access or a real resume transaction.")
    return 0 if all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
