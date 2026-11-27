import hashlib
import json
import os
import re
import traceback
import urllib.parse
import time
import uuid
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
RESULTS_TABLE = os.getenv("RESULTS_TABLE_NAME", "sys-ai-screening-results")
IDEMPOTENCY_TABLE = os.getenv("IDEMPOTENCY_TABLE_NAME", "sys-ai-resume-idempotency")
SECRET_ID = os.getenv("GEMINI_SECRET_ID", "sys-ai/gemini-api-key")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
RESULT_PREFIX = os.getenv("RESULT_PREFIX", "screening-results/")
MAX_TEXT_CHARS = int(os.getenv("MAX_TEXT_CHARS", "30000"))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "100"))
MAX_RESUME_BYTES = int(os.getenv("MAX_RESUME_BYTES", str(10 * 1024 * 1024)))
# Lambda functions can run for up to 900 seconds. Keep the default lease longer
# than that maximum so a healthy invocation cannot be reclaimed mid-processing.
LEASE_SECONDS = int(os.getenv("PROCESSING_LEASE_SECONDS", "1200"))
RETRY_ATTEMPTS = int(os.getenv("GEMINI_RETRY_ATTEMPTS", "3"))

s3 = boto3.client("s3", region_name=REGION)
secrets = boto3.client("secretsmanager", region_name=REGION)
jd_table = boto3.resource("dynamodb", region_name=REGION).Table(JD_TABLE)
results_table = boto3.resource("dynamodb", region_name=REGION).Table(RESULTS_TABLE)
idempotency_table = boto3.resource("dynamodb", region_name=REGION).Table(IDEMPOTENCY_TABLE)


def detect_role(key):
    # Split CamelCase/acronym boundaries before lowercasing so explicit names
    # such as JavaBackendEngineer.pdf can be recognized without guessing.
    key = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", key)
    key = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key)
    normalized = re.sub(r"\s+", " ", key.lower().replace("_", " ").replace("-", " "))
    folder = normalized.split("/", 1)[0]
    patterns = (
        (r"^(devops resumes?|dev ops resumes?)$", "devops_engineer_intern"),
        (r"^(ai tester resumes?|ai testing resumes?)$", "ai_tester_intern"),
        (r"^(manual automation resumes?|manual and automation resumes?)$", "manual_automation_testing_intern"),
        (r"^(java resumes?|java developer resumes?)$", "java_developer_intern"),
        (r"^(ui ux resumes?|ui ux designer resumes?)$", "ui_ux_designer_intern"),
    )
    for candidate in (folder, normalized):
        for pattern, role in patterns:
            if re.search(pattern, candidate):
                return role
    fallbacks = (
        (("java developer", "java backend engineer"), "java_developer_intern"),
        (("ui ux", "ui/ux"), "ui_ux_designer_intern"),
        (("devops", "dev ops"), "devops_engineer_intern"),
        (("ai tester", "ai testing"), "ai_tester_intern"),
    )
    for phrases, role in fallbacks:
        if any(p in normalized for p in phrases):
            return role
    if "manual" in normalized and "automation" in normalized:
        return "manual_automation_testing_intern"
    raise ValueError("Cannot identify JD role from S3 prefix or filename. Use a role-specific prefix or filename; refusing to guess.")


def get_approved_jd(role):
    response = jd_table.query(KeyConditionExpression=Key("PK").eq(f"ROLE#{role}"))
    versions = response.get("Items", [])
    while response.get("LastEvaluatedKey"):
        response = jd_table.query(KeyConditionExpression=Key("PK").eq(f"ROLE#{role}"), ExclusiveStartKey=response["LastEvaluatedKey"])
        versions.extend(response.get("Items", []))
    approved = [x for x in versions if x.get("status") == "approved" and isinstance(x.get("content"), str) and x["content"].strip()]
    if not approved:
        raise ValueError(f"No approved JD version found for role {role}.")
    return max(approved, key=lambda x: int(x.get("version_number", 0)))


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

def _is_transient_gemini_error(exc):
    """Return True only for retryable API/transport status codes.

    The Google GenAI SDK exposes HTTP codes and API status names on its API
    exceptions. Avoid parsing exception-message text because messages are
    unstable and can contain unrelated numbers.
    """
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True

    # The Google GenAI SDK may surface transport exceptions from its HTTP
    # client. Inspect class names across the MRO without depending on a
    # specific HTTP-client package being installed by the application.
    transport_exception_names = {
        "TimeoutException",
        "ConnectTimeout",
        "ReadTimeout",
        "WriteTimeout",
        "ConnectError",
        "NetworkError",
    }
    if any(
        base.__name__ in transport_exception_names
        for base in type(exc).__mro__
    ):
        return True

    transient_http_codes = {408, 429, 500, 502, 503, 504}
    transient_api_statuses = {
        "DEADLINE_EXCEEDED",
        "INTERNAL",
        "RESOURCE_EXHAUSTED",
        "SERVICE_UNAVAILABLE",
        "UNAVAILABLE",
    }

    values = [
        getattr(exc, "code", None),
        getattr(exc, "status_code", None),
        getattr(exc, "status", None),
    ]
    response = getattr(exc, "response", None)
    if response is not None:
        values.append(getattr(response, "status_code", None))

    for value in values:
        if value is None:
            continue
        try:
            if int(value) in transient_http_codes:
                return True
        except (TypeError, ValueError):
            pass
        normalized = str(value).strip().upper().replace(" ", "_")
        if normalized in transient_api_statuses:
            return True
    return False


def extract_text(filename, raw_bytes):
    suffix = os.path.splitext(filename.lower())[1]
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(raw_bytes))
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValueError(f"PDF exceeds page limit ({MAX_PDF_PAGES}).")
        parts = []
        remaining = MAX_TEXT_CHARS
        for page in reader.pages:
            if remaining <= 0:
                break
            text = page.extract_text() or ""
            parts.append(text[:remaining])
            remaining -= len(text)
        return "\n".join(parts).strip()
    if suffix == ".docx":
        doc = Document(BytesIO(raw_bytes))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(parts)[:MAX_TEXT_CHARS].strip()
    raise ValueError("Unsupported resume type. Only PDF and DOCX are accepted.")


def parse_response(text):
    text = text.strip()
    # Accept plain JSON and JSON wrapped in Markdown code fences.
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.IGNORECASE | re.DOTALL)
    if fence_match:
        text = fence_match.group(1).strip()
    data = json.loads(text)
    from backend.response_validator import validate_screening_result
    return validate_screening_result(data)


def _result_identity(bucket, key, version_id=None, etag=None):
    identity = {"bucket": bucket, "key": key, "version_id": version_id or "", "etag": etag or ""}
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


def _read_saved_result(result_key, resume_id, bucket, key):
    try:
        obj = s3.get_object(Bucket=BUCKET, Key=result_key)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code in ("404", "NoSuchKey", "NotFound") or status == 404:
            return None
        raise
    body = obj["Body"]
    try:
        saved = json.loads(body.read().decode("utf-8"))
    finally:
        body.close()
    if not isinstance(saved, dict) or saved.get("resume_id") != resume_id or saved.get("source_bucket") != bucket or saved.get("source_key") != key or saved.get("status") != "COMPLETED":
        raise ValueError("Existing screening result failed identity/status validation.")
    return saved


def save_screening_result(resume_id, result_s3_key, output):
    score = output.get("match_score_0_to_100")
    item = {
        "resume_id": resume_id, "resume_s3_key": output["source_key"],
        "result_s3_key": result_s3_key, "timestamp": output["created_at"],
        "status": "COMPLETED", "role": output["role"],
        "jd_version_number": output.get("jd_version_number"),
        "jd_content_sha256": output.get("jd_content_sha256"),
        "jd_status": output.get("jd_status"),
        "candidate_location": output.get("candidate_location"),
        "matched_skills": output.get("matched_skills", []),
        "missing_or_weak_skills": output.get("missing_or_weak_skills", []),
        "relevant_experience": output.get("relevant_experience"),
        "evidence_based_reasoning": output.get("evidence_based_reasoning"),
        "recommendation": output.get("recommendation"), "model": output.get("model"),
        "input_tokens": output.get("input_tokens"), "output_tokens": output.get("output_tokens"),
    }
    if score is not None:
        item["match_score_0_to_100"] = Decimal(str(score))
    item = {k: v for k, v in item.items() if v is not None}
    results_table.put_item(Item=item)
    print(json.dumps({"status": "DYNAMODB_SAVED", "resume_id": resume_id}))


def _claim(resume_id):
    now = int(time.time())
    owner_token = str(uuid.uuid4())
    try:
        idempotency_table.put_item(
            Item={"processing_id": resume_id, "state": "PROCESSING", "owner_token": owner_token, "lease_until": now + LEASE_SECONDS, "updated_at": now},
            ConditionExpression="attribute_not_exists(processing_id)",
        )
        return owner_token
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise
    try:
        current = idempotency_table.get_item(Key={"processing_id": resume_id}, ConsistentRead=True).get("Item", {})
    except Exception:
        raise
    if current.get("state") == "COMPLETED":
        return False
    if int(current.get("lease_until", 0)) < now:
        try:
            idempotency_table.update_item(
                Key={"processing_id": resume_id},
                UpdateExpression="SET #s=:processing, owner_token=:owner, lease_until=:lease, updated_at=:now",
                ConditionExpression="lease_until < :now OR attribute_not_exists(lease_until)",
                ExpressionAttributeNames={"#s": "state"},
                ExpressionAttributeValues={":processing": "PROCESSING", ":owner": owner_token, ":lease": now + LEASE_SECONDS, ":now": now},
            )
            return owner_token
        except ClientError as claim_exc:
            if claim_exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                raise RuntimeError("Resume is already being processed; retry later.")
            raise
    raise RuntimeError("Resume is already being processed; retry later.")


def _mark_complete(resume_id, owner_token):
    idempotency_table.update_item(
        Key={"processing_id": resume_id},
        UpdateExpression="SET #s=:completed, updated_at=:now REMOVE lease_until",
        ConditionExpression="owner_token = :owner",
        ExpressionAttributeNames={"#s": "state"},
        ExpressionAttributeValues={":completed": "COMPLETED", ":now": int(time.time()), ":owner": owner_token},
    )


def _complete_recovered_result(resume_id, result_key, saved):
    # Reconcile the result table and idempotency state when S3 already has a
    # validated completed result. This recovery path is intentionally claim-free.
    save_screening_result(resume_id, result_key, saved)
    try:
        idempotency_table.update_item(
            Key={"processing_id": resume_id},
            UpdateExpression="SET #s=:completed, updated_at=:now REMOVE lease_until",
            ConditionExpression="#s <> :processing OR attribute_not_exists(owner_token)",
            ExpressionAttributeNames={"#s": "state"},
            ExpressionAttributeValues={":completed": "COMPLETED", ":processing": "PROCESSING", ":now": int(time.time())},
        )
    except ClientError as exc:
        # Do not overwrite an active worker's claim. Result persistence has
        # succeeded; the active owner will complete its own claim.
        if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise


def _release_claim(resume_id, owner_token):
    try:
        idempotency_table.update_item(
            Key={"processing_id": resume_id},
            UpdateExpression="SET #s=:failed, updated_at=:now REMOVE lease_until",
            ConditionExpression="owner_token = :owner",
            ExpressionAttributeNames={"#s": "state"},
            ExpressionAttributeValues={":failed": "FAILED", ":now": int(time.time()), ":owner": owner_token},
        )
    except Exception as exc:
        print(json.dumps({"status": "CLAIM_RELEASE_FAILED", "error": str(exc)}))


def screen_resume(bucket, key, version_id=None, etag=None):
    if bucket != BUCKET:
        raise ValueError(f"Unexpected source bucket: {bucket}")
    resume_id = _result_identity(bucket, key, version_id, etag)
    result_key = f"{RESULT_PREFIX.rstrip('/')}/{resume_id}.json"

    saved = _read_saved_result(result_key, resume_id, bucket, key)
    if saved:
        _complete_recovered_result(resume_id, result_key, saved)
        print(json.dumps({"status": "RECOVERED_EXISTING_RESULT", "result_key": result_key}))
        return

    owner_token = _claim(resume_id)
    if not owner_token:
        saved = _read_saved_result(result_key, resume_id, bucket, key)
        if saved:
            _complete_recovered_result(resume_id, result_key, saved)
            return
        raise RuntimeError("Idempotency state is complete but result is unavailable; investigate record.")

    try:
        # Claim first so duplicate invocations don't perform JD/API work.
        role = detect_role(key)
        jd = get_approved_jd(role)
        response = s3.get_object(Bucket=bucket, Key=key, **({"VersionId": version_id} if version_id else {}))
        try:
            raw_bytes = response["Body"].read(MAX_RESUME_BYTES + 1)
        finally:
            response["Body"].close()
        if len(raw_bytes) > MAX_RESUME_BYTES:
            raise ValueError(f"Resume exceeds maximum file size ({MAX_RESUME_BYTES} bytes).")
        resume_text = extract_text(key, raw_bytes)
        if not resume_text:
            raise ValueError("No selectable text extracted; scanned PDFs need OCR.")

        prompt = f"""
You are assisting with evidence-based recruitment screening. Evaluate only work-related evidence against the job description. Do not infer protected or personal characteristics, invent qualifications, or treat missing evidence as proof of absence. Return JSON only with:
match_score_0_to_100, matched_skills, missing_or_weak_skills, relevant_experience, evidence_based_reasoning, recommendation, candidate_location.
Choose recommendation exactly from: Shortlist for human review, Review manually, Low match for this JD.
The score is an AI-generated estimate, not a validated ATS score; all results require human review.
candidate_location must be extracted only from explicit resume text, no street address, and must not influence score or recommendation. If absent use Not specified in resume.
Cite specific resume evidence and JD requirements in reasoning.

JOB DESCRIPTION:
{jd["content"]}

RESUME TEXT:
{resume_text}
""".strip()
        client = get_gemini_client()
        schema = {
            "type": "object", "properties": {
                "candidate_location": {"type": "string"},
                "match_score_0_to_100": {"type": "number", "minimum": 0, "maximum": 100},
                "matched_skills": {"type": "array", "items": {"type": "string"}},
                "missing_or_weak_skills": {"type": "array", "items": {"type": "string"}},
                "relevant_experience": {"type": "string"},
                "evidence_based_reasoning": {"type": "string"},
                "recommendation": {"type": "string", "enum": ["Shortlist for human review", "Review manually", "Low match for this JD"]},
            },
            "required": ["candidate_location", "match_score_0_to_100", "matched_skills", "missing_or_weak_skills", "relevant_experience", "evidence_based_reasoning", "recommendation"],
            "additionalProperties": False,
        }
        model_response = None
        for attempt in range(RETRY_ATTEMPTS):
            try:
                model_response = client.models.generate_content(model=MODEL, contents=prompt, config={"response_mime_type": "application/json", "response_json_schema": schema})
                break
            except Exception as exc:
                # Retry only SDK/API errors identified by structured status codes.
                if not _is_transient_gemini_error(exc) or attempt == RETRY_ATTEMPTS - 1:
                    raise
                time.sleep(min(2 ** attempt, 8))
        if not getattr(model_response, "text", None):
            raise ValueError("Gemini returned an empty response.")
        result = parse_response(model_response.text)
        usage = getattr(model_response, "usage_metadata", None)
        output = {
            "status": "COMPLETED", "resume_id": resume_id, "source_bucket": bucket, "source_key": key,
            "role": role, "jd_version_number": int(jd["version_number"]) if jd.get("version_number") is not None else None,
            "jd_content_sha256": jd.get("content_sha256"), "jd_status": jd.get("status"),
            "candidate_location": result["candidate_location"],
            "match_score_0_to_100": round(float(result["match_score_0_to_100"]), 1),
            "matched_skills": result["matched_skills"], "missing_or_weak_skills": result["missing_or_weak_skills"],
            "relevant_experience": result["relevant_experience"], "evidence_based_reasoning": result["evidence_based_reasoning"],
            "recommendation": result["recommendation"], "model": MODEL,
            "input_tokens": getattr(usage, "prompt_token_count", None) if usage else None,
            "output_tokens": getattr(usage, "candidates_token_count", None) if usage else None,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        s3.put_object(Bucket=BUCKET, Key=result_key, Body=json.dumps(output, ensure_ascii=False).encode("utf-8"), ContentType="application/json")
        save_screening_result(resume_id, result_key, output)
        _mark_complete(resume_id, owner_token)
        print(json.dumps({"status": "SUCCESS", "source_key": key, "result_key": result_key, "score": output["match_score_0_to_100"]}))
    except Exception:
        _release_claim(resume_id, owner_token)
        raise


def lambda_handler(event, context):
    failures = []
    for record in event.get("Records", []):
        message_id = record.get("messageId")
        failed = False
        try:
            body = json.loads(record["body"])
            s3_records = body.get("Records", [])
            if not s3_records:
                print(json.dumps({"status": "IGNORED_MESSAGE", "message_id": message_id, "event": body.get("Event")}))
                continue
            # Isolate each embedded S3 event. Continue processing later records
            # even if one fails; the SQS message is retried as a whole and
            # successful records are protected by idempotency.
            for s3_record in s3_records:
                try:
                    if not s3_record.get("eventName", "").startswith("ObjectCreated:"):
                        continue
                    s3_info = s3_record["s3"]
                    bucket = s3_info["bucket"]["name"]
                    obj = s3_info["object"]
                    key = urllib.parse.unquote_plus(obj["key"])
                    if key.startswith(RESULT_PREFIX):
                        continue
                    screen_resume(bucket, key, obj.get("versionId"), obj.get("eTag"))
                except Exception as exc:
                    failed = True
                    print(json.dumps({"status": "S3_RECORD_FAILED", "message_id": message_id, "error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc(limit=8)}))
            if failed and message_id:
                failures.append({"itemIdentifier": message_id})
        except Exception as exc:
            print(json.dumps({"status": "FAILED", "message_id": message_id, "error_type": type(exc).__name__, "error": str(exc), "traceback": traceback.format_exc(limit=8)}))
            if message_id:
                failures.append({"itemIdentifier": message_id})
    return {"batchItemFailures": failures}
