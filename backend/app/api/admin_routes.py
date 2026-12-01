
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr

from app.db.session import get_db
from app.models.user import User, Role
from app.core.auth import require_role
from app.core.security import hash_password


router = APIRouter(
    prefix="/api/v1/admin",
    tags=["Admin"]
)


# -------------------------------
# Request Schemas
# -------------------------------

class HRAdminCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str


class HRAdminUpdate(BaseModel):
    full_name: str
    email: EmailStr


# -------------------------------
# 1. Create HR Admin
# POST /api/v1/admin/hr-admin
# Super Admin only
# -------------------------------

@router.post("/hr-admin")
def create_hr_admin(
    data: HRAdminCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("Super Admin"))
):
    if len(data.password) < 12:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 12 characters"
        )

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    role = db.query(Role).filter(
        Role.name == "HR Admin"
    ).first()

    if not role:
        raise HTTPException(
            status_code=500,
            detail="HR Admin role not found"
        )

    new_user = User(
        full_name=data.full_name,
        email=data.email,
        hashed_password=hash_password(data.password),
        role_id=role.id,
        is_active=True
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "HR Admin created successfully",
        "id": new_user.id,
        "full_name": new_user.full_name,
        "email": new_user.email,
        "role": role.name
    }


# -------------------------------
# 2. View All HR Admins
# GET /api/v1/admin/hr-admins
# Super Admin only
# -------------------------------

@router.get("/hr-admins")
def get_hr_admins(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("Super Admin"))
):
    hr_admins = (
        db.query(User)
        .join(Role)
        .filter(Role.name == "HR Admin")
        .all()
    )

    return {
        "total": len(hr_admins),
        "hr_admins": [
            {
                "id": admin.id,
                "full_name": admin.full_name,
                "email": admin.email,
                "role": admin.role.name,
                "is_active": admin.is_active,
                "created_at": admin.created_at
            }
            for admin in hr_admins
        ]
    }


# -------------------------------
# 3. View HR Admin By ID
# GET /api/v1/admin/hr-admins/{admin_id}
# Super Admin only
# -------------------------------

@router.get("/hr-admins/{admin_id}")
def get_hr_admin_by_id(
    admin_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("Super Admin"))
):
    hr_admin = (
        db.query(User)
        .join(Role)
        .filter(
            User.id == admin_id,
            Role.name == "HR Admin"
        )
        .first()
    )

    if not hr_admin:
        raise HTTPException(
            status_code=404,
            detail="HR Admin not found"
        )

    return {
        "id": hr_admin.id,
        "full_name": hr_admin.full_name,
        "email": hr_admin.email,
        "role": hr_admin.role.name,
        "is_active": hr_admin.is_active,
        "created_at": hr_admin.created_at
    }


# -------------------------------
# 4. Update HR Admin Details
# PUT /api/v1/admin/hr-admins/{admin_id}
# Super Admin only
# -------------------------------

@router.put("/hr-admins/{admin_id}")
def update_hr_admin(
    admin_id: int,
    request: HRAdminUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("Super Admin"))
):
    hr_admin = (
        db.query(User)
        .join(Role)
        .filter(
            User.id == admin_id,
            Role.name == "HR Admin"
        )
        .first()
    )

    if not hr_admin:
        raise HTTPException(
            status_code=404,
            detail="HR Admin not found"
        )

    existing_email = db.query(User).filter(
        User.email == request.email,
        User.id != admin_id
    ).first()

    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    hr_admin.full_name = request.full_name
    hr_admin.email = request.email

    db.commit()
    db.refresh(hr_admin)

    return {
        "message": "HR Admin updated successfully",
        "id": hr_admin.id,
        "full_name": hr_admin.full_name,
        "email": hr_admin.email,
        "role": hr_admin.role.name,
        "is_active": hr_admin.is_active
    }


# -------------------------------
# 5. Activate / Deactivate HR Admin
# PATCH /api/v1/admin/hr-admins/{admin_id}/status
# Super Admin only
# -------------------------------

@router.patch("/hr-admins/{admin_id}/status")
def update_hr_admin_status(
    admin_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("Super Admin"))
):
    hr_admin = (
        db.query(User)
        .join(Role)
        .filter(
            User.id == admin_id,
            Role.name == "HR Admin"
        )
        .first()
    )

    if not hr_admin:
        raise HTTPException(
            status_code=404,
            detail="HR Admin not found"
        )

    # Prevent deactivating the currently logged-in account
    if hr_admin.id == current_user.id and not is_active:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account"
        )

    hr_admin.is_active = is_active

    db.commit()
    db.refresh(hr_admin)

    return {
        "message": (
            "HR Admin activated successfully"
            if is_active
            else "HR Admin deactivated successfully"
        ),
        "id": hr_admin.id,
        "full_name": hr_admin.full_name,
        "email": hr_admin.email,
        "is_active": hr_admin.is_active
    }
