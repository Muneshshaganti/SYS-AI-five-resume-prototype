
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import jwt

from app.db.session import get_db
from app.models.user import User, RevokedToken
from app.core.security import JWT_SECRET_KEY, JWT_ALGORITHM


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login"
)


# 1. Validate JWT and identify logged-in user
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid, expired, or revoked token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM]
        )

        user_id = payload.get("sub")
        token_id = payload.get("jti")

        if not user_id or not token_id:
            raise credentials_error

        user_id = int(user_id)

    except (jwt.InvalidTokenError, ValueError):
        raise credentials_error

    # 2. Check whether token is revoked
    revoked_token = db.query(RevokedToken).filter(
        RevokedToken.jti == token_id
    ).first()

    if revoked_token:
        raise credentials_error

    # 3. Fetch active user
    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user or not user.is_active:
        raise credentials_error

    return user


# 4. Check one or multiple allowed roles
def require_roles(*required_roles: str):

    def role_checker(
        current_user: User = Depends(get_current_user)
    ):
        if current_user.role.name not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource"
            )

        return current_user

    return role_checker


# 5. Keep compatibility with existing require_role calls
def require_role(required_role: str):
    return require_roles(required_role)
