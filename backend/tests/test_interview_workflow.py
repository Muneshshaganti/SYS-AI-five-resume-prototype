import os
import unittest
from datetime import datetime, timedelta, timezone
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
from app.models.interview import Interview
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


class InterviewWorkflowTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)

        with TestSessionLocal() as db:
            hr_role = Role(name="HR Admin")
            interviewer_role = Role(name="Interviewer")
            candidate_role = Role(name="Candidate")
            db.add_all([hr_role, interviewer_role, candidate_role])
            db.flush()

            self.hr_admin = User(
                full_name="Test HR Admin",
                email="interview-hr@example.com",
                hashed_password=hash_password("test-password-123"),
                role_id=hr_role.id,
                is_active=True,
            )
            self.interviewer = User(
                full_name="Test Interviewer",
                email="interviewer@example.com",
                hashed_password=hash_password("test-password-123"),
                role_id=interviewer_role.id,
                is_active=True,
            )
            self.candidate_user = User(
                full_name="Candidate Portal User",
                email="candidate-portal@example.com",
                hashed_password=hash_password("test-password-123"),
                role_id=candidate_role.id,
                is_active=True,
            )
            db.add_all([self.hr_admin, self.interviewer, self.candidate_user])
            db.flush()

            job = Job(
                title="Python Developer",
                department="Engineering",
                location="Hyderabad",
                status="open",
                created_by=self.hr_admin.id,
            )
            candidate = Candidate(
                full_name="Test Candidate",
                email="candidate-interview@example.com",
                phone="9000000000",
                location="Hyderabad",
            )
            db.add_all([job, candidate])
            db.flush()

            application = Application(
                candidate_id=candidate.id,
                job_id=job.id,
                status="APPLIED",
                processing_status="PENDING",
            )
            db.add(application)
            db.commit()
            self.hr_admin_id = self.hr_admin.id
            self.interviewer_id = self.interviewer.id
            self.candidate_user_id = self.candidate_user.id
            self.application_id = application.id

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
        self.headers = self.login("interview-hr@example.com")

    def login(self, email):
        response = self.client.post(
            "/api/v1/auth/login",
            data={"username": email, "password": "test-password-123"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def scheduled_at(self):
        return (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()

    def create_interview(self, scheduled_at=None):
        return self.client.post(
            "/api/v1/interviews/",
            headers=self.headers,
            json={
                "application_id": self.application_id,
                "interviewer_id": self.interviewer_id,
                "interview_type": "TECHNICAL",
                "scheduled_at": scheduled_at or self.scheduled_at(),
                "duration_minutes": 60,
                "meeting_url": "https://meet.example.com/technical",
            },
        )

    def test_hr_can_schedule_and_list_interview(self):
        created = self.create_interview()
        self.assertEqual(created.status_code, 201, created.text)
        payload = created.json()
        self.assertEqual(payload["application_id"], self.application_id)
        self.assertEqual(payload["interviewer_id"], self.interviewer_id)
        self.assertEqual(payload["status"], "SCHEDULED")
        self.assertEqual(payload["candidate_name"], "Test Candidate")

        listed = self.client.get("/api/v1/interviews/", headers=self.headers)
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual(listed.json()["total"], 1)
        self.assertEqual(listed.json()["interviews"][0]["id"], payload["id"])

    def test_interviewer_overlap_is_rejected(self):
        first = self.create_interview()
        self.assertEqual(first.status_code, 201, first.text)

        overlapping = self.create_interview(
            (datetime.fromisoformat(first.json()["scheduled_at"]) + timedelta(minutes=15)).isoformat()
        )
        self.assertEqual(overlapping.status_code, 409, overlapping.text)

        with TestSessionLocal() as db:
            self.assertEqual(db.query(Interview).count(), 1)

    def test_reschedule_rejects_interviewer_overlap_and_accepts_open_slot(self):
        first = self.create_interview()
        self.assertEqual(first.status_code, 201, first.text)
        first_id = first.json()["id"]
        first_start = datetime.fromisoformat(first.json()["scheduled_at"])

        with TestSessionLocal() as db:
            first_application = db.query(Application).filter(Application.id == self.application_id).one()
            candidate = Candidate(
                full_name="Second Candidate",
                email="second-interview-candidate@example.com",
                phone="9111111111",
                location="Hyderabad",
            )
            db.add(candidate)
            db.flush()
            second_application = Application(
                candidate_id=candidate.id,
                job_id=first_application.job_id,
                status="APPLIED",
                processing_status="PENDING",
            )
            db.add(second_application)
            db.commit()
            second_application_id = second_application.id

        second_start = first_start + timedelta(hours=3)
        second = self.client.post(
            "/api/v1/interviews/",
            headers=self.headers,
            json={
                "application_id": second_application_id,
                "interviewer_id": self.interviewer_id,
                "interview_type": "HR",
                "scheduled_at": second_start.isoformat(),
                "duration_minutes": 60,
            },
        )
        self.assertEqual(second.status_code, 201, second.text)

        overlap = self.client.patch(
            f"/api/v1/interviews/{first_id}",
            headers=self.headers,
            json={
                "scheduled_at": (second_start + timedelta(minutes=15)).isoformat(),
                "duration_minutes": 60,
            },
        )
        self.assertEqual(overlap.status_code, 409, overlap.text)

        available_slot = self.client.patch(
            f"/api/v1/interviews/{first_id}",
            headers=self.headers,
            json={
                "scheduled_at": (second_start + timedelta(hours=2)).isoformat(),
                "duration_minutes": 45,
            },
        )
        self.assertEqual(available_slot.status_code, 200, available_slot.text)
        self.assertEqual(available_slot.json()["duration_minutes"], 45)

    def test_scorecard_is_saved_with_submitter_audit(self):
        created = self.create_interview()
        self.assertEqual(created.status_code, 201, created.text)
        interview_id = created.json()["id"]

        saved = self.client.post(
            f"/api/v1/interviews/{interview_id}/scorecard",
            headers=self.headers,
            json={
                "overall_score": 86,
                "recommendation": "SELECT",
                "strengths": ["Python fundamentals", "Problem solving"],
                "notes": "Clear explanations and good debugging approach.",
            },
        )
        self.assertEqual(saved.status_code, 200, saved.text)
        record = saved.json()["interview"]
        self.assertEqual(record["status"], "COMPLETED")
        self.assertEqual(record["overall_score"], 86)
        self.assertEqual(record["recommendation"], "SELECT")
        self.assertEqual(record["scorecard_submitted_by"], self.hr_admin_id)
        self.assertIsNotNone(record["scorecard_submitted_at"])

        with TestSessionLocal() as db:
            stored = db.query(Interview).filter(Interview.id == interview_id).one()
            self.assertEqual(stored.scorecard_submitted_by, self.hr_admin_id)
            self.assertIsNotNone(stored.scorecard_submitted_at)

    def test_candidate_without_hr_role_cannot_manage_interviews(self):
        candidate_headers = self.login("candidate-portal@example.com")
        response = self.client.get("/api/v1/interviews/", headers=candidate_headers)
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
