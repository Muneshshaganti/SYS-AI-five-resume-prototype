import os
import unittest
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
from app.models.job import Job
from app.models.recruitment import Application, Candidate
from app.models.user import Role, User
from app.services.ats_scoring import configuration_fingerprint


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


class JobPublishingTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)
        with TestSessionLocal() as db:
            hr_role = Role(name="HR Admin")
            recruiter_role = Role(name="Recruiter")
            db.add_all([hr_role, recruiter_role])
            db.flush()
            self.hr_admin = User(
                full_name="Test HR Admin",
                email="hr-admin@example.com",
                hashed_password=hash_password("test-password-123"),
                role_id=hr_role.id,
                is_active=True,
            )
            self.recruiter = User(
                full_name="Test Recruiter",
                email="recruiter@example.com",
                hashed_password=hash_password("test-password-123"),
                role_id=recruiter_role.id,
                is_active=True,
            )
            db.add_all([self.hr_admin, self.recruiter])
            db.commit()
            self.hr_admin_id = self.hr_admin.id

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

    def login(self, email):
        response = self.client.post(
            "/api/v1/auth/login",
            data={"username": email, "password": "test-password-123"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def approved_config(self):
        config = {
            "version": 1,
            "weights": {
                "skills": 100,
                "experience": 0,
                "education": 0,
                "projects": 0,
                "certifications": 0,
                "location": 0,
            },
            "thresholds": {"minimum_score": 60},
            "criteria": {
                "jd_role": "java_developer",
                "required_skills": [{"name": "Python", "aliases": [], "importance": 5}],
            },
            "approval_status": "HR_APPROVED",
            "approved_by": self.hr_admin_id,
            "approved_at": "2026-12-04T00:00:00+00:00",
        }
        config["fingerprint"] = configuration_fingerprint(config)
        return config

    def add_job(self, *, ats_config=None):
        with TestSessionLocal() as db:
            job = Job(
                title="Java Developer Intern",
                department="Engineering",
                location="Hyderabad",
                status="draft",
                created_by=self.hr_admin_id,
                ats_config=ats_config,
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            return job.id

    def test_publish_requires_hr_admin_role(self):
        job_id = self.add_job(ats_config=self.approved_config())
        response = self.client.post(
            f"/api/v1/jobs/{job_id}/publish",
            headers=self.login("recruiter@example.com"),
        )
        self.assertEqual(response.status_code, 403)

    def test_publish_rejects_job_without_approved_ats_configuration(self):
        job_id = self.add_job()
        response = self.client.post(
            f"/api/v1/jobs/{job_id}/publish",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("ATS configuration", response.json()["detail"])
        with TestSessionLocal() as db:
            self.assertEqual(db.query(Job).filter(Job.id == job_id).one().status, "draft")

    def test_hr_admin_can_publish_approved_job_and_candidate_can_see_it(self):
        job_id = self.add_job(ats_config=self.approved_config())
        response = self.client.post(
            f"/api/v1/jobs/{job_id}/publish",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["job"]["status"], "open")

        public_jobs = self.client.get("/api/v1/jobs/open")
        self.assertEqual(public_jobs.status_code, 200, public_jobs.text)
        self.assertEqual([item["id"] for item in public_jobs.json()["jobs"]], [job_id])

    def test_job_list_returns_real_application_counts_per_job(self):
        first_job_id = self.add_job()
        second_job_id = self.add_job()

        with TestSessionLocal() as db:
            first_candidate = Candidate(
                full_name="First Candidate",
                email="first-candidate@example.com",
            )
            second_candidate = Candidate(
                full_name="Second Candidate",
                email="second-candidate@example.com",
            )
            db.add_all([first_candidate, second_candidate])
            db.flush()
            db.add_all([
                Application(candidate_id=first_candidate.id, job_id=first_job_id),
                Application(candidate_id=second_candidate.id, job_id=first_job_id),
                Application(candidate_id=first_candidate.id, job_id=second_job_id),
            ])
            db.commit()

        response = self.client.get("/api/v1/jobs/", headers=self.login("hr-admin@example.com"))
        self.assertEqual(response.status_code, 200, response.text)
        jobs = {item["id"]: item for item in response.json()["jobs"]}
        self.assertEqual(jobs[first_job_id]["applications_count"], 2)
        self.assertEqual(jobs[second_job_id]["applications_count"], 1)

    def set_job_status(self, job_id, status):
        with TestSessionLocal() as db:
            job = db.query(Job).filter(Job.id == job_id).one()
            job.status = status
            db.commit()

    def test_hr_admin_can_close_open_job_and_public_listing_excludes_it(self):
        job_id = self.add_job(ats_config=self.approved_config())
        self.set_job_status(job_id, "open")

        response = self.client.post(
            f"/api/v1/jobs/{job_id}/close",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["job"]["status"], "closed")

        with TestSessionLocal() as db:
            self.assertEqual(db.query(Job).filter(Job.id == job_id).one().status, "closed")

        public_jobs = self.client.get("/api/v1/jobs/open")
        self.assertEqual(public_jobs.status_code, 200, public_jobs.text)
        self.assertEqual(public_jobs.json()["jobs"], [])

    def test_reopening_closed_job_requires_approved_ats_configuration(self):
        job_id = self.add_job()
        self.set_job_status(job_id, "closed")

        response = self.client.post(
            f"/api/v1/jobs/{job_id}/reopen",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 409, response.text)
        self.assertIn("ATS configuration", response.json()["detail"])

        with TestSessionLocal() as db:
            self.assertEqual(db.query(Job).filter(Job.id == job_id).one().status, "closed")

    def test_hr_admin_can_reopen_closed_job_with_approved_ats_configuration(self):
        job_id = self.add_job(ats_config=self.approved_config())
        self.set_job_status(job_id, "closed")

        response = self.client.post(
            f"/api/v1/jobs/{job_id}/reopen",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["job"]["status"], "open")

    def test_recruiter_cannot_close_job(self):
        job_id = self.add_job(ats_config=self.approved_config())
        self.set_job_status(job_id, "open")
        response = self.client.post(
            f"/api/v1/jobs/{job_id}/close",
            headers=self.login("recruiter@example.com"),
        )
        self.assertEqual(response.status_code, 403, response.text)

    def test_only_draft_jobs_can_be_published(self):
        job_id = self.add_job(ats_config=self.approved_config())
        headers = self.login("hr-admin@example.com")
        first = self.client.post(f"/api/v1/jobs/{job_id}/publish", headers=headers)
        second = self.client.post(f"/api/v1/jobs/{job_id}/publish", headers=headers)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(second.status_code, 409)


    def test_hr_admin_can_delete_unused_draft_job(self):
        job_id = self.add_job()
        response = self.client.delete(
            f"/api/v1/jobs/{job_id}",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["job_id"], job_id)
        with TestSessionLocal() as db:
            self.assertIsNone(db.query(Job).filter(Job.id == job_id).first())

    def test_delete_rejects_draft_job_with_applications_and_preserves_history(self):
        job_id = self.add_job()
        with TestSessionLocal() as db:
            candidate = Candidate(
                full_name="Draft Applicant",
                email="draft-applicant@example.com",
            )
            db.add(candidate)
            db.flush()
            application = Application(candidate_id=candidate.id, job_id=job_id)
            db.add(application)
            db.commit()
            application_id = application.id

        response = self.client.delete(
            f"/api/v1/jobs/{job_id}",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 409, response.text)
        self.assertIn("applications", response.json()["detail"].lower())
        with TestSessionLocal() as db:
            self.assertIsNotNone(db.query(Job).filter(Job.id == job_id).first())
            self.assertIsNotNone(db.query(Application).filter(Application.id == application_id).first())

    def test_delete_rejects_non_draft_job(self):
        job_id = self.add_job()
        self.set_job_status(job_id, "open")
        response = self.client.delete(
            f"/api/v1/jobs/{job_id}",
            headers=self.login("hr-admin@example.com"),
        )
        self.assertEqual(response.status_code, 409, response.text)
        with TestSessionLocal() as db:
            self.assertEqual(db.query(Job).filter(Job.id == job_id).one().status, "open")

    def test_recruiter_cannot_delete_draft_job(self):
        job_id = self.add_job()
        response = self.client.delete(
            f"/api/v1/jobs/{job_id}",
            headers=self.login("recruiter@example.com"),
        )
        self.assertEqual(response.status_code, 403, response.text)
        with TestSessionLocal() as db:
            self.assertIsNotNone(db.query(Job).filter(Job.id == job_id).first())


if __name__ == "__main__":
    unittest.main()
