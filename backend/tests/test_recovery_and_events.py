import json
import unittest
from unittest.mock import patch

with patch("boto3.client"), patch("boto3.resource"):
    import lambda_function


class TestRecoveryAndEmbeddedEvents(unittest.TestCase):
    def test_recovery_syncs_idempotency_and_result_table(self):
        saved = {"resume_id": "id", "source_bucket": "sys-ai-resumes", "source_key": "Devops_resumes/a.pdf", "status": "COMPLETED", "created_at": "2026-01-01T00:00:00Z", "role": "devops_engineer_intern"}
        with patch.object(lambda_function, "save_screening_result") as save, patch.object(lambda_function.idempotency_table, "update_item") as update:
            lambda_function._complete_recovered_result("id", "screening-results/id.json", saved)
            save.assert_called_once()
            update.assert_called_once()

    @patch.object(lambda_function, "screen_resume")
    def test_embedded_s3_record_failure_does_not_skip_later_record(self, screen):
        screen.side_effect = [RuntimeError("first failed"), None]
        body = {"Records": [
            {"eventName": "ObjectCreated:Put", "s3": {"bucket": {"name": "sys-ai-resumes"}, "object": {"key": "Devops_resumes/a.pdf"}}},
            {"eventName": "ObjectCreated:Put", "s3": {"bucket": {"name": "sys-ai-resumes"}, "object": {"key": "Devops_resumes/b.pdf"}}}
        ]}
        event = {"Records": [{"messageId": "msg", "body": json.dumps(body)}]}
        result = lambda_function.lambda_handler(event, None)
        self.assertEqual(screen.call_count, 2)
        self.assertEqual(result["batchItemFailures"], [{"itemIdentifier": "msg"}])


if __name__ == "__main__":
    unittest.main()
