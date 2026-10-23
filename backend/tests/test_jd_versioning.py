import json
import tempfile
import unittest
from pathlib import Path

from jd_versioning import (
    approve_jd_version,
    build_jd_version,
    calculate_content_hash,
    get_or_create_jd_version,
    save_jd_version,
)


class TestJDVersioning(unittest.TestCase):
    def test_content_hash_is_stable(self):
        first = calculate_content_hash("DevOps Engineer")
        second = calculate_content_hash("DevOps Engineer")
        self.assertEqual(first, second)

    def test_empty_content_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "must not be empty"):
            calculate_content_hash("  ")

    def test_builds_version_metadata(self):
        version = build_jd_version(
            "devops_engineer_intern",
            "Requires AWS and Docker.",
            1,
        )
        self.assertEqual(version["version_number"], 1)
        self.assertEqual(version["status"], "draft")
        self.assertEqual(version["content"], "Requires AWS and Docker.")
        self.assertEqual(len(version["content_sha256"]), 64)
        self.assertIn("created_at", version)

    def test_rejects_invalid_version_number(self):
        for number in (0, -1, True, 1.5, "2", None):
            with self.subTest(number=number):
                with self.assertRaises(ValueError):
                    build_jd_version("devops", "Valid JD", number)

    def test_rejects_invalid_status(self):
        with self.assertRaisesRegex(ValueError, "Status must be"):
            build_jd_version("devops", "Valid JD", 1, "published")

    def test_appends_versions_without_overwriting(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"

            version1 = build_jd_version("devops", "AWS required", 1)
            version2 = build_jd_version(
                "devops", "AWS and Kubernetes required", 2
            )

            save_jd_version(registry, version1)
            save_jd_version(registry, version2)

            saved = json.loads(registry.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved[0]["content"], "AWS required")
            self.assertEqual(
                saved[1]["content"], "AWS and Kubernetes required"
            )

    def test_rejects_duplicate_version_number(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"
            save_jd_version(
                registry, build_jd_version("devops", "First JD", 1)
            )

            with self.assertRaisesRegex(ValueError, "already exists"):
                save_jd_version(
                    registry,
                    build_jd_version("devops", "Changed JD", 1),
                )

    def test_rejects_skipped_version_number(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"

            with self.assertRaisesRegex(ValueError, "must be 1"):
                save_jd_version(
                    registry, build_jd_version("devops", "JD", 2)
                )



    def test_reuses_version_when_content_is_unchanged(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"

            first = get_or_create_jd_version(
                registry, "devops", "AWS and Docker required"
            )
            second = get_or_create_jd_version(
                registry, "devops", "AWS and Docker required"
            )

            self.assertEqual(first["version_number"], 1)
            self.assertEqual(second["version_number"], 1)
            self.assertEqual(
                first["content_sha256"],
                second["content_sha256"],
            )

            saved = json.loads(registry.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 1)

    def test_changed_content_creates_next_version(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"

            first = get_or_create_jd_version(
                registry, "devops", "AWS required"
            )
            second = get_or_create_jd_version(
                registry, "devops", "AWS and Kubernetes required"
            )

            self.assertEqual(first["version_number"], 1)
            self.assertEqual(second["version_number"], 2)
            self.assertNotEqual(
                first["content_sha256"],
                second["content_sha256"],
            )

            saved = json.loads(registry.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), 2)
            self.assertEqual(saved[0]["content"], "AWS required")
            self.assertEqual(
                saved[1]["content"],
                "AWS and Kubernetes required",
            )


    def test_approval_records_approver_and_timestamp(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"
            get_or_create_jd_version(
                registry, "devops", "AWS required"
            )

            approved = approve_jd_version(
                registry, "devops", 1, "HR Reviewer"
            )

            self.assertEqual(approved["status"], "approved")
            self.assertEqual(approved["approved_by"], "HR Reviewer")
            self.assertIn("approved_at", approved)

    def test_approving_new_version_archives_previous_approval(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"

            get_or_create_jd_version(
                registry, "devops", "AWS required"
            )
            approve_jd_version(registry, "devops", 1, "Reviewer A")

            get_or_create_jd_version(
                registry, "devops", "AWS and Kubernetes required"
            )
            approve_jd_version(registry, "devops", 2, "Reviewer B")

            saved = json.loads(registry.read_text(encoding="utf-8"))
            self.assertEqual(saved[0]["status"], "archived")
            self.assertEqual(saved[0]["archived_by"], "Reviewer B")
            self.assertEqual(saved[1]["status"], "approved")
            self.assertEqual(saved[1]["approved_by"], "Reviewer B")

    def test_approval_rejects_content_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "jd_versions.json"
            get_or_create_jd_version(
                registry, "devops", "AWS required"
            )

            saved = json.loads(registry.read_text(encoding="utf-8"))
            saved[0]["content"] = "Tampered JD content"
            registry.write_text(
                json.dumps(saved, indent=2),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                approve_jd_version(registry, "devops", 1, "HR Reviewer")

if __name__ == "__main__":
    unittest.main()
