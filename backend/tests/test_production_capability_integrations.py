import os
import unittest
from unittest.mock import patch

from app.schemas.final_scoring import FinalScoringPolicyCreate
from app.services.code_execution import CodeExecutionNotConfigured, execute_candidate_code
from scripts.production_integration_preflight import event_source_is_ready, valid_https_url
from pydantic import ValidationError


class ProductionCapabilityIntegrationTests(unittest.TestCase):
    def test_preflight_requires_https_without_userinfo(self):
        self.assertTrue(valid_https_url("https://api.example.com"))
        self.assertFalse(valid_https_url("http://api.example.com"))
        self.assertFalse(valid_https_url("https://user:pass@api.example.com"))
        self.assertFalse(valid_https_url("/api"))

    def test_event_source_mapping_requires_enabled_partial_batch_failures(self):
        ok, _ = event_source_is_ready({"State": "Enabled", "FunctionResponseTypes": ["ReportBatchItemFailures"]})
        self.assertTrue(ok)
        ok, _ = event_source_is_ready({"State": "Enabled", "FunctionResponseTypes": []})
        self.assertFalse(ok)
        ok, _ = event_source_is_ready({"State": "Disabled", "FunctionResponseTypes": ["ReportBatchItemFailures"]})
        self.assertFalse(ok)

    def test_final_scoring_policy_requires_exactly_one_hundred_percent(self):
        policy = FinalScoringPolicyCreate(
            name="HR approved engineering policy",
            ats_weight=40,
            assessment_weight=35,
            interview_weight=25,
            reason="Approved weighting proposal for engineering recruitment.",
        )
        self.assertEqual(policy.ats_weight + policy.assessment_weight + policy.interview_weight, 100)
        with self.assertRaises(ValidationError):
            FinalScoringPolicyCreate(
                name="Invalid policy",
                ats_weight=40,
                assessment_weight=30,
                interview_weight=20,
                reason="Weights do not sum to one hundred.",
            )

    def test_code_execution_fails_closed_when_remote_runner_is_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(CodeExecutionNotConfigured):
                execute_candidate_code(source_code="print('hello')", language="python")


if __name__ == "__main__":
    unittest.main()
