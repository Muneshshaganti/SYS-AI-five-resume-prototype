# Lambda reliability and deployment checklist

This repository contains the S3 → SQS → Lambda resume-screening processor. **Review this checklist before deploying a changed Lambda package.** Code changes in this branch do not deploy or modify AWS resources.

## Required infrastructure

- DynamoDB table `sys-ai-resume-idempotency` with a String partition key named `processing_id`. The Lambda execution role needs `GetItem`, `PutItem`, and `UpdateItem`.
- The Lambda role must also have the required S3, JD table, results table, and Secrets Manager permissions.
- The configured secret (`GEMINI_SECRET_ID`, default `sys-ai/gemini-api-key`) must contain either the raw Gemini API key or JSON with `GEMINI_API_KEY` / `api_key`.
- Configure S3 versioning when source object versions should distinguish reuploads. ETags are also included in the processing identity, but multipart ETags are not content hashes.
- Keep the SQS visibility timeout compatible with the Lambda timeout and redrive policy. Verify these values together in the deployed environment; this code does not change queue settings.
- `PROCESSING_LEASE_SECONDS` must be longer than the configured Lambda timeout. The code default is 1,200 seconds, which is above Lambda's 900-second maximum. A worker killed before it releases its claim can remain blocked until the lease expires.

## Environment variables

- `AWS_REGION` (default: `ap-south-1`)
- `S3_BUCKET_NAME` (default: `sys-ai-resumes`)
- `JD_TABLE_NAME` (default: `sys-ai-jd-versions`)
- `RESULTS_TABLE_NAME` (default: `sys-ai-screening-results`)
- `IDEMPOTENCY_TABLE_NAME` (default: `sys-ai-resume-idempotency`)
- `GEMINI_SECRET_ID` (default: `sys-ai/gemini-api-key`)
- `GEMINI_MODEL` (default: `gemini-2.5-flash`)
- `RESULT_PREFIX` (default: `screening-results/`)
- `PROCESSING_LEASE_SECONDS` (default: `1200`)
- `MAX_RESUME_BYTES` (default: 10 MiB)
- `MAX_PDF_PAGES` (default: 100)
- `MAX_TEXT_CHARS` (default: 30,000)
- `GEMINI_RETRY_ATTEMPTS` (default: 3)

## Screening behavior

- Resume identity uses bucket, key, S3 version ID (when present), and event ETag.
- A DynamoDB conditional claim prevents simultaneous duplicate work and permits recovery after an expired or released claim.
- A previously saved result is checked before JD retrieval and validated against its source identity before reuse.
- Gemini retries are bounded and use structured HTTP/API status codes and recognized transport timeout/connection exceptions. Ordinary validation or configuration errors are not retried.
- PDF/DOCX size and page bounds are applied. Scanned/image-only PDFs are not OCR-processed and fail with a clear extraction error.
- Model scores are estimates for decision support, not validated ATS measurements. Every result requires human review.

## Job-description coverage

The Lambda role detector recognizes these role keys: `devops_engineer_intern`, `ai_tester_intern`, `manual_automation_testing_intern`, `java_developer_intern`, and `ui_ux_designer_intern`.

The repository seeding script currently supplies only the first three roles. The Java Developer and UI/UX Designer role detectors do not create or seed approved JDs. Before uploading those roles, confirm that a valid approved JD version already exists in DynamoDB. Otherwise, processing will fail with a missing-approved-JD error.

The JD seeding script writes records with `status=approved`. Run it only after the supplied JD text has been reviewed and approved by the authorized HR owner. It never overwrites a differing existing version.

## Operational cautions and validation

- S3 result writes and DynamoDB writes are separate operations, not one cross-service transaction. Monitor and reconcile partial writes.
- The processing lease has no heartbeat. Keep it longer than the Lambda timeout and review the SQS visibility timeout / redrive policy as one system.
- CI runs unit tests only. It does not verify IAM policies, deployed handler settings, network access, Gemini credentials, or live AWS integration.
- Validate the full S3 → SQS → Lambda → Gemini → S3/DynamoDB flow in a controlled test before production rollout.
- Candidate same-role 60-day cooldown is an application/portal rule; it is not implemented in this Lambda.
