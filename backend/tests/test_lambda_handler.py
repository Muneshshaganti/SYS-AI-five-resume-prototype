import json
import os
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
    def test_production_prompt_instructs_gemini_to_extract_all_six_categories(self):
        prompt = lambda_function.build_evidence_extraction_prompt(
            {
                "required_skills": [{"name": "Python"}],
                "minimum_experience_years": 0,
            },
            "Approved Java developer JD.",
            "Synthetic resume text.",
        )
        for category in ("technical skills", "experience", "education", "projects", "certifications", "location"):
            self.assertIn(category, prompt.lower())
        self.assertIn("scoring weight is 0", prompt)
        self.assertIn("verbatim excerpt", prompt)
        self.assertIn("source field to exactly 'Resume'", prompt)
        self.assertIn("internship", prompt.lower())
        self.assertIn("apprenticeship", prompt.lower())
        self.assertIn("Python calculates duration", prompt)
        self.assertIn("Copy each qualification label exactly as written", prompt)
        self.assertIn("do not expand abbreviations", prompt)
        self.assertIn("job_fit_assessment", prompt)
        self.assertIn("Do not reuse required_skills as project criteria", prompt)
        for dimension in ("Role relevance", "Individual contribution", "Technical depth", "Problem-solving", "Outcomes"):
            self.assertIn(dimension, prompt)
        self.assertIn("25/25/20/15/15", prompt)
        self.assertIn("what did this candidate personally design", prompt)
        self.assertIn("measurable improvement", prompt)
        self.assertIn("additional works", prompt)
        self.assertIn("MATCH", prompt)
        self.assertIn("Python maps MATCH", prompt)
        schema = lambda_function._result_schema()
        self.assertEqual(
            schema["properties"]["candidate_evidence"]["properties"]["skills"]["items"]["properties"]["evidence"]["items"]["properties"]["source"]["enum"],
            ["Resume"],
        )
        self.assertEqual(set(schema["properties"]), {"candidate_evidence", "job_fit_assessment"})
        self.assertIn("skills", schema["properties"]["job_fit_assessment"]["properties"])
        self.assertIn("projects", schema["properties"]["job_fit_assessment"]["properties"])
        self.assertIn("certifications", schema["properties"]["job_fit_assessment"]["properties"])
        position_schema = schema["properties"]["candidate_evidence"]["properties"]["experience"]["properties"]["positions"]["items"]
        experience_type = position_schema["properties"]["experience_type"]
        self.assertIn("internship", experience_type["enum"])
        self.assertIn("experience_type", position_schema["required"])
        self.assertIn("Never infer", prompt)
        self.assertIn("semantic relevance", prompt.lower())
        self.assertIn("match_level", prompt)
        self.assertIn("A project title or the mere existence of a project is never a match", prompt)
        evidence_schema = schema["properties"]["candidate_evidence"]
        self.assertIn("relevance_assessments", evidence_schema["required"])
        assessment_schema = evidence_schema["properties"]["relevance_assessments"]["items"]
        self.assertEqual(
            assessment_schema["properties"]["match_level"]["enum"],
            ["MATCH", "PARTIAL", "NO_MATCH", "INSUFFICIENT_EVIDENCE"],
        )

    def test_gemini_client_stays_alive_during_generation_request(self):
        state = {"destroyed": False}

        class FakeModels:
            def generate_content(inner_self, **kwargs):
                self.assertFalse(state["destroyed"])
                self.assertEqual(kwargs["model"], "gemini-test-model")
                self.assertEqual(kwargs["contents"], "synthetic prompt")
                return "synthetic response"

        class FakeClient:
            def __init__(self):
                self.models = FakeModels()

            def __del__(self):
                state["destroyed"] = True

        def create_client():
            return FakeClient()

        with patch.object(lambda_function, "get_gemini_client", side_effect=create_client):
            response = lambda_function.generate_evidence_content(
                "synthetic prompt", model="gemini-test-model"
            )

        self.assertEqual(response, "synthetic response")
        self.assertTrue(state["destroyed"])

    def test_gemini_client_uses_local_env_key_without_secrets_manager(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "local-test-key"}, clear=False),
            patch.object(lambda_function.genai, "Client", return_value="gemini-client") as client,
            patch.object(lambda_function.secrets, "get_secret_value") as get_secret,
        ):
            result = lambda_function.get_gemini_client()

        self.assertEqual(result, "gemini-client")
        client.assert_called_once_with(api_key="local-test-key")
        get_secret.assert_not_called()

    def test_gemini_client_uses_secrets_manager_when_no_local_key_exists(self):
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False),
            patch.object(
                lambda_function.secrets,
                "get_secret_value",
                return_value={"SecretString": '{"GEMINI_API_KEY":"aws-test-key"}'},
            ) as get_secret,
            patch.object(lambda_function.genai, "Client", return_value="gemini-client") as client,
        ):
            result = lambda_function.get_gemini_client()

        self.assertEqual(result, "gemini-client")
        get_secret.assert_called_once()
        client.assert_called_once_with(api_key="aws-test-key")

    def test_processing_failure_callback_includes_current_run_identity(self):
        context = {
            "scoring_version": "2.13.0",
            "resume_fingerprint": "a" * 64,
            "ats_config": {
                "version": 3,
                "fingerprint": "b" * 64,
            },
            "approved_jd": {
                "role": "java_developer_intern",
                "version_number": 2,
                "content_sha256": "c" * 64,
            },
        }
        with patch.object(
            lambda_function,
            "_signed_api_request",
            return_value={"status": "failure_recorded"},
        ) as request:
            response = lambda_function._record_processing_failure(
                42,
                screening_context=context,
                failure_stage="MODEL",
                failure_code="MODEL_UNAVAILABLE",
                retryable=True,
            )

        self.assertEqual(response["status"], "failure_recorded")
        method, path, payload = request.call_args.args
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/api/v1/internal/ats/failures")
        self.assertEqual(payload["scoring_version"], "2.13.0")
        self.assertEqual(payload["resume_fingerprint"], "a" * 64)
        self.assertEqual(payload["config_version"], 3)
        self.assertEqual(payload["config_fingerprint"], "b" * 64)
        self.assertEqual(payload["jd_role"], "java_developer_intern")
        self.assertEqual(payload["jd_version_number"], 2)
        self.assertEqual(payload["jd_content_sha256"], "c" * 64)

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
                "relevance_assessments": [],
            },
        }

    def test_pdf_extractor_preserves_physical_pages_for_citation_checks(self):
        class FakePage(dict):
            def __init__(self, value):
                super().__init__()
                self.value = value

            def extract_text(self):
                return self.value

        class FakeReader:
            is_encrypted = False

            def __init__(self, *_args, **_kwargs):
                self.pages = [
                    FakePage("First page candidate skills."),
                    FakePage("Second page work experience."),
                ]

        with patch.object(lambda_function, "PdfReader", FakeReader):
            text, pages = lambda_function.extract_resume_document("candidate.pdf", b"%PDF-test")
        self.assertEqual(pages, ["First page candidate skills.", "Second page work experience."])
        self.assertIn("First page candidate skills.", text)
        self.assertIn("Second page work experience.", text)

    def test_pdf_extractor_rejects_password_protected_files(self):
        class FakeReader:
            is_encrypted = True
            pages = []

            def __init__(self, *_args, **_kwargs):
                pass

            def decrypt(self, _password):
                return 0

        with patch.object(lambda_function, "PdfReader", FakeReader):
            with self.assertRaises(lambda_function.ResumeExtractionError) as raised:
                lambda_function.extract_resume_document("candidate.pdf", b"%PDF-test")
        self.assertEqual(raised.exception.code, "PDF_PASSWORD_PROTECTED")

    def test_pdf_extractor_rejects_image_only_pages_without_returning_partial_text(self):
        class FakeImage(dict):
            def get_object(self):
                return self

        class FakePage(dict):
            def extract_text(self):
                return ""

        page = FakePage({
            "/Resources": {
                "/XObject": {
                    "/Image1": FakeImage({"/Subtype": "/Image"}),
                },
            },
        })

        class FakeReader:
            is_encrypted = False
            pages = [page]

            def __init__(self, *_args, **_kwargs):
                pass

        with patch.object(lambda_function, "PdfReader", FakeReader):
            with self.assertRaises(lambda_function.ResumeExtractionError) as raised:
                lambda_function.extract_resume_document("scanned.pdf", b"%PDF-test")
        self.assertEqual(raised.exception.code, "PDF_SCANNED_PAGES")

    def test_pdf_extractor_rejects_page_limit_instead_of_screening_a_subset(self):
        class FakePage(dict):
            def extract_text(self):
                return "A selectable resume page."

        class FakeReader:
            is_encrypted = False
            pages = [FakePage(), FakePage()]

            def __init__(self, *_args, **_kwargs):
                pass

        with (
            patch.object(lambda_function, "PdfReader", FakeReader),
            patch.object(lambda_function, "MAX_PDF_PAGES", 1),
        ):
            with self.assertRaises(lambda_function.ResumeExtractionError) as raised:
                lambda_function.extract_resume_document("long.pdf", b"%PDF-test")
        self.assertEqual(raised.exception.code, "PDF_PAGE_LIMIT_EXCEEDED")

    def test_resume_text_limit_fails_closed_instead_of_silent_truncation(self):
        class FakePage(dict):
            def extract_text(self):
                return "A" * 1001

        class FakeReader:
            is_encrypted = False
            pages = [FakePage()]

            def __init__(self, *_args, **_kwargs):
                pass

        with (
            patch.object(lambda_function, "PdfReader", FakeReader),
            patch.object(lambda_function, "MAX_TEXT_CHARS", 1000),
        ):
            with self.assertRaises(lambda_function.ResumeExtractionError) as raised:
                lambda_function.extract_resume_document("long.pdf", b"%PDF-test")
        self.assertEqual(raised.exception.code, "RESUME_TEXT_LIMIT_EXCEEDED")

    def test_docx_extractor_includes_document_tables_and_headers(self):
        from io import BytesIO
        from docx import Document

        document = Document()
        document.add_paragraph("Candidate profile: Backend Developer")
        document.add_table(rows=1, cols=2).cell(0, 0).text = "Python"
        document.sections[0].header.paragraphs[0].text = "Munesh Candidate Resume"
        buffer = BytesIO()
        document.save(buffer)

        text, pages = lambda_function.extract_resume_document("candidate.docx", buffer.getvalue())
        self.assertIn("Candidate profile: Backend Developer", text)
        self.assertIn("Python", text)
        self.assertIn("Munesh Candidate Resume", text)
        self.assertEqual(pages, [])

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
        with self.assertRaisesRegex(ValueError, "candidate_evidence and job_fit_assessment only"):
            lambda_function.parse_response(json.dumps(payload), "Built Python APIs for the customer platform")

    def test_model_reasoning_fields_are_rejected(self):
        payload = self.evidence_payload()
        payload["evidence_based_reasoning"] = "The candidate is a strong match."
        with self.assertRaisesRegex(ValueError, "candidate_evidence and job_fit_assessment only"):
            lambda_function.parse_response(json.dumps(payload), "Built Python APIs for the customer platform")

    def test_active_processing_path_extracts_all_six_categories_and_scores_active_weights(self):
        import hashlib
        from app.schemas.ats import (
            ATSJobCriteria, ATSWeights, ATSThresholds, SkillRequirement,
            ExperienceEvidence, EducationEvidence, ProjectEvidence,
            CertificationEvidence, LocationEvidence,
        )
        from app.services.ats_scoring import configuration_fingerprint
        from jd_versioning import calculate_content_hash

        resume_bytes = b"test resume bytes"
        resume_text = (
            "Built Python APIs for the customer platform. "
            "3 years of software experience. "
            "Python Developer at Acme Systems, 2021 to 2024. "
            "B.Tech in Computer Science from Example University, 2021. "
            "Built a RAG Recruitment Portal. "
            "AWS Certified Developer. "
            "Based in Hyderabad."
        )
        jd_text = "Java Developer role. Required skill: Python. Work location: Hyderabad."
        jd = {
            "role": "java_developer_intern",
            "version_number": 1,
            "content": jd_text,
            "content_sha256": calculate_content_hash(jd_text),
        }
        config = {
            "version": 1,
            "weights": ATSWeights(
                skills=90, experience=0, education=0, projects=0,
                certifications=0, location=10,
            ).model_dump(),
            "thresholds": ATSThresholds(minimum_evidence_coverage=80).model_dump(),
            "criteria": ATSJobCriteria(
                jd_role="java_developer_intern",
                required_skills=[SkillRequirement(name="Python", importance=5)],
                minimum_experience_years=2,
                minimum_education_level="B.Tech",
                relevant_education_fields=["Computer Science"],
                project_keywords=["RAG"],
                required_certifications=["AWS Certified Developer"],
                location="Hyderabad",
                allowed_locations=["Hyderabad"],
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
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "The resume shows Python API implementation.",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs for the customer platform.",
                        "page": None, "section": "Skills",
                    }],
                }],
                "projects": [
                    {
                        "requirement": "Role relevance",
                        "status": "MATCH",
                        "rationale": "The project is relevant to the role.",
                        "evidence": [{"source": "Resume", "text": "Built a RAG Recruitment Portal.", "page": None, "section": "Projects"}],
                    },
                    {
                        "requirement": "Individual contribution",
                        "status": "MATCH",
                        "rationale": "The candidate describes building the portal.",
                        "evidence": [{"source": "Resume", "text": "Built a RAG Recruitment Portal.", "page": None, "section": "Projects"}],
                    },
                    {
                        "requirement": "Technical depth",
                        "status": "MATCH",
                        "rationale": "The project description names a RAG portal.",
                        "evidence": [{"source": "Resume", "text": "Built a RAG Recruitment Portal.", "page": None, "section": "Projects"}],
                    },
                    {
                        "requirement": "Problem-solving",
                        "status": "MATCH",
                        "rationale": "The candidate describes the problem area as recruitment.",
                        "evidence": [{"source": "Resume", "text": "Built a RAG Recruitment Portal.", "page": None, "section": "Projects"}],
                    },
                    {
                        "requirement": "Outcomes",
                        "status": "PARTIAL",
                        "rationale": "A project was built, but no measured outcome is described.",
                        "evidence": [{"source": "Resume", "text": "Built a RAG Recruitment Portal.", "page": None, "section": "Projects"}],
                    },
                ],
            },
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs for the customer platform.",
                        "page": None, "section": "Skills",
                    }],
                }],
                "experience": {
                    "years": 3,
                    "evidence": [{
                        "source": "Resume", "text": "3 years of software experience.",
                        "page": None, "section": "Summary",
                    }],
                    "positions": [{
                        "role_title": "Python Developer",
                        "company": "Acme Systems",
                        "start_date": "2021",
                        "end_date": "2024",
                        "summary": "Built backend APIs.",
                        "evidence": [{
                            "source": "Resume", "text": "Python Developer at Acme Systems, 2021 to 2024.",
                            "page": None, "section": "Experience",
                        }],
                    }],
                },
                "education": {
                    "qualification": "B.Tech",
                    "field_of_study": "Computer Science",
                    "evidence": [{
                        "source": "Resume", "text": "B.Tech in Computer Science from Example University, 2021.",
                        "page": None, "section": "Education",
                    }],
                    "records": [{
                        "qualification": "B.Tech",
                        "field_of_study": "Computer Science",
                        "institution": "Example University",
                        "graduation_year": 2021,
                        "evidence": [{
                            "source": "Resume", "text": "B.Tech in Computer Science from Example University, 2021.",
                            "page": None, "section": "Education",
                        }],
                    }],
                },
                "projects": [{
                    "title": "RAG Recruitment Portal",
                    "summary": "Built a retrieval-augmented recruitment portal.",
                    "evidence": [{
                        "source": "Resume", "text": "Built a RAG Recruitment Portal.",
                        "page": None, "section": "Projects",
                    }],
                }],
                "certifications": [{
                    "name": "AWS Certified Developer",
                    "evidence": [{
                        "source": "Resume", "text": "AWS Certified Developer.",
                        "page": None, "section": "Certifications",
                    }],
                }],
                "location": {
                    "location": "Hyderabad",
                    "evidence": [{
                        "source": "Resume", "text": "Based in Hyderabad.",
                        "page": None, "section": "Contact",
                    }],
                },
                "relevance_assessments": [
                    {
                        "category": "skills",
                        "requirement": "Python",
                        "match_level": "MATCH",
                        "subject": None,
                        "reason": "The resume describes Python API implementation.",
                        "evidence": [{
                            "source": "Resume", "text": "Built Python APIs for the customer platform.",
                            "page": None, "section": "Skills",
                        }],
                    },
                    {
                        "category": "projects",
                        "requirement": "RAG",
                        "match_level": "MATCH",
                        "subject": "RAG Recruitment Portal",
                        "reason": "The project explicitly describes a RAG recruitment portal.",
                        "evidence": [{
                            "source": "Resume", "text": "Built a RAG Recruitment Portal.",
                            "page": None, "section": "Projects",
                        }],
                    },
                    {
                        "category": "experience",
                        "requirement": "role_relevance",
                        "match_level": "MATCH",
                        "subject": "Python Developer",
                        "reason": "The cited developer role is relevant to the software engineering JD.",
                        "evidence": [{
                            "source": "Resume", "text": "Python Developer at Acme Systems, 2021 to 2024.",
                            "page": None, "section": "Experience",
                        }],
                    },
                ],
            },
        }
        model = SimpleNamespace(text=json.dumps(extraction), usage_metadata=None)
        captured = {}
        def generate_content(**kwargs):
            captured.update(kwargs)
            return model
        client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
        s3_response = {"Body": SimpleNamespace(read=lambda: resume_bytes, close=lambda: None)}

        with (
            patch.object(lambda_function, "get_gemini_client", return_value=client),
            patch.object(
                lambda_function,
                "extract_resume_document",
                return_value=(resume_text, []),
            ),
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
        self.assertNotIn("recommendation", output)
        stored_output = json.loads(put_object.call_args.kwargs["Body"].decode("utf-8"))
        self.assertNotIn("recommendation", stored_output)
        self.assertEqual(output["category_scores"]["skills"]["weighted_points"], 90.0)
        self.assertEqual(output["category_scores"]["location"]["weighted_points"], 10.0)
        for category in ("experience", "education", "projects", "certifications"):
            self.assertEqual(output["category_scores"][category]["evidence_status"], "NOT_APPLICABLE")
            self.assertEqual(output["category_scores"][category]["weight"], 0)
        self.assertEqual(output["candidate_evidence"]["experience"]["positions"][0]["role_title"], "Python Developer")
        self.assertEqual(output["candidate_evidence"]["education"]["records"][0]["institution"], "Example University")
        self.assertEqual(output["candidate_evidence"]["projects"][0]["title"], "RAG Recruitment Portal")
        self.assertEqual(output["candidate_evidence"]["certifications"][0]["name"], "AWS Certified Developer")
        self.assertEqual(output["candidate_evidence"]["location"]["location"], "Hyderabad")

        prompt = captured["contents"]
        self.assertIn("all six categories", prompt)
        self.assertIn("0 or because the HR criteria do not mention it", prompt)
        self.assertIn("certifications", prompt.lower())
        schema = captured["config"]["response_json_schema"]
        self.assertEqual(set(schema["properties"]), {"candidate_evidence", "job_fit_assessment"})
        self.assertIn("skills", schema["properties"]["job_fit_assessment"]["properties"])
        self.assertIn("projects", schema["properties"]["job_fit_assessment"]["properties"])
        self.assertIn("certifications", schema["properties"]["job_fit_assessment"]["properties"])
        evidence_schema = schema["properties"]["candidate_evidence"]["properties"]
        self.assertIn("positions", evidence_schema["experience"]["properties"])
        self.assertIn("records", evidence_schema["education"]["properties"])
        put_object.assert_called_once()
        save_result.assert_called_once()
        sync_result.assert_called_once()
        self.assertEqual(sync_result.call_args.args[0]["candidate_evidence"], output["candidate_evidence"])
        self.assertEqual(sync_result.call_args.args[0]["job_fit_assessment"], output["job_fit_assessment"])
        self.assertNotIn("recommendation", sync_result.call_args.args[0])

    def test_sync_output_to_api_includes_full_candidate_evidence(self):
        evidence = {
            "skills": [], "experience": None, "education": None,
            "projects": [], "certifications": [], "location": None,
            "relevance_assessments": [],
        }
        output = {
            "result_identity": "a" * 64, "application_id": 1, "candidate_id": 2, "job_id": 3,
            "resume_fingerprint": "b" * 64, "scoring_version": lambda_function.SCORING_VERSION,
            "config_version": 1, "config_fingerprint": "c" * 64, "jd_role": "java_developer_intern",
            "jd_version_number": 1, "jd_content_sha256": "d" * 64,
            "overall_score": None, "screening_status": "PENDING_EVIDENCE",
            "coverage_weight_pct": 0, "applicable_weight_pct": 90, "category_scores": {},
            "matched_skills": [], "missing_skills": [], "candidate_evidence": evidence,
            "job_fit_assessment": {"skills": [], "projects": []},
            "explanation": "Evidence pending.", "evidence_based_reasoning": "Evidence pending.",
            "result_s3_key": "screening-results/test.json", "created_at": "2026-12-09T00:00:00+00:00",
        }
        with patch.object(lambda_function, "_signed_api_request", return_value={"status": "synchronized"}) as signed:
            response = lambda_function._sync_output_to_api(output)
        self.assertEqual(response["status"], "synchronized")
        self.assertNotIn("recommendation", signed.call_args.args[2])
        self.assertEqual(signed.call_args.args[2]["candidate_evidence"], evidence)
        self.assertEqual(signed.call_args.args[2]["job_fit_assessment"], output["job_fit_assessment"])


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
