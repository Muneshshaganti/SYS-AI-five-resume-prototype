import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR / "scripts"))

from requeue_stale_ats_applications import (  # noqa: E402
    SCORING_VERSION,
    _enqueue_stale_applications,
    _s3_event_message,
    main,
)


class ProductionATSBackfillTests(unittest.TestCase):
    def test_s3_shaped_message_preserves_key_for_normal_lambda_handler(self):
        body = json.loads(_s3_event_message(
            "sys-ai-resumes",
            "applications/10/resumes/Sameer Resume+Final.pdf",
        ))
        record = body["Records"][0]
        self.assertEqual(record["eventName"], "ObjectCreated:Reprocess")
        self.assertEqual(record["s3"]["bucket"]["name"], "sys-ai-resumes")
        self.assertEqual(
            record["s3"]["object"]["key"],
            "applications/10/resumes/Sameer+Resume%2BFinal.pdf",
        )

    def test_standard_queue_replay_enqueues_one_message_per_stale_application(self):
        client = Mock()
        client.get_queue_attributes.return_value = {"Attributes": {"FifoQueue": "false"}}
        stale = [
            {
                "application_id": 10,
                "resume_s3_key": "applications/10/resumes/resume.pdf",
                "previous_scoring_version": "2.4.0",
                "current_scoring_version": SCORING_VERSION,
            },
            {
                "application_id": 11,
                "resume_s3_key": "applications/11/resumes/resume.docx",
                "previous_scoring_version": "2.4.0",
                "current_scoring_version": SCORING_VERSION,
            },
        ]
        with patch("requeue_stale_ats_applications.boto3.client", return_value=client):
            sent = _enqueue_stale_applications(stale, "https://sqs.example/queue", "sys-ai-resumes", "ap-south-1")
        self.assertEqual(sent, 2)
        self.assertEqual(client.send_message.call_count, 2)
        kwargs = client.send_message.call_args_list[0].kwargs
        self.assertEqual(kwargs["QueueUrl"], "https://sqs.example/queue")
        self.assertNotIn("MessageGroupId", kwargs)
        self.assertNotIn("MessageDeduplicationId", kwargs)

    def test_fifo_queue_replay_uses_application_group_and_deterministic_deduplication(self):
        client = Mock()
        client.get_queue_attributes.return_value = {"Attributes": {"FifoQueue": "true"}}
        stale = [{
            "application_id": 10,
            "resume_s3_key": "applications/10/resumes/resume.pdf",
            "previous_scoring_version": "2.4.0",
            "current_scoring_version": SCORING_VERSION,
        }]
        with patch("requeue_stale_ats_applications.boto3.client", return_value=client):
            _enqueue_stale_applications(stale, "https://sqs.example/queue.fifo", "sys-ai-resumes", "ap-south-1")
        kwargs = client.send_message.call_args.kwargs
        self.assertEqual(kwargs["MessageGroupId"], "application-10")
        self.assertEqual(len(kwargs["MessageDeduplicationId"]), 64)

    def test_default_command_is_dry_run_and_never_sends_messages(self):
        stale = [{
            "application_id": 10,
            "resume_s3_key": "applications/10/resumes/resume.pdf",
            "previous_scoring_version": "2.4.0",
            "current_scoring_version": SCORING_VERSION,
        }]
        db = Mock()
        with (
            patch("requeue_stale_ats_applications.SessionLocal", return_value=db),
            patch("requeue_stale_ats_applications._find_stale_applications", return_value=stale),
            patch("requeue_stale_ats_applications._enqueue_stale_applications") as enqueue,
            patch.object(sys, "argv", ["requeue_stale_ats_applications.py"]),
        ):
            self.assertEqual(main(), 0)
        enqueue.assert_not_called()
        db.close.assert_called_once()

    def test_apply_is_rejected_outside_production(self):
        with (
            patch.dict(os.environ, {"APP_ENV": "development"}, clear=False),
            patch.object(sys, "argv", [
                "requeue_stale_ats_applications.py",
                "--apply",
                "--queue-url",
                "https://sqs.example/queue",
            ]),
        ):
            with self.assertRaises(SystemExit) as raised:
                main()
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
