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


REQUIRED_ALARM_SUFFIXES = (
    "lambda-errors",
    "lambda-throttles",
    "queue-oldest-message",
    "dlq-visible-messages",
)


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


def lambda_configuration_is_ready(function: dict) -> tuple[bool, str]:
    state = function.get("State")
    update_status = function.get("LastUpdateStatus")
    if state != "Active":
        return False, f"Lambda function state is {state or 'unknown'}, expected Active."
    if update_status != "Successful":
        return False, f"Lambda last update status is {update_status or 'unknown'}, expected Successful."
    return True, "Lambda is Active and its latest update completed successfully."


def processing_lease_is_ready(function: dict, timeout_seconds: int) -> tuple[bool, str]:
    variables = (function.get("Environment") or {}).get("Variables") or {}
    raw_lease = variables.get("PROCESSING_LEASE_SECONDS", "960")
    try:
        lease_seconds = int(raw_lease)
    except (TypeError, ValueError):
        return False, "PROCESSING_LEASE_SECONDS must be an integer."
    if lease_seconds <= timeout_seconds:
        return False, (
            f"Processing lease {lease_seconds}s must exceed Lambda timeout "
            f"{timeout_seconds}s so a timed-out invocation can be reclaimed."
        )
    return True, f"Processing lease {lease_seconds}s exceeds Lambda timeout {timeout_seconds}s."


def parse_redrive_policy(value: str | dict | None) -> tuple[bool, str, dict | None]:
    if not value:
        return False, "Queue has no redrive policy / dead-letter queue.", None
    try:
        policy = json.loads(value) if isinstance(value, str) else value
    except (TypeError, ValueError):
        return False, "Queue redrive policy is not valid JSON.", None
    if not isinstance(policy, dict):
        return False, "Queue redrive policy must be a JSON object.", None
    target = policy.get("deadLetterTargetArn")
    try:
        max_receive_count = int(policy.get("maxReceiveCount", 0))
    except (TypeError, ValueError):
        max_receive_count = 0
    if not target:
        return False, "Queue redrive policy has no deadLetterTargetArn.", None
    if max_receive_count < 5:
        return False, f"maxReceiveCount is {max_receive_count}; configure at least 5 receives before DLQ redrive.", None
    return True, f"Dead-letter target configured with maxReceiveCount={max_receive_count}.", policy


def monitoring_alarms_are_ready(
    alarms: list[dict],
    prefix: str,
    *,
    function_name: str,
    queue_name: str,
    dlq_name: str,
) -> tuple[bool, str]:
    by_name = {item.get("AlarmName"): item for item in alarms}
    expected = {
        f"{prefix}lambda-errors": ("AWS/Lambda", "Errors", "FunctionName", function_name),
        f"{prefix}lambda-throttles": ("AWS/Lambda", "Throttles", "FunctionName", function_name),
        f"{prefix}queue-oldest-message": ("AWS/SQS", "ApproximateAgeOfOldestMessage", "QueueName", queue_name),
        f"{prefix}dlq-visible-messages": ("AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", dlq_name),
    }
    problems = []
    for alarm_name, (namespace, metric_name, dimension_name, dimension_value) in expected.items():
        alarm = by_name.get(alarm_name)
        if not alarm:
            problems.append(f"missing {alarm_name}")
            continue
        if alarm.get("Namespace") != namespace or alarm.get("MetricName") != metric_name:
            problems.append(f"{alarm_name} targets the wrong metric")
            continue
        dimensions = {item.get("Name"): item.get("Value") for item in alarm.get("Dimensions", [])}
        if dimensions.get(dimension_name) != dimension_value:
            problems.append(f"{alarm_name} targets the wrong resource")
            continue
        actions = alarm.get("AlarmActions") or []
        if not any(str(action).startswith("arn:aws:sns:") for action in actions):
            problems.append(f"{alarm_name} has no SNS notification action")
    if problems:
        return False, "; ".join(problems) + "."
    return True, "Lambda errors/throttles, queue age and DLQ depth alarms target the expected resources and notify SNS."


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
    parser.add_argument("--alarm-prefix", default=os.getenv("ATS_ALARM_PREFIX", "sys-ai-ats-"))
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
        account_id = identity.get("Account")
        record("aws_identity", True, f"Account {account_id}; caller identity verified.")

        s3 = boto3.client("s3", region_name=args.region)
        s3.head_bucket(Bucket=args.bucket)
        record("resume_bucket", True, f"Bucket {args.bucket} is reachable.")

        sqs = boto3.client("sqs", region_name=args.region)
        queue_attrs = sqs.get_queue_attributes(
            QueueUrl=args.queue_url,
            AttributeNames=["VisibilityTimeout", "RedrivePolicy", "QueueArn"],
        )["Attributes"]
        queue_arn = queue_attrs.get("QueueArn", "")
        queue_name = queue_arn.rsplit(":", 1)[-1] if queue_arn else ""
        record("sqs_queue", bool(queue_arn), f"Queue ARN {queue_arn or 'not returned'}.")

        redrive_ok, redrive_detail, redrive_policy = parse_redrive_policy(queue_attrs.get("RedrivePolicy"))
        record("sqs_redrive_policy", redrive_ok, redrive_detail)
        dlq_name = ""
        if redrive_ok and redrive_policy:
            dlq_arn = redrive_policy["deadLetterTargetArn"]
            arn_parts = dlq_arn.split(":")
            if (
                len(arn_parts) != 6
                or arn_parts[0] != "arn"
                or arn_parts[2] != "sqs"
                or arn_parts[3] != args.region
                or (account_id and arn_parts[4] != account_id)
            ):
                record("sqs_dlq", False, "Dead-letter queue ARN must belong to the configured account and Region.")
            else:
                dlq_name = arn_parts[5]
                try:
                    dlq_url = sqs.get_queue_url(QueueName=dlq_name)["QueueUrl"]
                    dlq_attrs = sqs.get_queue_attributes(
                        QueueUrl=dlq_url,
                        AttributeNames=["QueueArn"],
                    )["Attributes"]
                    dlq_matches = dlq_attrs.get("QueueArn") == dlq_arn
                    record("sqs_dlq", dlq_matches, "Dead-letter queue exists and matches the configured redrive target." if dlq_matches else "Resolved DLQ ARN does not match the redrive target.")
                except Exception as exc:
                    record("sqs_dlq", False, f"Dead-letter queue could not be verified: {type(exc).__name__}.")

        lam = boto3.client("lambda", region_name=args.region)
        function = lam.get_function_configuration(FunctionName=args.function_name)
        function_ok, function_detail = lambda_configuration_is_ready(function)
        record("lambda_state", function_ok, function_detail)
        timeout = int(function.get("Timeout") or 0)
        visibility = int(queue_attrs.get("VisibilityTimeout") or 0)
        record(
            "sqs_visibility",
            timeout > 0 and visibility >= timeout * 6,
            f"Queue visibility {visibility}s; Lambda timeout {timeout}s; require at least {timeout * 6}s.",
        )
        lease_ok, lease_detail = processing_lease_is_ready(function, timeout)
        record("processing_lease", lease_ok, lease_detail)

        mappings = lam.list_event_source_mappings(FunctionName=args.function_name).get("EventSourceMappings", [])
        matched = [item for item in mappings if item.get("EventSourceArn") == queue_arn]
        if not matched:
            record("lambda_event_source", False, "No event source mapping connects this SQS queue to the Lambda function.")
        else:
            for mapping in matched:
                ok, detail = event_source_is_ready(mapping)
                record("lambda_event_source", ok, detail)

        dynamodb = boto3.client("dynamodb", region_name=args.region)
        table = dynamodb.describe_table(TableName=args.idempotency_table)["Table"]
        table_active = table.get("TableStatus") == "ACTIVE"
        key_schema = table.get("KeySchema") or []
        key_ok = any(item.get("AttributeName") == "processing_id" and item.get("KeyType") == "HASH" for item in key_schema)
        record("idempotency_table", table_active and key_ok, f"Table state is {table.get('TableStatus')}; partition key processing_id {'present' if key_ok else 'missing'}.")

        secrets = boto3.client("secretsmanager", region_name=args.region)
        for label, secret_id in (("gemini_secret", args.gemini_secret), ("ats_sync_secret", args.sync_secret)):
            secret_meta = secrets.describe_secret(SecretId=secret_id)
            record(label, not secret_meta.get("DeletedDate"), "Secret metadata is accessible; secret value was not read or displayed.")

        cloudwatch = boto3.client("cloudwatch", region_name=args.region)
        alarms = cloudwatch.describe_alarms(AlarmNamePrefix=args.alarm_prefix).get("MetricAlarms", [])
        alarms_ok, alarms_detail = monitoring_alarms_are_ready(
            alarms,
            args.alarm_prefix,
            function_name=args.function_name,
            queue_name=queue_name,
            dlq_name=dlq_name,
        )
        record("cloudwatch_alarms", alarms_ok, alarms_detail)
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
