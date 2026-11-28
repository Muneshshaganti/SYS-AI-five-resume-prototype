from app.db.session import SessionLocal
from app.services.role_service import create_default_roles

db = SessionLocal()

try:
    create_default_roles(db)
    print("Default roles created successfully!")
finally:
    db.close()