import csv
import os
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader

BASE_DIR = Path(__file__).resolve().parent
RESUME_DIR = BASE_DIR / "test_resumes"
REPORT_DIR = BASE_DIR / "reports"

load_dotenv(BASE_DIR / ".env")

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1").strip()
AWS_PROFILE = os.getenv("AWS_PROFILE", "").strip()
S3_BUCKET = os.getenv("S3_BUCKET_NAME", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
MAX_TEXT_CHARS = int(os.getenv("MAX_TEXT_CHARS", "30000"))

def optional_price(name):
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"{name} must be a numeric USD price.") from exc
    if not value.is_finite() or value < 0:
        raise ValueError(f"{name} must be non-negative.")
    return value

INPUT_PRICE = optional_price("GEMINI_INPUT_USD_PER_1M")
OUTPUT_PRICE = optional_price("GEMINI_OUTPUT_USD_PER_1M")

def extract_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages).strip()

def estimate_gemini_cost(input_tokens: int, output_tokens: int):
    # These prices must be filled from current official pricing for the chosen model.
    if INPUT_PRICE is None or OUTPUT_PRICE is None:
        return ""
    cost = (
        Decimal(input_tokens) * INPUT_PRICE
        + Decimal(output_tokens) * OUTPUT_PRICE
    ) / Decimal(1_000_000)
    return f"{cost:.8f}"

def main():
    if not S3_BUCKET:
        raise ValueError("Set S3_BUCKET_NAME in backend/.env.")
    if not GEMINI_API_KEY:
        raise ValueError("Set GEMINI_API_KEY in backend/.env.")
    if not RESUME_DIR.is_dir():
        raise FileNotFoundError(f"Create the folder: {RESUME_DIR}")

    pdfs = sorted(p for p in RESUME_DIR.glob("*.pdf") if p.is_file())
    if len(pdfs) != 5:
        raise ValueError(
            f"Expected exactly 5 PDF files in {RESUME_DIR}; found {len(pdfs)}."
        )

    if AWS_PROFILE:
        session = boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
    else:
        session = boto3.Session(region_name=AWS_REGION)

    s3 = session.client("s3")
    gemini = genai.Client(api_key=GEMINI_API_KEY)

    # This checks bucket access; it does not guarantee PutObject permission.
    s3.head_bucket(Bucket=S3_BUCKET)

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = REPORT_DIR / f"resume_results_{run_id}.csv"
    summary_path = REPORT_DIR / f"resume_summary_{run_id}.txt"

    rows = []
    print(f"AWS region: {AWS_REGION}")
    print(f"S3 bucket: {S3_BUCKET}")
    print(f"Gemini model: {GEMINI_MODEL}")
    print(f"Run ID: {run_id}")

    for pdf in pdfs:
        print(f"\nProcessing {pdf.name}")
        started = time.perf_counter()
        key = f"resume-tests/{run_id}/{pdf.name}"
        row = {
            "filename": pdf.name,
            "file_size_bytes": pdf.stat().st_size,
            "s3_key": key,
            "s3_upload_status": "NOT_STARTED",
            "gemini_status": "NOT_STARTED",
            "input_tokens": "",
            "output_tokens": "",
            "total_tokens": "",
            "processing_seconds": "",
            "gemini_estimated_cost_usd": "",
            "error": "",
        }

        try:
            s3.upload_file(
                str(pdf),
                S3_BUCKET,
                key,
                ExtraArgs={"ContentType": "application/pdf"},
            )
            row["s3_upload_status"] = "SUCCESS"
            print(f"S3 upload successful: s3://{S3_BUCKET}/{key}")

            text = extract_pdf_text(pdf)
            if not text:
                raise ValueError(
                    "No selectable text found. Scanned PDFs need OCR, "
                    "which this prototype does not implement."
                )

            if len(text) > MAX_TEXT_CHARS:
                print(f"Warning: truncating {pdf.name} to {MAX_TEXT_CHARS} characters.")
                text = text[:MAX_TEXT_CHARS]

            prompt = f"""
Analyze this resume for recruitment screening.
Return a concise JSON object with:
- professional_summary
- skills
- education
- work_experience
- missing_or_unclear_information

Use only information supported by the resume. Do not invent details.
Resume text:
{text}
"""
            response = gemini.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
            )

            usage = getattr(response, "usage_metadata", None)
            if usage is not None:
                input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
                output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
                total_tokens = int(getattr(usage, "total_token_count", 0) or 0)
                row["input_tokens"] = input_tokens
                row["output_tokens"] = output_tokens
                row["total_tokens"] = total_tokens
                row["gemini_estimated_cost_usd"] = estimate_gemini_cost(
                    input_tokens, output_tokens
                )

            row["gemini_status"] = "SUCCESS"
            print(f"Input tokens: {row['input_tokens']}")
            print(f"Output tokens: {row['output_tokens']}")
            print(f"Total tokens: {row['total_tokens']}")
            if response.text:
                print("Gemini response received (not printed to avoid exposing candidate data).")

        except (ClientError, Exception) as exc:
            row["error"] = f"{type(exc).__name__}: {exc}"
            print(f"FAILED: {row['error']}")
        finally:
            row["processing_seconds"] = round(time.perf_counter() - started, 2)
            rows.append(row)

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    upload_ok = sum(r["s3_upload_status"] == "SUCCESS" for r in rows)
    gemini_ok = sum(r["gemini_status"] == "SUCCESS" for r in rows)
    total_bytes = sum(int(r["file_size_bytes"]) for r in rows)
    total_input = sum(int(r["input_tokens"] or 0) for r in rows)
    total_output = sum(int(r["output_tokens"] or 0) for r in rows)
    total_tokens = sum(int(r["total_tokens"] or 0) for r in rows)

    costs = [Decimal(r["gemini_estimated_cost_usd"]) for r in rows
             if r["gemini_estimated_cost_usd"] != ""]
    if len(costs) == len(rows):
        cost_line = f"Estimated Gemini cost (USD): ${sum(costs):.8f}"
    else:
        cost_line = "Estimated Gemini cost: not calculated; configure verified model prices in .env"

    summary = [
        f"Run ID: {run_id}",
        f"AWS region: {AWS_REGION}",
        f"S3 bucket: {S3_BUCKET}",
        f"Gemini model: {GEMINI_MODEL}",
        f"Resumes attempted: {len(rows)}",
        f"Successful S3 uploads: {upload_ok}",
        f"Successful Gemini requests: {gemini_ok}",
        f"Total PDF size: {total_bytes} bytes",
        f"Gemini input tokens: {total_input}",
        f"Gemini output tokens: {total_output}",
        f"Gemini reported total tokens: {total_tokens}",
        cost_line,
        "",
        "This script does not read the AWS credit balance or exact AWS bill.",
        "Check AWS Billing/Cost Explorer later; billing data can be delayed.",
        "Gemini API usage is billed separately from AWS credits.",
        "Uploaded S3 objects remain in the bucket after the test.",
    ]
    summary_path.write_text("\n".join(summary), encoding="utf-8")

    print("\n========== SUMMARY ==========")
    print("\n".join(summary))
    print(f"\nCSV report: {csv_path}")
    print(f"Summary report: {summary_path}")

if __name__ == "__main__":
    main()
