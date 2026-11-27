# Lambda reliability changes and deployment checklist

This branch changes the resume-processing Lambda code. **Do not deploy until the prerequisites below are completed and verified.**

## Required infrastructure

- DynamoDB table `sys-ai-resume-idempotency` (partition key `resume_id`, String). The Lambda execution role needs GetItem, PutItem, UpdateItem.
- The Lambda role must also have the existing S3, JD table, result table, and Secrets Manager permissions.
- Configure S3 versioning if source object versions are intended to distinguish reuploads. S3 ETags are also included in the identity, but multipart ETags are not content hashes.
- Keep the SQS visibility timeout comfortably above the Lambda timeout and any retry window. Validate this with the actual timeout and workload.
- The processing lease (`PROCESSING_LEASE_SECONDS`) must exceed the Lambda timeout. If not, concurrent workers could reclaim work while the original is still active.

## Environment variables

- `IDEMPOTENCY_TABLE_NAME` (default: `sys-ai-resume-idempotency`)
- `PROCESSING_LEASE_SECONDS` (default: 900)
- `MAX_RESUME_BYTES` (default: 10 MiB)
- `MAX_PDF_PAGES` (default: 100)
- `GEMINI_RETRY_ATTEMPTS` (default: 3)

## Behavior changes

- Resume identity uses bucket, key, S3 version ID (when present), and event ETag.
- A DynamoDB conditional claim prevents simultaneous duplicate work and permits recovery after expired leases.
- A saved result is checked before JD retrieval and validated against its source identity.
- Transient Gemini failures receive bounded retries.
- PDF/DOCX size and page bounds are applied; scanned PDFs remain unsupported and are reported as text-extraction failures.
- AI scoring remains a decision-support estimate; human review is required.

## Operational caution

The idempotency table is new infrastructure and must be provisioned before deploying this code. Results-table writes and S3 writes are not a cross-service transaction; monitor and reconcile partial writes. Candidate same-role 60-day cooldown is an application/portal rule and is not implemented in this resume-processing Lambda.


## GitHub Actions maintenance

- CI uses the supported Node.js 24-compatible major releases of `actions/checkout` and `actions/setup-python` to avoid the Node.js 20 deprecation warning.
- Keep action versions reviewed and updated periodically; CI success validates unit tests, not live AWS integration.

## Known follow-up reliability work

- Processing leases currently have no heartbeat/renewal. Set the lease longer than the Lambda timeout and monitor processing duration; duplicate work may be possible if a lease expires while a worker is still running.
- Gemini transient retry classification currently uses exception-message matching. Prefer structured SDK/API status codes when the SDK exposes them.
- S3 result writes and DynamoDB writes are separate operations; reconcile partial writes and monitor inconsistent states.
- Validate the full S3 → SQS → Lambda → Gemini → S3/DynamoDB flow in a controlled AWS test before production rollout.
