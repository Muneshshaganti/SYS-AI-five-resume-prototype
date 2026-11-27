import hashlib
import os
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = os.getenv("AWS_REGION", "ap-south-1")
TABLE_NAME = os.getenv("JD_TABLE_NAME", "sys-ai-jd-versions")

ROOT = Path(__file__).resolve().parent

JDS = {
    "manual_automation_testing_intern":
        ROOT / "backend" / "job_description.txt",
    "ai_tester_intern":
        ROOT / "backend" / "job_description_ai_tester.txt",
    "devops_engineer_intern":
        ROOT / "backend" / "job_description_devops.txt",
}

session = boto3.Session(
    profile_name=os.getenv("AWS_PROFILE") or None,
    region_name=REGION,
)
table = session.resource("dynamodb").Table(TABLE_NAME)

# Validate every JD before writing anything.
items = []

for role, path in JDS.items():
    if not path.is_file():
        raise FileNotFoundError(f"Missing JD file: {path}")

    content = path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"JD file is empty: {path}")

    items.append({
        "PK": f"ROLE#{role}",
        "SK": "VERSION#000001",
        "status": "approved",
        "content": content,
        "version_number": 1,
        "content_sha256": hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest(),
    })

print(f"Target table: {TABLE_NAME} ({REGION})")
print("AWS profile: " + (os.getenv("AWS_PROFILE") or "default credential chain"))
print(f"Validated {len(items)} non-empty JD files.")
print("Roles in this seed run: " + ", ".join(sorted(JDS)))

for item in items:
    key = {"PK": item["PK"], "SK": item["SK"]}

    existing = table.get_item(
        Key=key,
        ConsistentRead=True,
    ).get("Item")

    if existing:
        if (
            existing.get("content_sha256") == item["content_sha256"]
            and existing.get("content") == item["content"]
            and existing.get("status") == "approved"
            and int(existing.get("version_number", 0)) == 1
        ):
            print(f"ALREADY PRESENT AND APPROVED: {item['PK']}")
            continue

        raise RuntimeError(
            f"Existing record differs or is not approved: {item['PK']}. "
            "No overwrite performed. Review this record before proceeding."
        )

    try:
        table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(PK) AND attribute_not_exists(SK)"
            ),
        )
        print(f"CREATED AND APPROVED: {item['PK']} version 1")

    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise RuntimeError(
                f"Record appeared during seeding: {item['PK']}. "
                "No overwrite performed; inspect the existing record."
            ) from exc
        raise

print("JD seeding completed.")
