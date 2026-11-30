
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User, Role
from app.schemas.user import UserCreate, UserResponse
from app.core.security import hash_password
from datetime import timedelta
from fastapi.security import OAuth2PasswordRequestForm
from app.core.security import verify_password, create_access_token
router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
from datetime import datetime, timezone
from app.models.user import RevokedToken
from app.core.auth import get_current_user, oauth2_scheme
from fastapi.security import OAuth2PasswordBearer
import jwt
from app.core.security import JWT_SECRET_KEY, JWT_ALGORITHM
from app.core.auth import get_current_user

@router.post("/register", response_model=UserResponse)
def register_user(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):
    # Check whether email already exists
    existing_user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    # Verify the requested role exists
    role = db.query(Role).filter(
        Role.id == user_data.role_id
    ).first()

    if not role:
        raise HTTPException(
            status_code=404,
            detail="Role not found"
        )

    # Hash password
    hashed_password = hash_password(user_data.password)

    # Create user
    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        hashed_password=hashed_password,
        role_id=user_data.role_id
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


@router.post("/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    # Find user by email
    user = db.query(User).filter(
        User.email == form_data.username
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Verify password
    if not verify_password(
        form_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Account is inactive"
        )

    # Generate JWT token
    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "role": user.role.name
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role.name
        }
    }


@router.post("/logout")
def logout_user(
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM]
        )

        token_id = payload.get("jti")
        expires_at = payload.get("exp")

        if not token_id or not expires_at:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

        # Check if token is already revoked
        existing_token = db.query(RevokedToken).filter(
            RevokedToken.jti == token_id
        ).first()

        if existing_token:
            raise HTTPException(
                status_code=401,
                detail="Token already revoked"
            )

        revoked_token = RevokedToken(
            jti=token_id,
            expires_at=datetime.fromtimestamp(
                expires_at, timezone.utc
            )
        )

        db.add(revoked_token)
        db.commit()

        return {
            "message": "Logout successful"
        }

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )


@router.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    # Allow only Super Admin and HR Admin
    if current_user.role.name not in ["Super Admin", "HR Admin"]:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this profile"
        )

    return {
        "id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "role": current_user.role.name,
        "is_active": current_user.is_active
    }
