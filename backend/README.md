# SYS-AI: Five-Resume S3 + Gemini Prototype

This prototype runs on a developer's Mac. It uploads exactly five PDF resumes to a private Amazon S3 bucket, extracts selectable PDF text locally, sends the text to the Google Gemini API, records returned token usage, and creates local CSV/text reports.

## Architecture

- Local Mac: Python script, PDF text extraction, reports
- Amazon S3: original PDF storage
- Google Gemini API: resume text analysis and token usage metadata
- GitHub: shared source code only (not secrets, PDFs, or reports)

Gemini is an external Google API. Direct Gemini API usage is billed separately from AWS.

## Requirements

- Python 3.10+ recommended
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
