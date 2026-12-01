from app.db.session import SessionLocal
from app.models.user import User

db = SessionLocal()

try:
    users = db.query(User).all()

    if not users:
        print("No users found in database.")

    for user in users:
        print("ID:", user.id)
        print("Name:", user.full_name)
        print("Email:", user.email)
        print("Role ID:", user.role_id)
        print("Active:", user.is_active)
        print("--------------------")

finally:
    db.close()