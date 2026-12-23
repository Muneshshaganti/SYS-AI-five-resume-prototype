import hashlib
import json
import os
import time
import unittest
import csv
import zipfile
from io import BytesIO, StringIO
from types import SimpleNamespace
from datetime import datetime, timezone
from unittest.mock import patch

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-more-than-32-bytes"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["ATS_SYNC_SECRET"] = "test-only-internal-ats-secret-value-at-least-32-bytes"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

import main as api_main

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.internal_auth import signature_for
from app.db.session import Base, get_db
from app.models.job import Job
from app.models.recruitment import Application, ApplicationEvent, ATSResult, Candidate
from app.models.user import Role, User
from app.schemas.ats import ATSJobCriteria, ATSWeights, ATSThresholds, SkillRequirement
from app.services.ats_scoring import SCORING_VERSION, build_result_identity, configuration_fingerprint
from app.core.security import hash_password
from app.api.candidate_routes import _read_upload
from fastapi import HTTPException
from jd_versioning import calculate_content_hash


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


class CandidateATSFlowTests(unittest.TestCase):
    JD_ROLE = "java_developer_intern"
    JD_TEXT = "Java Developer role. Required skill: Python."
    JD_HASH = calculate_content_hash(JD_TEXT)

    def setUp(self):
        os.environ["ATS_SYNC_SECRET"] = "test-only-internal-ats-secret-value-at-least-32-bytes"
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)
        with TestSessionLocal() as db:
            admin_role = Role(name="HR Admin")
            recruiter_role = Role(name="Recruiter")
            db.add_all([admin_role, recruiter_role])
            db.flush()
            self.admin_id = 1
            db.add_all([
                User(full_name="Test Admin", email="admin@example.com", hashed_password=hash_password("test-password-123"), role_id=admin_role.id, is_active=True),
                User(full_name="Test Recruiter", email="recruiter@example.com", hashed_password=hash_password("test-password-123"), role_id=recruiter_role.id, is_active=True),
            ])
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

    def login(self, email="admin@example.com"):
        response = self.client.post("/api/v1/auth/login", data={"username": email, "password": "test-password-123"})
        self.assertEqual(response.status_code, 200)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def approved_config(self):
        values = {
            "version": 1,
            "weights": ATSWeights(
                skills=100, experience=0, education=0, projects=0,
                certifications=0, location=0,
            ).model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": ATSJobCriteria(
                jd_role=self.JD_ROLE,
                required_skills=[SkillRequirement(name="Python")],
            ).model_dump(),
            "jd_version_number": 1,
            "jd_content_sha256": self.JD_HASH,
            "approval_status": "HR_APPROVED",
            "approved_by": 1,
            "approved_at": datetime.now(timezone.utc).isoformat(),
        }
        values["fingerprint"] = configuration_fingerprint(values)
        return values

    def add_job(
        self,
        *,
        status="open",
        ats_config="default",
        title="Java Developer Intern",
        employment_type=None,
    ):
        with TestSessionLocal() as db:
            job = Job(
                title=title,
                department="Engineering",
                location="Hyderabad",
                employment_type=employment_type,
                status=status,
                created_by=self.admin_id,
                ats_config=self.approved_config() if ats_config == "default" else ats_config,
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            return job.id

    def signed_headers(self, method, path, body=b""):
        timestamp = str(int(time.time()))
        return {
            "X-ATS-Timestamp": timestamp,
            "X-ATS-Signature": signature_for(os.environ["ATS_SYNC_SECRET"], timestamp, method, path, body),
        }

    def add_application(self, job_id, email="candidate@example.com"):
        with TestSessionLocal() as db:
            candidate = Candidate(full_name="Original Candidate Name", email=email, phone="5550100", location="Hyderabad")
            db.add(candidate)
            db.flush()
            application = Application(
                candidate_id=candidate.id,
                job_id=job_id,
                resume_file_name="resume.pdf",
                resume_s3_key=f"applications/{candidate.id}/resumes/resume.pdf",
                resume_sha256="a" * 64,
                identity_verification_consented=True,
            )
            db.add(application)
            db.commit()
            db.refresh(application)
            return candidate.id, application.id

    def test_docx_upload_rejects_zip_bomb_before_accepting_resume(self):
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("word/document.xml", "A" * (4 * 1024 * 1024))
        upload = SimpleNamespace(
            filename="resume.docx",
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            file=BytesIO(buffer.getvalue()),
        )
        with self.assertRaises(HTTPException) as raised:
            _read_upload(
                upload,
                kind="resume",
                maximum_bytes=10 * 1024 * 1024,
            )
        self.assertEqual(raised.exception.status_code, 413)

    def test_docx_upload_rejects_archive_missing_required_parts(self):
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("word/styles.xml", "<styles/>")
        upload = SimpleNamespace(
            filename="resume.docx",
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            file=BytesIO(buffer.getvalue()),
        )
        with self.assertRaises(HTTPException) as raised:
            _read_upload(upload, kind="resume", maximum_bytes=10 * 1024 * 1024)
        self.assertEqual(raised.exception.status_code, 413)

    def test_public_open_jobs_and_multipart_application_preserve_existing_profile(self):
        job_id = self.add_job()
        self.add_job(status="draft")
        response = self.client.get("/api/v1/jobs/open")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.json()["jobs"]], [job_id])

        with TestSessionLocal() as db:
            candidate = Candidate(full_name="Existing Profile", email="candidate@example.com", phone="5550100", location="Hyderabad")
            db.add(candidate)
            db.commit()

        form = {
            "job_id": str(job_id), "full_name": "Submitted Name", "email": "candidate@example.com",
            "phone": "5550111", "location": "Bengaluru", "experience": "3 years",
            "willing_to_relocate": "true", "preferred_locations": "Hyderabad, Bengaluru",
            "identity_verification_consent": "true",
        }
        files = {
            "resume": ("resume.pdf", b"%PDF-1.7\nvalid pdf bytes", "application/pdf"),
            "photo": ("reference.png", b"\x89PNG\r\n\x1a\nvalid png bytes", "image/png"),
        }
        with patch("app.api.candidate_routes.storage.put_private_object") as put_object:
            submitted = self.client.post("/api/v1/candidates/applications/submit", data=form, files=files)
            self.assertEqual(submitted.status_code, 201, submitted.text)
            again = self.client.post("/api/v1/candidates/applications/submit", data=form, files=files)
        self.assertEqual(again.status_code, 409)
        self.assertEqual(put_object.call_count, 2)

        payload = submitted.json()
        with TestSessionLocal() as db:
            candidate = db.query(Candidate).filter(Candidate.id == payload["candidate_id"]).one()
            application = db.query(Application).filter(Application.id == payload["application_id"]).one()
            event = db.query(ApplicationEvent).filter(ApplicationEvent.application_id == application.id).one()
            self.assertEqual(candidate.full_name, "Existing Profile")
            self.assertEqual(candidate.location, "Hyderabad")
            self.assertEqual(application.candidate_reported_experience, "3 years")
            self.assertEqual(application.work_preferences, {
                "current_location": "Bengaluru",
                "willing_to_relocate": True,
                "preferred_locations": ["Hyderabad", "Bengaluru"],
            })
            self.assertTrue(application.identity_verification_consented)
            self.assertEqual(application.resume_sha256, hashlib.sha256(b"%PDF-1.7\nvalid pdf bytes").hexdigest())
            self.assertEqual(event.event_type, "APPLICATION_SUBMITTED")

        headers = self.login()
        with patch("app.api.candidate_routes.storage.presigned_resume_url", return_value="https://private.example/resume?signature=temporary"):
            preview = self.client.get(f"/api/v1/candidates/applications/{payload['application_id']}/resume-preview", headers=headers)
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.json()["expires_in_seconds"], 300)

    def test_candidate_csv_export_neutralizes_spreadsheet_formulas(self):
        job_id = self.add_job()
        candidate_id, _application_id = self.add_application(job_id)
        with TestSessionLocal() as db:
            candidate = db.query(Candidate).filter(Candidate.id == candidate_id).one()
            candidate.full_name = "=HYPERLINK(\"https://attacker.example\",\"Open\")"
            db.commit()

        response = self.client.get("/api/v1/candidates/export.csv", headers=self.login())
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(StringIO(response.text)))
        name_column = rows[0].index("Name")
        self.assertEqual(rows[1][name_column], "'=HYPERLINK(\"https://attacker.example\",\"Open\")")

    def test_ats_configuration_is_versioned_and_bound_to_approved_jd(self):
        job_id = self.add_job(ats_config=None)
        payload = {
            "recruitment_profile": "fresher_internship",
            "weights": ATSWeights(
                skills=40,
                experience=0,
                education=20,
                projects=35,
                certifications=5,
                location=0,
            ).model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": self.JD_ROLE,
                "required_skills": [{"name": "Python", "aliases": ["Python3"], "importance": 2}],
                "minimum_experience_years": None,
                "minimum_education_level": "B.Tech",
                "relevant_education_fields": ["Computer Science"],
                "project_keywords": ["RAG"],
                "required_certifications": ["AWS Certified Developer"],
                "location": None,
                "allowed_locations": [],
                "remote_allowed": False,
            },
        }
        fresher_jd = (
            self.JD_TEXT
            + " Minimum qualification B.Tech. Relevant education field Computer Science."
            + " Relevant project requirement RAG. Required certification AWS Certified Developer."
        )
        fresher_jd_hash = calculate_content_hash(fresher_jd)
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": self.JD_ROLE, "version_number": "1", "content": fresher_jd, "content_sha256": fresher_jd_hash,
        }):
            response = self.client.put(f"/api/v1/jobs/{job_id}/ats-config", json=payload, headers=self.login())
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertTrue(saved["configured"])
        self.assertEqual(saved["approval_status"], "HR_APPROVED")
        self.assertEqual(saved["recruitment_profile"], "fresher_internship")
        self.assertEqual(saved["weights"]["experience"], 0)
        self.assertEqual(saved["weights"]["location"], 0)
        self.assertEqual(saved["version"], 1)
        self.assertEqual(saved["jd_version_number"], 1)
        self.assertEqual(len(saved["fingerprint"]), 64)

    def test_fresher_configuration_accepts_optional_practical_experience_and_location(self):
        job_id = self.add_job(ats_config=None)
        weights = ATSWeights(
            skills=35,
            experience=15,
            education=15,
            projects=25,
            certifications=5,
            location=5,
        )
        payload = {
            "recruitment_profile": "fresher_internship",
            "weights": weights.model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": self.JD_ROLE,
                "required_skills": [{"name": "Python", "aliases": [], "importance": 5}],
                "minimum_experience_years": None,
                "minimum_relevant_experience_months": 3,
                "experience_required": False,
                "counted_experience_types": ["employment", "internship", "apprenticeship", "trainee"],
                "minimum_education_level": "B.Tech",
                "relevant_education_fields": ["Computer Science"],
                "project_keywords": ["RAG"],
                "required_certifications": ["AWS Certified Developer"],
                "location": "Hyderabad",
                "allowed_locations": ["Hyderabad"],
                "remote_allowed": False,
            },
        }
        approved_jd = (
            self.JD_TEXT
            + " Minimum 3 months relevant practical experience for internship or trainee applicants."
            + " Minimum qualification B.Tech. Relevant education field Computer Science."
            + " Relevant project requirement RAG. Required certification AWS Certified Developer."
            + " Work location Hyderabad."
        )
        jd_hash = calculate_content_hash(approved_jd)
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": self.JD_ROLE,
            "version_number": "1",
            "content": approved_jd,
            "content_sha256": jd_hash,
        }):
            response = self.client.put(
                f"/api/v1/jobs/{job_id}/ats-config",
                json=payload,
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertEqual(saved["weights"]["skills"], 35)
        self.assertEqual(saved["weights"]["experience"], 15)
        self.assertEqual(saved["weights"]["location"], 5)
        self.assertEqual(saved["criteria"]["minimum_relevant_experience_months"], 3)
        self.assertFalse(saved["criteria"]["experience_required"])
        self.assertEqual(saved["criteria"]["counted_experience_types"], [
            "employment", "internship", "apprenticeship", "trainee",
        ])

    def test_ats_configuration_preserves_positive_weights_without_named_category_requirements(self):
        job_id = self.add_job(ats_config=None)
        payload = {
            "weights": ATSWeights().model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": self.JD_ROLE,
                "required_skills": [{"name": "Python", "aliases": [], "importance": 5}],
                "minimum_experience_years": 2,
                "minimum_education_level": "Bachelor",
                "relevant_education_fields": [],
                "project_keywords": [],
                "required_certifications": [],
                "location": "Hyderabad",
                "allowed_locations": ["Hyderabad"],
                "remote_allowed": False,
            },
        }
        approved_jd = self.JD_TEXT + " 2+ years of Java experience. Minimum qualification: Bachelor. Allowed work location: Hyderabad."
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": self.JD_ROLE,
            "version_number": "1",
            "content": approved_jd,
            "content_sha256": calculate_content_hash(approved_jd),
        }):
            response = self.client.put(
                f"/api/v1/jobs/{job_id}/ats-config",
                json=payload,
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["weights"], payload["weights"])
        self.assertEqual(response.json()["criteria"]["required_certifications"], [])
        self.assertEqual(response.json()["approval_status"], "HR_APPROVED")

    def test_custom_weights_save_with_project_skill_fallback_and_zero_weight_optional_certifications(self):
        job_id = self.add_job(ats_config=None)
        weights = {
            "skills": 50,
            "experience": 0,
            "education": 20,
            "projects": 10,
            "certifications": 0,
            "location": 20,
        }
        approved_jd = (
            "Java Developer Intern. Required skill: Python. "
            "Minimum qualification: Bachelor. Allowed work locations: Hyderabad."
        )
        payload = {
            "recruitment_profile": "custom",
            "weights": weights,
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": self.JD_ROLE,
                "required_skills": [{"name": "Python", "aliases": [], "importance": 5}],
                "minimum_experience_years": None,
                "minimum_relevant_experience_months": None,
                "minimum_education_level": "Bachelor",
                "relevant_education_fields": [],
                "project_keywords": [],
                "required_certifications": [],
                "location": "Hyderabad",
                "allowed_locations": ["Hyderabad"],
                "remote_allowed": False,
            },
        }
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": self.JD_ROLE,
            "version_number": "2",
            "content": approved_jd,
            "content_sha256": calculate_content_hash(approved_jd),
        }):
            response = self.client.put(
                f"/api/v1/jobs/{job_id}/ats-config",
                json=payload,
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertEqual(saved["recruitment_profile"], "custom")
        self.assertEqual(saved["weights"], weights)
        self.assertEqual(saved["criteria"]["project_keywords"], [])
        self.assertEqual(saved["criteria"]["required_certifications"], [])
        self.assertEqual(saved["approval_status"], "HR_APPROVED")

    def test_ats_configuration_saves_when_zero_weight_categories_are_retained(self):
        job_id = self.add_job(ats_config=None)
        payload = {
            "weights": {
                "skills": 90,
                "experience": 0,
                "education": 0,
                "projects": 0,
                "certifications": 0,
                "location": 10,
            },
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": self.JD_ROLE,
                "required_skills": [{"name": "Python", "aliases": [], "importance": 5}],
                "minimum_experience_years": 2,
                "minimum_education_level": "B.Tech / B.E. in Computer Science or equivalent",
                "relevant_education_fields": ["Computer Science and Engineering"],
                "project_keywords": ["REST API", "Spring Boot", "Microservices", "Order Management"],
                "required_certifications": ["Spring Boot and REST API Development"],
                "location": "Hyderabad",
                "allowed_locations": ["Hyderabad", "Bengaluru"],
                "remote_allowed": False,
            },
        }
        approved_jd = self.JD_TEXT + " Work locations Hyderabad and Bengaluru."
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": self.JD_ROLE,
            "version_number": "3",
            "content": approved_jd,
            "content_sha256": calculate_content_hash(approved_jd),
        }):
            response = self.client.put(
                f"/api/v1/jobs/{job_id}/ats-config",
                json=payload,
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertEqual(saved["weights"]["skills"], 90)
        self.assertEqual(saved["weights"]["education"], 0)
        self.assertEqual(saved["criteria"]["minimum_education_level"], payload["criteria"]["minimum_education_level"])
        self.assertEqual(saved["approval_status"], "HR_APPROVED")

    def test_latest_approved_jd_preview_returns_only_approved_version(self):
        preview = {
            "role": self.JD_ROLE,
            "version_number": "4",
            "status": "approved",
            "approved_at": "2026-12-09T12:00:00+00:00",
            "content": "Java Developer role requiring Python experience",
        }
        with patch("jd_routes.get_latest_approved_jd", return_value=preview):
            response = self.client.get(
                f"/api/v1/jds/{self.JD_ROLE}/latest-approved",
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["version_number"], "4")
        self.assertEqual(response.json()["content"], preview["content"])

    def test_remote_ats_configuration_discards_location_requirements(self):
        job_id = self.add_job(ats_config=None)
        payload = {
            "weights": ATSWeights(
                skills=100, experience=0, education=0, projects=0,
                certifications=0, location=0,
            ).model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": self.JD_ROLE,
                "required_skills": [{"name": "Python", "aliases": [], "importance": 1}],
                "minimum_experience_years": None,
                "minimum_education_level": None,
                "relevant_education_fields": [],
                "project_keywords": [],
                "required_certifications": [],
                "location": "Hyderabad",
                "allowed_locations": ["Hyderabad"],
                "remote_allowed": True,
            },
        }
        remote_jd_text = self.JD_TEXT + " Remote role."
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": self.JD_ROLE, "version_number": "1", "content": remote_jd_text, "content_sha256": calculate_content_hash(remote_jd_text),
        }):
            response = self.client.put(f"/api/v1/jobs/{job_id}/ats-config", json=payload, headers=self.login())
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNone(response.json()["criteria"]["location"])
        self.assertEqual(response.json()["criteria"]["allowed_locations"], [])

    def test_internal_result_sync_persists_all_gemini_evidence_with_zero_weight_categories(self):
        jd_text = self.JD_TEXT + " Required skill: Java. Minimum education: B.Tech in Computer Science. Work location: Hyderabad."
        jd_hash = calculate_content_hash(jd_text)
        config = self.approved_config()
        config["weights"] = {
            "skills": 90, "experience": 0, "education": 0,
            "projects": 0, "certifications": 0, "location": 10,
        }
        config["criteria"] = ATSJobCriteria(
            jd_role=self.JD_ROLE,
            required_skills=[
                SkillRequirement(name="Python", importance=4),
                SkillRequirement(name="Java", importance=1),
            ],
            minimum_experience_years=2,
            minimum_education_level="B.Tech",
            relevant_education_fields=["Computer Science"],
            project_keywords=["RAG"],
            required_certifications=["AWS Certified Developer"],
            location="Hyderabad",
            allowed_locations=["Hyderabad"],
        ).model_dump()
        config["jd_content_sha256"] = jd_hash
        config["fingerprint"] = configuration_fingerprint(config)
        job_id = self.add_job(ats_config=config)
        candidate_id, application_id = self.add_application(job_id)

        # A result from the previous scorer version must not suppress a new
        # processing lease after the API/Lambda upgrade.
        with TestSessionLocal() as db:
            db.add(ATSResult(
                application_id=application_id,
                overall_score=72.0,
                screening_status="MANUAL_REVIEW",
                coverage_weight_pct=90.0,
                scoring_version="2.4.0",
                config_version=1,
                result_identity="b" * 64,
                resume_fingerprint="a" * 64,
                config_fingerprint=config["fingerprint"],
                jd_role=self.JD_ROLE,
                jd_version_number=1,
                jd_content_sha256=jd_hash,
                applicable_weight_pct=100.0,
                human_review_required=True,
                recommendation="Manual review required",
                category_scores={},
                matched_skills=[],
                missing_skills=[],
                evidence={},
                explanation="Legacy scoring result.",
            ))
            db.commit()

        context_path = f"/api/v1/internal/ats/applications/{application_id}/context"
        with TestSessionLocal() as db:
            screening_application = db.query(Application).filter(Application.id == application_id).one()
            screening_application.work_preferences = {
                "current_location": "Pune",
                "willing_to_relocate": True,
                "preferred_locations": ["Hyderabad"],
            }
            db.commit()
        with patch("jd_routes.get_approved_jd_version", return_value={
            "role": self.JD_ROLE, "version_number": "1", "content": jd_text, "content_sha256": jd_hash, "status": "approved",
        }):
            unauthorized = self.client.get(context_path)
            self.assertEqual(unauthorized.status_code, 401)
            context = self.client.get(context_path, headers=self.signed_headers("GET", context_path))
        self.assertEqual(context.status_code, 200, context.text)
        self.assertEqual(context.json()["application_id"], application_id)
        self.assertEqual(context.json()["ats_config"]["weights"]["experience"], 0)
        self.assertEqual(context.json()["candidate_work_preferences"], {
            "current_location": "Pune",
            "willing_to_relocate": True,
            "preferred_locations": ["Hyderabad"],
        })
        with TestSessionLocal() as db:
            screening_application = db.query(Application).filter(Application.id == application_id).one()
            started_events = db.query(ApplicationEvent).filter(
                ApplicationEvent.application_id == application_id,
                ApplicationEvent.event_type == "ATS_PROCESSING_STARTED",
            ).all()
            self.assertEqual(screening_application.processing_status, "PROCESSING")
            self.assertEqual(len(started_events), 1)
            legacy_result = db.query(ATSResult).filter(
                ATSResult.application_id == application_id,
                ATSResult.scoring_version == "2.4.0",
            ).one()
            self.assertEqual(legacy_result.overall_score, 72.0)
            self.assertEqual(started_events[0].details["source"], "aws_lambda")

        processing_filter = self.client.get(
            "/api/v1/candidates/?processing_status=PROCESSING",
            headers=self.login(),
        )
        self.assertEqual(processing_filter.status_code, 200, processing_filter.text)
        self.assertEqual(
            [row["application_id"] for row in processing_filter.json()["candidates"]],
            [application_id],
        )
        # The older scorer result remains in history but is not the active ATS card.
        self.assertIsNone(processing_filter.json()["candidates"][0]["ats_score"])

        result_identity = build_result_identity(
            application_id=application_id, resume_fingerprint="a" * 64,
            jd_role=self.JD_ROLE, jd_version_number=1, jd_content_sha256=jd_hash,
            scoring_version=SCORING_VERSION, config_version=1, config_fingerprint=config["fingerprint"],
            candidate_work_preferences={
                "current_location": "Pune",
                "willing_to_relocate": True,
                "preferred_locations": ["Hyderabad"],
            },
        )
        category_scores = {
            "skills": {
                "score": None, "weight": 90, "weighted_points": None,
                "verified_weight_pct": 72, "verified_weighted_points": 72,
                "verified_requirement_count": 1, "total_requirement_count": 2,
                "evidence_status": "MANUAL_REVIEW", "explanation": "Python is supported; Java evidence is unresolved.",
                "evidence": [{"source": "Resume", "text": "Built Python APIs", "page": None, "section": "Skills"}],
            },
            "education": {
                "score": None, "weight": 0, "weighted_points": None,
                "verified_weight_pct": 0, "verified_weighted_points": 0,
                "verified_requirement_count": 0, "total_requirement_count": 0,
                "evidence_status": "NOT_APPLICABLE",
                "explanation": "Education scoring is disabled at 0% weight.",
                "evidence": [],
            },
            "location": {
                "score": 100, "weight": 10, "weighted_points": 10,
                "verified_weight_pct": 10, "verified_weighted_points": 10,
                "verified_requirement_count": 1, "total_requirement_count": 1,
                "evidence_status": "SCORED", "explanation": "Hyderabad matches the approved location.",
                "evidence": [{"source": "Resume", "text": "Based in Hyderabad", "page": None, "section": "Contact"}],
            },
        }
        for name in ("experience", "projects", "certifications"):
            category_scores[name] = {
                "score": None, "weight": 0, "weighted_points": None,
                "evidence_status": "NOT_APPLICABLE",
                "explanation": "Category is intentionally disabled at 0% weight; extraction remains available.",
                "evidence": [],
            }
        candidate_evidence = {
            "skills": [{
                "name": "Python",
                "evidence": [{"source": "Resume", "text": "Built Python APIs", "page": None, "section": "Skills"}],
            }],
            "experience": {
                "years": 3,
                "evidence": [{"source": "Resume", "text": "3 years of software experience", "page": None, "section": "Summary"}],
                "positions": [{
                    "role_title": "Python Developer",
                    "company": "Example Systems",
                    "start_date": "2021",
                    "end_date": "2024",
                    "summary": "Built Python API services.",
                    "evidence": [{"source": "Resume", "text": "Python Developer at Example Systems, 2021 to 2024", "page": None, "section": "Experience"}],
                }],
            },
            "education": {
                "qualification": "B.Tech",
                "field_of_study": "Computer Science",
                "evidence": [{"source": "Resume", "text": "B.Tech in Computer Science", "page": None, "section": "Education"}],
                "records": [{
                    "qualification": "B.Tech",
                    "field_of_study": "Computer Science",
                    "institution": "Example University",
                    "graduation_year": 2021,
                    "evidence": [{"source": "Resume", "text": "B.Tech in Computer Science from Example University, 2021", "page": None, "section": "Education"}],
                }],
            },
            "projects": [{
                "title": "RAG Recruitment Portal",
                "summary": "Built a retrieval-augmented recruitment portal.",
                "evidence": [{"source": "Resume", "text": "Built a RAG Recruitment Portal", "page": None, "section": "Projects"}],
            }],
            "certifications": [{
                "name": "AWS Certified Developer",
                "evidence": [{"source": "Resume", "text": "AWS Certified Developer", "page": None, "section": "Certifications"}],
            }],
            "location": {
                "location": "Hyderabad",
                "evidence": [{"source": "Resume", "text": "Based in Hyderabad", "page": None, "section": "Contact"}],
            },
        }
        result = {
            "result_identity": result_identity, "application_id": application_id, "candidate_id": candidate_id,
            "job_id": job_id, "resume_fingerprint": "a" * 64, "scoring_version": SCORING_VERSION,
            "config_version": 1, "config_fingerprint": config["fingerprint"], "jd_role": self.JD_ROLE,
            "jd_version_number": 1, "jd_content_sha256": jd_hash, "overall_score": 100,
            "screening_status": "MANUAL_REVIEW", "coverage_weight_pct": 82, "applicable_weight_pct": 100,
            "category_scores": category_scores, "matched_skills": ["Python"], "missing_skills": [],
            "candidate_evidence": candidate_evidence,
            "job_fit_assessment": {
                "skills": [
                    {
                        "requirement": "Python",
                        "status": "MATCH",
                        "rationale": "The resume directly demonstrates Python API work.",
                        "evidence": [{"source": "Resume", "text": "Built Python APIs", "page": None, "section": "Skills"}],
                    },
                    {
                        "requirement": "Java",
                        "status": "INSUFFICIENT_EVIDENCE",
                        "rationale": "The source does not verify Java experience.",
                        "evidence": [],
                    },
                ],
                "projects": [
                    {"requirement": "Role relevance", "status": "MATCH", "rationale": "The test resume identifies this project as relevant.", "evidence": [{"source": "Resume", "text": "Built a RAG Recruitment Portal", "page": None, "section": "Projects"}]},
                    {"requirement": "Individual contribution", "status": "NO_MATCH", "rationale": "No project scoring is active for this zero-weight category.", "evidence": []},
                    {"requirement": "Technical depth", "status": "NO_MATCH", "rationale": "No project scoring is active for this zero-weight category.", "evidence": []},
                    {"requirement": "Problem-solving", "status": "NO_MATCH", "rationale": "No project scoring is active for this zero-weight category.", "evidence": []},
                    {"requirement": "Outcomes", "status": "NO_MATCH", "rationale": "No project scoring is active for this zero-weight category.", "evidence": []},
                ],
                "certifications": [{
                    "requirement": "AWS Certified Developer",
                    "status": "MATCH",
                    "rationale": "The resume contains the HR-configured certification title.",
                    "evidence": [{"source": "Resume", "text": "AWS Certified Developer", "page": None, "section": "Certifications"}],
                }],
            },
            "evidence_validation_diagnostics": [{
                "category": "skills",
                "evidence_kind": "job_fit_assessment",
                "requirement": "Java",
                "quote_index": 0,
                "reason_code": "QUOTE_NOT_FOUND_IN_RESUME",
                "action": "QUOTE_DROPPED",
            }],
            "explanation": "Deterministic score. Human review is required.",
            "evidence_based_reasoning": "The cited resume excerpts support the active skills and location requirements.",
            "recommendation": "Strong match; HR review required",
            "human_review_required": True, "result_s3_key": f"screening-results/{result_identity}.json",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        body = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
        headers = {**self.signed_headers("POST", "/api/v1/internal/ats/results", body), "Content-Type": "application/json"}
        with patch("jd_routes.get_approved_jd_version", return_value={
            "role": self.JD_ROLE, "version_number": "1", "content": jd_text, "content_sha256": jd_hash, "status": "approved",
        }):
            response = self.client.post("/api/v1/internal/ats/results", content=body, headers=headers)
            with TestSessionLocal() as db:
                stale_state = db.query(Application).filter(Application.id == application_id).one()
                stale_state.processing_status = "PROCESSING"
                db.commit()
            duplicate = self.client.post("/api/v1/internal/ats/results", content=body, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "synchronized")
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json()["status"], "already_synchronized")
        with TestSessionLocal() as db:
            saved = db.query(ATSResult).filter(ATSResult.result_identity == result_identity).one()
            application = db.query(Application).filter(Application.id == application_id).one()
            events = db.query(ApplicationEvent).filter(ApplicationEvent.application_id == application_id).all()
            self.assertEqual(saved.overall_score, 100)
            self.assertEqual(saved.scoring_version, SCORING_VERSION)
            self.assertEqual(saved.scoring_version, "2.15.0")
            self.assertEqual(saved.screening_status, "MANUAL_REVIEW")
            self.assertEqual(saved.category_scores["education"]["evidence_status"], "NOT_APPLICABLE")
            self.assertEqual(application.processing_status, "MANUAL_REVIEW")
            self.assertIn("ATS_PROCESSING_STARTED", [event.event_type for event in events])
            self.assertIn("ATS_RESULT_SYNCHRONIZED", [event.event_type for event in events])
            self.assertIn("ATS_RESULT_STATE_RECONCILED", [event.event_type for event in events])
            self.assertEqual(saved.evidence["candidate_evidence"]["experience"]["positions"][0]["role_title"], "Python Developer")
            self.assertEqual(saved.evidence["candidate_evidence"]["education"]["records"][0]["institution"], "Example University")
            self.assertEqual(saved.evidence["candidate_evidence"]["projects"][0]["title"], "RAG Recruitment Portal")
            self.assertEqual(saved.evidence["job_fit_assessment"]["skills"][0]["status"], "MATCH")
            self.assertEqual(saved.evidence["evidence_validation_diagnostics"][0]["requirement"], "Java")
            self.assertIsNone(saved.recommendation)
            self.assertNotIn("recommendation", saved.evidence)
            self.assertEqual(application.status, "APPLIED")
            self.assertEqual(len(events), 3)

        candidate_response = self.client.get(f"/api/v1/candidates/{candidate_id}", headers=self.login())
        self.assertEqual(candidate_response.status_code, 200, candidate_response.text)
        candidate_payload = candidate_response.json()
        self.assertEqual(
            candidate_payload["applications"][0]["ats_score"]["evidence_validation_diagnostics"][0]["requirement"],
            "Java",
        )
        saved_profile = candidate_payload["applications"][0]["ats_score"]["candidate_evidence"]
        self.assertEqual(saved_profile["location"]["location"], "Hyderabad")
        self.assertEqual(saved_profile["certifications"][0]["name"], "AWS Certified Developer")
        saved_fit = candidate_payload["applications"][0]["ats_score"]["job_fit_assessment"]
        self.assertEqual(saved_fit["projects"][0]["status"], "MATCH")
        self.assertEqual(saved_fit["certifications"][0]["status"], "MATCH")
        self.assertNotIn("recommendation", candidate_payload["applications"][0]["ats_score"])

    def test_processing_failure_is_not_blocked_by_an_old_scorer_result(self):
        job_id = self.add_job()
        _candidate_id, application_id = self.add_application(job_id)
        with TestSessionLocal() as db:
            job = db.query(Job).filter(Job.id == job_id).one()
            config = job.ats_config
            db.add(ATSResult(
                application_id=application_id,
                overall_score=72.0,
                screening_status="MANUAL_REVIEW",
                coverage_weight_pct=90.0,
                scoring_version="2.12.0",
                config_version=config["version"],
                result_identity="d" * 64,
                resume_fingerprint="a" * 64,
                config_fingerprint=config["fingerprint"],
                jd_role=config["criteria"]["jd_role"],
                jd_version_number=config["jd_version_number"],
                jd_content_sha256=config["jd_content_sha256"],
                applicable_weight_pct=100.0,
                human_review_required=True,
                category_scores={},
                matched_skills=[],
                missing_skills=[],
                evidence={},
                explanation="Legacy scorer result.",
            ))
            db.commit()

        path = "/api/v1/internal/ats/failures"
        payload = {
            "application_id": application_id,
            "resume_fingerprint": "a" * 64,
            "failure_stage": "MODEL",
            "failure_code": "MODEL_UNAVAILABLE",
            "retryable": True,
        }
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        headers = {
            **self.signed_headers("POST", path, body),
            "Content-Type": "application/json",
        }
        response = self.client.post(path, content=body, headers=headers)

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "failure_recorded")
        with TestSessionLocal() as db:
            application = db.query(Application).filter(Application.id == application_id).one()
            self.assertEqual(application.processing_status, "FAILED")
            legacy = db.query(ATSResult).filter(
                ATSResult.application_id == application_id,
                ATSResult.scoring_version == "2.12.0",
            ).one()
            self.assertEqual(legacy.overall_score, 72.0)

        dashboard = self.client.get("/api/v1/dashboard/stats", headers=self.login())
        self.assertEqual(dashboard.status_code, 200, dashboard.text)
        self.assertEqual(dashboard.json()["ats_completed"], 0)

    def test_outdated_worker_failure_is_ignored_for_a_newer_scorer_run(self):
        job_id = self.add_job()
        _candidate_id, application_id = self.add_application(job_id)
        with TestSessionLocal() as db:
            application = db.query(Application).filter(Application.id == application_id).one()
            application.processing_status = "PROCESSING"
            job = db.query(Job).filter(Job.id == job_id).one()
            config = job.ats_config
            db.commit()

        path = "/api/v1/internal/ats/failures"
        payload = {
            "application_id": application_id,
            "resume_fingerprint": "a" * 64,
            "scoring_version": "2.12.0",
            "config_version": config["version"],
            "config_fingerprint": config["fingerprint"],
            "jd_role": config["criteria"]["jd_role"],
            "jd_version_number": config["jd_version_number"],
            "jd_content_sha256": config["jd_content_sha256"],
            "failure_stage": "MODEL",
            "failure_code": "MODEL_UNAVAILABLE",
            "retryable": True,
        }
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        headers = {
            **self.signed_headers("POST", path, body),
            "Content-Type": "application/json",
        }
        response = self.client.post(path, content=body, headers=headers)

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "stale_failure_ignored")
        with TestSessionLocal() as db:
            application = db.query(Application).filter(Application.id == application_id).one()
            self.assertEqual(application.processing_status, "PROCESSING")
            self.assertEqual(
                db.query(ApplicationEvent).filter(
                    ApplicationEvent.application_id == application_id
                ).count(),
                0,
            )

    def test_processing_failure_updates_dashboard_state_and_application_history(self):
        job_id = self.add_job()
        _candidate_id, application_id = self.add_application(job_id)
        with TestSessionLocal() as db:
            job = db.query(Job).filter(Job.id == job_id).one()
            config = job.ats_config
            db.add(ATSResult(
                application_id=application_id,
                overall_score=72.0,
                screening_status="MANUAL_REVIEW",
                coverage_weight_pct=90.0,
                scoring_version="2.12.0",
                config_version=config["version"],
                result_identity="e" * 64,
                resume_fingerprint="a" * 64,
                config_fingerprint=config["fingerprint"],
                jd_role=config["criteria"]["jd_role"],
                jd_version_number=config["jd_version_number"],
                jd_content_sha256=config["jd_content_sha256"],
                applicable_weight_pct=100.0,
                human_review_required=True,
                category_scores={},
                matched_skills=[],
                missing_skills=[],
                evidence={},
                explanation="Legacy scorer result.",
            ))
            db.commit()
        path = "/api/v1/internal/ats/failures"
        payload = {
            "application_id": application_id,
            "resume_fingerprint": "a" * 64,
            "failure_stage": "MODEL",
            "failure_code": "MODEL_UNAVAILABLE",
            "retryable": True,
        }
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        headers = {**self.signed_headers("POST", path, body), "Content-Type": "application/json"}
        response = self.client.post(path, content=body, headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "failure_recorded")
        with TestSessionLocal() as db:
            application = db.query(Application).filter(Application.id == application_id).one()
            event = db.query(ApplicationEvent).filter(ApplicationEvent.application_id == application_id).one()
            self.assertEqual(application.processing_status, "FAILED")
            self.assertEqual(event.status, "MODEL_UNAVAILABLE")
        dashboard = self.client.get("/api/v1/dashboard/stats", headers=self.login())
        self.assertEqual(dashboard.status_code, 200, dashboard.text)
        self.assertEqual(dashboard.json()["processing_failures"], 1)


    def _create_published_assessment(self, job_id, *, include_subjective=False):
        headers = self.login()
        questions = [{
            "question_text": "Which Python type stores key value pairs?",
            "question_type": "MCQ",
            "difficulty": "Easy",
            "marks": 5,
            "options": ["List", "Dictionary", "Tuple", "Set"],
            "answer_key": "Dictionary",
            "source": "MANUAL",
        }]
        if include_subjective:
            questions.append({
                "question_text": "Explain how you would debug a production API timeout.",
                "question_type": "SUBJECTIVE",
                "difficulty": "Medium",
                "marks": 5,
                "options": [],
                "answer_key": None,
                "rubric": {"criteria": ["Diagnosis", "Evidence", "Mitigation"]},
                "source": "MANUAL",
            })
        created = self.client.post("/api/v1/assessments/", headers=headers, json={
            "job_id": job_id,
            "title": "Backend Engineer Assessment",
            "description": "Assessment integration test",
            "duration_minutes": 45,
            "passing_score": 70,
            "sections": [{
                "name": "Backend Fundamentals",
                "description": "Python and production operations",
                "duration_minutes": 30,
                "questions": questions,
            }],
        })
        self.assertEqual(created.status_code, 200, created.text)
        blueprint_id = created.json()["id"]
        published = self.client.post(f"/api/v1/assessments/{blueprint_id}/publish", headers=headers)
        self.assertEqual(published.status_code, 200, published.text)
        return blueprint_id, headers

    def _issue_invitation(self, blueprint_id, application_id, headers):
        with patch("app.api.assessment_routes.assessment_notifications.send_email", return_value={
            "status": "NOT_CONFIGURED", "provider": "SMTP", "summary": "Test-only provider not configured.",
        }):
            response = self.client.post("/api/v1/assessments/invitations", headers=headers, json={
                "blueprint_id": blueprint_id,
                "application_ids": [application_id],
                "expires_in_hours": 24,
                "channels": ["EMAIL"],
            })
        self.assertEqual(response.status_code, 200, response.text)
        invitation = response.json()["invitations"][0]
        self.assertEqual(invitation["deliveries"][0]["status"], "NOT_CONFIGURED")
        token = invitation["candidate_invitation_url"].split("#token=", 1)[1]
        return invitation["invitation_id"], token

    def test_assessment_invitation_token_consent_autosave_and_objective_grading(self):
        job_id = self.add_job()
        _candidate_id, application_id = self.add_application(job_id)
        blueprint_id, headers = self._create_published_assessment(job_id)
        _invitation_id, token = self._issue_invitation(blueprint_id, application_id, headers)
        candidate_headers = {"X-Assessment-Token": token}

        missing_header = self.client.get("/api/v1/candidate-assessments/invitation")
        self.assertEqual(missing_header.status_code, 422)
        invitation = self.client.get("/api/v1/candidate-assessments/invitation", headers=candidate_headers)
        self.assertEqual(invitation.status_code, 200, invitation.text)
        self.assertEqual(invitation.json()["assessment_title"], "Backend Engineer Assessment")

        consent = self.client.post("/api/v1/candidate-assessments/invitation/consent", headers=candidate_headers, json={"consent": True})
        self.assertEqual(consent.status_code, 200, consent.text)
        started = self.client.post("/api/v1/candidate-assessments/invitation/start", headers=candidate_headers)
        self.assertEqual(started.status_code, 200, started.text)
        questions = self.client.get("/api/v1/candidate-assessments/invitation/questions", headers=candidate_headers)
        self.assertEqual(questions.status_code, 200, questions.text)
        question_id = questions.json()["questions"][0]["id"]

        saved = self.client.put("/api/v1/candidate-assessments/invitation/answers", headers=candidate_headers, json={
            "question_id": question_id, "answer": "Dictionary",
        })
        self.assertEqual(saved.status_code, 200, saved.text)
        reloaded = self.client.get("/api/v1/candidate-assessments/invitation/questions", headers=candidate_headers)
        self.assertEqual(reloaded.json()["answers"][str(question_id)], "Dictionary")

        submitted = self.client.post("/api/v1/candidate-assessments/invitation/submit", headers=candidate_headers)
        self.assertEqual(submitted.status_code, 200, submitted.text)
        self.assertEqual(submitted.json()["review_status"], "AUTO_GRADED")
        duplicate = self.client.post("/api/v1/candidate-assessments/invitation/submit", headers=candidate_headers)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json()["status"], "already_submitted")
        result = self.client.get("/api/v1/candidate-assessments/invitation/result", headers=candidate_headers)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["score"], 100.0)

    def test_subjective_assessment_requires_hr_review_and_declined_token_is_blocked(self):
        job_id = self.add_job()
        _candidate_id, application_id = self.add_application(job_id)
        blueprint_id, headers = self._create_published_assessment(job_id, include_subjective=True)
        _invitation_id, token = self._issue_invitation(blueprint_id, application_id, headers)
        candidate_headers = {"X-Assessment-Token": token}
        self.client.post("/api/v1/candidate-assessments/invitation/consent", headers=candidate_headers, json={"consent": True})
        self.client.post("/api/v1/candidate-assessments/invitation/start", headers=candidate_headers)
        questions = self.client.get("/api/v1/candidate-assessments/invitation/questions", headers=candidate_headers).json()["questions"]
        mcq = next(item for item in questions if item["question_type"] == "MCQ")
        subjective = next(item for item in questions if item["question_type"] == "SUBJECTIVE")
        for item, answer in ((mcq, "Dictionary"), (subjective, "I would inspect traces, logs and dependencies, then isolate the slow component.")):
            saved = self.client.put("/api/v1/candidate-assessments/invitation/answers", headers=candidate_headers, json={
                "question_id": item["id"], "answer": answer,
            })
            self.assertEqual(saved.status_code, 200, saved.text)
        submitted = self.client.post("/api/v1/candidate-assessments/invitation/submit", headers=candidate_headers)
        self.assertEqual(submitted.status_code, 200, submitted.text)
        self.assertEqual(submitted.json()["review_status"], "PENDING")
        pending_result = self.client.get("/api/v1/candidate-assessments/invitation/result", headers=candidate_headers)
        self.assertEqual(pending_result.json()["status"], "pending_hr_review")
        rows = self.client.get("/api/v1/assessments/results", headers=headers)
        self.assertEqual(rows.status_code, 200, rows.text)
        result_id = rows.json()["results"][0]["id"]
        reviewed = self.client.post(f"/api/v1/assessments/results/{result_id}/review", headers=headers, json={
            "score": 85, "notes": "Strong reasoning; review completed by HR.",
        })
        self.assertEqual(reviewed.status_code, 200, reviewed.text)
        final_result = self.client.get("/api/v1/candidate-assessments/invitation/result", headers=candidate_headers)
        self.assertEqual(final_result.json()["status"], "reviewed")
        self.assertEqual(final_result.json()["score"], 85.0)

        # A second application can receive an invitation that is explicitly declined.
        _candidate_two, application_two = self.add_application(job_id, email="candidate-two@example.com")
        _invitation_two, declined_token = self._issue_invitation(blueprint_id, application_two, headers)
        declined_headers = {"X-Assessment-Token": declined_token}
        declined = self.client.post("/api/v1/candidate-assessments/invitation/consent", headers=declined_headers, json={"consent": False})
        self.assertEqual(declined.status_code, 403)
        blocked = self.client.get("/api/v1/candidate-assessments/invitation", headers=declined_headers)
        self.assertEqual(blocked.status_code, 404)



    def test_ats_configuration_rejects_java_intern_jd_for_general_java_job(self):
        job_id = self.add_job(
            ats_config=None,
            title="Java Developer",
            employment_type="FULL_TIME",
        )
        payload = {
            "weights": {
                "skills": 100, "experience": 0, "education": 0,
                "projects": 0, "certifications": 0, "location": 0,
            },
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": "java_developer_intern",
                "required_skills": [{"name": "Python", "aliases": [], "importance": 5}],
                "minimum_experience_years": None,
                "minimum_education_level": None,
                "relevant_education_fields": [],
                "project_keywords": [],
                "required_certifications": [],
                "location": None,
                "allowed_locations": [],
                "remote_allowed": False,
            },
        }
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": "java_developer_intern",
            "version_number": "3",
            "content": self.JD_TEXT,
            "content_sha256": self.JD_HASH,
        }):
            response = self.client.put(
                f"/api/v1/jobs/{job_id}/ats-config",
                json=payload,
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("Java Developer (General)", response.json()["detail"])

    def test_ats_configuration_rejects_general_java_jd_for_internship_job(self):
        job_id = self.add_job(
            ats_config=None,
            title="Java Developer Intern",
            employment_type="INTERNSHIP",
        )
        payload = {
            "weights": {
                "skills": 100, "experience": 0, "education": 0,
                "projects": 0, "certifications": 0, "location": 0,
            },
            "thresholds": ATSThresholds().model_dump(),
            "criteria": {
                "jd_role": "java_developer",
                "required_skills": [{"name": "Python", "aliases": [], "importance": 5}],
                "minimum_experience_years": None,
                "minimum_education_level": None,
                "relevant_education_fields": [],
                "project_keywords": [],
                "required_certifications": [],
                "location": None,
                "allowed_locations": [],
                "remote_allowed": False,
            },
        }
        with patch("jd_routes.get_latest_approved_jd", return_value={
            "role": "java_developer",
            "version_number": "3",
            "content": self.JD_TEXT,
            "content_sha256": self.JD_HASH,
        }):
            response = self.client.put(
                f"/api/v1/jobs/{job_id}/ats-config",
                json=payload,
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("Java Developer Intern", response.json()["detail"])



    def test_hr_bulk_resume_intake_creates_applications_in_current_candidate_pipeline(self):
        job_id = self.add_job()
        with TestSessionLocal() as db:
            db.add(Candidate(
                full_name="Existing Candidate Profile",
                email="existing@example.com",
                phone="5550100",
                location="Hyderabad",
            ))
            db.commit()

        multipart = [
            ("job_id", (None, str(job_id))),
            ("full_names", (None, "Submitted Existing Name")),
            ("full_names", (None, "New Candidate")),
            ("emails", (None, "existing@example.com")),
            ("emails", (None, "new@example.com")),
            ("phones", (None, "5550111")),
            ("phones", (None, "5550222")),
            ("locations", (None, "Bengaluru")),
            ("locations", (None, "Hyderabad")),
            ("identity_verification_consents", (None, "true")),
            ("identity_verification_consents", (None, "true")),
            ("experiences", (None, "3 years")),
            ("experiences", (None, "6 months")),
            ("resumes", ("existing.pdf", b"%PDF-1.7\nexisting resume", "application/pdf")),
            ("resumes", ("new.pdf", b"%PDF-1.7\nnew resume", "application/pdf")),
        ]
        with patch("app.api.candidate_routes.storage.put_private_object") as put_object:
            response = self.client.post(
                "/api/v1/candidates/applications/bulk-submit",
                files=multipart,
                headers=self.login(email="recruiter@example.com"),
            )

        self.assertEqual(response.status_code, 201, response.text)
        payload = response.json()
        self.assertEqual(payload["total_submitted"], 2)
        self.assertEqual(put_object.call_count, 2)
        self.assertTrue(all(item["processing_status"] == "PENDING" for item in payload["applications"]))

        with TestSessionLocal() as db:
            existing = db.query(Candidate).filter(Candidate.email == "existing@example.com").one()
            new_candidate = db.query(Candidate).filter(Candidate.email == "new@example.com").one()
            applications = (
                db.query(Application)
                .filter(Application.job_id == job_id)
                .order_by(Application.id.asc())
                .all()
            )
            events = (
                db.query(ApplicationEvent)
                .filter(ApplicationEvent.application_id.in_([item.id for item in applications]))
                .all()
            )
            self.assertEqual(existing.full_name, "Existing Candidate Profile")
            self.assertEqual(existing.location, "Hyderabad")
            self.assertEqual(new_candidate.full_name, "New Candidate")
            self.assertEqual(len(applications), 2)
            self.assertEqual({item.event_type for item in events}, {"APPLICATION_SUBMITTED"})
            self.assertEqual({item.details["intake_source"] for item in events}, {"HR_BULK_UPLOAD"})
            self.assertTrue(all(item.identity_verification_consented for item in applications))
            self.assertTrue(all(item.resume_s3_key.startswith("applications/") for item in applications))
            self.assertEqual(
                {item.candidate_reported_experience for item in applications},
                {"3 years", "6 months"},
            )

    def test_hr_bulk_resume_intake_rejects_mismatched_candidate_fields_before_storage(self):
        job_id = self.add_job()
        multipart = [
            ("job_id", (None, str(job_id))),
            ("full_names", (None, "Candidate One")),
            ("full_names", (None, "Candidate Two")),
            ("emails", (None, "one@example.com")),
            ("phones", (None, "5550100")),
            ("locations", (None, "Hyderabad")),
            ("identity_verification_consents", (None, "true")),
            ("resumes", ("one.pdf", b"%PDF-1.7\nresume", "application/pdf")),
        ]
        with patch("app.api.candidate_routes.storage.put_private_object") as put_object:
            response = self.client.post(
                "/api/v1/candidates/applications/bulk-submit",
                files=multipart,
                headers=self.login(),
            )
        self.assertEqual(response.status_code, 422, response.text)
        put_object.assert_not_called()
        with TestSessionLocal() as db:
            self.assertEqual(db.query(Candidate).count(), 0)
            self.assertEqual(db.query(Application).count(), 0)

    def test_hr_bulk_resume_intake_cleans_up_uploaded_objects_when_a_later_upload_fails(self):
        job_id = self.add_job()
        multipart = [
            ("job_id", (None, str(job_id))),
            ("full_names", (None, "Candidate One")),
            ("full_names", (None, "Candidate Two")),
            ("emails", (None, "one@example.com")),
            ("emails", (None, "two@example.com")),
            ("phones", (None, "5550100")),
            ("phones", (None, "5550200")),
            ("locations", (None, "Hyderabad")),
            ("locations", (None, "Bengaluru")),
            ("identity_verification_consents", (None, "true")),
            ("identity_verification_consents", (None, "true")),
            ("resumes", ("one.pdf", b"%PDF-1.7\nresume one", "application/pdf")),
            ("resumes", ("two.pdf", b"%PDF-1.7\nresume two", "application/pdf")),
        ]
        with (
            patch(
                "app.api.candidate_routes.storage.put_private_object",
                side_effect=[None, RuntimeError("simulated S3 failure")],
            ),
            patch("app.api.candidate_routes.storage.delete_private_object") as delete_object,
        ):
            response = self.client.post(
                "/api/v1/candidates/applications/bulk-submit",
                files=multipart,
                headers=self.login(),
            )

        self.assertEqual(response.status_code, 503, response.text)
        delete_object.assert_called_once()
        with TestSessionLocal() as db:
            self.assertEqual(db.query(Candidate).count(), 0)
            self.assertEqual(db.query(Application).count(), 0)
            self.assertEqual(db.query(ApplicationEvent).count(), 0)


if __name__ == "__main__":
    unittest.main()
