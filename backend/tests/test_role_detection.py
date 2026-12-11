import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

with patch("boto3.client"), patch("boto3.resource"):
    import lambda_function


class TestRoleDetection(unittest.TestCase):
    def test_role_prefixes(self):
        cases = {
            "Devops_resumes/a.pdf": "devops_engineer_intern",
            "AI_Tester_resumes/a.pdf": "ai_tester_intern",
            "Manual_Automation_resumes/a.pdf": "manual_automation_testing_intern",
            "Java_resumes/a.pdf": "java_developer_intern",
            "UI_UX_resumes/a.pdf": "ui_ux_designer_intern",
        }
        for key, expected in cases.items():
            with self.subTest(key=key):
                self.assertEqual(lambda_function.detect_role(key), expected)

    def test_filename_fallbacks(self):
        cases = {
            "candidate-java-developer.pdf": "java_developer",
            "candidate-java-intern-resume.pdf": "java_developer_intern",
            "candidate-devops-resume.pdf": "devops_engineer_intern",
            "candidate-ai-tester.pdf": "ai_tester_intern",
        }
        for key, expected in cases.items():
            with self.subTest(key=key):
                self.assertEqual(lambda_function.detect_role(key), expected)

    def test_camel_case_filename_fallback(self):
        self.assertEqual(
            lambda_function.detect_role("resume/JavaBackendEngineer.pdf"),
            "java_developer_intern",
        )

    def test_whitespace_normalization(self):
        self.assertEqual(lambda_function.detect_role("Java   Resumes/a.pdf"), "java_developer_intern")

    def test_general_java_role_uses_existing_java_results_table(self):
        with patch("lambda_function.boto3.resource") as resource:
            lambda_function.get_results_table("java_developer")
        resource.assert_called_once_with("dynamodb", region_name=lambda_function.REGION)
        resource.return_value.Table.assert_called_once_with("sys-ai-java-results")

    def test_unknown_role_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Cannot identify JD role"):
            lambda_function.detect_role("resume-tests/unknown-role.pdf")


if __name__ == "__main__":
    unittest.main()
