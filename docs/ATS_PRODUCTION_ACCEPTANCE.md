# SYS-AI ATS production acceptance

## The production worker is event-driven

This repository has two different execution paths:

- **Local development:** `LocalATSWorkerSupervisor` starts a polling subprocess only when `APP_ENV=development` and `LOCAL_ATS_WORKER_ENABLED=true`. It is tied to the FastAPI lifespan and stops when that development API shuts down or reloads. It must use local PostgreSQL only.
- **Production:** private resume objects in S3 generate SQS messages. The SQS event-source mapping invokes `sys-ai-resume-processor` (the Lambda handler `lambda_function.lambda_handler`). Lambda is the production ATS consumer. It is not supposed to run as an idle, always-on process and it must not be launched from FastAPI.

The production flow is:

`Candidate upload → FastAPI → private S3 resume → SQS → Lambda/Gemini/deterministic Python scorer → S3 + DynamoDB result → signed FastAPI sync → PostgreSQL → HR/candidate status`

Therefore, restarting FastAPI must not stop Lambda from receiving SQS events. If the API is temporarily unavailable during result synchronization, the Lambda invocation must fail the SQS item so it can be retried.

Do not enable `LOCAL_ATS_WORKER_ENABLED` in staging or production. Do not run the local polling worker against a production database or alongside the S3/SQS/Lambda pipeline.

## Acceptance criteria and how to prove them

| # | Acceptance criterion | Implementation / proof |
|---|---|---|
| 1 | API restarts do not stop ATS processing | API and SQS-triggered Lambda are separate AWS services. During a controlled test, restart the API while an SQS item is pending; verify Lambda still runs and the result sync retries if the API is unavailable. |
| 2 | A crashed processor is recovered automatically | SQS visibility timeout must exceed six times the Lambda timeout. Event source mapping must be Enabled and include `ReportBatchItemFailures`. A failed message becomes eligible for retry after visibility timeout. |
| 3 | Queued applications are not silently discarded | Keep the original resume in private S3 and retain application state in PostgreSQL. Configure a source-queue redrive policy and a real DLQ. Alert on oldest-message age and DLQ depth. Use the documented stale-application requeue tool for controlled recovery. |
| 4 | Multiple applications are processed safely | SQS event-source mapping and Lambda concurrency provide event-driven parallelism. Set concurrency to respect Gemini quotas and database connection limits; run a controlled burst test before increasing it. |
| 5 | Duplicate delivery does not create duplicate ATS results | The Lambda uses a DynamoDB conditional idempotency claim and a result identity containing application, resume fingerprint, approved JD version/hash, scorer version and ATS configuration fingerprint. Replaying the same message must reuse the matching result. |
| 6 | Transient Gemini/AWS/API errors retry safely | Retryable failures return the affected SQS item in `batchItemFailures`. Permanent invalid-input or response-contract failures are recorded with safe stage/code metadata and acknowledged rather than retried forever. |
| 7 | HR sees processing state and outcome | PostgreSQL is the application-facing source of processing state and ATS result. Verify PENDING, PROCESSING, COMPLETED, MANUAL_REVIEW and safe failure states in the UI/API. |
| 8 | Operators are alerted about failures and queue buildup | Deploy the CloudWatch alarms in `infrastructure/ats-monitoring-alarms.yaml`. Confirm an SNS topic has a confirmed operator subscription. |
| 9 | API and processor releases remain compatible | Deploy FastAPI and Lambda with the same `SCORING_VERSION`. Test Lambda package import and backend tests before deployment. Do not reprocess historical applications until both sides are aligned. |
| 10 | Real workflow succeeds end to end | Upload a synthetic, selectable-text PDF through the candidate application flow. Verify S3 source object, SQS delivery, Lambda logs, S3 result, DynamoDB result, PostgreSQL sync and UI state. Then force a safe transient failure in a non-production environment and prove retry/DLQ recovery. |

## Production preflight

The preflight is read-only. It checks:

- AWS caller identity and S3 bucket access.
- Source SQS queue, redrive policy, actual DLQ existence and matching ARN.
- Queue visibility timeout (at least six times the Lambda timeout).
- Lambda state and last update status.
- Processing lease longer than the Lambda timeout.
- Enabled SQS event-source mapping with partial-batch failure reporting.
- Active DynamoDB idempotency table with `processing_id` as its partition key.
- Gemini and ATS sync secret metadata, without reading secret values.
- Four resource-specific CloudWatch alarms with SNS notification actions.
- Public API liveness and database readiness.

Run from `backend/` using credentials for the production AWS account:

```bash
python scripts/production_integration_preflight.py \
  --region ap-south-1 \
  --bucket "$S3_BUCKET_NAME" \
  --queue-url "$SQS_QUEUE_URL" \
  --function-name sys-ai-resume-processor \
  --api-url "$ATS_API_BASE_URL"
```

The caller needs read-only access to STS identity, S3 HeadBucket, SQS GetQueueAttributes/GetQueueUrl, Lambda GetFunctionConfiguration/ListEventSourceMappings, DynamoDB DescribeTable, Secrets Manager DescribeSecret and CloudWatch DescribeAlarms. The script does not deploy, change, or delete AWS resources.

A passing preflight verifies resource configuration and reachability from the machine running the script. It does **not** prove Lambda-to-API network reachability or a successful resume transaction. The synthetic end-to-end test in criterion 10 is mandatory.

## Deploy the monitoring alarms

The CloudFormation template creates only four CloudWatch alarms. It does not create, replace, or modify the S3 bucket, SQS queues, Lambda function, DynamoDB tables, API or SNS topic.

First create or select an SNS topic for production alerts and confirm its email/endpoint subscription. Then deploy:

```bash
aws cloudformation deploy \
  --region ap-south-1 \
  --template-file infrastructure/ats-monitoring-alarms.yaml \
  --stack-name sys-ai-ats-monitoring \
  --parameter-overrides \
    LambdaFunctionName=sys-ai-resume-processor \
    MainQueueName="$SQS_QUEUE_NAME" \
    DeadLetterQueueName="$ATS_DLQ_NAME" \
    NotificationTopicArn="$ATS_ALERTS_TOPIC_ARN"
```

The alarms cover Lambda Errors, Lambda Throttles, age of the oldest source-queue message (five minutes) and visible messages in the DLQ. Thresholds are starting operational defaults; tune them with the service owner after observing baseline load.

## Important retention and recovery rule

SQS is a delivery/retry buffer, not the long-term candidate record. Keep the resume in private S3 and the application/processing state in PostgreSQL according to the approved retention policy. SQS and DLQ retention are bounded; an application that must be reprocessed after queue retention expires must be re-enqueued from its durable application record and S3 resume object. Never rely on keeping a queue message for months or years.

## Local development commands

For local-only testing, the development worker may be started through FastAPI:

```bash
APP_ENV=development \
LOCAL_ATS_WORKER_ENABLED=true \
LOCAL_ATS_WORKER_INTERVAL_SECONDS=5 \
LOCAL_ATS_WORKER_BATCH_SIZE=10 \
PYTHONPATH=.. \
python -m uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

Use `Ctrl+C` for a normal shutdown. `Ctrl+Z` suspends the terminal job; it does not perform a graceful shutdown. Uvicorn reloads and API shutdowns stop the development child worker by design. This behaviour does not apply to the independent production SQS/Lambda consumer.
