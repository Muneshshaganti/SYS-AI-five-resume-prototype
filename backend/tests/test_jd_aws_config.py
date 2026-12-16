import os
import unittest
from unittest.mock import patch

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-with-more-than-32-bytes")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

import jd_routes


class JDAwsProfileTests(unittest.TestCase):
    def setUp(self):
        jd_routes.get_jd_table.cache_clear()

    def tearDown(self):
        jd_routes.get_jd_table.cache_clear()

    def test_jd_table_uses_profile_from_local_environment(self):
        expected_table = object()
        with patch.dict(os.environ, {"AWS_PROFILE": "sys-ai-deploy"}):
            with patch("jd_routes.boto3.Session") as session_factory:
                session = session_factory.return_value
                session.resource.return_value.Table.return_value = expected_table

                actual_table = jd_routes.get_jd_table()

        self.assertIs(actual_table, expected_table)
        session_factory.assert_called_once_with(
            profile_name="sys-ai-deploy",
            region_name=jd_routes.AWS_REGION,
        )
        session.resource.assert_called_once_with("dynamodb")
        session.resource.return_value.Table.assert_called_once_with(jd_routes.TABLE_NAME)

    def test_jd_table_uses_default_credential_chain_when_profile_is_not_set(self):
        expected_table = object()
        with patch.dict(os.environ, {"AWS_PROFILE": ""}):
            with patch("jd_routes.boto3.Session") as session_factory:
                session = session_factory.return_value
                session.resource.return_value.Table.return_value = expected_table

                actual_table = jd_routes.get_jd_table()

        self.assertIs(actual_table, expected_table)
        session_factory.assert_called_once_with(
            profile_name=None,
            region_name=jd_routes.AWS_REGION,
        )


if __name__ == "__main__":
    unittest.main()
