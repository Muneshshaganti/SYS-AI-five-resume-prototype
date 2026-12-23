import importlib
import os
import unittest
from pathlib import Path
from unittest.mock import patch

# The API module validates configuration at import time. Use isolated test-only
# values and an in-memory database; never read local credentials or call services.
os.environ["APP_ENV"] = "development"
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-more-than-32-bytes"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["FRONTEND_ORIGINS"] = "http://localhost:5174,http://localhost:5173"
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import main as api_main
from app.core.config import get_frontend_origins
from app.core.security import hash_password
from app.db.session import Base, get_db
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


api_main.app.dependency_overrides[get_db] = override_get_db


class APIFoundationTests(unittest.TestCase):
    def setUp(self) -> None:
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)
        with TestSessionLocal() as db:
            hr_role = Role(name="HR Admin")
            candidate_role = Role(name="Candidate")
            db.add_all([hr_role, candidate_role])
            db.flush()
            db.add_all([
                User(
                    full_name="Test HR",
                    email="hr@example.test",
                    hashed_password=hash_password("test-password-123"),
                    role_id=hr_role.id,
                    is_active=True,
                ),
                User(
                    full_name="Inactive HR",
                    email="inactive@example.test",
                    hashed_password=hash_password("test-password-123"),
                    role_id=hr_role.id,
                    is_active=False,
                ),
                User(
                    full_name="Test Candidate",
                    email="candidate@example.test",
                    hashed_password=hash_password("test-password-123"),
                    role_id=candidate_role.id,
                    is_active=True,
                ),
            ])
            db.commit()
        self.client_context = TestClient(api_main.app)
        self.client = self.client_context.__enter__()
        self.addCleanup(self.client_context.__exit__, None, None, None)

    def test_startup_and_liveness_health(self) -> None:
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")

    def test_jd_router_import_defers_dynamodb_resource_creation(self) -> None:
        import jd_routes

        with patch("boto3.resource") as resource_factory:
            importlib.reload(jd_routes)

        resource_factory.assert_not_called()
        self.assertEqual(jd_routes.get_jd_table.cache_info().currsize, 0)

    def test_readiness_reports_database_connection(self) -> None:
        response = self.client.get("/api/v1/health/ready")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "success", "database": "connected"})

    def test_readiness_returns_503_when_database_is_unavailable(self) -> None:
        with patch.object(api_main.engine, "connect", side_effect=SQLAlchemyError("database unavailable")):
            response = self.client.get("/api/v1/health/ready")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["database"], "disconnected")

    def test_cors_allows_both_local_frontend_ports(self) -> None:
        for origin in ("http://localhost:5174", "http://localhost:5173"):
            with self.subTest(origin=origin):
                response = self.client.options(
                    "/api/v1/health",
                    headers={
                        "Origin": origin,
                        "Access-Control-Request-Method": "GET",
                    },
                )
                self.assertEqual(response.headers.get("access-control-allow-origin"), origin)
                self.assertEqual(response.headers.get("access-control-allow-credentials"), "true")

    def test_cors_rejects_unconfigured_origin(self) -> None:
        response = self.client.options(
            "/api/v1/health",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_production_requires_explicit_https_origins_and_rejects_wildcard(self) -> None:
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=False):
            os.environ.pop("FRONTEND_ORIGINS", None)
            with self.assertRaisesRegex(ValueError, "configured in staging and production"):
                get_frontend_origins()
            os.environ["FRONTEND_ORIGINS"] = "*"
            with self.assertRaisesRegex(ValueError, "Wildcard"):
                get_frontend_origins()
            os.environ["FRONTEND_ORIGINS"] = "http://hr.example.com"
            with self.assertRaisesRegex(ValueError, "must use HTTPS"):
                get_frontend_origins()

    def test_login_accepts_oauth2_form_fields_and_returns_profile(self) -> None:
        response = self.client.post(
            "/api/v1/auth/login",
            data={"username": "hr@example.test", "password": "test-password-123"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["token_type"], "bearer")
        self.assertEqual(payload["user"]["email"], "hr@example.test")
        self.assertTrue(payload["access_token"])

    def test_login_rejects_json_contract(self) -> None:
        response = self.client.post(
            "/api/v1/auth/login",
            json={"email": "hr@example.test", "password": "test-password-123"},
        )
        self.assertEqual(response.status_code, 422)

    def test_login_rejects_bad_password_and_inactive_account(self) -> None:
        bad_password = self.client.post(
            "/api/v1/auth/login",
            data={"username": "hr@example.test", "password": "wrong-password"},
        )
        inactive_user = self.client.post(
            "/api/v1/auth/login",
            data={"username": "inactive@example.test", "password": "test-password-123"},
        )
        self.assertEqual(bad_password.status_code, 401)
        self.assertEqual(inactive_user.status_code, 403)

    def test_authenticated_profile_and_logout_revocation(self) -> None:
        login_response = self.client.post(
            "/api/v1/auth/login",
            data={"username": "hr@example.test", "password": "test-password-123"},
        )
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        profile = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.json()["role"], "HR Admin")

        logout = self.client.post("/api/v1/auth/logout", headers=headers)
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/auth/me", headers=headers).status_code, 401)

    def test_role_check_rejects_candidate_from_hr_jobs(self) -> None:
        login_response = self.client.post(
            "/api/v1/auth/login",
            data={"username": "candidate@example.test", "password": "test-password-123"},
        )
        token = login_response.json()["access_token"]
        response = self.client.get("/api/v1/jobs/", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 403)

    def test_migration_graph_has_one_head_and_merges_feature_revisions(self) -> None:
        backend_root = Path(__file__).resolve().parents[1]
        config = Config(str(backend_root / "alembic.ini"))
        script = ScriptDirectory.from_config(config)

        heads = script.get_heads()
        self.assertEqual(heads, ["b8f3d91a6c20"])

        revisions = {revision.revision: revision for revision in script.walk_revisions()}
        self.assertIn("5e6075eb1a6e", revisions)
        self.assertIn("94afc67907f0", revisions)
        self.assertEqual(
            set(revisions["b8f3d91a6c20"].down_revision),
            {"5e6075eb1a6e", "94afc67907f0"},
        )

        base_revisions = [
            revision.revision
            for revision in revisions.values()
            if revision.down_revision is None
        ]
        self.assertEqual(base_revisions, ["cbb606f98889"])


if __name__ == "__main__":
    unittest.main()
