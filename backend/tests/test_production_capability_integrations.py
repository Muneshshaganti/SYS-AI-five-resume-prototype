import os
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from app.schemas.final_scoring import FinalScoringPolicyCreate
from app.services.code_execution import CodeExecutionNotConfigured, execute_candidate_code
from scripts.production_integration_preflight import (
    event_source_is_ready,
    lambda_configuration_is_ready,
    monitoring_alarms_are_ready,
    parse_redrive_policy,
    processing_lease_is_ready,
    valid_https_url,
)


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

    def test_lambda_must_be_active_and_last_update_successful(self):
        ok, _ = lambda_configuration_is_ready({"State": "Active", "LastUpdateStatus": "Successful"})
        self.assertTrue(ok)
        ok, _ = lambda_configuration_is_ready({"State": "Pending", "LastUpdateStatus": "Successful"})
        self.assertFalse(ok)
        ok, _ = lambda_configuration_is_ready({"State": "Active", "LastUpdateStatus": "InProgress"})
        self.assertFalse(ok)

    def test_processing_lease_must_exceed_lambda_timeout(self):
        function = {"Environment": {"Variables": {"PROCESSING_LEASE_SECONDS": "960"}}}
        ok, _ = processing_lease_is_ready(function, 120)
        self.assertTrue(ok)
        ok, _ = processing_lease_is_ready(function, 960)
        self.assertFalse(ok)
        malformed = {"Environment": {"Variables": {"PROCESSING_LEASE_SECONDS": "not-a-number"}}}
        ok, _ = processing_lease_is_ready(malformed, 120)
        self.assertFalse(ok)

    def test_missing_or_weak_redrive_policy_fails_preflight(self):
        self.assertFalse(parse_redrive_policy(None)[0])
        policy = {"deadLetterTargetArn": "arn:aws:sqs:ap-south-1:123456789012:sys-ai-dlq", "maxReceiveCount": "4"}
        self.assertFalse(parse_redrive_policy(policy)[0])
        policy["maxReceiveCount"] = "5"
        ok, _, parsed = parse_redrive_policy(policy)
        self.assertTrue(ok)
        self.assertEqual(parsed["deadLetterTargetArn"], policy["deadLetterTargetArn"])

    def test_monitoring_requires_all_four_resource_specific_alarms_and_sns_actions(self):
        prefix = "sys-ai-ats-"
        alarms = [
            {"AlarmName": prefix + "lambda-errors", "Namespace": "AWS/Lambda", "MetricName": "Errors", "Dimensions": [{"Name": "FunctionName", "Value": "sys-ai-resume-processor"}], "AlarmActions": ["arn:aws:sns:ap-south-1:123456789012:ops"]},
            {"AlarmName": prefix + "lambda-throttles", "Namespace": "AWS/Lambda", "MetricName": "Throttles", "Dimensions": [{"Name": "FunctionName", "Value": "sys-ai-resume-processor"}], "AlarmActions": ["arn:aws:sns:ap-south-1:123456789012:ops"]},
            {"AlarmName": prefix + "queue-oldest-message", "Namespace": "AWS/SQS", "MetricName": "ApproximateAgeOfOldestMessage", "Dimensions": [{"Name": "QueueName", "Value": "sys-ai-resume-queue"}], "AlarmActions": ["arn:aws:sns:ap-south-1:123456789012:ops"]},
            {"AlarmName": prefix + "dlq-visible-messages", "Namespace": "AWS/SQS", "MetricName": "ApproximateNumberOfMessagesVisible", "Dimensions": [{"Name": "QueueName", "Value": "sys-ai-resume-dlq"}], "AlarmActions": ["arn:aws:sns:ap-south-1:123456789012:ops"]},
        ]
        ok, _ = monitoring_alarms_are_ready(
            alarms,
            prefix,
            function_name="sys-ai-resume-processor",
            queue_name="sys-ai-resume-queue",
            dlq_name="sys-ai-resume-dlq",
        )
        self.assertTrue(ok)
        ok, _ = monitoring_alarms_are_ready(
            alarms[:-1],
            prefix,
            function_name="sys-ai-resume-processor",
            queue_name="sys-ai-resume-queue",
            dlq_name="sys-ai-resume-dlq",
        )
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
