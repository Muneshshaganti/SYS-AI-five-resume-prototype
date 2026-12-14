import pytest
from pydantic import ValidationError

from scripts.production_integration_preflight import event_source_is_ready, valid_https_url
from app.schemas.final_scoring import FinalScoringPolicyCreate
from app.services.code_execution import CodeExecutionNotConfigured, execute_candidate_code


def test_preflight_requires_https_without_userinfo():
    assert valid_https_url("https://api.example.com")
    assert not valid_https_url("http://api.example.com")
    assert not valid_https_url("https://user:pass@api.example.com")
    assert not valid_https_url("/api")


def test_event_source_mapping_requires_enabled_partial_batch_failures():
    ok, _ = event_source_is_ready({"State": "Enabled", "FunctionResponseTypes": ["ReportBatchItemFailures"]})
    assert ok
    ok, _ = event_source_is_ready({"State": "Enabled", "FunctionResponseTypes": []})
    assert not ok
    ok, _ = event_source_is_ready({"State": "Disabled", "FunctionResponseTypes": ["ReportBatchItemFailures"]})
    assert not ok


def test_final_scoring_policy_requires_exactly_one_hundred_percent():
    policy = FinalScoringPolicyCreate(
        name="HR approved engineering policy",
        ats_weight=40,
        assessment_weight=35,
        interview_weight=25,
        reason="Approved weighting proposal for engineering recruitment.",
    )
    assert policy.ats_weight + policy.assessment_weight + policy.interview_weight == 100
    with pytest.raises(ValidationError):
        FinalScoringPolicyCreate(
            name="Invalid policy",
            ats_weight=40,
            assessment_weight=30,
            interview_weight=20,
            reason="Weights do not sum to one hundred.",
        )


def test_code_execution_fails_closed_when_remote_runner_is_not_configured(monkeypatch):
    monkeypatch.delenv("CODE_EXECUTION_API_URL", raising=False)
    monkeypatch.delenv("CODE_EXECUTION_API_KEY", raising=False)
    monkeypatch.delenv("CODE_EXECUTION_LANGUAGE_IDS", raising=False)
    with pytest.raises(CodeExecutionNotConfigured):
        execute_candidate_code(source_code="print('hello')", language="python")
