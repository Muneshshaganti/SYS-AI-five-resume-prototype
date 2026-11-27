import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import lambda_function


def sqs_event(body, message_id="msg-1"):
    return {
        "Records": [
            {
                "messageId": message_id,
                "body": json.dumps(body),
            }
        ]
    }


def s3_event(key, event_name="ObjectCreated:Put"):
    return {
        "Records": [
            {
                "eventName": event_name,
                "s3": {
                    "bucket": {"name": "sys-ai-resumes"},
                    "object": {"key": key},
                },
            }
        ]
    }


class TestLambdaHandler(unittest.TestCase):
    def test_detects_supported_roles_from_s3_prefixes(self):
        cases = {
            "Devops_resumes/candidate.pdf": "devops_engineer_intern",
            "AI_Tester_resumes/candidate.pdf": "ai_tester_intern",
            "Manual_Automation_resumes/candidate.pdf": "manual_automation_testing_intern",
            "java_resumes/candidate.pdf": "java_developer_intern",
            "UI_UX_resumes/candidate.pdf": "ui_ux_designer_intern",
        }
        for key, expected_role in cases.items():
            with self.subTest(key=key):
                self.assertEqual(lambda_function.detect_role(key), expected_role)

    def test_detects_role_from_explicit_filename(self):
        self.assertEqual(
            lambda_function.detect_role("resume/JavaBackendEngineer.pdf"),
            "java_developer_intern",
        )

    def test_does_not_guess_unknown_role(self):
        with self.assertRaisesRegex(ValueError, "refusing to guess"):
            lambda_function.detect_role("incoming/candidate_resume.pdf")

    def test_retries_structured_transient_http_status(self):
        error = RuntimeError("temporary API failure")
        error.status_code = 503
        self.assertTrue(lambda_function._is_transient_gemini_error(error))

    def test_retries_transient_api_status_name(self):
        error = RuntimeError("temporary API failure")
        error.status = "UNAVAILABLE"
        self.assertTrue(lambda_function._is_transient_gemini_error(error))

    def test_retries_transport_timeout(self):
        self.assertTrue(
            lambda_function._is_transient_gemini_error(TimeoutError("timed out"))
        )

    def test_does_not_retry_based_only_on_message_text(self):
        self.assertFalse(
            lambda_function._is_transient_gemini_error(
                RuntimeError("HTTP 503 mentioned in unrelated validation text")
            )
        )

    def test_parse_plain_json(self):
        payload = {"match_score_0_to_100": 75, "matched_skills": ["Python"], "missing_or_weak_skills": [], "relevant_experience": "Relevant experience", "evidence_based_reasoning": "Evidence", "recommendation": "Review manually"}
        self.assertEqual(lambda_function.parse_response(json.dumps(payload))["match_score_0_to_100"], 75)

    def test_parse_markdown_fenced_json(self):
        payload = {"match_score_0_to_100": 75, "matched_skills": ["Python"], "missing_or_weak_skills": [], "relevant_experience": "Relevant experience", "evidence_based_reasoning": "Evidence", "recommendation": "Review manually"}
        wrapped = " ```json\n" + json.dumps(payload) + "\n``` "
        self.assertEqual(lambda_function.parse_response(wrapped)["match_score_0_to_100"], 75)

    def test_parse_malformed_json_fails(self):
        with self.assertRaises(json.JSONDecodeError):
            lambda_function.parse_response(" ```json\n{invalid}\n``` ")


    @patch.object(lambda_function, "screen_resume")
    def test_processes_s3_upload(self, mock_screen):
        event = sqs_event(s3_event("Devops_resumes/resume1.pdf"))

        result = lambda_function.lambda_handler(event, None)

        mock_screen.assert_called_once_with(
            "sys-ai-resumes", "Devops_resumes/resume1.pdf", None, None
        )
        self.assertEqual(result, {"batchItemFailures": []})

    @patch.object(lambda_function, "screen_resume")
    def test_decodes_url_encoded_s3_key(self, mock_screen):
        event = sqs_event(s3_event("Devops_resumes/John+Resume.pdf"))

        result = lambda_function.lambda_handler(event, None)

        mock_screen.assert_called_once_with(
            "sys-ai-resumes", "Devops_resumes/John Resume.pdf", None, None
        )
        self.assertEqual(result, {"batchItemFailures": []})

    @patch.object(lambda_function, "screen_resume")
    def test_ignores_non_upload_events(self, mock_screen):
        event = sqs_event(s3_event("Devops_resumes/resume1.pdf",
                                   "ObjectRemoved:Delete"))

        result = lambda_function.lambda_handler(event, None)

        mock_screen.assert_not_called()
        self.assertEqual(result, {"batchItemFailures": []})

    @patch.object(lambda_function, "screen_resume",
                  side_effect=ValueError("Test failure"))
    def test_reports_failed_sqs_message(self, mock_screen):
        event = sqs_event(s3_event("Devops_resumes/resume1.pdf"))

        result = lambda_function.lambda_handler(event, None)

        self.assertEqual(
            result,
            {"batchItemFailures": [{"itemIdentifier": "msg-1"}]},
        )


if __name__ == "__main__":
    unittest.main()
