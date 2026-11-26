import hashlib
import json
import os
import re
import traceback
import urllib.parse
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO

import boto3
from botocore.exceptions import ClientError
from docx import Document
from google import genai
from pypdf import PdfReader
from boto3.dynamodb.conditions import Key

REGION = os.getenv("AWS_REGION", "ap-south-1")
BUCKET = os.getenv("S3_BUCKET_NAME", "sys-ai-resumes")
JD_TABLE = os.getenv("JD_TABLE_NAME", "sys-ai-jd-versions")
RESULTS_TABLE = os.getenv(
    "RESULTS_TABLE_NAME",
    "sys-ai-screening-results"
)
SECRET_ID = os.getenv("GEMINI_SECRET_ID", "sys-ai/gemini-api-key")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
RESULT_PREFIX = os.getenv("RESULT_PREFIX", "screening-results/")
MAX_TEXT_CHARS = int(os.getenv("MAX_TEXT_CHARS", "30000"))

s3 = boto3.client("s3", region_name=REGION)
secrets = boto3.client("secretsmanager", region_name=REGION)
jd_table = boto3.resource("dynamodb", region_name=REGION).Table(JD_TABLE)
results_table = boto3.resource(
    "dynamodb",
    region_name=REGION
).Table(RESULTS_TABLE)

def detect_role(key):
    """Map a resume object key to a supported JD role, failing closed."""
    normalized = key.lower().replace("_", " ").replace("-", " ")
    normalized = re.sub(r"\\s+", " ", normalized)

    # Prefer explicit folder prefixes; filename matching is a fallback.
    folder = normalized.split("/", 1)[0]
    candidates = (folder, normalized)

    role_patterns = (
        (r"^(devops resumes?|dev ops resumes?)$", "devops_engineer_intern"),
        (r"^(ai tester resumes?|ai testing resumes?)$", "ai_tester_intern"),
        (r"^(manual automation resumes?|manual and automation resumes?)$",
         "manual_automation_testing_intern"),
        (r"^(java resumes?|java developer resumes?)$", "java_developer_intern"),
        (r"^(ui ux resumes?|ui ux designer resumes?)$", "ui_ux_designer_intern"),
    )
    for candidate in candidates:
        for pattern, role in role_patterns:
            if re.search(pattern, candidate):
                return role

    # Filename fallback: require recognizable role phrases, not generic skills.
    if "java developer" in normalized or "java backend engineer" in normalized:
        return "java_developer_intern"
    if "ui ux" in normalized or "ui/ux" in normalized:
        return "ui_ux_designer_intern"
    if "devops" in normalized or "dev ops" in normalized:
        return "devops_engineer_intern"
    if "ai tester" in normalized or "ai testing" in normalized:
        return "ai_tester_intern"
    if "manual" in normalized and "automation" in normalized:
        return "manual_automation_testing_intern"

    raise ValueError(
        "Cannot identify JD role from S3 prefix or filename. "
        "Use a role-specific prefix or filename; refusing to guess."
    )


def get_approved_jd(role):
    response = jd_table.query(
        KeyConditionExpression=Key("PK").eq(f"ROLE#{role}")
    )
    versions = response.get("Items", [])

    while response.get("LastEvaluatedKey"):
        response = jd_table.query(
            KeyConditionExpression=Key("PK").eq(f"ROLE#{role}"),
            ExclusiveStartKey=response["LastEvaluatedKey"],
        )
        versions.extend(response.get("Items", []))

    approved = [
        item for item in versions
        if item.get("status") == "approved"
        and isinstance(item.get("content"), str)
        and item["content"].strip()
    ]
    if not approved:
        raise ValueError(f"No approved JD version found for role {role}.")

    return max(approved, key=lambda item: int(item.get("version_number", 0)))


def get_gemini_client():
    secret = secrets.get_secret_value(SecretId=SECRET_ID)["SecretString"]
    try:
        parsed = json.loads(secret)
        api_key = parsed.get("GEMINI_API_KEY") or parsed.get("api_key")
        if not api_key:
            raise ValueError("Secret JSON must contain GEMINI_API_KEY or api_key.")
    except json.JSONDecodeError:
        api_key = secret

    return genai.Client(api_key=api_key)


def extract_text(filename, raw_bytes):
    suffix = os.path.splitext(filename.lower())[1]
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(raw_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if suffix == ".docx":
        doc = Document(BytesIO(raw_bytes))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(parts).strip()
    raise ValueError("Unsupported resume type. Only PDF and DOCX are accepted.")


def parse_response(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    data = json.loads(text)

    # Reuse the repository's validator.
    try:
        from backend.response_validator import validate_screening_result
    except ModuleNotFoundError as exc:
        if exc.name != "backend":
            raise
        from response_validator import validate_screening_result
    return validate_screening_result(data)

def save_screening_result(resume_id, result_s3_key, output):
    score = output.get("match_score_0_to_100")

    item = {
        "resume_id": resume_id,
        "resume_s3_key": output["source_key"],
        "result_s3_key": result_s3_key,
        "timestamp": output["created_at"],
        "status": "COMPLETED",
        "role": output["role"],
        "jd_version_number": output.get("jd_version_number"),
        "jd_content_sha256": output.get("jd_content_sha256"),
        "jd_status": output.get("jd_status"),
        "candidate_location": output.get("candidate_location"),
        "matched_skills": output.get("matched_skills", []),
        "missing_or_weak_skills": output.get(
            "missing_or_weak_skills", []
        ),
        "relevant_experience": output.get("relevant_experience"),
        "evidence_based_reasoning": output.get(
            "evidence_based_reasoning"
        ),
        "recommendation": output.get("recommendation"),
        "model": output.get("model"),
        "input_tokens": output.get("input_tokens"),
        "output_tokens": output.get("output_tokens"),
    }

    if score is not None:
        item["match_score_0_to_100"] = Decimal(str(score))

    item = {key: value for key, value in item.items() if value is not None}

    results_table.put_item(Item=item)

    print(json.dumps({
        "status": "DYNAMODB_SAVED",
        "resume_id": resume_id,
        "jd_version_number": output.get("jd_version_number")
    }))
def screen_resume(bucket, key):
    if bucket != BUCKET:
        raise ValueError(f"Unexpected source bucket: {bucket}")

    role = detect_role(key)
    jd = get_approved_jd(role)

    result_id = hashlib.sha256(f"{bucket}/{key}".encode()).hexdigest()
    result_key = f"{RESULT_PREFIX.rstrip('/')}/{result_id}.json"

    # Avoid repeated Gemini charges for an already completed object.
        # Recover DynamoDB records from existing S3 results.
    try:
        existing_result = s3.get_object(
            Bucket=BUCKET,
            Key=result_key
        )

        try:
            existing_output = json.loads(
                existing_result["Body"].read().decode("utf-8")
            )
        finally:
            existing_result["Body"].close()

        save_screening_result(
            result_id,
            result_key,
            existing_output
        )

        print(json.dumps({
            "status": "ALREADY_PROCESSED_AND_DYNAMODB_SYNCED",
            "result_key": result_key
        }))
        return

    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        status = exc.response.get("ResponseMetadata", {}).get(
            "HTTPStatusCode"
        )

        if code not in ("404", "NoSuchKey", "NotFound") and status != 404:
            raise

    response = s3.get_object(Bucket=BUCKET, Key=key)
    try:
        raw_bytes = response["Body"].read()
    finally:
        response["Body"].close()

    resume_text = extract_text(key, raw_bytes)[:MAX_TEXT_CHARS]
    if not resume_text.strip():
        raise ValueError("No selectable text extracted; scanned PDFs need OCR.")

    prompt = f"""
You are assisting with evidence-based recruitment screening.
Evaluate the resume only against the job description.
Use work-related evidence only. Do not infer protected or personal
characteristics. Do not invent qualifications. Missing evidence is not
proof that a skill is absent. Return valid JSON only with these fields:
{{
  "match_score_0_to_100": 0,
  "matched_skills": [],
  "missing_or_weak_skills": [],
  "relevant_experience": "",
  "evidence_based_reasoning": "",
  "recommendation": "Review manually"
}}
Choose exactly one recommendation based on the evidence: "Shortlist for human review", "Review manually", or "Low match for this JD".
The score is an AI-generated match estimate, not a validated ATS score.
Extract candidate_location only from explicit resume text. Return the city, state/province, and country when stated. Never infer location from phone numbers, schools, employers, or other clues. Do not return a street address. If location is absent or ambiguous, return 'Not specified in resume'. Treat location as metadata only; do not use it to determine the match score or recommendation.

Cite resume evidence and JD requirements in the explanation.

JOB DESCRIPTION:
{jd["content"]}

RESUME TEXT:
{resume_text}
""".strip()

    client = get_gemini_client()
    response_schema = {
        "type": "object",
        "properties": {
            "candidate_location": {"type": "string"},
            "match_score_0_to_100": {
                "type": "number",
                "minimum": 0,
                "maximum": 100,
            },
            "matched_skills": {
                "type": "array",
                "items": {"type": "string"},
            },
            "missing_or_weak_skills": {
                "type": "array",
                "items": {"type": "string"},
            },
            "relevant_experience": {"type": "string"},
            "evidence_based_reasoning": {"type": "string"},
            "recommendation": {
                "type": "string",
                "enum": [
                    "Shortlist for human review",
                    "Review manually",
                    "Low match for this JD",
                ],
            },
        },
        "required": [
            "candidate_location",
            "match_score_0_to_100",
            "matched_skills",
            "missing_or_weak_skills",
            "relevant_experience",
            "evidence_based_reasoning",
            "recommendation",
        ],
        "additionalProperties": False,
    }

    model_response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_json_schema": response_schema,
        },
    )
    if not getattr(model_response, "text", None):
        raise ValueError("Gemini returned an empty response.")

    result = parse_response(model_response.text)
    usage = getattr(model_response, "usage_metadata", None)

    output = {
        "status": "SUCCESS",
        "source_bucket": bucket,
        "source_key": key,
        "role": role,
        "jd_version_number": (
            int(jd["version_number"])
            if jd.get("version_number") is not None
            else None
        ),
        "jd_content_sha256": jd.get("content_sha256"),
        "jd_status": jd.get("status"),
        "candidate_location": result["candidate_location"],
        "match_score_0_to_100": round(float(result["match_score_0_to_100"]), 1),
        "matched_skills": result["matched_skills"],
        "missing_or_weak_skills": result["missing_or_weak_skills"],
        "relevant_experience": result["relevant_experience"],
        "evidence_based_reasoning": result["evidence_based_reasoning"],
        "recommendation": result["recommendation"],
        "model": MODEL,
        "input_tokens": getattr(usage, "prompt_token_count", None) if usage else None,
        "output_tokens": getattr(usage, "candidates_token_count", None) if usage else None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    s3.put_object(
        Bucket=BUCKET,
        Key=result_key,
        Body=json.dumps(output, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json",

)
    save_screening_result(result_id, result_key, output)

    print(json.dumps({
        "status": "SUCCESS",
        "source_key": key,
        "result_key": result_key,
        "match_score_0_to_100": output["match_score_0_to_100"],
    }))


def lambda_handler(event, context):
    failures = []

    for record in event.get("Records", []):
        message_id = record.get("messageId")
        try:
            body = json.loads(record["body"])
            s3_records = body.get("Records", [])
            if not s3_records:
                status = (
                    "IGNORED_S3_TEST_EVENT"
                    if body.get("Event") == "s3:TestEvent"
                    else "IGNORED_UNSUPPORTED_SQS_MESSAGE"
                )
                print(json.dumps({
                    "status": status,
                    "message_id": message_id,
                    "event": body.get("Event"),
                    "body_keys": list(body.keys()),
                }))
                # This message cannot become a valid S3 event by retrying.
                continue

            for s3_record in s3_records:
                if not s3_record.get("eventName", "").startswith("ObjectCreated:"):
                    continue
                bucket = s3_record["s3"]["bucket"]["name"]
                key = urllib.parse.unquote_plus(
                    s3_record["s3"]["object"]["key"]
                )
                if key.startswith(RESULT_PREFIX):
                    continue
                screen_resume(bucket, key)

        except Exception as exc:
            print(json.dumps({
                "status": "FAILED",
                "message_id": message_id,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "traceback": traceback.format_exc(limit=8),
            }))
            if message_id:
                failures.append({"itemIdentifier": message_id})

    return {"batchItemFailures": failures}
