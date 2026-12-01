
from sqlalchemy.orm import Session

from app.models.user import Role


DEFAULT_ROLES = [
    "Super Admin",
    "HR Admin",
    "Recruiter",
    "Interviewer",
    "Reviewer",
    "Candidate",
]


def create_default_roles(db: Session):
    for role_name in DEFAULT_ROLES:
        existing_role = db.query(Role).filter(
            Role.name == role_name
        ).first()

        if not existing_role:
            db.add(Role(name=role_name))

    db.commit()
