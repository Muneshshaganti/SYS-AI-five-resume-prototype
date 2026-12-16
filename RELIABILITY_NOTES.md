# ATS Lambda packaging and deployment checklist

This checklist describes the existing S3 → SQS → Lambda workflow and its integration with the FastAPI recruitment API. Code changes in this branch do not deploy or modify AWS resources.

## Data flow and invariants

- Public application intake stores resume objects at `applications/{application_id}/resumes/{uuid}.{pdf|docx}`. Identity-reference photos use `applications/{application_id}/identity-photo/…` and must not be sent through ATS screening.
- S3 event notifications should cover the private application documents bucket. Lambda ignores identity-photo events, generated screening-result objects, and unlinked legacy uploads.
- Lambda calls the HTTPS `ATS_API_BASE_URL` internal context endpoint to load the PostgreSQL application, its HR-approved ATS config, and the pinned approved JD version. The API reads that exact approved version from the existing JD DynamoDB table.
- Gemini returns candidate evidence only. The shared deterministic service validates only positively weighted criteria against the approved JD and computes scores in Python. If a category is invalid but the remaining verified categories meet the HR evidence-coverage threshold, the system publishes a clearly provisional score over the verified weight and keeps the screening status at `MANUAL_REVIEW`. Invalid categories are excluded from the score and shown for HR verification. If verified coverage is below the configured threshold, no numeric score is published. All outcomes require human review. The current scorer version is `2.7.0`.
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

## Education evidence and scorer 2.6.0

- Education scoring uses source-validated resume excerpts. Recognized degree abbreviations (for example B.Des, B.Tech, B.Sc, M.Tech and MCA) may be mapped to a qualification band only when the abbreviation appears in a verbatim, validated resume excerpt.
- Composite minimum qualifications written as alternatives (for example "Any Graduate / Diploma / Degree") are interpreted as the lowest explicitly listed acceptable level, not the highest option.
- A valid resume excerpt whose qualification cannot be mapped is labelled `MANUAL_REVIEW`, not `INVALID_EVIDENCE`. A fabricated or unsupported excerpt remains `INVALID_EVIDENCE` and is excluded from the score.
- When verified evidence coverage meets the HR-approved threshold, the result includes a provisional score calculated over verified categories while retaining `MANUAL_REVIEW`. When coverage is below threshold, the overall score remains withheld.
- Scorer upgrades do not silently replace prior ATS results. Run the version-aware local reprocessor for local PostgreSQL or the production SQS backfill utility after deploying the matching API and Lambda packages.

## Gemini evidence profile and ATS scorer 2.6.0

- Gemini is instructed to extract all six categories even when one or more ATS weights are 0%: technical skills, employment history, education records, projects, earned certifications, and explicitly stated location.
- Experience positions and education records are persisted with verbatim excerpts. Relevant employment, internships, apprenticeships, contracts, freelance roles, and trainee roles count when their cited excerpts match the job requirements. Python calculates duration from month-level dates supported by that role's own excerpts; overlapping periods count once. Unrelated roles remain visible to HR but do not inflate relevant experience. Year-only dates remain pending rather than guessing months.
- Zero-weight categories remain in the extracted candidate profile and appear as `NOT_APPLICABLE` in scoring. They do not block approved-JD validation, evidence coverage, or score publication.
- Lambda sends `candidate_evidence` to the signed FastAPI result-sync endpoint. The PostgreSQL ATS result stores the extracted profile in its existing JSON evidence column, and Candidate Detail renders all six categories with source excerpts.
- API and Lambda must run the same `SCORING_VERSION` (`2.6.0`). Deploy the matching FastAPI version and Lambda package as a coordinated release. A local API at `127.0.0.1` on a developer Mac is not reachable from AWS Lambda; `ATS_API_BASE_URL` must be the deployed HTTPS API endpoint.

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


## ATS practical experience and location preferences (2.6.0)

- Fresher and internship profiles may use a practical-experience target in months instead of a full-time-years target. HR selects which role types qualify and whether experience is mandatory.
- Internship, apprenticeship, trainee, employment, freelance and contract experience is credited only when the role type and role relevance are supported by verbatim resume excerpts.
- Python calculates experience from cited month-level date ranges, merges overlapping periods once, and uses the lower bound of an explicitly cited duration range when dates are unavailable. Year-only dates remain pending for HR review.
- Unrelated roles remain visible to HR but do not inflate role-relevant experience. When practical experience is optional and no relevant role is evidenced, the Experience category is excluded from the applicable-weight denominator.
- Each application may include current location, preferred work locations and willingness to relocate. An unknown relocation answer remains pending HR confirmation; an explicit refusal with no location match scores zero. Remote roles exclude location scoring.
- The Candidate Detail view exposes the six category results, experience-type evidence and application work preferences. Human review remains required for all recommendations.

## Gemini semantic ATS and candidate summary (2.7.0)

- HR must approve the JD and a job-specific scoring configuration before applicants are screened. Every category with a positive weight needs an actual criterion; certifications require named credentials. Project scoring uses project requirements or the job's required skills as the relevance basis. HR's weight allocation is never silently changed.
- Gemini extracts all six resume categories and assesses each configured required skill, project requirement and qualifying experience role against the approved JD. Assessments are qualitative (`MATCH`, `PARTIAL`, `NO_MATCH`, `INSUFFICIENT_EVIDENCE`) and must cite verbatim resume excerpts. Gemini does not return a numeric ATS score or hiring recommendation.
- The resume parser verifies excerpts against the uploaded resume. The scorer also verifies that a project's or role's cited excerpts belong to that exact project or role. Missing role assessments stay pending; they are not silently counted as irrelevant.
- Python converts assessment levels to deterministic values (match = 100%, partial = 50%, no match = 0%) and applies the exact HR-approved weights. The total is based only on valid, applicable and assessed categories. A score is withheld when verified evidence coverage is below the configured threshold.
- Candidate Detail includes a capability summary: extracted skills, JD-matched and unevidenced requirements, scored strengths, employment/internship history, project descriptions, relevance assessments, reasons and cited excerpts.
- Status meanings: `STRONG_MATCH` means the verified score meets the HR strong-match threshold; `REVIEW_REQUIRED` means it falls between the HR minimum and strong thresholds; `BELOW_THRESHOLD` means it is below the HR minimum; `PENDING_EVIDENCE` means there is not enough verified evidence for a reliable score; `MANUAL_REVIEW` means a citation, date, qualification or other evidence needs human verification. Manual review is not a rejection or a judgement that the candidate is weak. All outcomes remain advisory; HR makes the final decision.
- API and Lambda must run the same `SCORING_VERSION` (`2.7.0`). Deploy the matching API and Lambda package together and reprocess existing applications after rollout so saved results use the new semantic assessment format.
