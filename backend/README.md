# SYS-AI: Five-Resume S3 + Gemini Prototype

This prototype runs on a developer's Mac. It uploads exactly five PDF resumes to a private Amazon S3 bucket, extracts selectable PDF text locally, sends the text to the Google Gemini API, records returned token usage, and creates local CSV/text reports.

This directory also contains the FastAPI recruitment API. Install its dependencies separately with `requirements-api.txt`; that file includes `requirements_s3.txt` so the existing resume scripts and tests remain available.

## FastAPI API setup

From the repository root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-api.txt
test -f .env || cp .env.example .env
```

Edit `backend/.env` before starting the API. Set `DATABASE_URL` to a local PostgreSQL database, replace the JWT secret placeholder with a newly generated secret of at least 32 bytes (generate one with `python -c 'import secrets; print(secrets.token_urlsafe(48))'`), and set `FRONTEND_ORIGINS` to the exact browser origins. Development defaults allow `http://localhost:5174` and `http://localhost:5173`; staging and production require explicitly configured HTTPS origins. Do not use a wildcard origin or commit `.env`.

Start the API from the `backend` directory:

```bash
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8001
```

The frontend development proxy targets port `8001` by default, so start the API on that port when using the local Vite frontend. The liveness endpoint is `http://localhost:8001/api/v1/health`, database readiness is `http://localhost:8001/api/v1/health/ready`, and interactive API documentation is `http://localhost:8001/docs`. Readiness returns HTTP 503 if the database cannot be reached.

Alembic migrations are not applied automatically at startup. Before applying one, verify that `DATABASE_URL` points only to the intended local development database. Never use these local setup instructions to migrate staging or production.

The API login endpoint uses OAuth2 form fields: `username` contains the account email and `password` contains the password. Provisioned account credentials are required; the frontend no longer offers a demo-token login.

## Automated tests

Run the backend unit tests from this directory with either command:

```bash
python -m unittest discover -s tests -v
python -m pytest -q
```

Pytest is configured to collect only `backend/tests/`. The root-level `test_*.py` files are manual database or AWS/Gemini scripts and are not part of the automated unit-test suite. Run those scripts deliberately and only when their required local services and credentials are configured.

## Architecture

- Local Mac: Python script, PDF text extraction, reports
- Amazon S3: original PDF storage
- Google Gemini API: resume text analysis and token usage metadata
- GitHub: shared source code only (not secrets, PDFs, or reports)

Gemini is an external Google API. Direct Gemini API usage is billed separately from AWS.

## Requirements

- Python 3.11 or newer for the FastAPI API and CI workflow
- Existing private S3 bucket in the configured AWS region
- AWS CLI credentials for an IAM identity allowed to upload objects to the bucket
- Gemini API key
- Five test PDF resumes containing selectable text

Scanned/image-only PDFs are not OCR-processed by this prototype.

## Setup on macOS

From the `backend` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your bucket name, AWS profile and Gemini API key. Never commit `.env`.

Configure an approved AWS identity/profile if not already configured. For example, `aws configure --profile default`, or use your organization's AWS SSO setup. Do not use root account access keys.

Place exactly five PDFs in `test_resumes/`. Do not commit real candidate resumes.

## Run

```bash
python test_five_resumes.py
```

The script uploads each file to:

```text
s3://YOUR_BUCKET/resume-tests/<UTC-run-id>/<filename>.pdf
```

It creates a CSV and a text summary in `reports/`. The script does not delete S3 objects automatically.

## What it measures

- S3 upload success and PDF file sizes
- Gemini token usage reported by the API (input, output, total, when metadata is returned)
- Processing time
- Optional estimated Gemini cost if verified model prices are entered in `.env`

## What it does not measure

- Exact AWS credits remaining
- Exact AWS bill in real time
- AWS Lambda/ECS compute (the script runs locally)
- OCR for scanned PDFs
- ATS match score against a job description

Check AWS Billing and Cost Explorer later; billing information can be delayed. Five small files may generate very little S3 cost. AWS credits apply only according to the credit terms and eligible charges. Gemini API billing is separate.

## GitHub safety

Commit the source files, `requirements.txt`, `.env.example`, `.gitignore`, and this README. Do not commit `.env`, AWS credentials, candidate PDFs, or generated reports. Use a private repository for team collaboration.

## Cleanup

After verifying your results, delete the test objects from the S3 prefix `resume-tests/` if they are no longer needed and your retention policy permits it.
