
from getpass import getpass

from app.db.session import SessionLocal
from app.models.user import User, Role
from app.core.security import hash_password

db = SessionLocal()

try:
    print("=== Create HR Admin ===")

    full_name = input("Enter HR Admin name: ")
    email = input("Enter HR Admin email: ")
    password = getpass("Enter HR Admin password: ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        raise ValueError("Passwords do not match")

    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")

    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise ValueError("This email is already registered")

    role = db.query(Role).filter(Role.name == "HR Admin").first()
    if not role:
        raise ValueError("HR Admin role not found")

    hr_admin = User(
        full_name=full_name,
        email=email,
        hashed_password=hash_password(password),
        role_id=role.id,
        is_active=True
    )

    db.add(hr_admin)
    db.commit()

    print("HR Admin created successfully!")

except Exception as error:
    db.rollback()
    print("Error:", error)

finally:
    db.close()
