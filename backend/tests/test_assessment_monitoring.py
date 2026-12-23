import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-more-than-32-bytes"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

with patch("boto3.resource"):
    import main as api_main

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.session import Base, get_db
from app.models.assessment import (
    AssessmentAnswer,
    AssessmentAttempt,
    AssessmentBlueprint,
    AssessmentInvitation,
    AssessmentQuestion,
    AssessmentSection,
)
from app.models.job import Job
from app.models.recruitment import Application, Candidate
from app.models.user import Role, User


TEST_ENGINE = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSessionLocal = sessionmaker(bind=TEST_ENGINE, autoflush=False, autocommit=False)


def override_get_db():
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


class LiveExamMonitoringTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)

        with TestSessionLocal() as db:
            hr_role = Role(name="HR Admin")
            db.add(hr_role)
            db.flush()
            hr = User(
                full_name="Monitoring HR",
                email="monitoring-hr@example.test",
                hashed_password=hash_password("test-password-123"),
                role_id=hr_role.id,
                is_active=True,
            )
            db.add(hr)
            db.flush()

            job = Job(
                title="Python Developer",
                department="Engineering",
                location="Hyderabad",
                status="open",
                created_by=hr.id,
            )
            db.add(job)
            db.flush()

            blueprint = AssessmentBlueprint(
                job_id=job.id,
                title="Junior Python Developer",
                description="Monitoring test blueprint",
                duration_minutes=60,
                passing_score=70,
                status="PUBLISHED",
                version=1,
                created_by=hr.id,
            )
            db.add(blueprint)
            db.flush()

            section = AssessmentSection(
                blueprint_id=blueprint.id,
                name="Python Fundamentals",
                description="Basic Python knowledge",
                position=0,
                duration_minutes=20,
            )
            db.add(section)
            db.flush()

            question = AssessmentQuestion(
                section_id=section.id,
                question_text="What is a Python dictionary?",
                question_type="MCQ",
                difficulty="Easy",
                marks=5,
                options=["Mapping", "Loop", "Class"],
                answer_key="Mapping",
                source="MANUAL",
                active=True,
            )
            db.add(question)
            db.flush()

            active_candidate = Candidate(
                full_name="Active Candidate",
                email="active-candidate@example.test",
            )
            expired_candidate = Candidate(
                full_name="Expired Candidate",
                email="expired-candidate@example.test",
            )
            db.add_all([active_candidate, expired_candidate])
            db.flush()

            now = datetime.utcnow()
            applications = [
                Application(candidate_id=active_candidate.id, job_id=job.id, status="APPLIED", processing_status="COMPLETED"),
                Application(candidate_id=expired_candidate.id, job_id=job.id, status="APPLIED", processing_status="COMPLETED"),
            ]
            db.add_all(applications)
            db.flush()

            invitations = [
                AssessmentInvitation(
                    application_id=applications[0].id,
                    blueprint_id=blueprint.id,
                    token_hash="a" * 64,
                    status="IN_PROGRESS",
                    expires_at=now + timedelta(days=1),
                    created_by=hr.id,
                ),
                AssessmentInvitation(
                    application_id=applications[1].id,
                    blueprint_id=blueprint.id,
                    token_hash="b" * 64,
                    status="IN_PROGRESS",
                    expires_at=now + timedelta(days=1),
                    created_by=hr.id,
                ),
            ]
            db.add_all(invitations)
            db.flush()

            active_attempt = AssessmentAttempt(
                invitation_id=invitations[0].id,
                status="IN_PROGRESS",
                started_at=now - timedelta(minutes=10),
                expires_at=now + timedelta(minutes=50),
                last_saved_at=now - timedelta(minutes=2),
            )
            expired_attempt = AssessmentAttempt(
                invitation_id=invitations[1].id,
                status="IN_PROGRESS",
                started_at=now - timedelta(minutes=90),
                expires_at=now - timedelta(minutes=30),
            )
            db.add_all([active_attempt, expired_attempt])
            db.flush()
            db.add(AssessmentAnswer(
                attempt_id=active_attempt.id,
                question_id=question.id,
                answer_payload="Mapping",
                saved_at=now - timedelta(minutes=2),
            ))
            db.commit()

        previous_override = api_main.app.dependency_overrides.get(get_db)
        api_main.app.dependency_overrides[get_db] = override_get_db

        def restore_override():
            if previous_override is None:
                api_main.app.dependency_overrides.pop(get_db, None)
            else:
                api_main.app.dependency_overrides[get_db] = previous_override

        self.addCleanup(restore_override)
        self.client_context = TestClient(api_main.app)
        self.client = self.client_context.__enter__()
        self.addCleanup(self.client_context.__exit__, None, None, None)
        login = self.client.post(
            "/api/v1/auth/login",
            data={"username": "monitoring-hr@example.test", "password": "test-password-123"},
        )
        self.assertEqual(login.status_code, 200, login.text)
        self.headers = {"Authorization": "Bearer " + login.json()["access_token"]}

    def test_monitoring_returns_active_and_expired_session_metadata_without_answers(self):
        response = self.client.get("/api/v1/assessments/monitoring/sessions", headers=self.headers)

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["total"], 2)
        self.assertEqual(payload["active_count"], 1)
        self.assertEqual(payload["expired_count"], 1)

        sessions = {item["candidate_name"]: item for item in payload["sessions"]}
        active = sessions["Active Candidate"]
        expired = sessions["Expired Candidate"]

        self.assertEqual(active["status"], "IN_PROGRESS")
        self.assertEqual(active["answered_questions"], 1)
        self.assertEqual(active["total_questions"], 1)
        self.assertEqual(active["progress_pct"], 100.0)
        self.assertEqual(expired["status"], "TIME_EXPIRED")
        self.assertEqual(expired["answered_questions"], 0)

        # The monitor returns progress metadata only; candidate answer payloads are private.
        self.assertNotIn("answers", active)
        self.assertNotIn("answer_payload", active)
        self.assertNotIn("answers", expired)

    def test_monitoring_requires_an_authorized_hr_session(self):
        response = self.client.get("/api/v1/assessments/monitoring/sessions")
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
