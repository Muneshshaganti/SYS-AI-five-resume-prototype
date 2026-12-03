import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

with patch("boto3.client"), patch("boto3.resource"):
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

    def evidence_payload(self):
        return {
            "candidate_evidence": {
                "skills": [{"name": "Python", "evidence": [{"source": "Resume", "text": "Built Python APIs for the customer platform", "page": None, "section": None}]}],
                "experience": None, "education": None, "projects": [], "certifications": [], "location": None,
            },
            "evidence_based_reasoning": "The resume contains an exact skill excerpt.",
        }

    def test_parse_plain_json_evidence_without_scores(self):
        payload = self.evidence_payload()
        parsed = lambda_function.parse_response(json.dumps(payload), "Built Python APIs for the customer platform")
        self.assertEqual(parsed["candidate_evidence"].skills[0].name, "Python")

    def test_parse_markdown_fenced_json(self):
        payload = self.evidence_payload()
        wrapped = " ```json\n" + json.dumps(payload) + "\n``` "
        self.assertEqual(lambda_function.parse_response(wrapped, "Built Python APIs for the customer platform")["candidate_evidence"].skills[0].name, "Python")

    def test_parse_malformed_json_fails(self):
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            lambda_function.parse_response(" ```json\n{invalid}\n``` ", "Resume text is long enough")

    def test_model_score_fields_are_rejected(self):
        payload = self.evidence_payload()
        payload["score"] = 100
        with self.assertRaisesRegex(ValueError, "candidate_evidence and evidence_based_reasoning only"):
            lambda_function.parse_response(json.dumps(payload), "Built Python APIs for the customer platform")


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
