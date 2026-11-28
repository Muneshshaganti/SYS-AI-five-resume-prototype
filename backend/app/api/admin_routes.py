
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


class HRAdminCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str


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
