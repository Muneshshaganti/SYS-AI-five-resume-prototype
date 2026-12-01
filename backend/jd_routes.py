
import os
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.models.user import User
from app.core.auth import require_role
from jd_versioning import calculate_content_hash


router = APIRouter(
    prefix="/api/v1/jds",
    tags=["Job Descriptions"]
)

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


# --------------------------------
# 1. Create JD
# HR Admin only
# --------------------------------

@router.post("/")
def create_jd(
    request: JDCreateRequest,
    current_user: User = Depends(require_role("HR Admin"))
):
    role = request.role.strip().lower()
    content = request.content.strip()

    if role not in SUPPORTED_ROLES:
        raise HTTPException(
            status_code=400,
            detail="This role is not currently supported by the screening Lambda."
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="JD content cannot be empty."
        )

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

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# --------------------------------
# 2. Get JD Versions
# HR Admin only
# --------------------------------

@router.get("/{role}")
def get_jd_versions(
    role: str,
    current_user: User = Depends(require_role("HR Admin"))
):
    role = role.strip().lower()

    if role not in SUPPORTED_ROLES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported role."
        )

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

        items.sort(
            key=lambda item: int(item.get("version_number", "0"))
        )

        return {
            "status": "success",
            "role": role,
            "total_versions": len(items),
            "versions": items
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )

class JDUpdateRequest(BaseModel):
    content: str = Field(min_length=20)


@router.put("/{role}/{version_number}")
def update_jd(
    role: str,
    version_number: int,
    request: JDUpdateRequest,
    current_user: User = Depends(require_role("HR Admin"))
):
    role = role.strip().lower()
    content = request.content.strip()

    if role not in SUPPORTED_ROLES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported role."
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="JD content cannot be empty."
        )

    pk = f"ROLE#{role}"
    sk = f"VERSION#{version_number:06d}"

    try:
        # Retrieve the existing JD version
        response = jd_table.get_item(
            Key={
                "PK": pk,
                "SK": sk
            }
        )

        jd_item = response.get("Item")

        if not jd_item:
            raise HTTPException(
                status_code=404,
                detail="JD version not found."
            )

        # Only draft versions can be edited
        if jd_item.get("status") != "draft":
            raise HTTPException(
                status_code=400,
                detail="Only draft JD versions can be edited."
            )

        updated_at = datetime.now(timezone.utc).isoformat()

        # Update the existing draft
        jd_table.update_item(
            Key={
                "PK": pk,
                "SK": sk
            },
            UpdateExpression=(
                "SET #content = :content, "
                "content_sha256 = :content_hash, "
                "updated_at = :updated_at"
            ),
            ConditionExpression="#status = :draft",
            ExpressionAttributeNames={
                "#content": "content",
                "#status": "status"
            },
            ExpressionAttributeValues={
                ":content": content,
                ":content_hash": calculate_content_hash(content),
                ":updated_at": updated_at,
                ":draft": "draft"
            }
        )

        return {
            "status": "success",
            "message": "JD draft updated successfully",
            "role": role,
            "version_number": version_number,
            "updated_at": updated_at
        }

    except HTTPException:
        raise

    except Exception as error:
        if error.__class__.__name__ == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=409,
                detail="JD status changed. Only draft versions can be edited."
            )

        raise HTTPException(
            status_code=500,
            detail="Unable to update JD."
        )


# --------------------------------
# 4. Approve JD
# HR Admin only
# --------------------------------

@router.post("/{role}/{version_number}/approve")
def approve_jd(
    role: str,
    version_number: int,
    current_user: User = Depends(require_role("HR Admin"))
):
    role = role.strip().lower()

    if role not in SUPPORTED_ROLES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported role."
        )

    pk = f"ROLE#{role}"
    sk = f"VERSION#{version_number:06d}"
    approved_at = datetime.now(timezone.utc).isoformat()

    try:
        response = jd_table.update_item(
            Key={
                "PK": pk,
                "SK": sk
            },
            UpdateExpression=(
                "SET #status = :approved, "
                "approved_by = :approved_by, "
                "approved_at = :approved_at"
            ),
            ConditionExpression=(
                "attribute_exists(PK) AND #status = :pending"
            ),
            ExpressionAttributeNames={
                "#status": "status"
            },
            ExpressionAttributeValues={
                ":approved": "approved",
                ":pending": "pending_approval",
                ":approved_by": current_user.id,
                ":approved_at": approved_at
            },
            ReturnValues="ALL_NEW"
        )

        return {
            "status": "success",
            "message": "JD approved successfully.",
            "jd": response["Attributes"]
        }

    except Exception as error:
        if error.__class__.__name__ == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=409,
                detail="JD not found or JD is not pending approval."
            )

        raise HTTPException(
            status_code=500,
            detail="Unable to approve JD."
        )
