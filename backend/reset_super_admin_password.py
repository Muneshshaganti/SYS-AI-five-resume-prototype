
from getpass import getpass

from app.db.session import SessionLocal
from app.models.user import User
from app.core.security import hash_password

db = SessionLocal()

try:
    user = db.query(User).filter(
        User.email == "adithi@123"
    ).first()

    if not user or user.role.name != "Super Admin":
        print("Super Admin account not found.")
    else:
        password = getpass("Enter new Super Admin password: ")

        if len(password) < 12:
            print("Password must be at least 12 characters.")
        else:
            confirm = getpass("Confirm new password: ")

            if password != confirm:
                print("Passwords do not match.")
            else:
                user.hashed_password = hash_password(password)
                db.commit()
                print("Super Admin password reset successfully!")

finally:
    db.close()
