import hashlib
import json
import os
import re
import time
import uuid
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
from ats_scoring_core import WEIGHTS as ATS_SCORING_WEIGHTS, parse_evidence_response, calculate_ats_score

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
IDEMPOTENCY_TABLE_NAME = os.getenv(
    "IDEMPOTENCY_TABLE_NAME",
    "sys-ai-resume-idempotency"
)

s3 = boto3.client("s3", region_name=REGION)
secrets = boto3.client("secretsmanager", region_name=REGION)
jd_table = boto3.resource("dynamodb", region_name=REGION).Table(JD_TABLE)
results_table = boto3.resource(
    "dynamodb",
    region_name=REGION
).Table(RESULTS_TABLE)
idempotency_table = boto3.resource(
    "dynamodb",
    region_name=REGION
).Table(IDEMPOTENCY_TABLE_NAME)


LEASE_SECONDS = 960


class ProcessingAlreadyInProgress(Exception):
    pass


def claim_processing(processing_id, owner_token):
    now = int(time.time())

    item = {
        "processing_id": processing_id,
        "status": "IN_PROGRESS",
        "owner_token": owner_token,
        "lease_expires_at": now + LEASE_SECONDS,
    }

    try:
        idempotency_table.put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(processing_id)"
        )
        print("IDEMPOTENCY CLAIM CREATED:", processing_id)
        return True

    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise

    response = idempotency_table.get_item(
        Key={"processing_id": processing_id},
        ConsistentRead=True
    )

    existing = response.get("Item")

    if not existing:
        raise ProcessingAlreadyInProgress(
            "Could not confirm the existing processing claim."
        )

    if existing.get("status") == "COMPLETED":
        print("ALREADY COMPLETED:", processing_id)
        return False

    if (
        existing.get("status") == "IN_PROGRESS"
        and int(existing.get("lease_expires_at", 0)) > now
    ):
        raise ProcessingAlreadyInProgress(
            f"Another worker is processing {processing_id}"
        )

    try:
        idempotency_table.update_item(
            Key={"processing_id": processing_id},
            UpdateExpression=(
                "SET #status = :in_progress, "
                "owner_token = :owner, "
                "lease_expires_at = :expiry"
            ),
            ConditionExpression=(
                "attribute_exists(processing_id) AND "
                "(attribute_not_exists(lease_expires_at) "
                "OR lease_expires_at < :now "
                "OR #status = :failed)"
            ),
            ExpressionAttributeNames={
                "#status": "status"
            },
            ExpressionAttributeValues={
                ":in_progress": "IN_PROGRESS",
                ":failed": "FAILED",
                ":owner": owner_token,
                ":expiry": now + LEASE_SECONDS,
                ":now": now,
            }
        )

        print("EXPIRED CLAIM RECOVERED:", processing_id)
        return True

    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise ProcessingAlreadyInProgress(
                f"Another worker owns {processing_id}"
            )
        raise


def complete_processing(processing_id, owner_token, result_key):
    idempotency_table.update_item(
        Key={"processing_id": processing_id},
        UpdateExpression=(
            "SET #status = :completed, result_s3_key = :result_key "
            "REMOVE owner_token, lease_expires_at"
        ),
        ConditionExpression=(
            "owner_token = :owner AND #status = :in_progress"
        ),
        ExpressionAttributeNames={
            "#status": "status"
        },
        ExpressionAttributeValues={
            ":completed": "COMPLETED",
            ":in_progress": "IN_PROGRESS",
            ":owner": owner_token,
            ":result_key": result_key,
        }
    )

    print("IDEMPOTENCY COMPLETED:", processing_id)


def release_processing(processing_id, owner_token):
    try:
        idempotency_table.update_item(
            Key={"processing_id": processing_id},
            UpdateExpression=(
                "SET #status = :failed "
                "REMOVE owner_token, lease_expires_at"
            ),
            ConditionExpression=(
                "owner_token = :owner AND #status = :in_progress"
            ),
            ExpressionAttributeNames={
                "#status": "status"
            },
            ExpressionAttributeValues={
                ":failed": "FAILED",
                ":in_progress": "IN_PROGRESS",
                ":owner": owner_token,
            }
        )

        print("IDEMPOTENCY CLAIM RELEASED:", processing_id)

    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def detect_role(key):
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", key)
    name = " ".join(spaced.lower().replace("_", " ").replace("-", " ").split())
    if name.startswith("devops resumes/") or "devops" in name or "dev ops" in name:
        return "devops_engineer_intern"
    if "ai tester" in name or "ai testing" in name:
        return "ai_tester_intern"
    if "manual" in name and "automation" in name:
        return "manual_automation_testing_intern"
    if name.startswith("java resumes/") or any(k in name for k in ("java developer", "java backend", "java engineer")):
        return "java_developer_intern"
    if "ui ux" in name or "ui/ux" in name:
        return "ui_ux_designer_intern"
    raise ValueError("Cannot identify JD role from S3 prefix or filename. Use a role-specific prefix or filename; refusing to guess.")

def get_approved_jd(role):
    partition_key = f"ROLE#{role}"

    print("========== JD RETRIEVAL DEBUG ==========")
    print("REGION:", REGION)
    print("TABLE:", JD_TABLE)
    print("ROLE:", role)
    print("EXPECTED PK:", partition_key)

    response = jd_table.query(
        KeyConditionExpression=Key("PK").eq(partition_key)
    )

    versions = response.get("Items", [])

    while response.get("LastEvaluatedKey"):
        response = jd_table.query(
            KeyConditionExpression=Key("PK").eq(partition_key),
            ExclusiveStartKey=response["LastEvaluatedKey"],
        )
        versions.extend(response.get("Items", []))

    print("TOTAL ITEMS FOUND:", len(versions))

    for item in versions:
        print("ACTUAL ATTRIBUTE NAMES:", [repr(k) for k in item.keys()])

        print("FOUND ITEM:", {
            "PK": item.get("PK"),
            "SK": item.get("SK"),
            "status": item.get("status"),
            "version_number": item.get("version_number"),
            "content_exists": bool(item.get("content"))
        })

    approved = [
        item for item in versions
        if item.get("status") == "approved"
        and isinstance(item.get("content"), str)
        and item["content"].strip()
    ]

    print("APPROVED ITEMS FOUND:", len(approved))

    if not approved:
        raise ValueError(
            f"No approved JD version found for role {role}."
        )

    selected_jd = max(
        approved,
        key=lambda item: int(item.get("version_number", 0))
    )

    print("SELECTED JD VERSION:", selected_jd.get("version_number"))
    print("JD RETRIEVAL SUCCESSFUL")
    print("========================================")

    return selected_jd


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
    """Parse and validate Gemini's six-category evaluation response."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    data = json.loads(text)
    if isinstance(data, dict) and "category_evaluations" not in data:
        try:
            from backend.response_validator import validate_screening_result
        except ImportError:
            from response_validator import validate_screening_result
        return validate_screening_result(data)

    required_top_level = {
        "candidate_location",
        "category_evaluations",
        "matched_skills",
        "missing_or_weak_skills",
        "relevant_experience",
        "evidence_based_reasoning",
    }
    if not isinstance(data, dict) or set(data) != required_top_level:
        raise ValueError("Gemini response has missing or unexpected top-level fields.")

    categories = {
        "technical_skills",
        "experience",
        "education",
        "projects",
        "additional_requirements",
        "location_suitability",
    }
    evaluations = data["category_evaluations"]
    if not isinstance(evaluations, dict) or set(evaluations) != categories:
        raise ValueError("Gemini response must contain all six evaluation categories.")

    for category, evaluation in evaluations.items():
        if not isinstance(evaluation, dict):
            raise ValueError(f"{category} evaluation must be an object.")
        if set(evaluation) != {"score", "evidence_status", "evidence"}:
            raise ValueError(f"{category} must contain score, evidence_status and evidence.")

        score = evaluation["score"]
        status = evaluation["evidence_status"]
        evidence = evaluation["evidence"]

        if status not in ("available", "insufficient"):
            raise ValueError(f"Invalid evidence_status for {category}.")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(f"Evidence explanation is required for {category}.")

        if status == "available":
            if isinstance(score, bool) or not isinstance(score, (int, float)):
                raise ValueError(f"{category} score must be numeric when evidence is available.")
            if not 0 <= score <= 100:
                raise ValueError(f"{category} score must be between 0 and 100.")
        else:
            # The score is ignored when evidence is insufficient.
            evaluation["score"] = None

    for field in ("matched_skills", "missing_or_weak_skills"):
        if not isinstance(data[field], list) or not all(
            isinstance(item, str) for item in data[field]
        ):
            raise ValueError(f"{field} must be a list of strings.")

    for field in ("candidate_location", "relevant_experience", "evidence_based_reasoning"):
        if not isinstance(data[field], str):
            raise ValueError(f"{field} must be a string.")

    return data


LEGACY_WEIGHTS = {
    "technical_skills": 35,
    "experience": 20,
    "education": 15,
    "projects": 10,
    "additional_requirements": 10,
    "location_suitability": 10,
}
WEIGHTS = ATS_SCORING_WEIGHTS

# These are initial business rules. Adjust them with HR after reviewing test results.
SHORTLIST_THRESHOLD = float(os.getenv("SHORTLIST_THRESHOLD", "70"))
LOW_MATCH_THRESHOLD = float(os.getenv("LOW_MATCH_THRESHOLD", "45"))


def calculate_weighted_score(category_evaluations):
    """Calculate a normalized score using only categories with sufficient evidence."""
    weighted_total = 0.0
    available_weight = 0
    breakdown = {}

    for category, weight in LEGACY_WEIGHTS.items():
        evaluation = category_evaluations[category]
        score = evaluation["score"]
        status = evaluation["evidence_status"]

        breakdown[category] = {
            "weight_percent": weight,
            "score": score,
            "evidence_status": status,
            "evidence": evaluation["evidence"],
            "weighted_contribution": None,
        }

        if status == "available":
            contribution = float(score) * weight / 100
            weighted_total += contribution
            available_weight += weight
            breakdown[category]["weighted_contribution"] = round(contribution, 2)

    if available_weight == 0:
        return None, breakdown, True

    # Normalize against the available weight so missing evidence is not treated as zero.
    final_score = (weighted_total / available_weight) * 100
    requires_hr_review = available_weight < 100
    return round(final_score, 1), breakdown, requires_hr_review


def make_recommendation(score, requires_hr_review):
    """Produce a review recommendation, never an automatic hiring rejection."""
    if score is None:
        return "Review manually"
    if requires_hr_review:
        return "Review manually"
    if score >= SHORTLIST_THRESHOLD:
        return "Shortlist for human review"
    if score < LOW_MATCH_THRESHOLD:
        return "Low match for this JD - HR review required"
    return "Review manually"


def to_dynamodb_compatible(value):
    """Convert Python floats recursively because DynamoDB rejects float values."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: to_dynamodb_compatible(item) for key, item in value.items()}
    if isinstance(value, list):
        return [to_dynamodb_compatible(item) for item in value]
    return value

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
        "resume_fingerprint": output.get("resume_fingerprint"),
        "jd_fingerprint": output.get("jd_fingerprint"),
        "candidate_location": output.get("candidate_location"),
        "category_evaluations": output.get("category_evaluations", {}),
        "score_breakdown": output.get("score_breakdown", {}),
        "requires_hr_review": output.get("requires_hr_review", True),
        "available_weight_percent": output.get("available_weight_percent"),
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
    item = to_dynamodb_compatible(item)
    results_table = get_results_table(output["role"])
    results_table.put_item(Item=item)

    print(json.dumps({
        "status": "DYNAMODB_SAVED",
        "resume_id": resume_id,
        "jd_version_number": output.get("jd_version_number")
    }))

def get_results_table(role):
    role_to_table = {
        "java_developer_intern": "sys-ai-java-results",
        "devops_engineer_intern": "sys-ai-devops-results",
        "ai_tester_intern": "sys-ai-ai-tester-results",
        "manual_automation_testing_intern": "sys-ai-manual-automation-results",
        "ui_ux_designer_intern": "sys-ai-ui-ux-results",
    }

    safe_role = re.sub(r"[^a-z0-9-]", "-", role.lower()).strip("-")
    table_name = role_to_table.get(
        role,
        f"sys-ai-{safe_role}-results"
    )

    dynamodb = boto3.resource("dynamodb", region_name=REGION)
    client = dynamodb.meta.client

    try:
        client.describe_table(TableName=table_name)
        print(f"Results table already exists: {table_name}")

    except client.exceptions.ResourceNotFoundException:
        print(f"Creating results table: {table_name}")

        client.create_table(
            TableName=table_name,
            AttributeDefinitions=[
                {"AttributeName": "resume_id", "AttributeType": "S"},
                {"AttributeName": "status", "AttributeType": "S"},
                {"AttributeName": "timestamp", "AttributeType": "S"},
            ],
            KeySchema=[
                {"AttributeName": "resume_id", "KeyType": "HASH"}
            ],
            BillingMode="PAY_PER_REQUEST",
            GlobalSecondaryIndexes=[
                {
                    "IndexName": "status-timestamp-index",
                    "KeySchema": [
                        {"AttributeName": "status", "KeyType": "HASH"},
                        {"AttributeName": "timestamp", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        )

        client.get_waiter("table_exists").wait(
            TableName=table_name
        )

        print(f"Results table is ready: {table_name}")

    return dynamodb.Table(table_name)

def _screen_resume_without_claim(bucket, key):
    if bucket != BUCKET:
        raise ValueError(f"Unexpected source bucket: {bucket}")

    role = detect_role(key)
    jd = get_approved_jd(role)

    # Build a result ID from the resume object and approved JD version/content.
    # This prevents an old result being reused after a resume or JD is updated.
    head = s3.head_object(Bucket=BUCKET, Key=key)
    resume_fingerprint = (
        head.get("VersionId")
        or head.get("ETag", "").strip('"')
        or str(head.get("LastModified", ""))
    )
    jd_fingerprint = jd.get("content_sha256") or hashlib.sha256(
        jd["content"].encode("utf-8")
    ).hexdigest()
    identity = f"{bucket}/{key}/{resume_fingerprint}/{jd_fingerprint}"
    result_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    result_key = f"{RESULT_PREFIX.rstrip('/')}/{result_id}.json"

    # Reuse only a complete result for this exact resume object and JD version.
    try:
        existing_result = s3.get_object(Bucket=BUCKET, Key=result_key)
        try:
            existing_output = json.loads(
                existing_result["Body"].read().decode("utf-8")
            )
        finally:
            existing_result["Body"].close()

        existing_categories = existing_output.get("category_evaluations")
        existing_breakdown = existing_output.get("score_breakdown")
        if (
            isinstance(existing_categories, dict)
            and set(existing_categories) == set(WEIGHTS)
            and isinstance(existing_breakdown, dict)
            and set(existing_breakdown) == set(WEIGHTS)
        ):
            save_screening_result(result_id, result_key, existing_output)
            print(json.dumps({
                "status": "ALREADY_PROCESSED_AND_DYNAMODB_SYNCED",
                "result_key": result_key,
            }))
            return

        print("Incomplete cached result found; reprocessing with Gemini.")

    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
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
You are an evidence-based recruitment screening assistant.
Evaluate this resume only against the job description and use only work-related evidence.

Evaluate each of these six categories independently:
- technical_skills (weight 35): required languages, frameworks, tools and technical knowledge
- experience (weight 20): relevant work experience, internships, responsibilities and duration
- education (weight 15): required degree, qualification and relevant academic background
- projects (weight 10): relevance, technologies used and demonstrated contribution
- additional_requirements (weight 10): explicit certifications, domain knowledge and other job requirements
- location_suitability (weight 10): compatibility with the JD's stated work mode, location constraints,
  and explicit willingness/availability to relocate where required

For every category return:
- score: a number from 0 to 100 when there is sufficient resume/JD evidence; otherwise null
- evidence_status: "available" or "insufficient"
- evidence: concise explanation referencing resume evidence and the relevant JD requirement

If evidence_status is "insufficient", score must be null.
Do not treat missing resume information as proof that the candidate lacks a skill.
If the JD does not state a location or work-mode requirement, mark location_suitability as insufficient.
Do not penalize someone merely for living in another city when remote work is permitted.
Never infer protected or personal characteristics, age, gender, religion, caste, disability,
marital status, or other non-job-related traits.
Do not invent qualifications or experience.
Do not calculate an overall score or recommendation; Python will do that.
Return valid JSON only with exactly the fields in the response schema.

Extract candidate_location only from explicit resume text. Never infer it from phone numbers,
schools, employers or other clues. Do not return a street address. If absent, use
"Not specified in resume".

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
            "category_evaluations": {
                "type": "object",
                "properties": {
                    category: {
                        "type": "object",
                        "properties": {
                            "score": {"type": "number", "nullable": True},
                            "evidence_status": {
                                "type": "string",
                                "enum": ["available", "insufficient"],
                            },
                            "evidence": {"type": "string"},
                        },
                        "required": ["score", "evidence_status", "evidence"],
                    }
                    for category in WEIGHTS
                },
                "required": list(WEIGHTS.keys()),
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
        },
        "required": [
            "candidate_location",
            "category_evaluations",
            "matched_skills",
            "missing_or_weak_skills",
            "relevant_experience",
            "evidence_based_reasoning",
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

    final_score, score_breakdown, requires_hr_review = calculate_weighted_score(
        result["category_evaluations"]
    )
    recommendation = make_recommendation(final_score, requires_hr_review)

    if set(result["category_evaluations"]) != set(WEIGHTS):
        raise ValueError("Cannot save result: Gemini evaluation is missing one or more categories.")
    if set(score_breakdown) != set(WEIGHTS):
        raise ValueError("Cannot save result: score breakdown is missing one or more categories.")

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
        "resume_fingerprint": resume_fingerprint,
        "jd_fingerprint": jd_fingerprint,
        "candidate_location": result["candidate_location"],
        "category_evaluations": result["category_evaluations"],
        "score_breakdown": score_breakdown,
        "available_weight_percent": sum(
            WEIGHTS[name]
            for name, evaluation in result["category_evaluations"].items()
            if evaluation["evidence_status"] == "available"
        ),
        "match_score_0_to_100": final_score,
        "requires_hr_review": requires_hr_review,
        "matched_skills": result["matched_skills"],
        "missing_or_weak_skills": result["missing_or_weak_skills"],
        "relevant_experience": result["relevant_experience"],
        "evidence_based_reasoning": result["evidence_based_reasoning"],
        "recommendation": recommendation,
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
        "category_names": list(output["category_evaluations"].keys()),
        "available_weight_percent": output["available_weight_percent"],
        "requires_hr_review": output["requires_hr_review"],
        "recommendation": output["recommendation"],
    }))


TRANSIENT_CODES = {408, 429, 500, 502, 503, 504}
TRANSIENT_STATUSES = {"UNAVAILABLE", "RESOURCE_EXHAUSTED", "DEADLINE_EXCEEDED", "INTERNAL", "ABORTED"}

def _is_transient_gemini_error(exc):
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    status = getattr(exc, "status", None)
    return (isinstance(code, int) and code in TRANSIENT_CODES) or (isinstance(status, str) and status.upper() in TRANSIENT_STATUSES)

def _claim(processing_id):
    now, owner = int(time.time()), str(uuid.uuid4())
    try:
        idempotency_table.put_item(Item={"processing_id": processing_id, "state": "PROCESSING", "owner_token": owner, "lease_until": now + LEASE_SECONDS}, ConditionExpression="attribute_not_exists(processing_id)")
        return owner
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        item = idempotency_table.get_item(Key={"processing_id": processing_id}, ConsistentRead=True).get("Item")
        if not item:
            raise RuntimeError("Item is already being processed.")
        state = item.get("state") or item.get("status")
        if state == "COMPLETED":
            return False
        if state in ("PROCESSING", "IN_PROGRESS") and int(item.get("lease_until") or item.get("lease_expires_at") or 0) > now:
            raise RuntimeError("Item is already being processed.")
        idempotency_table.update_item(Key={"processing_id": processing_id}, UpdateExpression="SET #state = :p, owner_token = :o, lease_until = :e", ExpressionAttributeNames={"#state": "state"}, ExpressionAttributeValues={":p": "PROCESSING", ":o": owner, ":e": now + LEASE_SECONDS})
        return owner

def _mark_complete(processing_id, owner_token, result_key=None):
    expr = "SET #state = :c, result_s3_key = :r REMOVE owner_token, lease_until" if result_key else "SET #state = :c REMOVE owner_token, lease_until"
    vals = {":c": "COMPLETED", ":o": owner_token, **({":r": result_key} if result_key else {})}
    idempotency_table.update_item(Key={"processing_id": processing_id}, UpdateExpression=expr, ConditionExpression="owner_token = :o", ExpressionAttributeNames={"#state": "state"}, ExpressionAttributeValues=vals)

def _release_claim(processing_id, owner_token):
    idempotency_table.update_item(Key={"processing_id": processing_id}, UpdateExpression="SET #state = :f REMOVE owner_token, lease_until", ConditionExpression="owner_token = :o", ExpressionAttributeNames={"#state": "state"}, ExpressionAttributeValues={":f": "FAILED", ":o": owner_token})

def _complete_recovered_result(processing_id, result_key, output):
    save_screening_result(processing_id, result_key, output)
    idempotency_table.update_item(Key={"processing_id": processing_id}, UpdateExpression="SET #state = :c, #status = :c, result_s3_key = :r REMOVE owner_token, lease_expires_at, lease_until", ExpressionAttributeNames={"#state": "state", "#status": "status"}, ExpressionAttributeValues={":c": "COMPLETED", ":r": result_key})

def lambda_handler(event, context):
    failures = []
    for rec in event.get("Records", []):
        mid = rec.get("messageId")
        try:
            for s3_rec in json.loads(rec["body"]).get("Records", []):
                if not s3_rec.get("eventName", "").startswith("ObjectCreated:"):
                    continue
                try:
                    obj = s3_rec["s3"]["object"]
                    key = urllib.parse.unquote_plus(obj["key"])
                    if not key.startswith(RESULT_PREFIX):
                        screen_resume(s3_rec["s3"]["bucket"]["name"], key, s3_rec.get("eventTime"), obj.get("eTag"))
                except Exception:
                    if mid and not any(f["itemIdentifier"] == mid for f in failures):
                        failures.append({"itemIdentifier": mid})
        except Exception:
            if mid and not any(f["itemIdentifier"] == mid for f in failures):
                failures.append({"itemIdentifier": mid})
    return {"batchItemFailures": failures}

def screen_resume(bucket, key, event_time=None, etag=None):
    if bucket != BUCKET:
        raise ValueError(f"Unexpected source bucket: {bucket}")
    jd = get_approved_jd(detect_role(key))
    head = s3.head_object(Bucket=BUCKET, Key=key)
    rfp = head.get("VersionId") or head.get("ETag", "").strip(chr(34)) or str(head.get("LastModified", ""))
    jfp = jd.get("content_sha256") or hashlib.sha256(jd["content"].encode()).hexdigest()
    pid = hashlib.sha256(f"{bucket}/{key}/{rfp}/{jfp}".encode()).hexdigest()
    rkey = f"{RESULT_PREFIX.rstrip(chr(47))}/{pid}.json"
    tok = uuid.uuid4().hex
    if not claim_processing(pid, tok):
        return
    try:
        _screen_resume_without_claim(bucket, key)
        complete_processing(pid, tok, rkey)
    except Exception:
        release_processing(pid, tok)
        raise
