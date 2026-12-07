
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.ats_configuration import ATSConfiguration
from app.models.job import Job
from app.models.user import User
from app.schemas.ats_configuration import (
    ATSConfigurationCreate,
    ATSConfigurationUpdate,
    ATSConfigurationResponse,
)
from app.core.auth import require_role


router = APIRouter(
    prefix="/api/v1/ats-configurations",
    tags=["ATS Configuration"]
)


# ============================================================
# 1. DYNAMIC ROLE VALIDATION
# ============================================================

def validate_role(db: Session, role: str):
    job = (
        db.query(Job)
        .filter(Job.role_code == role)
        .first()
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail=f"No job found for role: {role}"
        )

    return job


# ============================================================
# 2. GET NEXT CONFIGURATION VERSION
# ============================================================

def get_next_version(db: Session, role: str) -> int:
    latest = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.role == role)
        .order_by(ATSConfiguration.version_number.desc())
        .first()
    )

    return latest.version_number + 1 if latest else 1


# ============================================================
# 3. CREATE ATS CONFIGURATION
# ============================================================

@router.post(
    "/",
    response_model=ATSConfigurationResponse
)
def create_ats_configuration(
    config_data: ATSConfigurationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    validate_role(db, config_data.role)

    new_config = ATSConfiguration(
        role=config_data.role,
        version_number=get_next_version(db, config_data.role),
        technical_skills=config_data.technical_skills,
        experience=config_data.experience,
        education=config_data.education,
        projects=config_data.projects,
        additional_requirements=config_data.additional_requirements,
        location_suitability=config_data.location_suitability,
        minimum_threshold=config_data.minimum_threshold,
        status="draft",
        created_by=current_user.id
    )

    db.add(new_config)
    db.commit()
    db.refresh(new_config)

    return new_config


# ============================================================
# 4. GET LATEST ATS CONFIGURATION
# ============================================================

@router.get(
    "/{role}",
    response_model=ATSConfigurationResponse
)
def get_ats_configuration(
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    validate_role(db, role)

    config = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.role == role)
        .order_by(ATSConfiguration.version_number.desc())
        .first()
    )

    if not config:
        raise HTTPException(
            status_code=404,
            detail="No ATS configuration found for this role"
        )

    return config


# ============================================================
# 5. GET CONFIGURATION VERSION HISTORY
# ============================================================

@router.get(
    "/{role}/versions",
    response_model=list[ATSConfigurationResponse]
)
def get_ats_configuration_versions(
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    validate_role(db, role)

    return (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.role == role)
        .order_by(ATSConfiguration.version_number.desc())
        .all()
    )


# ============================================================
# 6. UPDATE EXISTING DRAFT CONFIGURATION
# ============================================================

@router.put(
    "/{config_id}",
    response_model=ATSConfigurationResponse
)
def update_ats_configuration(
    config_id: int,
    config_data: ATSConfigurationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    config = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.id == config_id)
        .first()
    )

    if not config:
        raise HTTPException(
            status_code=404,
            detail="ATS configuration not found"
        )

    if config.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft configurations can be edited"
        )

    for field, value in config_data.model_dump().items():
        setattr(config, field, value)

    db.commit()
    db.refresh(config)

    return config


# ============================================================
# 7. SUBMIT CONFIGURATION FOR APPROVAL
# ============================================================

@router.post(
    "/{config_id}/submit",
    response_model=ATSConfigurationResponse
)
def submit_ats_configuration(
    config_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    config = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.id == config_id)
        .first()
    )

    if not config:
        raise HTTPException(
            status_code=404,
            detail="ATS configuration not found"
        )

    if config.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft configurations can be submitted"
        )

    config.status = "pending_approval"

    db.commit()
    db.refresh(config)

    return config


# ============================================================
# 8. APPROVE CONFIGURATION
# ============================================================

@router.post(
    "/{config_id}/approve",
    response_model=ATSConfigurationResponse
)
def approve_ats_configuration(
    config_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    config = (
        db.query(ATSConfiguration)
        .filter(ATSConfiguration.id == config_id)
        .first()
    )

    if not config:
        raise HTTPException(
            status_code=404,
            detail="ATS configuration not found"
        )

    if config.status != "pending_approval":
        raise HTTPException(
            status_code=400,
            detail="Only pending configurations can be approved"
        )

    config.status = "approved"
    config.approved_by = current_user.id
    config.approved_at = datetime.utcnow()

    db.commit()
    db.refresh(config)

    return config


# ============================================================
# 9. RESET TO LATEST APPROVED CONFIGURATION
# ============================================================

@router.post(
    "/{role}/reset",
    response_model=ATSConfigurationResponse
)
def reset_ats_configuration(
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("HR Admin"))
):
    validate_role(db, role)

    approved_config = (
        db.query(ATSConfiguration)
        .filter(
            ATSConfiguration.role == role,
            ATSConfiguration.status == "approved"
        )
        .order_by(ATSConfiguration.version_number.desc())
        .first()
    )

    if not approved_config:
        raise HTTPException(
            status_code=404,
            detail="No approved configuration exists to reset to"
        )

    new_config = ATSConfiguration(
        role=role,
        version_number=get_next_version(db, role),
        technical_skills=approved_config.technical_skills,
        experience=approved_config.experience,
        education=approved_config.education,
        projects=approved_config.projects,
        additional_requirements=approved_config.additional_requirements,
        location_suitability=approved_config.location_suitability,
        minimum_threshold=approved_config.minimum_threshold,
        status="draft",
        created_by=current_user.id
    )

    db.add(new_config)
    db.commit()
    db.refresh(new_config)

    return new_config
