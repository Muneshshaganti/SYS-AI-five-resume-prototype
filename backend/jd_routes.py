
import os
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from jd_versioning import calculate_content_hash

router = APIRouter(prefix="/api/v1/jds", tags=["Job Descriptions"])

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
TABLE_NAME = "sys-ai-jd-versions"

dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
jd_table = dynamodb.Table(TABLE_NAME)

SUPPORTED_ROLES = {
    "devops_engineer_intern",
    "manual_automation_testing_intern",
    "java_developer_intern",
    "ui_ux_designer_intern",
    "ai_tester_intern",
}


class JDCreateRequest(BaseModel):
    role: str
    content: str = Field(min_length=20)


@router.post("/")
def create_jd(request: JDCreateRequest):
    role = request.role.strip().lower()
    content = request.content.strip()

    if role not in SUPPORTED_ROLES:
        raise HTTPException(
            status_code=400,
            detail="This role is not currently supported by the screening Lambda."
        )

    if not content:
        raise HTTPException(status_code=400, detail="JD content cannot be empty.")

    try:
        response = jd_table.query(
            KeyConditionExpression=Key("PK").eq(f"ROLE#{role}")
        )

        items = response.get("Items", [])

        while "LastEvaluatedKey" in response:
            response = jd_table.query(
                KeyConditionExpression=Key("PK").eq(f"ROLE#{role}"),
                ExclusiveStartKey=response["LastEvaluatedKey"]
            )
            items.extend(response.get("Items", []))

        versions = [
            int(item["version_number"])
            for item in items
            if str(item.get("version_number", "")).isdigit()
        ]

        next_version = max(versions, default=0) + 1

        item = {
            "PK": f"ROLE#{role}",
            "SK": f"VERSION#{next_version:06d}",
            "role": role,
            "version_number": str(next_version),
            "status": "draft",
            "content": content,
            "content_sha256": calculate_content_hash(content),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        jd_table.put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)"
        )

        return {
            "status": "success",
            "message": "JD draft created successfully",
            "jd": item
        }

    except Exception as error:
        if error.__class__.__name__ == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=409,
                detail="This JD version already exists."
            )

        raise HTTPException(status_code=500, detail=str(error))


@router.get("/{role}")
def get_jd_versions(role: str):
    role = role.strip().lower()

    if role not in SUPPORTED_ROLES:
        raise HTTPException(status_code=400, detail="Unsupported role.")

    try:
        response = jd_table.query(
            KeyConditionExpression=Key("PK").eq(f"ROLE#{role}")
        )

        items = response.get("Items", [])

        while "LastEvaluatedKey" in response:
            response = jd_table.query(
                KeyConditionExpression=Key("PK").eq(f"ROLE#{role}"),
                ExclusiveStartKey=response["LastEvaluatedKey"]
            )
            items.extend(response.get("Items", []))

        items.sort(key=lambda item: int(item.get("version_number", "0")))

        return {
            "status": "success",
            "role": role,
            "total_versions": len(items),
            "versions": items
        }

    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error))
