# SYS-AI Resume Screening Prototype

This repository contains two related workflows. They serve different purposes and should not be confused.

## 1. AWS resume-screening pipeline

The Lambda processor handles S3 upload events delivered through SQS:

```text
Resume upload to S3
       ↓
S3 event notification
       ↓
SQS queue
       ↓
AWS Lambda (lambda_function.lambda_handler)
       ↓
Role detection → approved JD lookup → resume text extraction
       ↓
Gemini evaluation
       ↓
S3 screening result + DynamoDB result/idempotency records
```

The processor supports PDF and DOCX text extraction. Scanned/image-only PDFs are not OCR-processed. AI scores are estimates for human review, not a validated ATS decision.

Before deployment, review [RELIABILITY_NOTES.md](RELIABILITY_NOTES.md) for DynamoDB key schema, IAM permissions, Lambda environment variables, queue/lease settings, role coverage, and validation requirements.

## 2. Local five-resume token/cost experiment

The `backend/` directory also contains a developer-run script for testing five selectable-text PDF resumes, measuring Gemini token usage, and producing local reports.

Follow [backend/README.md](backend/README.md) for the local setup and execution instructions. This experiment runs its analysis locally; it is not the AWS Lambda event-processing flow.

## Tests

The GitHub Actions workflow installs `backend/requirements_s3.txt` and runs the unit tests:

```bash
cd backend
python -m unittest discover -s tests -v
```

The tests mock AWS/Gemini boundaries where appropriate. Passing CI does not prove that the deployed AWS resources, IAM policies, Lambda configuration, credentials, or external API are correct.

## Job-description data

The seeding script currently includes Manual & Automation Testing, AI Tester, and DevOps Engineer Intern job descriptions. The Lambda recognizes Java Developer and UI/UX Designer prefixes too, but this repository does not supply their JD seed files. Confirm an approved JD exists in DynamoDB before processing those roles.

Run `seed_jds_to_dynamodb.py` only after the JD contents have been reviewed and approved by HR. The script writes them with `status=approved` and intentionally refuses to overwrite a differing existing record.

## Security and candidate data

- Never commit API keys, AWS credentials, `.env` files, candidate resumes, or generated reports.
- Use a least-privilege IAM role for Lambda; do not deploy with root credentials.
- Keep candidate data in approved storage locations and follow the organization's retention/access policies.
