"""Read resume files directly from S3, evaluate against role-specific JDs via Gemini, and record usage.

This script does NOT upload or modify source resumes. It lists objects under S3_PREFIX,
reads supported PDF/DOCX objects into memory, and writes local reports to backend/reports/.
"""

import csv
import json
import os
import re
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from docx import Document
from google import genai
from pypdf import PdfReader
from response_validator import validate_screening_result
from jd_versioning import get_or_create_jd_version

BASE_DIR = Path(__file__).resolve().parent
REPORT_DIR = BASE_DIR / "reports"
JD_REGISTRY_PATH = BASE_DIR / "jd_versions.json"

load_dotenv(BASE_DIR / ".env")

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1").strip()
AWS_PROFILE = os.getenv("AWS_PROFILE", "").strip()
S3_BUCKET = os.getenv("S3_BUCKET_NAME", "").strip()
S3_PREFIX = os.getenv("S3_PREFIX", "resume-tests/").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
MAX_TEXT_CHARS = int(os.getenv("MAX_TEXT_CHARS", "30000"))

JD_FILES = {
    "manual_automation_testing_intern": BASE_DIR / "job_description.txt",
    "ai_tester_intern": BASE_DIR / "job_description_ai_tester.txt",
    "devops_engineer_intern": BASE_DIR / "job_description_devops.txt",
}


def optional_price(name: str):
    raw = os.getenv(name, "").strip()
    if not raw:
        return None
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"{name} must be a numeric USD price per 1M tokens.") from exc
    if not value.is_finite() or value < 0:
        raise ValueError(f"{name} must be non-negative.")
    return value


INPUT_PRICE = optional_price("GEMINI_INPUT_USD_PER_1M")
OUTPUT_PRICE = optional_price("GEMINI_OUTPUT_USD_PER_1M")


def detect_role(filename: str) -> str:
    name = filename.casefold().replace("_", " ").replace("-", " ")
    if "devops" in name or "dev ops" in name:
        return "devops_engineer_intern"
    if "ai tester" in name or "ai testing" in name:
        return "ai_tester_intern"
    if "manual" in name and "automation" in name:
        return "manual_automation_testing_intern"
    raise ValueError(
        "Could not map this filename to a JD. Rename it to include Manual and Automation, "
        "AI Tester/AI Testing, or DevOps: " + filename
    )


def load_job_descriptions() -> dict[str, str]:
    jds: dict[str, str] = {}
    missing = []
    for role, path in JD_FILES.items():
        if not path.exists():
            missing.append(f"{path.name} (missing)")
            continue
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            missing.append(f"{path.name} (empty)")
            continue
        jds[role] = text
    if missing:
        raise ValueError(
            "Before running the analysis, fill these JD files with their complete job descriptions: "
            + ", ".join(missing)
        )
    return jds


def extract_text(filename: str, raw_bytes: bytes) -> str:
    suffix = Path(filename).suffix.casefold()
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(raw_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    elif suffix == ".docx":
        doc = Document(BytesIO(raw_bytes))
        segments = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cell_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if cell_text:
                    segments.append(cell_text)
        text = "\n".join(segments).strip()
    else:
        raise ValueError(f"Unsupported resume type: {suffix}. Only PDF and DOCX are supported.")
    return text


def estimate_gemini_cost(input_tokens: int, output_tokens: int) -> str:
    if INPUT_PRICE is None or OUTPUT_PRICE is None:
        return ""
    cost = (
        Decimal(input_tokens) * INPUT_PRICE + Decimal(output_tokens) * OUTPUT_PRICE
    ) / Decimal(1_000_000)
    return f"{cost:.8f}"


def parse_json_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError("Gemini response was not valid JSON.")
        data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("Gemini JSON response was not an object.")
    return data


def main() -> None:
    if not S3_BUCKET:
        raise ValueError("Set S3_BUCKET_NAME in backend/.env.")
    if not GEMINI_API_KEY:
        raise ValueError("Set GEMINI_API_KEY in backend/.env.")
    if not S3_PREFIX.endswith("/"):
        raise ValueError("S3_PREFIX should end with '/'; default is resume-tests/.")

    # Register or reuse versions before making external API requests.
    job_descriptions = load_job_descriptions()
    jd_versions = {
        role: get_or_create_jd_version(
            JD_REGISTRY_PATH, role, content
        )
        for role, content in job_descriptions.items()
    }

    unapproved_roles = [
        role
        for role, version in jd_versions.items()
        if version.get("status") != "approved"
    ]
    if unapproved_roles:
        raise ValueError(
            "Resume screening blocked: JD versions must be approved "
            "before use. Review the local registry at "
            f"{JD_REGISTRY_PATH}. Unapproved roles: "
            + ", ".join(unapproved_roles)
        )

    session = (
        boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
        if AWS_PROFILE
        else boto3.Session(region_name=AWS_REGION)
    )
    s3 = session.client("s3")
    gemini = genai.Client(api_key=GEMINI_API_KEY)

    metrics = {
        "head_bucket_requests_observed": 0,
        "list_objects_v2_requests_observed": 0,
        "get_object_requests_observed": 0,
        "objects_listed_under_prefix": 0,
        "supported_resume_objects_found": 0,
        "bytes_downloaded_from_s3": 0,
        "gemini_requests_attempted": 0,
        "gemini_requests_succeeded": 0,
    }

    # Counts are application-observed SDK calls; SDK retries, if any, may add wire requests.
    s3.head_bucket(Bucket=S3_BUCKET)
    metrics["head_bucket_requests_observed"] += 1

    object_details = []
    continuation_token = None
    while True:
        params = {"Bucket": S3_BUCKET, "Prefix": S3_PREFIX, "MaxKeys": 1000}
        if continuation_token:
            params["ContinuationToken"] = continuation_token
        page = s3.list_objects_v2(**params)
        metrics["list_objects_v2_requests_observed"] += 1
        for obj in page.get("Contents", []):
            metrics["objects_listed_under_prefix"] += 1
            key = obj.get("Key", "")
            suffix = Path(key).suffix.casefold()
            if key.endswith("/") or int(obj.get("Size", 0)) <= 0:
                continue
            if suffix not in {".pdf", ".docx"}:
                continue
            object_details.append(obj)
        if not page.get("IsTruncated"):
            break
        continuation_token = page.get("NextContinuationToken")

    metrics["supported_resume_objects_found"] = len(object_details)
    if not object_details:
        raise ValueError(
            f"No PDF or DOCX objects found under s3://{S3_BUCKET}/{S3_PREFIX}. "
            "Check the S3 prefix and bucket permissions."
        )

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = REPORT_DIR / f"s3_gemini_results_{run_id}.csv"
    summary_path = REPORT_DIR / f"s3_gemini_summary_{run_id}.txt"
    rows: list[dict[str, Any]] = []

    print(f"AWS region: {AWS_REGION}")
    print(f"S3 bucket/prefix: s3://{S3_BUCKET}/{S3_PREFIX}")
    print(f"Found {len(object_details)} supported PDF/DOCX resume objects.")
    print(f"Gemini model: {GEMINI_MODEL}")
    print(f"Run ID: {run_id}")

    for obj in sorted(object_details, key=lambda item: item["Key"].casefold()):
        key = obj["Key"]
        filename = Path(key).name
        row: dict[str, Any] = {
            "filename": filename,
            "role_jd": "",
            "jd_version_number": "",
            "jd_content_sha256": "",
            "jd_status": "",
            "s3_key": key,
            "file_type": Path(filename).suffix.casefold(),
            "s3_listed_size_bytes": int(obj.get("Size", 0)),
            "s3_downloaded_bytes": 0,
            "resume_text_characters": 0,
            "s3_download_seconds": "",
            "gemini_status": "NOT_STARTED",
            "gemini_latency_seconds": "",
            "input_tokens": "",
            "output_tokens": "",
            "total_tokens": "",
            "gemini_estimated_cost_usd": "",
            "match_score_0_to_100": "",
            "matched_skills": "",
            "missing_or_weak_skills": "",
            "relevant_experience": "",
            "evidence_based_reasoning": "",
            "recommendation": "",
            "error": "",
        }
        try:
            role = detect_role(filename)
            row["role_jd"] = role
            jd_version = jd_versions[role]
            row["jd_version_number"] = jd_version["version_number"]
            row["jd_content_sha256"] = jd_version["content_sha256"]
            row["jd_status"] = jd_version["status"]

            s3_started = time.perf_counter()
            response = s3.get_object(Bucket=S3_BUCKET, Key=key)
            metrics["get_object_requests_observed"] += 1
            raw_bytes = response["Body"].read()
            response["Body"].close()
            s3_elapsed = round(time.perf_counter() - s3_started, 3)
            row["s3_download_seconds"] = s3_elapsed
            row["s3_downloaded_bytes"] = len(raw_bytes)
            metrics["bytes_downloaded_from_s3"] += len(raw_bytes)

            resume_text = extract_text(filename, raw_bytes)
            if not resume_text:
                raise ValueError(
                    "No selectable text was extracted. If this is a scanned PDF, OCR is needed."
                )
            if len(resume_text) > MAX_TEXT_CHARS:
                resume_text = resume_text[:MAX_TEXT_CHARS]
            row["resume_text_characters"] = len(resume_text)

            prompt = f"""
You are assisting with evidence-based recruitment screening. Evaluate the resume only against the job description below.
Use only work-related evidence in the documents. Do not infer age, gender, caste, religion, disability, or other protected/personal characteristics. Do not invent candidate qualifications.
Return valid JSON only with this schema:
{{
  "match_score_0_to_100": 0,
  "matched_skills": ["skills explicitly supported by the resume"],
  "missing_or_weak_skills": ["important JD requirements not evidenced or weakly evidenced"],
  "relevant_experience": "brief evidence-based summary",
  "evidence_based_reasoning": "brief explanation of score citing resume evidence and JD criteria",
  "recommendation": "Shortlist for human review | Review manually | Low match for this JD"
}}
The score is an AI-generated screening estimate, not a validated ATS score. Base it on required skills, relevant experience, and evidence from the resume. Be consistent and conservative; do not treat missing evidence as proof that a skill is absent.

JOB DESCRIPTION:
{jd_versions[role]['content']}

RESUME TEXT:
{resume_text}
""".strip()

            gemini_started = time.perf_counter()
            metrics["gemini_requests_attempted"] += 1
            row["gemini_status"] = "IN_PROGRESS"
            response = gemini.models.generate_content(model=GEMINI_MODEL, contents=prompt)
            gemini_elapsed = round(time.perf_counter() - gemini_started, 3)
            row["gemini_latency_seconds"] = gemini_elapsed

            usage = getattr(response, "usage_metadata", None)
            if usage is not None:
                input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
                output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
                total_tokens = int(getattr(usage, "total_token_count", 0) or 0)
                row["input_tokens"] = input_tokens
                row["output_tokens"] = output_tokens
                row["total_tokens"] = total_tokens
                row["gemini_estimated_cost_usd"] = estimate_gemini_cost(input_tokens, output_tokens)

            if not getattr(response, "text", None):
                raise ValueError("Gemini returned an empty text response.")
            result = validate_screening_result(
                parse_json_response(response.text)
            )
            score_num = float(result["match_score_0_to_100"])
            row["match_score_0_to_100"] = round(score_num, 1)

            for field in ("matched_skills", "missing_or_weak_skills"):
                value = result.get(field, [])
                if isinstance(value, list):
                    row[field] = "; ".join(str(item) for item in value)
                else:
                    row[field] = str(value)
            for field in ("relevant_experience", "evidence_based_reasoning", "recommendation"):
                row[field] = str(result.get(field, ""))

            row["gemini_status"] = "SUCCESS"
            metrics["gemini_requests_succeeded"] += 1
            print(
                f"Processed {filename}: role={role}, score={row['match_score_0_to_100']}, "
                f"tokens={row['total_tokens']}"
            )
        except Exception as exc:
            if row["gemini_status"] == "IN_PROGRESS":
                row["gemini_status"] = "FAILED"
            row["error"] = f"{type(exc).__name__}: {exc}"
            print(f"FAILED {filename}: {row['error']}")
        rows.append(row)

    with csv_path.open("w", newline="", encoding="utf-8") as file_obj:
        writer = csv.DictWriter(file_obj, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    total_input = sum(int(row["input_tokens"] or 0) for row in rows)
    total_output = sum(int(row["output_tokens"] or 0) for row in rows)
    total_tokens = sum(int(row["total_tokens"] or 0) for row in rows)
    total_gemini_costs = [
        Decimal(str(row["gemini_estimated_cost_usd"]))
        for row in rows if row["gemini_estimated_cost_usd"] != ""
    ]
    cost_line = (
        f"Estimated Gemini API cost USD: ${sum(total_gemini_costs):.8f}"
        if len(total_gemini_costs) == len(rows) and rows
        else "Estimated Gemini API cost: not calculated (set verified model prices in .env)"
    )
    success_count = sum(row["gemini_status"] == "SUCCESS" for row in rows)
    summary = [
        f"Run ID: {run_id}",
        f"AWS region: {AWS_REGION}",
        f"S3 bucket/prefix: s3://{S3_BUCKET}/{S3_PREFIX}",
        f"Gemini model: {GEMINI_MODEL}",
        f"Supported resume objects found: {len(object_details)}",
        f"Gemini requests attempted: {metrics['gemini_requests_attempted']}",
        f"Gemini requests succeeded: {metrics['gemini_requests_succeeded']}",
        f"Successful resume analyses: {success_count}/{len(rows)}",
        "",
        "S3 SDK calls observed by this script (SDK retries may add wire requests):",
        f"HeadBucket calls: {metrics['head_bucket_requests_observed']}",
        f"ListObjectsV2 calls: {metrics['list_objects_v2_requests_observed']}",
        f"GetObject calls: {metrics['get_object_requests_observed']}",
        f"Objects listed under prefix: {metrics['objects_listed_under_prefix']}",
        f"Resume object downloads: {metrics['get_object_requests_observed']}",
        f"Bytes downloaded from S3: {metrics['bytes_downloaded_from_s3']}",
        "",
        f"Gemini input tokens: {total_input}",
        f"Gemini output tokens: {total_output}",
        f"Gemini total tokens (API-reported): {total_tokens}",
        cost_line,
        "",
        "This report measures application-observed API calls and downloaded bytes, not the exact AWS bill or remaining credits.",
        "S3 charges depend on applicable regional rates, storage duration, request type, credits, and account terms.",
        "Check AWS Billing/Cost Explorer for billed costs; billing data may be delayed.",
        "Gemini API billing is separate from AWS credits. ATS estimates require human review.",
        "Resume content and analysis are written only to this local report; protect these files as candidate data.",
    ]
    summary_path.write_text("\n".join(summary), encoding="utf-8")

    print("\n========== SUMMARY ==========")
    print("\n".join(summary))
    print(f"\nCSV report: {csv_path}")
    print(f"Summary report: {summary_path}")


if __name__ == "__main__":
    main()
