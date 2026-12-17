# SYS-AI Recruitment Platform

The repository contains the React recruitment portal, FastAPI API, PostgreSQL models and migrations, and the S3 → SQS → Lambda resume-processing workflow. The implementation remains in the existing application.

## ATS screening flow

HR controls the scoring mix per job. The six supported categories are technical skills, relevant experience, education, projects, certifications and location. HR can choose a preset or set any custom percentage distribution; the total must equal 100%, and the saved percentages are preserved exactly. A positive weight does not force HR to invent a category-specific mandatory requirement: when HR has not supplied a sub-criterion, Gemini assesses source-backed candidate profile evidence against the approved JD and Python applies the same configured weight using a deterministic profile-based assessment. Only a 0% weight disables that category. A missing certificate, skill, project or experience record is represented transparently and does not disappear from the denominator. Presets are starting points, not fixed scoring rules.

1. A candidate applies to a public open job with an explicitly HR-approved ATS configuration. The API stores a private resume at `applications/{application_id}/resumes/…` and stores identity-reference photos under a separate prefix.
2. S3 sends object-created events through SQS. Lambda processes only application resume keys; identity photos and unlinked legacy uploads are not screened.
3. Lambda retrieves the application, saved ATS configuration, and the approved JD version pinned to that configuration through the signed FastAPI integration.
4. Gemini extracts candidate details and verbatim resume evidence. The response schema rejects scores, rankings, recommendations, and unexpected fields. Evidence excerpts and experience figures are checked against the extracted resume text.
5. The shared Python scoring service calculates all six category results, weighted contributions, evidence coverage, and overall score from the exact HR-approved weights. Explicit HR criteria take precedence; categories without named sub-criteria use evidence-backed profile assessment against the approved JD. A readable resume with no evidence for a weighted category receives 0 points for that category; missing or ambiguous source evidence is routed to HR review. Every outcome requires HR review.
6. Lambda stores the result JSON in private S3 and the existing role-specific DynamoDB results table, then synchronizes it to PostgreSQL over a timestamped HMAC-authenticated API call. Results are idempotent across retries and scoring/configuration/JD changes.

The decision boundary is strict: Gemini understands and classifies candidate evidence; Python validates the cited resume excerpts and computes the weighted ATS score; HR alone makes the final recruitment decision. ATS processing never changes the application hiring status or issues a hiring recommendation. Only the HR decision endpoints can change that status.

The scorer handles PDF and DOCX text. Scanned/image-only PDFs require a separately configured OCR workflow and currently fail without a score.

Review [RELIABILITY_NOTES.md](RELIABILITY_NOTES.md) before packaging or deploying Lambda. This branch does not deploy or change AWS resources.

## Local five-resume token experiment

The `backend/test_five_resumes.py` script uploads exactly five selectable-text PDF files, measures Gemini token usage, and writes local usage reports. It does not calculate ATS scores. See [backend/README.md](backend/README.md) for local setup.

## Tests

Install API and test dependencies with `backend/requirements-api.txt`, then run:

```bash
cd backend
python -m unittest discover -s tests -v
```

Tests mock AWS and Gemini service boundaries. Passing tests do not validate deployed IAM policies, AWS configuration, network access, credentials, or external API availability.

## Job-description data

ATS configuration saves are HR Admin-only. The API verifies configured requirements against a specific approved JD version in DynamoDB and stores that JD version and content hash with the PostgreSQL job configuration. The S3/Lambda worker uses that same saved configuration and JD version.

The seeding script currently supplies Manual & Automation Testing, AI Tester, and DevOps Engineer Intern JDs. Java Developer and UI/UX Designer JDs must be created and approved by HR before ATS configuration can be approved for those roles.

## Security and candidate data

- Never commit API keys, AWS credentials, `.env` files, candidate resumes, or generated reports.
- The internal Lambda-to-API secret must be shared through Secrets Manager and backend environment configuration, never source code.
- Resume access uses short-lived, HR-authorized presigned URLs.
- Keep candidate data in approved storage locations and follow the organization's retention/access policies.
