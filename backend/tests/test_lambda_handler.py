import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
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
        with self.assertRaisesRegex(ValueError, "candidate_evidence only"):
            lambda_function.parse_response(json.dumps(payload), "Built Python APIs for the customer platform")

    def test_model_reasoning_fields_are_rejected(self):
        payload = self.evidence_payload()
        payload["evidence_based_reasoning"] = "The candidate is a strong match."
        with self.assertRaisesRegex(ValueError, "candidate_evidence only"):
            lambda_function.parse_response(json.dumps(payload), "Built Python APIs for the customer platform")

    def test_active_processing_path_extracts_evidence_then_scores_in_python(self):
        import hashlib
        from app.schemas.ats import ATSJobCriteria, ATSWeights, ATSThresholds, SkillRequirement
        from app.services.ats_scoring import configuration_fingerprint
        from jd_versioning import calculate_content_hash

        resume_bytes = b"test resume bytes"
        resume_text = "Built Python APIs for the customer platform"
        jd_text = "Java Developer role. Required skill: Python."
        jd = {
            "role": "java_developer_intern",
            "version_number": 1,
            "content": jd_text,
            "content_sha256": calculate_content_hash(jd_text),
        }
        config = {
            "version": 1,
            "weights": ATSWeights().model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": ATSJobCriteria(
                jd_role="java_developer_intern",
                required_skills=[SkillRequirement(name="Python")],
            ).model_dump(),
        }
        config["fingerprint"] = configuration_fingerprint(config)
        context = {
            "application_id": 101,
            "candidate_id": 202,
            "job_id": 303,
            "resume_s3_key": "applications/101/resumes/test.pdf",
            "resume_fingerprint": hashlib.sha256(resume_bytes).hexdigest(),
            "scoring_version": lambda_function.SCORING_VERSION,
            "ats_config": config,
            "approved_jd": jd,
        }
        extraction = {
            "candidate_evidence": {
                "skills": [{"name": "Python", "evidence": [{"source": "Resume", "text": resume_text, "page": None, "section": None}]}],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
        }
        model = SimpleNamespace(text=json.dumps(extraction), usage_metadata=None)
        client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kwargs: model))
        s3_response = {"Body": SimpleNamespace(read=lambda: resume_bytes, close=lambda: None)}

        with (
            patch.object(lambda_function, "get_gemini_client", return_value=client),
            patch.object(lambda_function, "extract_text", return_value=resume_text),
            patch.object(lambda_function.s3, "get_object", return_value=s3_response),
            patch.object(lambda_function.s3, "put_object") as put_object,
            patch.object(lambda_function, "save_screening_result") as save_result,
            patch.object(lambda_function, "_sync_output_to_api") as sync_result,
        ):
            output = lambda_function._process_application_resume(
                "sys-ai-resumes",
                context["resume_s3_key"],
                context,
                "screening-results/result.json",
                "a" * 64,
            )

        self.assertEqual(output["overall_score"], 100.0)
        self.assertEqual(output["category_scores"]["skills"]["weighted_points"], 35.0)
        self.assertEqual(output["evidence_based_reasoning"], output["explanation"])
        schema = lambda_function._result_schema()
        self.assertEqual(set(schema["properties"]), {"candidate_evidence"})
        self.assertEqual(schema["required"], ["candidate_evidence"])
        put_object.assert_called_once()
        save_result.assert_called_once()
        sync_result.assert_called_once()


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
