# ATS Lambda packaging and deployment checklist

This checklist describes the existing S3 → SQS → Lambda workflow and its integration with the FastAPI recruitment API. Code changes in this branch do not deploy or modify AWS resources.

## Data flow and invariants

- Public application intake stores resume objects at `applications/{application_id}/resumes/{uuid}.{pdf|docx}`. Identity-reference photos use `applications/{application_id}/identity-photo/…` and must not be sent through ATS screening.
- S3 event notifications should cover the private application documents bucket. Lambda ignores identity-photo events, generated screening-result objects, and unlinked legacy uploads.
- Lambda calls the HTTPS `ATS_API_BASE_URL` internal context endpoint to load the PostgreSQL application, its HR-approved ATS config, and the pinned approved JD version. The API reads that exact approved version from the existing JD DynamoDB table.
- Gemini returns candidate evidence only. The shared deterministic service validates only positively weighted criteria against the approved JD and computes scores in Python. A score is withheld when active-weight evidence is incomplete or ambiguous; all outcomes require human review. The current scorer version is `2.3.0`.
- Results are written to private S3 and the existing role-specific results table, then synchronized to PostgreSQL through a timestamped HMAC request. A result identity includes application ID, resume SHA-256, JD role/version/hash, scorer version, and ATS configuration version/fingerprint.
- On retry, Lambda checks the S3 result for that exact identity, retries DynamoDB persistence and API synchronization, then acknowledges the message only after those writes succeed. SQS partial batch responses must be enabled so failed messages are retried individually.
- S3, DynamoDB, and PostgreSQL writes are separate operations. S3 result storage and DynamoDB storage are replayable; monitor and reconcile a prolonged API/database outage.

## Environment and secrets

Lambda requires:

- `AWS_REGION` (default `ap-south-1`)
- `S3_BUCKET_NAME` (the private candidate document bucket)
- `IDEMPOTENCY_TABLE_NAME` (default `sys-ai-resume-idempotency`)
- `GEMINI_SECRET_ID` (default `sys-ai/gemini-api-key`; raw key or JSON `GEMINI_API_KEY` / `api_key`)
- `ATS_API_BASE_URL` (private, reachable HTTPS FastAPI base URL)
- `ATS_SYNC_SECRET_ID` (default `sys-ai/ats-sync-secret`; raw secret or JSON `ATS_SYNC_SECRET` / `secret`, at least 32 characters)
- `GEMINI_MODEL` (default `gemini-2.5-flash`)
- `RESULT_PREFIX` (default `screening-results/`)
- `MAX_TEXT_CHARS` (default 30,000)
- `PROCESSING_LEASE_SECONDS` (default 960 seconds; longer than the maximum Lambda execution time)

FastAPI requires the same `ATS_SYNC_SECRET` value in its environment. Timestamped signatures expire after five minutes, so both hosts need synchronized clocks. Do not place either secret in source code, event payloads, or logs.

## Existing DynamoDB schemas

- `sys-ai-jd-versions`: partition key `PK`, sort key `SK`; items contain role, version, approval status, content, and content SHA-256.
- `sys-ai-resume-idempotency`: String partition key `processing_id`. Lambda uses conditional claims and state/lease attributes to prevent duplicate work and recover released or expired claims.
- Role-specific results tables retain the existing names: `sys-ai-java-results`, `sys-ai-devops-results`, `sys-ai-ai-tester-results`, `sys-ai-manual-automation-results`, and `sys-ai-ui-ux-results`. Each table must already exist with String partition key `resume_id`. Lambda only calls `PutItem`; it does not create or alter tables.

Confirm that these tables and their IAM policies exist before deployment. No AWS resource creation is performed by the package script.

## Required permissions

Lambda execution role needs narrowly scoped:

- S3 `GetObject` for application resume prefixes and `PutObject` for the screening-result prefix.
- DynamoDB `GetItem`, `PutItem`, and `UpdateItem` on the idempotency table; `PutItem` on the role-specific results tables.
- Secrets Manager `GetSecretValue` for the Gemini and ATS synchronization secrets. Add `kms:Decrypt` only if the secrets use a customer-managed key.
- Network access to the private HTTPS FastAPI endpoint and Gemini API.

The FastAPI role needs S3 `PutObject`, `DeleteObject` for failed-upload cleanup, and `GetObject` for presigned resume access; DynamoDB `GetItem`/`Query` on the JD-version table. Scope all permissions to the specific resources and prefixes.

## SQS and retry setup

- Configure the Lambda event source mapping for `ReportBatchItemFailures`.
- Set the queue visibility timeout longer than the Lambda timeout and configure an approved redrive policy/DLQ.
- Keep the processing lease longer than the maximum Lambda execution time. The lease has no heartbeat; a killed worker may block the same identity until expiry.
- Model/network errors, evidence validation failures, S3/DynamoDB writes, and API synchronization failures return the SQS message as failed. When reachable, the API records a safe failure stage/code in the application history; raw resume text and exception messages are not sent.
- Confirm S3 notification filters do not loop screening-result writes back into the queue. The handler also ignores keys under `RESULT_PREFIX`.

## Packaging

Run `scripts/package_lambda.sh` from any directory to create a ZIP under a fresh temporary directory. It installs `backend/requirements_s3.txt` using wheels selected for the configured Lambda CPython version and architecture, then copies the Lambda entry point, JD versioning helper, ATS schema, and shared Python scorer. Set `LAMBDA_PYTHON_VERSION` and `LAMBDA_ARCH` to match the live function configuration. The last recorded deployment snapshot (2026-11-27) was Python 3.14 on x86_64; always verify live settings before packaging. The ZIP remains outside the repository and is not deployed by the script.

Configure the Lambda handler as `lambda_function.lambda_handler`. For a ZIP above 50 MB, upload it to a private S3 bucket in the same Region and pass the bucket/key to `aws lambda update-function-code`; do not try to send a large package directly through the Lambda API.

## Gemini evidence profile and ATS scorer 2.3.0
- Fresher / Internship scoring supports a separate relevant-practical-experience target in months. Verified internships, apprenticeships, trainee roles, employment, freelance and contract roles can count when the HR-approved policy includes their type and resume excerpts support role relevance and duration.
- Duration is never inferred from date subtraction. For an explicit duration range such as 4–6 months, the scorer uses the lower bound. Overlapping roles are not added together; only the longest individually evidenced relevant record is credited.
- Fresher experience can be optional. When no qualifying practical role is listed, the Experience category is marked `NOT_APPLICABLE` and excluded from the scoring denominator rather than automatically receiving zero. HR can mark practical experience mandatory.
- Candidate application intake records current work location, preferred locations and an optional relocation answer. Location mismatches with no relocation answer remain pending HR confirmation; only an explicit no-relocation answer with no matching preferred location produces a zero. Remote jobs continue to exclude location scoring.
- The default Fresher / Internship profile is 35% skills, 15% relevant experience, 15% education, 25% projects, 5% certifications and 5% location. HR must review and approve the role-specific criteria and work-mode policy before publishing a job.

- Gemini is instructed to extract all six categories even when one or more ATS weights are 0%: technical skills, employment history, education records, projects, earned certifications, and explicitly stated location.
- Experience positions and education records are persisted with verbatim excerpts. Total years of experience are scored only when an explicit total-years figure has supporting evidence; employment dates alone are not converted into an estimated score.
- Zero-weight categories remain in the extracted candidate profile and appear as `NOT_APPLICABLE` in scoring. They do not block approved-JD validation, evidence coverage, or score publication.
- Lambda sends `candidate_evidence` to the signed FastAPI result-sync endpoint. The PostgreSQL ATS result stores the extracted profile in its existing JSON evidence column, and Candidate Detail renders all six categories with source excerpts.
- API and Lambda must run the same `SCORING_VERSION` (`2.3.0`). Deploy the matching FastAPI version and Lambda package as a coordinated release. A local API at `127.0.0.1` on a developer Mac is not reachable from AWS Lambda; `ATS_API_BASE_URL` must be the deployed HTTPS API endpoint.

## Operational limitations

- Scanned/image-only PDFs are not OCR-processed; processing fails without assigning a score.
- The FastAPI service must be privately reachable from Lambda over HTTPS. A database outage or unavailable network prevents PostgreSQL synchronization and leaves the SQS message retryable.
## Assessment workflow status in this branch

The assessment module now persists blueprints, sections, questions and question-version snapshots, invitations, attempts, answers, assessment results, and notification-delivery records in PostgreSQL through Alembic migrations. HR endpoints manage draft blueprints, generation/manual questions, publishing, invitations, retries/revocation and manual review. Candidate invitation, consent, attempt, autosave, submission and result endpoints are token-protected.

- Objective MCQ items are graded in the API. Subjective, scenario, situational, debugging and coding responses require HR review; candidate code is stored as text and is never executed by the API server.
- SMTP and Meta WhatsApp adapters return `NOT_CONFIGURED` when required credentials are missing. `ACCEPTED` means the provider accepted the request, not that the candidate received it. Provider webhook delivery confirmations are not implemented.
- Candidate application receipt capabilities are returned once to the applicant, stored as hashes, and expire after 30 days. Assessment invitation tokens are stored as hashes and are carried in URL fragments before being transferred to the candidate API header.
- This branch has not verified an actual SMTP/WhatsApp account, a live Gemini assessment-generation call, provider delivery webhooks, concurrent multi-worker load, or a full browser candidate session. Apply migrations and run the documented test suite in the isolated development environment before accepting the workflow.
- Proctoring, webcam identity matching, screen recording, and code execution remain `NOT_CONFIGURED`; the UI must not represent them as active.


- Validate IAM, existing table schemas, API routing/networking, secret configuration, SQS visibility/redrive settings, and one controlled end-to-end test before production rollout. This checklist does not indicate deployed AWS resources have been verified.
