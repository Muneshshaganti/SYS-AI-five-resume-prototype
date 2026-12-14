# Production capability integrations

This document describes the new integration adapters. Adding these adapters does not deploy infrastructure or configure live third-party accounts.

## 1. Verify S3 → SQS → Lambda → FastAPI

Run the read-only AWS and HTTPS preflight from the backend virtual environment:

    cd backend
    python scripts/production_integration_preflight.py \
      --region ap-south-1 \
      --bucket "$S3_BUCKET_NAME" \
      --queue-url "$SQS_QUEUE_URL" \
      --function-name sys-ai-resume-processor \
      --api-url "$ATS_API_BASE_URL"

The script checks the AWS caller identity, S3 bucket visibility, SQS redrive/DLQ policy, queue visibility against Lambda timeout, enabled SQS event-source mapping with ReportBatchItemFailures, DynamoDB idempotency table state, Secrets Manager metadata, and public FastAPI health/readiness endpoints. Secret values are not read or printed. The script never deploys or modifies resources.

A passing preflight is not proof that Lambda can reach FastAPI from its actual VPC/network. Complete a controlled synthetic resume test through the real S3 event path and verify the matching resume object, SQS message handling, Lambda logs, S3 result, DynamoDB result and PostgreSQL sync. Confirm failed-message retry and DLQ behavior as well. Keep ATS_SYNC_SECRET identical in the Lambda-loaded Secrets Manager secret and the FastAPI environment; do not put it in source control.

## 2. Email and WhatsApp delivery receipts

Invitation sends now include a per-delivery correlation reference. The API provides a normalized callback contract:

- POST /api/v1/webhooks/notification-delivery/email
- POST /api/v1/webhooks/notification-delivery/whatsapp

Sign the exact raw request body with HMAC-SHA256 and send X-Delivery-Signature: sha256=<hex>. Use EMAIL_DELIVERY_WEBHOOK_SECRET for email and WHATSAPP_DELIVERY_WEBHOOK_SECRET for WhatsApp. The JSON payload must contain event_id, status (SENT, DELIVERED, READ, FAILED or BOUNCED), occurred_at, and either delivery_reference or message_id. Event IDs are de-duplicated and the delivery status is updated using provider timestamps.

Meta WhatsApp also has native GET/POST callbacks at /api/v1/webhooks/meta/whatsapp. Configure WHATSAPP_WEBHOOK_VERIFY_TOKEN and WHATSAPP_APP_SECRET and register this callback in Meta. The POST handler validates X-Hub-Signature-256 against the exact raw body before recording status updates.

SMTP acceptance is not proof of delivery. The email adapter adds X-SysAI-Delivery-Reference to the outbound message; the SMTP relay or delivery provider must support a callback integration that forwards status using the normalized contract. Meta callbacks update WhatsApp deliveries directly. Do not place webhook secrets in browser code.

## 3. Consent-based browser telemetry

Assessment consent and optional browser telemetry consent are separate. Browser events are recorded only after the candidate opts in. The first release records tab visibility, window focus, fullscreen exit, copy/paste occurrence and online/offline changes. It does not read clipboard contents, record screen content, collect keystrokes, or capture webcam or microphone media.

Browser events are client-reported indicators and may be inaccurate or manipulated. They are not proof of misconduct and must not trigger automatic rejection. HR review actions are append-only records with reviewer identity, timestamp and required reason. Any future webcam, microphone or screen-recording feature requires a separate privacy/legal review, consent flow, notice, access control, secure storage and retention/deletion policy.

## 4. Isolated code execution

Candidate source code is never executed inside FastAPI. To enable Run code, configure CODE_EXECUTION_API_URL as an HTTPS Judge0-compatible endpoint, CODE_EXECUTION_API_KEY, and CODE_EXECUTION_LANGUAGE_IDS as a JSON map of approved language names to provider language IDs. The adapter sends resource constraints and has no local-execution fallback. It bounds source/input sizes and truncates returned output. Code execution remains ungraded; the candidate answer still requires human review.

Before production, verify that the external runner enforces process/container isolation, network egress restrictions, CPU/memory/time/process limits, tenant separation, output limits, provider-side retention and deletion. Candidate source code and standard input leave this application and are sent to the configured provider. Do not enable this feature until the service terms and isolation controls are approved.

## 5. Google Calendar

Calendar integration uses a Google service account with access to the selected calendar. Configure GOOGLE_CALENDAR_SERVICE_ACCOUNT_JSON, GOOGLE_CALENDAR_ID and, where needed, GOOGLE_CALENDAR_IMPERSONATED_USER using Workspace domain-wide delegation. The API creates, updates and cancels events and stores the provider event ID/status. A meeting link appears only when Google returns one. Local interview scheduling remains available if Calendar is not configured or fails.

Use a managed secret store for deployed service-account JSON. Never commit the credential or expose it to the frontend.

## 6. HR-approved combined final score

An HR Admin must create and approve a scoring policy defining ATS, assessment and interview percentages. The API enforces a 100% total, versions policies and records the create/approve actor and reason. Approving a new policy retires the previous approved policy.

The final score is withheld if any positively weighted component is missing or awaiting human review. ATS uses the latest numeric ATS result, assessment uses the HR-reviewed score or a permitted auto-graded percentage, and interview uses a completed interview with a submitted scorecard. No default weighting is imposed by the application. Review downstream hiring decisions when policy versions change.
