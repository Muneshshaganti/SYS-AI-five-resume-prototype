import json
import sys
import unittest
from pathlib import Path

from pydantic import ValidationError

from app.schemas.ats import (
    ATSConfigUpdate,
    ATSJobCriteria,
    ATSWeights,
    ATSThresholds,
    CandidateEvidence,
    CandidateWorkPreferences,
    CertificationEvidence,
    EducationEvidence,
    EducationRecord,
    EvidenceQuote,
    ExperienceEvidence,
    ExperienceRecord,
    LocationEvidence,
    ProjectEvidence,
    RequirementAssessment,
    SkillEvidence,
    SkillRequirement,
    JobFitAssessment,
    JobRequirementAssessment,
)
from app.services.ats_scoring import (
    build_result_identity,
    calculate_ats_score,
    configuration_fingerprint,
    is_hr_approved_config,
    validate_criteria_against_jd,
    validate_weighted_criteria_defined,
    experience_position_dates_are_evidence_backed,
)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ats_scoring_core import parse_evidence_response


def quote(text):
    return EvidenceQuote(source="Resume", text=text)


PROJECT_DIMENSIONS = (
    "Role relevance",
    "Individual contribution",
    "Technical depth",
    "Problem-solving",
    "Outcomes",
)


def project_assessments(statuses=None, evidence_text=None):
    """Create the canonical five-dimension project rubric fixture."""
    statuses = statuses or {}
    items = []
    for dimension in PROJECT_DIMENSIONS:
        status = statuses.get(dimension, "NO_MATCH")
        evidence = [quote(evidence_text)] if status in {"MATCH", "PARTIAL"} and evidence_text else []
        items.append(JobRequirementAssessment(
            requirement=dimension,
            status=status,
            rationale=f"Test assessment for {dimension}: {status}.",
            evidence=evidence,
        ))
    return items


class DeterministicATSScoringTests(unittest.TestCase):
    def test_default_weights_total_one_hundred_and_invalid_weights_are_rejected(self):
        weights = ATSWeights()
        self.assertEqual(sum(weights.model_dump().values()), 100)
        self.assertEqual(weights.model_dump(), {
            "skills": 35,
            "experience": 25,
            "education": 10,
            "projects": 20,
            "certifications": 5,
            "location": 5,
        })
        with self.assertRaises(ValidationError):
            ATSWeights(skills=36)

    def test_hr_approval_revalidates_current_weighted_criteria(self):
        invalid_config = {
            "approval_status": "HR_APPROVED",
            "approved_by": 7,
            "approved_at": "2026-12-16T10:00:00Z",
            "weights": ATSWeights(
                skills=95, experience=0, education=0, projects=0, certifications=5, location=0,
            ).model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": ATSJobCriteria(
                jd_role="java_developer",
                required_skills=[SkillRequirement(name="Python")],
            ).model_dump(),
        }
        invalid_config["fingerprint"] = configuration_fingerprint(invalid_config)
        self.assertFalse(is_hr_approved_config(invalid_config))

        valid_config = {
            **invalid_config,
            "weights": ATSWeights(
                skills=100, experience=0, education=0, projects=0, certifications=0, location=0,
            ).model_dump(),
        }
        valid_config["fingerprint"] = configuration_fingerprint(valid_config)
        self.assertTrue(is_hr_approved_config(valid_config))

    def test_recruitment_profile_is_bound_to_new_config_fingerprints(self):
        base = {
            "weights": ATSWeights().model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": ATSJobCriteria().model_dump(),
        }
        fresher = {**base, "recruitment_profile": "fresher_internship"}
        junior = {**base, "recruitment_profile": "junior_developer"}
        self.assertNotEqual(
            configuration_fingerprint(fresher),
            configuration_fingerprint(junior),
        )
        # Historical configurations without the metadata field remain supported.
        self.assertEqual(
            configuration_fingerprint(base),
            configuration_fingerprint({**base}),
        )

    def test_alias_and_importance_weighted_skill_score(self):
        criteria = ATSJobCriteria(required_skills=[
            SkillRequirement(name="Python", aliases=["Python3"], importance=3),
            SkillRequirement(name="PostgreSQL", aliases=["Postgres"], importance=1),
        ])
        evidence = CandidateEvidence(skills=[
            SkillEvidence(name="python3", evidence=[quote("Built Python3 services")]),
        ])
        result = calculate_ats_score(criteria, evidence, thresholds=ATSThresholds(minimum_evidence_coverage=0))
        self.assertEqual(result["category_scores"]["skills"]["score"], 75.0)
        self.assertEqual(result["matched_skills"], ["Python"])
        self.assertEqual(result["missing_skills"], ["PostgreSQL"])

    def test_experience_is_capped_and_must_have_numeric_resume_support(self):
        criteria = ATSJobCriteria(minimum_experience_years=4)
        supported = CandidateEvidence(experience=ExperienceEvidence(years=8, evidence=[quote("8 years of software experience")]))
        result = calculate_ats_score(criteria, supported, thresholds=ATSThresholds(minimum_evidence_coverage=0))
        self.assertEqual(result["category_scores"]["experience"]["score"], 100.0)
        unsupported = CandidateEvidence(experience=ExperienceEvidence(years=8, evidence=[quote("Worked as a software engineer")]))
        invalid = calculate_ats_score(criteria, unsupported)
        self.assertIsNone(invalid["overall_score"])
        self.assertEqual(invalid["screening_status"], "MANUAL_REVIEW")
        self.assertEqual(invalid["category_scores"]["experience"]["evidence_status"], "INVALID_EVIDENCE")

    def test_fresher_internship_duration_counts_conservatively(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship", "trainee", "apprenticeship"],
            experience_required=False,
        )
        weights = ATSWeights(skills=85, experience=15, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Java", evidence=[quote("Built Java applications using Core Java")])],
            experience=ExperienceEvidence(positions=[
                ExperienceRecord(
                    role_title="Java Full Stack Developer – Trainee",
                    experience_type="trainee",
                    company="Codenera Training Institute",
                    summary="Built Java applications using Core Java and JDBC.",
                    evidence=[
                        quote("Java Full Stack Developer – Trainee at Codenera Training Institute"),
                        quote("Duration: 4–6 Months (Full-Time)"),
                        quote("Developed Java applications using Core Java and JDBC"),
                    ],
                )
            ]),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
        )
        category = result["category_scores"]["experience"]
        self.assertEqual(category["evidence_status"], "SCORED")
        self.assertEqual(category["score"], 100.0)
        self.assertIn("at least 4 months", category["explanation"])
        self.assertEqual(result["scoring_version"], "2.7.0")

    def test_score_with_enough_coverage_but_pending_evidence_is_provisional_review(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
            experience_required=False,
            counted_experience_types=["internship", "employment"],
        )
        weights = ATSWeights(
            skills=85, experience=15, education=0,
            projects=0, certifications=0, location=0,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Java", evidence=[quote("Built a Java REST API")])],
            experience=ExperienceEvidence(positions=[
                ExperienceRecord(
                    role_title="Java Developer Intern",
                    experience_type="internship",
                    company="Example Labs",
                    start_date="2023",
                    end_date="2024",
                    evidence=[quote("Java Developer Intern at Example Labs, 2023 to 2024")],
                )
            ]),
        )
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Java",
                status="MATCH",
                rationale="The resume shows implementation of a Java REST API.",
                evidence=[quote("Built a Java REST API")],
            )],
            projects=project_assessments(),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            job_fit_assessment=fit,
        )
        self.assertEqual(result["coverage_weight_pct"], 85.0)
        self.assertEqual(result["overall_score"], 100.0)
        self.assertEqual(result["screening_status"], "REVIEW_REQUIRED")
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "PENDING_EVIDENCE")

    def test_optional_fresher_experience_keeps_hr_weight_and_scores_zero_when_absent(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
            experience_required=False,
        )
        weights = ATSWeights(skills=85, experience=15, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Java", evidence=[quote("Java programming")])],
            experience=ExperienceEvidence(positions=[]),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["experience"]["weight"], 15)
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        self.assertEqual(result["coverage_weight_pct"], 100.0)
        self.assertEqual(result["overall_score"], 85.0)

    def test_relevant_internship_without_explicit_duration_requires_review(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship", "trainee"],
        )
        evidence = CandidateEvidence(experience=ExperienceEvidence(positions=[
            ExperienceRecord(
                role_title="Java Developer Intern",
                experience_type="internship",
                evidence=[quote("Java Developer Intern at Example Labs")],
            )
        ]))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(result["category_scores"]["experience"]["score"])


    def test_gemini_semantically_matches_project_even_without_literal_keyword(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Python", importance=2)],
            project_keywords=["Recommendation engine"],
        )
        weights = ATSWeights(
            skills=50, experience=0, education=0,
            projects=50, certifications=0, location=0,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Implemented Python data pipelines")])],
            projects=[ProjectEvidence(
                title="Book discovery platform",
                summary="Used user-item similarity to suggest relevant books.",
                evidence=[quote("Built a book suggestion workflow using user-item similarity and Python embeddings")],
            )],
        )
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Python",
                status="MATCH",
                rationale="The resume describes Python data pipeline implementation.",
                evidence=[quote("Implemented Python data pipelines")],
            )],
            projects=project_assessments(
                {dimension: "MATCH" for dimension in PROJECT_DIMENSIONS},
                "Built a book suggestion workflow using user-item similarity and Python embeddings",
            ),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
            job_fit_assessment=fit,
        )
        self.assertEqual(result["category_scores"]["projects"]["score"], 100.0)
        self.assertEqual(result["category_scores"]["skills"]["score"], 100.0)
        self.assertEqual(result["matched_project_requirements"], list(PROJECT_DIMENSIONS))

    def test_gemini_partial_skill_assessment_receives_half_credit(self):
        criteria = ATSJobCriteria(required_skills=[
            SkillRequirement(name="Kubernetes", importance=2),
            SkillRequirement(name="Terraform", importance=2),
        ])
        weights = ATSWeights(
            skills=100, experience=0, education=0,
            projects=0, certifications=0, location=0,
        )
        evidence = CandidateEvidence(skills=[
            SkillEvidence(name="Kubernetes", evidence=[quote("Deployed a small Kubernetes test cluster")]),
        ])
        fit = JobFitAssessment(
            skills=[
                JobRequirementAssessment(
                    requirement="Kubernetes", status="MATCH",
                    rationale="Clear hands-on use is described.",
                    evidence=[quote("Deployed a small Kubernetes test cluster")],
                ),
                JobRequirementAssessment(
                    requirement="Terraform", status="PARTIAL",
                    rationale="Infrastructure automation concepts are mentioned, but Terraform itself is not demonstrated.",
                    evidence=[quote("Worked with infrastructure automation concepts")],
                ),
            ],
            projects=[],
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
            job_fit_assessment=fit,
        )
        self.assertEqual(result["category_scores"]["skills"]["score"], 75.0)

    def test_gemini_no_match_project_does_not_get_presence_points(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Python")],
            project_keywords=["Cloud infrastructure automation"],
        )
        weights = ATSWeights(
            skills=50, experience=0, education=0,
            projects=50, certifications=0, location=0,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Used Python for data analysis")])],
            projects=[ProjectEvidence(
                title="Personal portfolio",
                summary="Created a simple portfolio page.",
                evidence=[quote("Created a personal portfolio page using HTML and CSS")],
            )],
        )
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Python", status="MATCH", rationale="Explicit Python use.",
                evidence=[quote("Used Python for data analysis")],
            )],
            projects=project_assessments(),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
            job_fit_assessment=fit,
        )
        self.assertEqual(result["category_scores"]["projects"]["score"], 0.0)
        self.assertEqual(result["missing_project_requirements"], list(PROJECT_DIMENSIONS))

    def test_incomplete_gemini_requirement_assessment_routes_to_manual_review(self):
        criteria = ATSJobCriteria(required_skills=[
            SkillRequirement(name="Python"),
            SkillRequirement(name="PostgreSQL"),
        ])
        weights = ATSWeights(
            skills=100, experience=0, education=0,
            projects=0, certifications=0, location=0,
        )
        evidence = CandidateEvidence(skills=[
            SkillEvidence(name="Python", evidence=[quote("Built Python APIs")]),
        ])
        fit = JobFitAssessment(skills=[
            JobRequirementAssessment(
                requirement="Python", status="MATCH",
                rationale="Supported by the resume.",
                evidence=[quote("Built Python APIs")],
            ),
        ])
        result = calculate_ats_score(
            criteria, evidence, weights,
            job_fit_assessment=fit,
        )
        self.assertEqual(result["category_scores"]["skills"]["evidence_status"], "MANUAL_REVIEW")
        self.assertIsNone(result["category_scores"]["skills"]["score"])

    def test_positive_certification_weight_uses_profile_assessment_without_named_titles(self):
        weights = ATSWeights(
            skills=95, experience=0, education=0,
            projects=0, certifications=5, location=0,
        )
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Python")],
        )
        config = ATSConfigUpdate(weights=weights, criteria=criteria)
        self.assertEqual(config.weights.certifications, 5)
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Built Python APIs")])],
            certifications=[],
        )
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Python", status="MATCH",
                rationale="Python is demonstrated in the resume.",
                evidence=[quote("Built Python APIs")],
            )],
            certifications=[JobRequirementAssessment(
                requirement="role-relevant certifications", status="NO_MATCH",
                rationale="The readable resume contains no earned certification.",
                evidence=[],
            )],
        )
        result = calculate_ats_score(criteria, evidence, weights, job_fit_assessment=fit)
        self.assertEqual(result["category_scores"]["certifications"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["certifications"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["certifications"]["weight"], 5)
        self.assertEqual(result["overall_score"], 95.0)

    def test_positive_profile_weights_without_category_criteria_do_not_award_presence_only_points(self):
        criteria = ATSJobCriteria(jd_role="java_developer_intern")
        weights = ATSWeights(
            skills=15, experience=10, education=15,
            projects=20, certifications=10, location=30,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Built Python APIs for the recruitment portal")])],
            experience=ExperienceEvidence(positions=[ExperienceRecord(
                role_title="Java Developer Intern",
                experience_type="internship",
                company="Example Labs",
                evidence=[quote("Java Developer Intern at Example Labs")],
            )]),
            education=EducationEvidence(
                qualification="B.Tech",
                field_of_study="Computer Science",
                evidence=[quote("B.Tech in Computer Science")],
            ),
            projects=[ProjectEvidence(
                title="Recruitment Portal",
                summary="Built a Java recruitment portal.",
                evidence=[quote("Built a Java recruitment portal using Spring Boot")],
            )],
            certifications=[CertificationEvidence(
                name="AWS Certified Developer",
                evidence=[quote("AWS Certified Developer")],
            )],
        )
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="role-relevant technical skills", status="MATCH",
                rationale="The cited Python work supports the software-development role.",
                evidence=[quote("Built Python APIs for the recruitment portal")],
            )],
            projects=project_assessments(
                {dimension: "MATCH" for dimension in PROJECT_DIMENSIONS},
                "Built a Java recruitment portal using Spring Boot",
            ),
            certifications=[JobRequirementAssessment(
                requirement="role-relevant certifications", status="PARTIAL",
                rationale="The credential is adjacent to the role.",
                evidence=[quote("AWS Certified Developer")],
            )],
        )

        with self.assertRaisesRegex(ValueError, "Experience has a positive weight"):
            validate_weighted_criteria_defined(criteria, weights)

        result = calculate_ats_score(
            criteria,
            evidence,
            weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            job_fit_assessment=fit,
            candidate_work_preferences=CandidateWorkPreferences(current_location="Hyderabad"),
        )
        for category in ("experience", "education", "location"):
            self.assertEqual(result["category_scores"][category]["evidence_status"], "MANUAL_REVIEW")
            self.assertIsNone(result["category_scores"][category]["score"])
            self.assertIsNone(result["category_scores"][category]["weighted_points"])
        self.assertEqual(result["category_scores"]["skills"]["score"], 100.0)
        self.assertEqual(result["category_scores"]["projects"]["score"], 100.0)
        self.assertEqual(result["category_scores"]["certifications"]["score"], 50.0)
        self.assertEqual(result["coverage_weight_pct"], 45.0)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")

    def test_profile_based_project_scoring_does_not_reward_project_presence_alone(self):
        criteria = ATSJobCriteria(jd_role="java_developer_intern")
        weights = ATSWeights(
            skills=0, experience=0, education=0,
            projects=100, certifications=0, location=0,
        )
        evidence = CandidateEvidence(projects=[ProjectEvidence(
            title="Personal Portfolio",
            summary="A generic portfolio page.",
            evidence=[quote("Created a personal portfolio page using HTML and CSS")],
        )])
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Figma",
                status="MATCH",
                rationale="The resume explicitly describes Figma use.",
                evidence=[quote("Designed interfaces using Figma")],
            )],
            projects=project_assessments(),
        )
        result = calculate_ats_score(criteria, evidence, weights, job_fit_assessment=fit)
        self.assertEqual(result["category_scores"]["projects"]["score"], 0.0)
        self.assertEqual(result["overall_score"], 0.0)
        self.assertEqual(result["screening_status"], "BELOW_THRESHOLD")

    def test_location_mismatch_without_relocation_answer_is_pending_not_zero(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Java")],
            allowed_locations=["Hyderabad"],
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Java", evidence=[quote("Java developer")])],
        )
        weights = ATSWeights(skills=85, experience=0, education=0, projects=0, certifications=0, location=15)
        result = calculate_ats_score(
            criteria, evidence, weights,
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Pune, Maharashtra",
                willing_to_relocate=None,
            ),
        )
        location = result["category_scores"]["location"]
        self.assertEqual(location["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(location["score"])
        self.assertIn("must be confirmed by HR", location["explanation"])

    def test_location_accepts_confirmed_relocation_and_respects_explicit_decline(self):
        criteria = ATSJobCriteria(allowed_locations=["Hyderabad"])
        weights = ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=0, location=100)
        evidence = CandidateEvidence()
        willing = calculate_ats_score(
            criteria, evidence, weights,
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Pune",
                willing_to_relocate=True,
            ),
        )
        not_willing = calculate_ats_score(
            criteria, evidence, weights,
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Pune",
                willing_to_relocate=False,
            ),
        )
        preferred_but_not_willing = calculate_ats_score(
            criteria, evidence, weights,
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Pune",
                willing_to_relocate=False,
                preferred_locations=["Hyderabad"],
            ),
        )
        self.assertEqual(willing["category_scores"]["location"]["score"], 50.0)
        self.assertEqual(not_willing["category_scores"]["location"]["score"], 0.0)
        self.assertEqual(preferred_but_not_willing["category_scores"]["location"]["score"], 0.0)
        self.assertIn("partial location credit", willing["category_scores"]["location"]["explanation"])
        self.assertEqual(willing["category_scores"]["location"]["evidence"][0]["source"], "Application form")

    def test_preferred_location_can_match_job_location(self):
        criteria = ATSJobCriteria(allowed_locations=["Hyderabad"])
        weights = ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=0, location=100)
        result = calculate_ats_score(
            criteria, CandidateEvidence(), weights,
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Pune",
                willing_to_relocate=True,
                preferred_locations=["Hyderabad, Telangana"],
            ),
        )
        self.assertEqual(result["category_scores"]["location"]["score"], 100.0)

    def test_practical_experience_months_satisfies_positive_experience_weight(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
        )
        weights = ATSWeights(skills=85, experience=15, education=0, projects=0, certifications=0, location=0)
        validate_weighted_criteria_defined(criteria, weights)
        jd = "Java internship role requiring Java skills and at least 3 months of practical experience."
        validate_criteria_against_jd(criteria, jd, weights)

    def test_cited_role_title_and_employer_count_as_employment(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=12,
            counted_experience_types=["employment"],
        )
        evidence = CandidateEvidence(experience=ExperienceEvidence(positions=[
            ExperienceRecord(
                role_title="Java Developer",
                experience_type="employment",
                company="Acme Systems",
                summary="Developed backend Java services.",
                evidence=[
                    quote("Java Developer at Acme Systems"),
                    quote("Duration: 12 months"),
                    quote("Developed backend Java services"),
                ],
            )
        ]))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 100.0)

    def test_mandatory_practical_experience_without_records_scores_zero(self):
        criteria = ATSJobCriteria(
            minimum_relevant_experience_months=3,
            experience_required=True,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        result = calculate_ats_score(
            criteria,
            CandidateEvidence(experience=ExperienceEvidence(positions=[])),
            weights,
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 0.0)

    def test_education_matches_literal_degree_abbreviation_and_composite_minimum(self):
        criteria = ATSJobCriteria(
            minimum_education_level=(
                "Any Graduate / Diploma / Degree in Graphic Design, Multimedia, "
                "Fine Arts, Visual Communication, or a related field"
            ),
            relevant_education_fields=["Visual Communication"],
        )
        excerpt = quote("B.Des in Visual Communication from Example Institute, 2024.")
        evidence = CandidateEvidence(education=EducationEvidence(
            qualification="Bachelor of Design",
            field_of_study="Visual Communication",
            evidence=[excerpt],
            records=[EducationRecord(
                qualification="Bachelor of Design",
                field_of_study="Visual Communication",
                institution="Example Institute",
                graduation_year=2024,
                evidence=[excerpt],
            )],
        ))
        weights = ATSWeights(
            skills=0, experience=0, education=100, projects=0,
            certifications=0, location=0,
        )

        result = calculate_ats_score(criteria, evidence, weights)
        category = result["category_scores"]["education"]
        self.assertEqual(category["evidence_status"], "SCORED")
        self.assertEqual(category["score"], 100.0)
        self.assertIn("B.Des", category["explanation"])
        self.assertIn("Diploma", category["explanation"])
        self.assertEqual(result["screening_status"], "STRONG_MATCH")

    def test_education_abbreviation_is_resolved_only_from_verified_resume_quote(self):
        criteria = ATSJobCriteria(minimum_education_level="B.Tech")
        evidence = CandidateEvidence(education=EducationEvidence(
            qualification="Bachelor of Technology",
            evidence=[quote("Bachelor of Technology in Computer Science, Example University.")],
            records=[EducationRecord(
                qualification="Bachelor of Technology",
                field_of_study="Computer Science",
                evidence=[quote("Bachelor of Technology in Computer Science, Example University.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["education"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["education"]["score"], 100.0)

    def test_unmapped_education_with_valid_excerpt_is_manual_review_not_invalid_evidence(self):
        criteria = ATSJobCriteria(minimum_education_level="specialist credential")
        evidence = CandidateEvidence(education=EducationEvidence(
            qualification="specialist credential",
            evidence=[quote("Specialist credential awarded by Example Institute")],
        ))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["education"]["evidence_status"], "MANUAL_REVIEW")
        self.assertIn("source-verified", result["category_scores"]["education"]["explanation"])
        self.assertNotEqual(result["category_scores"]["education"]["evidence_status"], "INVALID_EVIDENCE")

    def test_invalid_education_citation_remains_invalid_and_is_not_scored(self):
        criteria = ATSJobCriteria(minimum_education_level="Bachelor")
        result = calculate_ats_score(
            criteria,
            CandidateEvidence(education=EducationEvidence(
                qualification="Bachelor",
                evidence=[quote("Invented Bachelor degree excerpt")],
            )),
            invalid_categories=["education"],
        )
        self.assertEqual(result["category_scores"]["education"]["evidence_status"], "INVALID_EVIDENCE")
        self.assertIsNone(result["category_scores"]["education"]["score"])

    def test_unknown_education_mapping_requires_manual_review(self):
        criteria = ATSJobCriteria(minimum_education_level="specialist credential")
        evidence = CandidateEvidence(education=EducationEvidence(
            qualification="specialist credential", evidence=[quote("specialist credential awarded")]
        ))
        result = calculate_ats_score(criteria, evidence)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["category_scores"]["education"]["evidence_status"], "MANUAL_REVIEW")

    def test_project_relevance_uses_required_skills_when_project_keywords_are_blank(self):
        criteria = ATSJobCriteria(
            jd_role="ui_ux_designer_intern",
            required_skills=[SkillRequirement(name="Figma", aliases=["Figma Design"], importance=2)],
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        weights = ATSWeights(
            skills=50,
            experience=0,
            education=25,
            projects=10,
            certifications=0,
            location=20,
        )
        validate_weighted_criteria_defined(criteria, weights)
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Figma", evidence=[quote("Designed prototypes using Figma")])],
            education=EducationEvidence(qualification="Bachelor", evidence=[quote("Bachelor degree")]),
            projects=[ProjectEvidence(
                title="Portfolio redesign",
                evidence=[quote("Created a responsive UI portfolio redesign using Figma")],
            )],
            certifications=[CertificationEvidence(
                name="UX Design Fundamentals",
                evidence=[quote("UX Design Fundamentals certificate")],
            )],
            location=LocationEvidence(location="Hyderabad", evidence=[quote("Based in Hyderabad")]),
        )
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["weights_used"], weights.model_dump())
        self.assertIsNone(result["category_scores"]["projects"]["score"])
        self.assertEqual(result["category_scores"]["projects"]["evidence_status"], "MANUAL_REVIEW")
        self.assertIn("five-dimension JD-fit assessment is missing", result["category_scores"]["projects"]["explanation"])
        self.assertIsNone(result["category_scores"]["certifications"]["score"])
        self.assertEqual(result["category_scores"]["certifications"]["evidence_status"], "NOT_APPLICABLE")
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        self.assertEqual(result["overall_score"], 100.0)

    def test_custom_weight_distribution_changes_score_for_the_same_candidate_evidence(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Python")],
            project_keywords=["RAG"],
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(
                name="Python",
                evidence=[quote("Built Python services")],
            )],
            projects=[ProjectEvidence(
                title="Internal dashboard",
                summary="Built an internal dashboard.",
                evidence=[quote("Built an internal dashboard")],
            )],
        )
        gemini_assessment = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Python",
                status="MATCH",
                rationale="The resume demonstrates Python service development.",
                evidence=[quote("Built Python services")],
            )],
            projects=project_assessments(),
        )

        skills_focused = calculate_ats_score(
            criteria,
            evidence,
            ATSWeights(skills=80, experience=0, education=0, projects=20, certifications=0, location=0),
            job_fit_assessment=gemini_assessment,
        )
        self.assertEqual(result["weights_used"], weights.model_dump())
        self.assertEqual(result["category_scores"]["projects"]["score"], 100.0)
        self.assertEqual(result["category_scores"]["projects"]["evidence_status"], "SCORED")
        self.assertIn("required job skills", result["category_scores"]["projects"]["explanation"])
        self.assertEqual(result["category_scores"]["certifications"]["score"], None)
        self.assertEqual(result["category_scores"]["certifications"]["evidence_status"], "NOT_APPLICABLE")
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        self.assertEqual(result["overall_score"], 100.0)

    def test_project_presence_without_relevance_does_not_earn_points(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Figma")],
        )
        weights = ATSWeights(
            skills=80, experience=0, education=0, projects=20, certifications=0, location=0,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Figma", evidence=[quote("Designed interfaces using Figma")])],
            projects=[ProjectEvidence(
                title="Generic project",
                evidence=[quote("Created a responsive portfolio website")],
            )],
        )
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Figma",
                status="MATCH",
                rationale="The resume explicitly describes Figma use.",
                evidence=[quote("Designed interfaces using Figma")],
            )],
            projects=project_assessments(),
        )
        result = calculate_ats_score(criteria, evidence, weights, job_fit_assessment=fit)
        self.assertEqual(result["category_scores"]["projects"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["projects"]["evidence_status"], "SCORED")
        self.assertEqual(result["overall_score"], 80.0)

    def test_weighted_project_scoring_accepts_profile_fallback_without_named_keywords(self):
        criteria = ATSJobCriteria(jd_role="ui_ux_designer_intern")
        weights = ATSWeights(
            skills=0, experience=0, education=0, projects=100, certifications=0, location=0,
        )
        validated = validate_weighted_criteria_defined(criteria, weights)
        self.assertEqual(validated.jd_role, "ui_ux_designer_intern")
        self.assertEqual(weights.projects, 100)
    def test_unmatched_projects_score_zero_and_unconfigured_certifications_are_excluded(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Figma")],
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        weights = ATSWeights(
            skills=50,
            experience=0,
            education=25,
            projects=10,
            certifications=0,
            location=15,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Figma", evidence=[quote("Designed with Figma")])],
            education=EducationEvidence(qualification="Bachelor", evidence=[quote("Bachelor degree")]),
            projects=[],
            certifications=[],
            location=LocationEvidence(location="Hyderabad", evidence=[quote("Based in Hyderabad")]),
        )
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["projects"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["projects"]["evidence_status"], "SCORED")
        self.assertIsNone(result["category_scores"]["certifications"]["score"])
        self.assertEqual(result["category_scores"]["certifications"]["evidence_status"], "NOT_APPLICABLE")
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        self.assertAlmostEqual(result["overall_score"], 90.0, places=2)
    def test_project_extraction_pending_withholds_score_and_unconfigured_certifications_are_excluded(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Figma")])
        weights = ATSWeights(
            skills=89,
            experience=0,
            education=0,
            projects=11,
            certifications=0,
            location=0,
        )
        result = calculate_ats_score(
            criteria,
            CandidateEvidence(
                skills=[SkillEvidence(name="Figma", evidence=[quote("Designed with Figma")])],
                projects=None,
                certifications=None,
            ),
            weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=90),
        )
        self.assertEqual(result["category_scores"]["projects"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertEqual(result["category_scores"]["certifications"]["evidence_status"], "NOT_APPLICABLE")
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "PENDING_EVIDENCE")
        self.assertAlmostEqual(result["coverage_weight_pct"], 89.0, places=2)
    def test_projects_certifications_and_location_are_evidence_based(self):
        criteria = ATSJobCriteria(
            project_keywords=["RAG"],
            required_certifications=["AWS Certified Developer"],
            allowed_locations=["Hyderabad"],
        )
        evidence = CandidateEvidence(
            projects=[ProjectEvidence(title="Search app", evidence=[quote("Built a RAG search application")])],
            certifications=[CertificationEvidence(name="AWS Certified Developer", evidence=[quote("AWS Certified Developer")])],
            location=LocationEvidence(location="Hyderabad", evidence=[quote("Based in Hyderabad")]),
        )
        weights = ATSWeights(
            skills=0, experience=0, education=0, projects=50,
            certifications=30, location=20,
        )
        fit = JobFitAssessment(
            projects=project_assessments(
                {dimension: "MATCH" for dimension in PROJECT_DIMENSIONS},
                "Built a RAG search application",
            ),
            certifications=[JobRequirementAssessment(
                requirement="AWS Certified Developer",
                status="MATCH",
                rationale="The candidate lists the exact required certification.",
                evidence=[quote("AWS Certified Developer")],
            )],
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
            job_fit_assessment=fit,
        )
        self.assertEqual(result["category_scores"]["projects"]["score"], 100)
        self.assertEqual(result["category_scores"]["certifications"]["score"], 100)
        self.assertEqual(result["category_scores"]["location"]["score"], 100)

    def test_country_only_candidate_location_does_not_match_city_restricted_role(self):
        criteria = ATSJobCriteria(
            location="Hyderabad, Telangana, India",
            allowed_locations=["Hyderabad, Telangana, India"],
            remote_allowed=False,
        )
        weights = ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=0, location=100)
        result = calculate_ats_score(
            criteria,
            CandidateEvidence(),
            weights,
            candidate_work_preferences=CandidateWorkPreferences(current_location="India"),
        )
        self.assertEqual(result["category_scores"]["location"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(result["category_scores"]["location"]["score"])
        self.assertIsNone(result["overall_score"])

    def test_city_only_candidate_location_matches_detailed_approved_region(self):
        criteria = ATSJobCriteria(
            location="Hyderabad, Telangana, India",
            allowed_locations=["Hyderabad, Telangana, India"],
            remote_allowed=False,
        )
        weights = ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=0, location=100)
        result = calculate_ats_score(
            criteria,
            CandidateEvidence(),
            weights,
            candidate_work_preferences=CandidateWorkPreferences(current_location="Hyderabad"),
        )
        self.assertEqual(result["category_scores"]["location"]["score"], 100.0)

    def test_remote_location_weight_is_scored_from_explicit_candidate_profile(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Python")],
            location="India",
            allowed_locations=["India"],
            remote_allowed=True,
        )
        weights = ATSWeights(
            skills=95, experience=0, education=0, projects=0,
            certifications=0, location=5,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Python development")])],
            location=LocationEvidence(location="Hyderabad, India", evidence=[quote("Based in Hyderabad, India")]),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            candidate_work_preferences={"current_location": "Hyderabad, India"},
        )
        self.assertEqual(result["category_scores"]["location"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["location"]["weight"], 5)
        self.assertEqual(result["category_scores"]["location"]["score"], 100.0)
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        self.assertEqual(result["coverage_weight_pct"], 100.0)
        self.assertEqual(result["overall_score"], 100.0)

    def test_null_is_pending_but_empty_list_is_completed_without_matches(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Python")])
        pending = calculate_ats_score(criteria, CandidateEvidence(skills=None))
        completed_empty = calculate_ats_score(criteria, CandidateEvidence(skills=[]))
        self.assertEqual(pending["category_scores"]["skills"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(pending["overall_score"])
        self.assertEqual(completed_empty["category_scores"]["skills"]["evidence_status"], "SCORED")
        self.assertEqual(completed_empty["category_scores"]["skills"]["score"], 0)

    def test_insufficient_coverage_does_not_publish_score(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Python")],
            minimum_experience_years=2,
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        evidence = CandidateEvidence(skills=[], experience=None, education=None)
        result = calculate_ats_score(criteria, evidence)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "PENDING_EVIDENCE")
        self.assertLess(result["coverage_weight_pct"], 80)

    def test_invalid_category_keeps_provisional_score_when_verified_coverage_meets_threshold(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Figma")],
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        weights = ATSWeights(
            skills=40,
            experience=0,
            education=15,
            projects=30,
            certifications=5,
            location=10,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Photoshop", evidence=[quote("Used Photoshop for design work")])],
            education=EducationEvidence(
                qualification="B.Tech",
                evidence=[quote("B.Tech degree in Computer Science")],
                records=[EducationRecord(
                    qualification="B.Tech",
                    field_of_study="Computer Science",
                    evidence=[quote("B.Tech degree in Computer Science")],
                )],
            ),
            projects=[ProjectEvidence(
                title="Portfolio redesign",
                evidence=[quote("Created a responsive UI portfolio redesign")],
            )],
            certifications=[],
            location=LocationEvidence(location="Hyderabad", evidence=[quote("Based in Hyderabad")]),
        )

        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Figma", status="NO_MATCH",
                rationale="The cited skills list does not show Figma use.",
                evidence=[],
            )],
            projects=project_assessments(),
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            invalid_categories=["education"],
            job_fit_assessment=fit,
        )

        self.assertAlmostEqual(result["coverage_weight_pct"], 85.0, places=2)
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        self.assertEqual(result["assessed_weight_pct"], 85.0)
        self.assertEqual(result["category_scores"]["education"]["evidence_status"], "INVALID_EVIDENCE")
        self.assertIsNone(result["category_scores"]["education"]["score"])
        self.assertEqual(result["category_scores"]["skills"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["projects"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["certifications"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["certifications"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["certifications"]["weight"], 5)
        self.assertEqual(result["category_scores"]["location"]["score"], 100.0)
        self.assertAlmostEqual(result["overall_score"], 11.76, places=2)
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")
        self.assertIn("Provisional ATS score", result["explanation"])
        self.assertIn("Education", result["explanation"])
        self.assertTrue(result["human_review_required"])

    def test_invalid_category_still_withholds_score_when_verified_coverage_is_below_threshold(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Figma")],
            minimum_education_level="Bachelor",
        )
        weights = ATSWeights(
            skills=60,
            experience=0,
            education=40,
            projects=0,
            certifications=0,
            location=0,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Photoshop", evidence=[quote("Used Photoshop for design work")])],
            education=EducationEvidence(
                qualification="B.Tech",
                evidence=[quote("B.Tech degree in Computer Science")],
                records=[EducationRecord(
                    qualification="B.Tech",
                    field_of_study="Computer Science",
                    evidence=[quote("B.Tech degree in Computer Science")],
                )],
            ),
        )

        result = calculate_ats_score(
            criteria,
            evidence,
            weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            invalid_categories=["education"],
        )

        self.assertEqual(result["coverage_weight_pct"], 60.0)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")
        self.assertIn("overall ATS score is withheld", result["explanation"])

    def test_zero_weight_categories_are_neutral_but_all_evidence_is_retained(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Python")],
            minimum_experience_years=2,
            minimum_education_level="specialist credential",
            relevant_education_fields=["Computer Science"],
            project_keywords=["RAG"],
            required_certifications=["AWS Certified Developer"],
            allowed_locations=["Hyderabad"],
        )
        weights = ATSWeights(
            skills=90, experience=0, education=0, projects=0,
            certifications=0, location=10,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Built Python APIs")])],
            experience=ExperienceEvidence(
                years=8,
                evidence=[quote("Worked in software engineering")],
                positions=[ExperienceRecord(
                    role_title="Software Engineer",
                    company="Acme",
                    start_date="Jan 2021",
                    end_date="Dec 2024",
                    summary="Built backend services.",
                    evidence=[quote("Software Engineer at Acme from Jan 2021 to Dec 2024")],
                )],
            ),
            education=EducationEvidence(
                qualification="specialist credential",
                field_of_study="Computer Science",
                evidence=[quote("specialist credential in Computer Science")],
                records=[EducationRecord(
                    qualification="B.Tech",
                    field_of_study="Computer Science",
                    institution="Example University",
                    graduation_year=2022,
                    evidence=[quote("B.Tech in Computer Science at Example University, 2022")],
                )],
            ),
            projects=[ProjectEvidence(title="RAG portal", summary="Built a RAG project.", evidence=[quote("Built a RAG project")])],
            certifications=[CertificationEvidence(name="AWS Certified Developer", evidence=[quote("AWS Certified Developer")])],
            location=LocationEvidence(location="Hyderabad", evidence=[quote("Based in Hyderabad")]),
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            invalid_categories=["education"],
        )
        self.assertEqual(result["overall_score"], 100.0)
        self.assertEqual(result["screening_status"], "STRONG_MATCH")
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        for category in ("experience", "education", "projects", "certifications"):
            self.assertEqual(result["category_scores"][category]["evidence_status"], "NOT_APPLICABLE")
            self.assertEqual(result["category_scores"][category]["weight"], 0)
        self.assertEqual(evidence.experience.positions[0].role_title, "Software Engineer")
        self.assertEqual(evidence.education.records[0].institution, "Example University")

    def test_experience_history_without_stated_total_years_remains_pending_not_invented(self):
        criteria = ATSJobCriteria(minimum_experience_years=2)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None,
            evidence=[],
            positions=[ExperienceRecord(
                role_title="Python Developer",
                company="Example",
                start_date="2021",
                end_date="2024",
                summary="Built Python services.",
                evidence=[quote("Python Developer at Example, 2021 to 2024")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(result["overall_score"])

    def test_pdf_unicode_punctuation_is_normalized_for_resume_citations(self):
        resume = "Designed user flows – wireframes, prototypes • Figma."
        payload = {
            "candidate_evidence": {
                "skills": [{"name": "Figma", "evidence": [{
                    "source": "Resume",
                    "text": "Designed user flows - wireframes, prototypes Figma.",
                    "page": 1,
                    "section": "Skills",
                }]}],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {"skills": [], "projects": [], "certifications": []},
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].skills[0].name, "Figma")

    def test_pdf_line_end_hyphenation_is_normalized_for_resume_citations(self):
        resume = "Built micro-\nservices APIs using Python."
        excerpt = "Built microservices APIs using Python."
        payload = {
            "candidate_evidence": {
                "skills": [{"name": "Microservices", "evidence": [{
                    "source": "Resume", "text": excerpt, "page": 1, "section": "Projects",
                }]}],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Microservices",
                    "status": "MATCH",
                    "rationale": "The resume explicitly describes microservices implementation.",
                    "evidence": [{
                        "source": "Resume", "text": excerpt, "page": 1, "section": "Projects",
                    }],
                }],
                "projects": [],
                "certifications": [],
            },
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].skills[0].name, "Microservices")

    def test_pdf_wrong_page_is_repaired_only_when_exact_quote_is_unique(self):
        resume = "Page one: Built Python APIs.\n\fPage two: Designed React components."
        payload = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs.",
                        "page": 2, "section": "Experience",
                    }],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "The resume shows Python API implementation.",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs.",
                        "page": 2, "section": "Experience",
                    }],
                }],
                "projects": [],
                "certifications": [],
            },
        }
        parsed = parse_evidence_response(
            json.dumps(payload),
            resume,
            resume_pages=["Page one: Built Python APIs.", "Page two: Designed React components."],
        )
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].skills[0].evidence[0].page, 1)
        self.assertEqual(parsed["job_fit_assessment"].skills[0].status, "MATCH")
        self.assertEqual(parsed["job_fit_assessment"].skills[0].evidence[0].page, 1)
        self.assertTrue(any(
            item["reason_code"] == "PDF_PAGE_CITATION_RECOVERED"
            and item["action"] == "PAGE_CITATION_CORRECTED"
            for item in parsed["evidence_validation_diagnostics"]
        ))

    def test_pdf_page_citations_are_one_based_and_null_page_remains_supported(self):
        resume = "Page one: Built Python APIs.\n\fPage two: Designed React components."
        payload = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs.",
                        "page": 1, "section": "Experience",
                    }],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "The resume shows Python API implementation.",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs.",
                        "page": None, "section": "Experience",
                    }],
                }],
                "projects": [],
                "certifications": [],
            },
        }
        parsed = parse_evidence_response(
            json.dumps(payload),
            resume,
            resume_pages=["Page one: Built Python APIs.", "Page two: Designed React components."],
        )
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].skills[0].evidence[0].page, 1)
        self.assertEqual(parsed["job_fit_assessment"].skills[0].evidence[0].page, 1)
        self.assertTrue(any(
            item["reason_code"] == "PDF_PAGE_CITATION_RECOVERED"
            for item in parsed["evidence_validation_diagnostics"]
        ))

    def test_pdf_quote_repeated_on_multiple_pages_is_not_guessed(self):
        resume = "Page one: Built Python APIs.\n\fPage two: Built Python APIs."
        pages = ["Page one: Built Python APIs.", "Page two: Built Python APIs."]
        payload = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs.",
                        "page": None, "section": "Experience",
                    }],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "The resume shows Python API implementation.",
                    "evidence": [{
                        "source": "Resume", "text": "Built Python APIs.",
                        "page": None, "section": "Experience",
                    }],
                }],
                "projects": [],
                "certifications": [],
            },
        }
        parsed = parse_evidence_response(json.dumps(payload), resume, resume_pages=pages)
        self.assertEqual(parsed["job_fit_assessment"].skills[0].status, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(parsed["job_fit_assessment"].skills[0].evidence, [])
        self.assertTrue(any(
            item["reason_code"] == "PDF_PAGE_MATCH_AMBIGUOUS"
            for item in parsed["evidence_validation_diagnostics"]
        ))

    def test_non_resume_source_label_is_rejected_even_when_text_appears_in_resume(self):
        resume = "Built Python APIs for the recruitment platform."
        payload = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Job Description",
                        "text": "Built Python APIs for the recruitment platform.",
                        "page": None,
                        "section": "Skills",
                    }],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "The candidate demonstrates Python API development.",
                    "evidence": [{
                        "source": "Job Description",
                        "text": "Built Python APIs for the recruitment platform.",
                        "page": None,
                        "section": "Skills",
                    }],
                }],
                "projects": [],
                "certifications": [],
            },
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].skills, [])
        self.assertEqual(parsed["job_fit_assessment"].skills[0].status, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(parsed["job_fit_assessment"].skills[0].evidence, [])

    def test_citation_does_not_match_a_substring_inside_a_different_skill(self):
        resume = "JavaScript developer building responsive web applications."
        payload = {
            "candidate_evidence": {
                "skills": [{"name": "Java", "evidence": [{
                    "source": "Resume", "text": "Java", "page": 1, "section": "Skills",
                }]}],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Java",
                    "status": "MATCH",
                    "rationale": "Claimed evidence.",
                    "evidence": [{
                        "source": "Resume", "text": "Java", "page": 1, "section": "Skills",
                    }],
                }],
                "projects": [],
                "certifications": [],
            },
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].skills, [])
        self.assertEqual(parsed["job_fit_assessment"].skills[0].status, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(parsed["job_fit_assessment"].skills[0].evidence, [])

    def test_csharp_cpp_and_dotnet_tokens_remain_valid_citations(self):
        resume = "Built services with C#, C++, and .NET."
        payload = {
            "candidate_evidence": {
                "skills": [
                    {"name": "C#", "evidence": [{"source": "Resume", "text": "C#", "page": 1, "section": "Skills"}]},
                    {"name": "C++", "evidence": [{"source": "Resume", "text": "C++", "page": 1, "section": "Skills"}]},
                    {"name": ".NET", "evidence": [{"source": "Resume", "text": ".NET", "page": 1, "section": "Skills"}]},
                ],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {"skills": [], "projects": [], "certifications": []},
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])

    def test_insufficient_requirement_keeps_a_conservative_provisional_category_score(self):
        criteria = ATSJobCriteria(required_skills=[
            SkillRequirement(name="Figma"),
            SkillRequirement(name="Typography"),
        ])
        weights = ATSWeights(
            skills=100, experience=0, education=0, projects=0,
            certifications=0, location=0,
        )
        evidence = CandidateEvidence(skills=[
            SkillEvidence(name="Figma", evidence=[quote("Designed prototypes in Figma")]),
        ])
        fit = JobFitAssessment(skills=[
            JobRequirementAssessment(
                requirement="Figma", status="MATCH",
                rationale="The resume explicitly describes Figma use.",
                evidence=[quote("Designed prototypes in Figma")],
            ),
            JobRequirementAssessment(
                requirement="Typography", status="INSUFFICIENT_EVIDENCE",
                rationale="The resume has limited evidence for typography as a standalone skill.",
                evidence=[],
            ),
        ])
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            job_fit_assessment=fit,
        )
        category = result["category_scores"]["skills"]
        self.assertEqual(category["evidence_status"], "MANUAL_REVIEW")
        self.assertIsNone(category["score"])
        self.assertIsNone(category["weighted_points"])
        self.assertEqual(category["verified_weight_pct"], 50.0)
        self.assertEqual(category["verified_weighted_points"], 50.0)
        self.assertEqual(result["coverage_weight_pct"], 50.0)
        self.assertEqual(result["assessed_weight_pct"], 50.0)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")
        self.assertIn("insufficient evidence", category["explanation"])

    def test_certification_entries_without_gemini_relevance_assessment_are_zero_and_reviewable(self):
        criteria = ATSJobCriteria(jd_role="ui_ux_designer_intern")
        weights = ATSWeights(
            skills=0, experience=0, education=0, projects=0,
            certifications=100, location=0,
        )
        evidence = CandidateEvidence(certifications=[
            CertificationEvidence(name="UI/UX Design", evidence=[quote("Certifications: UI/UX Design")]),
            CertificationEvidence(name="2D & 3D Game Design", evidence=[quote("2D & 3D Game Design")]),
        ])
        result = calculate_ats_score(criteria, evidence, weights, job_fit_assessment=JobFitAssessment())
        category = result["category_scores"]["certifications"]
        self.assertIsNone(category["score"])
        self.assertIsNone(category["weighted_points"])
        self.assertEqual(category["verified_weight_pct"], 0.0)
        self.assertEqual(category["evidence_status"], "MANUAL_REVIEW")
        self.assertIn("Gemini did not supply a JD-relevance assessment", category["explanation"])
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")

    def test_location_presence_without_eligible_region_does_not_receive_points(self):
        criteria = ATSJobCriteria(jd_role="ui_ux_designer_intern", remote_allowed=True)
        weights = ATSWeights(
            skills=0, experience=0, education=0, projects=0,
            certifications=0, location=100,
        )
        result = calculate_ats_score(
            criteria,
            CandidateEvidence(location=None),
            weights,
            invalid_categories=["location"],
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Vijayawada, Andhra Pradesh",
                preferred_locations=["Hyderabad"],
                willing_to_relocate=True,
            ),
        )
        category = result["category_scores"]["location"]
        self.assertEqual(category["evidence_status"], "MANUAL_REVIEW")
        self.assertIsNone(category["score"])
        self.assertIsNone(result["overall_score"])

    def test_project_fallback_is_assessed_separately_from_required_skills(self):
        criteria = ATSJobCriteria(
            jd_role="ui_ux_designer_intern",
            required_skills=[SkillRequirement(name="Figma")],
        )
        weights = ATSWeights(
            skills=50, experience=0, education=0, projects=50,
            certifications=0, location=0,
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Figma", evidence=[quote("Designed prototypes in Figma")])],
            projects=[ProjectEvidence(
                title="Portfolio redesign",
                summary="A responsive UI portfolio",
                evidence=[quote("Created a responsive UI portfolio using Figma")],
            )],
        )
        fit = JobFitAssessment(
            skills=[JobRequirementAssessment(
                requirement="Figma", status="MATCH",
                rationale="The resume explicitly describes Figma use.",
                evidence=[quote("Designed prototypes in Figma")],
            )],
            projects=project_assessments(
                {
                    "Role relevance": "PARTIAL",
                    "Individual contribution": "PARTIAL",
                    "Technical depth": "PARTIAL",
                    "Problem-solving": "NO_MATCH",
                    "Outcomes": "NO_MATCH",
                },
                "Created a responsive UI portfolio using Figma",
            ),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            job_fit_assessment=fit,
        )
        self.assertEqual(result["category_scores"]["skills"]["score"], 100.0)
        self.assertEqual(result["category_scores"]["projects"]["score"], 35.0)
        self.assertEqual(result["category_scores"]["projects"]["weighted_points"], 17.5)

    def test_invalid_gemini_assessment_excerpt_is_removed_from_hr_result(self):
        resume = "Built a Python API for an internal reporting service."
        payload = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Resume",
                        "text": "Built a Python API for an internal reporting service.",
                        "page": None,
                        "section": "Projects",
                    }],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "The candidate used Python.",
                    "evidence": [{
                        "source": "Resume",
                        "text": "Led five years of production Python architecture.",
                        "page": None,
                        "section": "Experience",
                    }],
                }],
                "projects": [],
            },
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].skills[0].name, "Python")
        self.assertEqual(parsed["job_fit_assessment"].skills[0].status, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(parsed["job_fit_assessment"].skills[0].evidence, [])

    def test_project_assessment_cannot_reuse_a_skill_excerpt_as_project_evidence(self):
        resume = "Java is listed under Skills. Built a static landing page with HTML and CSS."
        payload = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Java",
                    "evidence": [{"source": "Resume", "text": "Java is listed under Skills.", "page": 1, "section": "Skills"}],
                }],
                "experience": None,
                "education": None,
                "projects": [{
                    "title": "Static landing page",
                    "summary": "Built a static landing page.",
                    "evidence": [{"source": "Resume", "text": "Built a static landing page with HTML and CSS.", "page": 1, "section": "Projects"}],
                }],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [],
                "projects": [{
                    "requirement": "Role relevance",
                    "status": "MATCH",
                    "rationale": "Claimed project match.",
                    "evidence": [{"source": "Resume", "text": "Java is listed under Skills.", "page": 1, "section": "Skills"}],
                }],
                "certifications": [],
            },
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(len(parsed["candidate_evidence"].projects), 1)
        self.assertEqual(parsed["job_fit_assessment"].projects[0].status, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(parsed["job_fit_assessment"].projects[0].evidence, [])

    def test_nested_experience_and_education_quotes_are_verified(self):
        resume = "Python Developer at Acme, 2021 to 2024. B.Tech in Computer Science at Example University, 2022."
        payload = {
            "candidate_evidence": {
                "skills": [],
                "experience": {
                    "years": None,
                    "evidence": [],
                    "positions": [{
                        "role_title": "Python Developer",
                        "company": "Acme",
                        "start_date": "2021",
                        "end_date": "2024",
                        "summary": "Developed Python software.",
                        "evidence": [{"source": "Resume", "text": "Python Developer at Acme, 2021 to 2024.", "page": None, "section": "Experience"}],
                    }],
                },
                "education": {
                    "qualification": "B.Tech",
                    "field_of_study": "Computer Science",
                    "evidence": [{"source": "Resume", "text": "B.Tech in Computer Science at Example University, 2022.", "page": None, "section": "Education"}],
                    "records": [{
                        "qualification": "B.Tech",
                        "field_of_study": "Computer Science",
                        "institution": "Example University",
                        "graduation_year": 2022,
                        "evidence": [{"source": "Resume", "text": "B.Tech in Computer Science at Example University, 2022.", "page": None, "section": "Education"}],
                    }],
                },
                "projects": [],
                "certifications": [],
                "location": None, "relevance_assessments": [],
            },
        }
        parsed = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(parsed["candidate_evidence"].experience.positions[0].company, "Acme")
        payload["candidate_evidence"]["education"]["records"][0]["evidence"][0]["text"] = "An invented university excerpt"
        invalid = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(invalid["invalid_categories"], [])
        self.assertIsNotNone(invalid["candidate_evidence"].education)
        self.assertEqual(invalid["candidate_evidence"].education.qualification, "B.Tech")
        self.assertEqual(invalid["candidate_evidence"].education.records, [])

    def test_parser_recovers_explicit_education_and_dated_internships_from_resume(self):
        resume = """PRATAPA V N SIDDHARDHA
UI/UX Designer • Frontend Developer
EXPERIENCE
GAMEPROS
UI/UX Design Intern • Vijayawada, India • Jul 2022 – Aug 2022
• Designed and delivered pixel-accurate, user-friendly interfaces using Figma.
VXL IT SOLUTIONS
Full Stack Developer Intern • Vijayawada, India • Jan 2023 – May 2023
• Translated UI designs into working HTML5, CSS3, and JavaScript front-ends.
EDUCATION
Master of Computer Applications (M.C.A) — GPA: 9.36 / 10
KL University, Vijayawada • 2023 – 2025
Bachelor of Science (B.Sc) — GPA: 8.56 / 10
KBN College, Vijayawada • 2020 – 2023
CERTIFICATIONS & AWARDS
UI/UX Design | 2D & 3D Game Design"""
        payload = {
            "candidate_evidence": {
                "skills": [],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [],
                "projects": [],
                "certifications": [],
            },
        }

        parsed = parse_evidence_response(json.dumps(payload), resume)

        self.assertEqual(parsed["invalid_categories"], [])
        recovered = parsed["candidate_evidence"]
        self.assertEqual(len(recovered.experience.positions), 2)
        self.assertEqual(
            [item.role_title for item in recovered.experience.positions],
            ["UI/UX Design Intern", "Full Stack Developer Intern"],
        )
        self.assertEqual(
            [item.experience_type for item in recovered.experience.positions],
            ["internship", "internship"],
        )
        self.assertEqual(
            [(item.start_date, item.end_date) for item in recovered.experience.positions],
            [("Jul 2022", "Aug 2022"), ("Jan 2023", "May 2023")],
        )
        self.assertEqual(
            [item.company for item in recovered.experience.positions],
            ["GAMEPROS", "VXL IT SOLUTIONS"],
        )
        self.assertEqual(
            [item.qualification for item in recovered.education.records],
            ["Master of Computer Applications", "Bachelor of Science"],
        )
        self.assertEqual(
            [item.institution for item in recovered.education.records],
            ["KL University, Vijayawada", "KBN College, Vijayawada"],
        )
        self.assertEqual(
            [item.graduation_year for item in recovered.education.records],
            [2025, 2023],
        )
        for position in recovered.experience.positions:
            self.assertTrue(position.evidence)
            self.assertTrue(experience_position_dates_are_evidence_backed(position))

    def test_partial_semantic_evidence_is_not_published_as_a_category_or_overall_score_below_gate(self):
        criteria = ATSJobCriteria(required_skills=[
            SkillRequirement(name="Figma"),
            SkillRequirement(name="Typography"),
        ])
        weights = ATSWeights(
            skills=40, experience=0, education=0,
            projects=60, certifications=0, location=0,
        )
        evidence = CandidateEvidence(skills=[
            SkillEvidence(name="Figma", evidence=[quote("Designed wireframes and prototypes in Figma")]),
        ], projects=[])
        fit = JobFitAssessment(
            skills=[
                JobRequirementAssessment(
                    requirement="Figma", status="MATCH",
                    rationale="The resume explicitly demonstrates Figma.",
                    evidence=[quote("Designed wireframes and prototypes in Figma")],
                ),
                JobRequirementAssessment(
                    requirement="Typography", status="INSUFFICIENT_EVIDENCE",
                    rationale="No sufficiently clear source excerpt was supplied.",
                    evidence=[],
                ),
            ],
            projects=project_assessments(),
        )
        result = calculate_ats_score(
            criteria, evidence, weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            job_fit_assessment=fit,
        )
        skills = result["category_scores"]["skills"]
        self.assertEqual(skills["evidence_status"], "MANUAL_REVIEW")
        self.assertIsNone(skills["score"])
        self.assertIsNone(skills["weighted_points"])
        self.assertEqual(skills["verified_weight_pct"], 20.0)
        self.assertEqual(skills["verified_weighted_points"], 20.0)
        self.assertEqual(result["coverage_weight_pct"], 80.0)
        self.assertIsNotNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")
        self.assertIn("not an automatic rejection", result["explanation"].lower())

    def test_semantic_assessment_quotes_are_verified_and_trusted_parser_flag_is_set(self):
        resume = (
            "Event Booking Service. Built FastAPI endpoints for booking and documented API routes."
        )
        project_quote = {
            "source": "Resume",
            "text": "Built FastAPI endpoints for booking and documented API routes.",
            "page": None,
            "section": "Projects",
        }
        payload = {
            "candidate_evidence": {
                "skills": [],
                "experience": None,
                "education": None,
                "projects": [{
                    "title": "Event Booking Service",
                    "summary": "Backend API project.",
                    "evidence": [{
                        "source": "Resume",
                        "text": "Event Booking Service.",
                        "page": None,
                        "section": "Projects",
                    }, project_quote],
                }],
                "certifications": [],
                "location": None,
                "relevance_assessments": [{
                    "category": "projects",
                    "requirement": "Develop REST APIs",
                    "match_level": "MATCH",
                    "subject": "Event Booking Service",
                    "reason": "The project contains implemented API endpoints.",
                    "evidence": [project_quote],
                }],
            },
        }
        parsed = parse_evidence_response(
            json.dumps(payload),
            resume,
            require_relevance_assessments=True,
        )
        self.assertEqual(parsed["invalid_categories"], [])
        self.assertTrue(parsed["candidate_evidence"].semantic_assessments_required)

        payload["candidate_evidence"]["relevance_assessments"][0]["evidence"][0]["text"] = "Invented project excerpt"
        invalid = parse_evidence_response(json.dumps(payload), resume)
        self.assertEqual(invalid["invalid_categories"], ["projects"])
        self.assertIsNone(invalid["candidate_evidence"].projects)

    def test_invalid_resume_quote_triggers_manual_review_without_publishing_evidence_or_score(self):
        response = {
            "candidate_evidence": {
                "skills": [{"name": "Python", "evidence": [{"source": "Resume", "text": "Invented Python quote"}]}],
                "experience": None, "education": None, "projects": [], "certifications": [], "location": None, "relevance_assessments": [],
            },
        }
        extracted = parse_evidence_response(json.dumps(response), "The resume mentions Java only.")
        self.assertEqual(extracted["invalid_categories"], ["skills"])
        self.assertIsNone(extracted["candidate_evidence"].skills)
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Python")])
        result = calculate_ats_score(
            criteria,
            extracted["candidate_evidence"],
            invalid_categories=extracted["invalid_categories"],
        )
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")
        self.assertEqual(result["category_scores"]["skills"]["evidence_status"], "INVALID_EVIDENCE")
        self.assertEqual(result["category_scores"]["skills"]["evidence"], [])

    def test_numeric_model_scores_and_unexpected_fields_are_rejected(self):
        response = {
            "candidate_evidence": {"skills": [], "experience": None, "education": None, "projects": [], "certifications": [], "location": None, "relevance_assessments": []},
            "overall_score": 99,
        }
        with self.assertRaisesRegex(ValueError, "must return candidate_evidence and job_fit_assessment only"):
            parse_evidence_response(json.dumps(response), "A long enough resume source text.")

    def test_free_form_model_reasoning_is_rejected(self):
        response = {
            "candidate_evidence": {"skills": [], "experience": None, "education": None, "projects": [], "certifications": [], "location": None, "relevance_assessments": []},
            "evidence_based_reasoning": "The candidate looks promising.",
        }
        with self.assertRaisesRegex(ValueError, "candidate_evidence and job_fit_assessment only"):
            parse_evidence_response(json.dumps(response), "A long enough resume source text.")

    def test_configured_requirements_must_be_in_approved_jd(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Python")], jd_role="java_developer_intern")
        validate_criteria_against_jd(criteria, "Java Developer role requiring Python experience")
        with self.assertRaisesRegex(ValueError, "not present"):
            validate_criteria_against_jd(criteria, "Java Developer role requiring Java experience")

    def test_project_weight_can_use_required_skills_as_relevance_fallback(self):
        criteria = ATSJobCriteria(
            jd_role="ui_ux_designer_intern",
            required_skills=[SkillRequirement(name="Figma")],
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        custom_weights = ATSWeights(
            skills=50,
            experience=0,
            education=25,
            projects=10,
            certifications=0,
            location=20,
        )
        validated = validate_weighted_criteria_defined(criteria, custom_weights)
        self.assertEqual(validated.required_skills[0].name, "Figma")
        validate_criteria_against_jd(
            criteria,
            "UI/UX Designer Intern. Required skill: Figma. Minimum qualification: Bachelor. "
            "Allowed work locations: Hyderabad.",
            custom_weights,
        )

    def test_positive_weights_are_preserved_without_named_category_requirements(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer",
            required_skills=[SkillRequirement(name="Python")],
            minimum_experience_years=2,
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        weights = ATSWeights()
        validated = validate_weighted_criteria_defined(criteria, weights)
        self.assertEqual(validated.required_skills[0].name, "Python")
        self.assertEqual(weights.model_dump(), {
            "skills": 35, "experience": 25, "education": 10,
            "projects": 20, "certifications": 5, "location": 5,
        })

    def test_remote_role_preserves_hr_selected_positive_location_weight(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer",
            required_skills=[SkillRequirement(name="Python")],
            location="India",
            allowed_locations=["India"],
            remote_allowed=True,
        )
        weights = ATSWeights(
            skills=95, experience=0, education=0, projects=0,
            certifications=0, location=5,
        )
        validated = validate_weighted_criteria_defined(criteria, weights)
        self.assertTrue(validated.remote_allowed)
        self.assertEqual(weights.location, 5)


    def test_zero_weight_requirements_are_not_checked_against_approved_jd(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Python")],
            minimum_experience_years=2,
            minimum_education_level="B.Tech / B.E. in Computer Science or equivalent",
            relevant_education_fields=["Computer Science and Engineering"],
            project_keywords=["REST API", "Spring Boot"],
            required_certifications=["Spring Boot and REST API Development"],
            allowed_locations=["Hyderabad", "Bengaluru"],
        )
        weights = ATSWeights(
            skills=90, experience=0, education=0, projects=0,
            certifications=0, location=10,
        )
        validate_criteria_against_jd(
            criteria,
            "Java Developer role requiring Python. Work locations Hyderabad and Bengaluru.",
            weights,
        )

    def test_positive_weighted_requirement_must_match_approved_jd(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Python")],
            minimum_education_level="Bachelor",
        )
        weights = ATSWeights(
            skills=90, experience=0, education=0, projects=0,
            certifications=0, location=10,
        )
        with self.assertRaisesRegex(ValueError, "required skill"):
            validate_criteria_against_jd(criteria, "Java Developer role requiring Java.", weights)

    def test_remote_eligible_regions_must_be_present_in_approved_jd(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Python")],
            location="India",
            allowed_locations=["India"],
            remote_allowed=True,
        )
        validate_criteria_against_jd(
            criteria,
            "Java Developer role requiring Python experience. Remote role. Eligible locations: India.",
        )
        with self.assertRaisesRegex(ValueError, "allowed location"):
            validate_criteria_against_jd(
                criteria,
                "Java Developer role requiring Python experience. Remote role.",
            )

    def test_approved_jd_validation_reports_all_missing_requirements(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Python")],
            relevant_education_fields=["Computer Science", "Information Technology"],
            project_keywords=["Spring Boot"],
        )
        with self.assertRaises(ValueError) as raised:
            validate_criteria_against_jd(criteria, "Java Developer role requiring Java experience")
        message = str(raised.exception)
        self.assertIn("required skill", message)
        self.assertIn("Computer Science", message)
        self.assertIn("Information Technology", message)
        self.assertIn("Spring Boot", message)

    def test_configured_criteria_can_have_zero_weight_when_another_category_is_active(self):
        config = ATSConfigUpdate(
            weights=ATSWeights(skills=100, experience=0, education=0, projects=0, certifications=0, location=0),
            criteria=ATSJobCriteria(
                jd_role="java_developer_intern",
                required_skills=[SkillRequirement(name="Python")],
                minimum_education_level="Bachelor",
            ),
        )
        self.assertEqual(config.weights.skills, 100)
        self.assertEqual(config.weights.education, 0)

    def test_every_positive_weight_category_must_have_its_own_active_requirement(self):
        with self.assertRaisesRegex(ValidationError, "Location has 100% weight"):
            ATSConfigUpdate(
                weights=ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=0, location=100),
                criteria=ATSJobCriteria(
                    jd_role="java_developer_intern",
                    required_skills=[SkillRequirement(name="Python")],
                ),
            )

    def test_positive_certification_weight_requires_named_certification_criteria(self):
        with self.assertRaisesRegex(ValidationError, "Certifications has 5% weight"):
            ATSConfigUpdate(
                weights=ATSWeights(skills=95, experience=0, education=0, projects=0, certifications=5, location=0),
                criteria=ATSJobCriteria(
                    jd_role="java_developer_intern",
                    required_skills=[SkillRequirement(name="Python")],
                ),
            )

    def test_gemini_semantic_skill_match_can_use_different_resume_wording(self):
        excerpt = quote("Designed and maintained versioned REST endpoints for internal services.")
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="REST API design", importance=2)])
        evidence = CandidateEvidence(
            skills=[],
            relevance_assessments=[RequirementAssessment(
                category="skills",
                requirement="REST API design",
                match_level="MATCH",
                reason="The candidate designed versioned REST endpoints, which demonstrates API design.",
                evidence=[excerpt],
            )],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=100, experience=0, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["skills"]["score"], 100.0)
        self.assertEqual(result["matched_skills"], ["REST API design"])

    def test_live_semantic_mode_requires_project_assessments_even_when_keywords_match(self):
        criteria = ATSJobCriteria(project_keywords=["REST API"])
        evidence = CandidateEvidence(
            projects=[ProjectEvidence(
                title="REST API Service",
                evidence=[quote("REST API Service"), quote("Built a REST API service.")],
            )],
            semantic_assessments_required=True,
            relevance_assessments=[],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=0, experience=0, education=0, projects=100, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["projects"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(result["category_scores"]["projects"]["score"])

    def test_live_semantic_mode_does_not_score_unlinked_total_experience_years(self):
        criteria = ATSJobCriteria(
            minimum_experience_years=2,
            required_skills=[SkillRequirement(name="Python")],
        )
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Python Developer")])],
            experience=ExperienceEvidence(
                years=3,
                evidence=[quote("3 years of software development experience")],
                positions=[],
            ),
            semantic_assessments_required=True,
            relevance_assessments=[
                RequirementAssessment(
                    category="skills",
                    requirement="Python",
                    match_level="MATCH",
                    reason="The resume explicitly identifies Python development.",
                    evidence=[quote("Python Developer")],
                )
            ],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=50, experience=50, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(result["category_scores"]["experience"]["score"])
        self.assertIsNone(result["overall_score"])

    def test_live_semantic_mode_never_falls_back_to_literal_skill_matching(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Python")])
        evidence = CandidateEvidence(
            skills=[SkillEvidence(name="Python", evidence=[quote("Python developer")])],
            semantic_assessments_required=True,
            relevance_assessments=[],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=100, experience=0, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertIsNone(result["category_scores"]["skills"]["score"])
        self.assertEqual(result["category_scores"]["skills"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(result["overall_score"])

    def test_gemini_project_relevance_uses_semantics_and_partial_matches(self):
        excerpt = quote("Built FastAPI endpoints for an event booking service and documented the routes.")
        criteria = ATSJobCriteria(project_keywords=["Develop REST APIs"])
        evidence = CandidateEvidence(
            projects=[ProjectEvidence(
                title="Event Booking Service",
                summary="Implemented backend endpoints.",
                evidence=[excerpt],
            )],
            relevance_assessments=[RequirementAssessment(
                category="projects",
                requirement="Develop REST APIs",
                match_level="PARTIAL",
                subject="Event Booking Service",
                reason="The project demonstrates endpoint implementation, but the resume does not describe the full API design and testing scope.",
                evidence=[excerpt],
            )],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=0, experience=0, education=0, projects=100, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["projects"]["score"], 50.0)
        self.assertEqual(result["matched_project_requirements"], ["Develop REST APIs (partial)"])

    def test_gemini_semantically_relevant_internship_contributes_to_fresher_experience(self):
        role_excerpt = quote("Product Design Intern at Design Lab")
        work_excerpt = quote("Created user journey maps and low-fidelity interaction wireframes after usability sessions.")
        duration_excerpt = quote("Duration: 3 months")
        criteria = ATSJobCriteria(
            jd_role="ui_ux_designer_intern",
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
        )
        evidence = CandidateEvidence(
            experience=ExperienceEvidence(positions=[ExperienceRecord(
                role_title="Product Design Intern",
                experience_type="internship",
                company="Design Lab",
                evidence=[role_excerpt, work_excerpt, duration_excerpt],
            )]),
            relevance_assessments=[RequirementAssessment(
                category="experience",
                requirement="role_relevance",
                match_level="MATCH",
                subject="Product Design Intern",
                reason="The role includes user research and interaction design work relevant to the UI/UX internship.",
                evidence=[work_excerpt],
            )],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 100.0)

    def test_partial_relevance_contributes_half_credit_for_professional_experience_years(self):
        work_excerpt = quote("Implemented and maintained a subset of backend application modules.")
        criteria = ATSJobCriteria(
            minimum_experience_years=2,
            required_skills=[SkillRequirement(name="Python")],
        )
        evidence = CandidateEvidence(
            experience=ExperienceEvidence(positions=[ExperienceRecord(
                role_title="Backend Developer",
                experience_type="employment",
                company="Example Systems",
                start_date="2022-01",
                end_date="2023-12",
                evidence=[
                    quote("Backend Developer at Example Systems"),
                    quote("Jan 2022 - Dec 2023"),
                    work_excerpt,
                ],
            )]),
            relevance_assessments=[RequirementAssessment(
                category="experience",
                requirement="role_relevance",
                match_level="PARTIAL",
                subject="Backend Developer",
                reason="The candidate performed backend development, but the excerpt does not demonstrate the full range of target role responsibilities.",
                evidence=[work_excerpt],
            )],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertAlmostEqual(result["category_scores"]["experience"]["score"], 50.0, places=2)

    def test_partial_internship_relevance_contributes_half_experience_credit(self):
        work_excerpt = quote("Created user journey maps and interaction wireframes.")
        criteria = ATSJobCriteria(
            jd_role="ui_ux_designer_intern",
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
        )
        evidence = CandidateEvidence(
            experience=ExperienceEvidence(positions=[ExperienceRecord(
                role_title="Product Design Intern",
                experience_type="internship",
                evidence=[
                    quote("Product Design Intern at Design Lab"),
                    work_excerpt,
                    quote("Duration: 3 months"),
                ],
            )]),
            relevance_assessments=[RequirementAssessment(
                category="experience",
                requirement="role_relevance",
                match_level="PARTIAL",
                subject="Product Design Intern",
                reason="The candidate has some interaction design exposure, but the resume does not demonstrate the full role scope.",
                evidence=[work_excerpt],
            )],
        )
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 50.0)

    def test_missing_gemini_experience_assessment_is_pending_not_silently_irrelevant(self):
        criteria = ATSJobCriteria(
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
        )
        evidence = CandidateEvidence(experience=ExperienceEvidence(positions=[ExperienceRecord(
            role_title="Developer Intern",
            experience_type="internship",
            evidence=[quote("Developer Intern at Example Labs"), quote("Duration: 3 months")],
        )]), relevance_assessments=[
            RequirementAssessment(
                category="skills",
                requirement="Python",
                match_level="NO_MATCH",
                reason="No supporting evidence was found.",
            )
        ])
        result = calculate_ats_score(
            criteria,
            evidence,
            weights=ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0),
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "PENDING_EVIDENCE")
        self.assertIsNone(result["category_scores"]["experience"]["score"])

    def test_generic_database_requirement_matches_a_named_database_engine(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Database")])
        evidence = CandidateEvidence(skills=[
            SkillEvidence(name="MySQL", evidence=[quote("Database Technologies: MySQL")]),
        ])
        result = calculate_ats_score(
            criteria, evidence,
            weights=ATSWeights(skills=100, experience=0, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["skills"]["score"], 100.0)
        self.assertEqual(result["matched_skills"], ["Database"])

    def test_broad_web_development_requirement_needs_two_distinct_evidenced_skills(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="web development concepts")])
        one_signal = CandidateEvidence(skills=[
            SkillEvidence(name="HTML", evidence=[quote("Web Technologies: HTML")]),
        ])
        insufficient = calculate_ats_score(
            criteria, one_signal,
            weights=ATSWeights(skills=100, experience=0, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(insufficient["missing_skills"], ["web development concepts"])
        two_signals = CandidateEvidence(skills=[
            SkillEvidence(name="HTML", evidence=[quote("Web Technologies: HTML")]),
            SkillEvidence(name="CSS", evidence=[quote("Web Technologies: CSS")]),
            SkillEvidence(name="JavaScript", evidence=[quote("Web Technologies: JavaScript")]),
        ])
        sufficient = calculate_ats_score(
            criteria, two_signals,
            weights=ATSWeights(skills=100, experience=0, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(sufficient["category_scores"]["skills"]["score"], 100.0)
        self.assertEqual(sufficient["matched_skills"], ["web development concepts"])

    def test_react_remains_missing_when_resume_has_no_react_evidence(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="React.js")])
        evidence = CandidateEvidence(skills=[
            SkillEvidence(name="JavaScript", evidence=[quote("Web Technologies: HTML, CSS, JavaScript")]),
        ])
        result = calculate_ats_score(
            criteria, evidence,
            weights=ATSWeights(skills=100, experience=0, education=0, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["missing_skills"], ["React.js"])
        self.assertEqual(result["category_scores"]["skills"]["score"], 0.0)

    def test_nested_education_records_supply_evidence_when_summary_quotes_are_empty(self):
        criteria = ATSJobCriteria(
            minimum_education_level="Bachelor",
            relevant_education_fields=["Computer Science"],
        )
        evidence = CandidateEvidence(education=EducationEvidence(
            qualification="B.Tech",
            field_of_study=None,
            evidence=[],
            records=[
                EducationRecord(
                    qualification="B.Tech",
                    field_of_study="Computer Science",
                    institution="Example University",
                    graduation_year=2022,
                    evidence=[quote("B.Tech in Computer Science at Example University, 2022")],
                ),
            ],
        ))
        result = calculate_ats_score(
            criteria, evidence,
            weights=ATSWeights(skills=0, experience=0, education=100, projects=0, certifications=0, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["education"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["education"]["score"], 100.0)

    def test_certification_title_is_matched_when_issuer_is_appended(self):
        criteria = ATSJobCriteria(required_certifications=["Java Full Stack Development"])
        evidence = CandidateEvidence(certifications=[
            CertificationEvidence(
                name="Java Full Stack Development – Codenera Training Institute, Pune",
                evidence=[quote("Java Full Stack Development – Codenera Training Institute, Pune")],
            ),
        ])
        result = calculate_ats_score(
            criteria, evidence,
            weights=ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=100, location=0),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["certifications"]["score"], 100.0)
        self.assertEqual(result["matched_certifications"], ["Java Full Stack Development"])

    def test_location_city_matches_city_and_state_resume_format(self):
        criteria = ATSJobCriteria(allowed_locations=["Pune"])
        evidence = CandidateEvidence(location=LocationEvidence(
            location="Pune, Maharashtra",
            evidence=[quote("Pune, Maharashtra")],
        ))
        result = calculate_ats_score(
            criteria, evidence,
            weights=ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=0, location=100),
            thresholds=ATSThresholds(minimum_evidence_coverage=0),
        )
        self.assertEqual(result["category_scores"]["location"]["score"], 100.0)

    def test_review_required_explanation_reports_threshold_and_unscored_categories(self):
        criteria = ATSJobCriteria(
            required_skills=[
                SkillRequirement(name="Java"),
                SkillRequirement(name="Spring Boot"),
                SkillRequirement(name="React.js"),
            ],
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        evidence = CandidateEvidence(
            skills=[
                SkillEvidence(name="Core Java", evidence=[quote("Core Java")]),
                SkillEvidence(name="Spring Boot", evidence=[quote("Spring Boot")]),
            ],
            location=LocationEvidence(location="Pune, Maharashtra", evidence=[quote("Pune, Maharashtra")]),
        )
        weights = ATSWeights(skills=90, experience=0, education=0, projects=0, certifications=0, location=10)
        result = calculate_ats_score(criteria, evidence, weights, ATSThresholds())
        self.assertEqual(result["screening_status"], "REVIEW_REQUIRED")
        self.assertIn("below the strong-match threshold", result["explanation"])
        self.assertIn("React.js", result["explanation"])
        self.assertIn("Education", result["explanation"])
        self.assertIn("Location", result["explanation"])

    def test_result_identity_changes_when_scoring_inputs_change(self):
        config = {"weights": ATSWeights().model_dump(), "thresholds": ATSThresholds().model_dump(), "criteria": ATSJobCriteria(required_skills=[SkillRequirement(name="Python")], jd_role="java_developer_intern").model_dump()}
        fingerprint = configuration_fingerprint(config)
        base = dict(application_id=1, resume_fingerprint="a" * 64, jd_role="java_developer_intern", jd_version_number=1, jd_content_sha256="b" * 64, scoring_version="2.3.0", config_version=1, config_fingerprint=fingerprint)
        identity = build_result_identity(**base)
        changed = build_result_identity(**{**base, "config_version": 2})
        self.assertNotEqual(identity, changed)



    def test_relevant_internship_dates_count_as_experience_for_fresher_roles(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_experience_years=0,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Java Developer Intern", company="Example Labs",
                start_date="Jan 2025", end_date="Jun 2025",
                summary="Built Java REST APIs during the internship.",
                evidence=[quote("Java Developer Intern at Example Labs from Jan 2025 to Jun 2025; built Java REST APIs.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence, weights, thresholds=ATSThresholds(minimum_evidence_coverage=0))
        experience = result["category_scores"]["experience"]
        self.assertEqual(experience["evidence_status"], "SCORED")
        self.assertEqual(experience["score"], 100.0)
        self.assertIn("internship", experience["explanation"].lower())

    def test_unrelated_internship_does_not_inflate_role_relevant_experience(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern", required_skills=[SkillRequirement(name="Java")],
            minimum_experience_years=0,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Marketing Intern", company="MarketCo",
                start_date="Jan 2025", end_date="Jun 2025",
                summary="Supported marketing campaigns.",
                evidence=[quote("Marketing Intern at MarketCo from Jan 2025 to Jun 2025.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 0.0)
        self.assertIn("none matched", result["category_scores"]["experience"]["explanation"].lower())

    def test_overlapping_relevant_internships_are_not_double_counted(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern", required_skills=[SkillRequirement(name="Java")],
            minimum_experience_years=1,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[
                ExperienceRecord(
                    role_title="Java Developer Intern", company="Example Labs",
                    start_date="Jan 2025", end_date="Jun 2025", summary="Built Java APIs.",
                    evidence=[quote("Java Developer Intern at Example Labs from Jan 2025 to Jun 2025; built Java APIs.")],
                ),
                ExperienceRecord(
                    role_title="Backend Engineering Intern", company="Another Labs",
                    start_date="May 2025", end_date="Aug 2025", summary="Built Java backend services.",
                    evidence=[quote("Backend Engineering Intern at Another Labs from May 2025 to Aug 2025; built Java backend services.")],
                ),
            ],
        ))
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["experience"]["score"], 66.67)
        self.assertIn("counted once", result["category_scores"]["experience"]["explanation"])

    def test_empty_experience_history_is_scored_zero_for_fresher_profiles(self):
        criteria = ATSJobCriteria(minimum_experience_years=0)
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        result = calculate_ats_score(
            criteria,
            CandidateEvidence(experience=ExperienceEvidence(years=None, evidence=[], positions=[])),
            weights,
        )
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 0.0)

    def test_experience_dates_must_be_supported_by_role_excerpts(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern", required_skills=[SkillRequirement(name="Java")],
            minimum_experience_years=0,
        )
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Java Developer Intern", company="Example Labs",
                start_date="Jan 2025", end_date="Jun 2025", summary="Built Java APIs.",
                evidence=[quote("Java Developer Intern at Example Labs from Feb 2025 to Jun 2025; built Java APIs.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "INVALID_EVIDENCE")
        self.assertIsNone(result["category_scores"]["experience"]["score"])

    def test_fresher_zero_year_target_accepts_month_based_approved_jd(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_experience_years=0,
        )
        validated = validate_criteria_against_jd(
            criteria,
            "Java Developer Intern. Experience: 0–6 Months. Required skill: Java.",
        )
        self.assertEqual(validated.minimum_experience_years, 0)

    def test_location_city_matches_configured_city_and_state(self):
        criteria = ATSJobCriteria(allowed_locations=["Hyderabad, Telangana"])
        evidence = CandidateEvidence(location=LocationEvidence(
            location="Hyderabad",
            evidence=[quote("Current location: Hyderabad.")],
        ))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["location"]["score"], 100.0)

    def test_month_target_counts_cited_internship_date_ranges(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
            experience_required=False,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Java Developer Intern",
                experience_type="internship",
                company="Example Labs",
                start_date="May 2025",
                end_date="Aug 2025",
                summary="Built Java REST APIs.",
                evidence=[quote("Java Developer Intern at Example Labs from May 2025 to Aug 2025; built Java REST APIs.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence, weights)
        experience = result["category_scores"]["experience"]
        self.assertEqual(experience["evidence_status"], "SCORED")
        self.assertEqual(experience["score"], 100.0)
        self.assertIn("4 months", experience["explanation"])

    def test_month_target_merges_overlapping_internship_date_ranges(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=9,
            counted_experience_types=["internship"],
            experience_required=True,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[
                ExperienceRecord(
                    role_title="Java Developer Intern", experience_type="internship",
                    company="Example Labs", start_date="Jan 2025", end_date="Jun 2025",
                    summary="Built Java APIs.",
                    evidence=[quote("Java Developer Intern at Example Labs from Jan 2025 to Jun 2025; built Java APIs.")],
                ),
                ExperienceRecord(
                    role_title="Backend Engineering Intern", experience_type="internship",
                    company="Another Labs", start_date="May 2025", end_date="Aug 2025",
                    summary="Built Java backend services.",
                    evidence=[quote("Backend Engineering Intern at Another Labs from May 2025 to Aug 2025; built Java backend services.")],
                ),
            ],
        ))
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["experience"]["score"], 88.89)
        self.assertIn("counted once", result["category_scores"]["experience"]["explanation"])

    def test_unrelated_internship_is_excluded_for_optional_fresher_experience(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
            experience_required=False,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Marketing Intern", experience_type="internship",
                company="MarketCo", start_date="Jan 2025", end_date="Jun 2025",
                summary="Supported marketing campaigns.",
                evidence=[quote("Marketing Intern at MarketCo from Jan 2025 to Jun 2025; supported marketing campaigns.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["experience"]["weight"], 100)
        self.assertEqual(result["applicable_weight_pct"], 100.0)
        self.assertEqual(result["overall_score"], 0.0)

    def test_unsupported_month_level_practical_experience_dates_are_invalid(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Java")],
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
            experience_required=True,
        )
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Java Developer Intern", experience_type="internship",
                company="Example Labs", start_date="May 2025", end_date="Aug 2025",
                summary="Built Java REST APIs.",
                evidence=[quote("Java Developer Intern at Example Labs from Jun 2025 to Aug 2025; built Java REST APIs.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "INVALID_EVIDENCE")
        self.assertIsNone(result["category_scores"]["experience"]["score"])



    def test_practical_experience_relevance_uses_project_and_role_family_terms(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            project_keywords=["REST API"],
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
            experience_required=True,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Java Developer Intern",
                experience_type="internship",
                company="Example Labs",
                start_date="May 2025",
                end_date="Aug 2025",
                summary="Built Java REST APIs.",
                evidence=[quote("Java Developer Intern at Example Labs from May 2025 to Aug 2025; built Java REST APIs.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence, weights)
        experience = result["category_scores"]["experience"]
        self.assertEqual(experience["evidence_status"], "SCORED")
        self.assertEqual(experience["score"], 100.0)


    def test_practical_experience_relevance_uses_project_and_role_family_terms(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            project_keywords=["REST API"],
            minimum_relevant_experience_months=3,
            counted_experience_types=["internship"],
            experience_required=True,
        )
        weights = ATSWeights(skills=0, experience=100, education=0, projects=0, certifications=0, location=0)
        evidence = CandidateEvidence(experience=ExperienceEvidence(
            years=None, evidence=[],
            positions=[ExperienceRecord(
                role_title="Java Developer Intern",
                experience_type="internship",
                company="Example Labs",
                start_date="May 2025",
                end_date="Aug 2025",
                summary="Built Java REST APIs.",
                evidence=[quote("Java Developer Intern at Example Labs from May 2025 to Aug 2025; built Java REST APIs.")],
            )],
        ))
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "SCORED")
        self.assertEqual(result["category_scores"]["experience"]["score"], 100.0)

    def test_result_identity_changes_when_candidate_work_preferences_change(self):
        config = {
            "weights": ATSWeights().model_dump(),
            "thresholds": ATSThresholds().model_dump(),
            "criteria": ATSJobCriteria(
                required_skills=[SkillRequirement(name="Python")],
                jd_role="java_developer",
            ).model_dump(),
        }
        base = dict(
            application_id=22,
            resume_fingerprint="c" * 64,
            jd_role="java_developer",
            jd_version_number=2,
            jd_content_sha256="d" * 64,
            scoring_version="2.3.0",
            config_version=4,
            config_fingerprint=configuration_fingerprint(config),
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Pune, Maharashtra",
                willing_to_relocate=False,
                preferred_locations=[],
            ),
        )
        original = build_result_identity(**base)
        changed = build_result_identity(**{
            **base,
            "candidate_work_preferences": CandidateWorkPreferences(
                current_location="Pune, Maharashtra",
                willing_to_relocate=True,
                preferred_locations=["Hyderabad"],
            ),
        })
        self.assertNotEqual(original, changed)



    def test_invalid_quote_downgrades_only_its_requirement_and_preserves_valid_peer(self):
        resume = "Built Python APIs for reporting."
        response = {
            "candidate_evidence": {
                "skills": [
                    {"name": "Python", "evidence": [{"source": "Resume", "text": "Built Python APIs for reporting.", "page": None, "section": "Experience"}]},
                    {"name": "Java", "evidence": [{"source": "Resume", "text": "Invented Java production work.", "page": None, "section": "Experience"}]},
                ],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [
                    {"requirement": "Python", "status": "MATCH", "rationale": "Supported by the resume.", "evidence": [{"source": "Resume", "text": "Built Python APIs for reporting.", "page": None, "section": "Experience"}]},
                    {"requirement": "Java", "status": "MATCH", "rationale": "Claimed Java experience.", "evidence": [{"source": "Resume", "text": "Invented Java production work.", "page": None, "section": "Experience"}]},
                ],
                "projects": [],
                "certifications": [],
            },
        }

        parsed = parse_evidence_response(json.dumps(response), resume)

        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual([item.name for item in parsed["candidate_evidence"].skills], ["Python"])
        assessments = parsed["job_fit_assessment"].skills
        self.assertEqual(assessments[0].status, "MATCH")
        self.assertEqual(assessments[1].status, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(assessments[1].evidence, [])
        self.assertTrue(any(
            item["requirement"] == "Java"
            and item["reason_code"] == "QUOTE_NOT_FOUND_IN_RESUME"
            and item["action"] == "QUOTE_DROPPED"
            for item in parsed["evidence_validation_diagnostics"]
        ))

        criteria = ATSJobCriteria(required_skills=[
            SkillRequirement(name="Python"),
            SkillRequirement(name="Java"),
        ])
        weights = ATSWeights(
            skills=100, experience=0, education=0,
            projects=0, certifications=0, location=0,
        )
        result = calculate_ats_score(
            criteria,
            parsed["candidate_evidence"],
            weights,
            job_fit_assessment=parsed["job_fit_assessment"],
        )
        self.assertEqual(result["category_scores"]["skills"]["verified_weight_pct"], 50.0)
        self.assertEqual(result["coverage_weight_pct"], 50.0)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["screening_status"], "MANUAL_REVIEW")

    def test_mixed_valid_and_invalid_quotes_keep_the_valid_citation(self):
        resume = "Built Python APIs for reporting."
        response = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [
                        {"source": "Resume", "text": "Built Python APIs for reporting.", "page": None, "section": "Experience"},
                        {"source": "Candidate profile", "text": "Built Python APIs for reporting.", "page": None, "section": "Summary"},
                    ],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "Python API development is demonstrated.",
                    "evidence": [
                        {"source": "Resume", "text": "Built Python APIs for reporting.", "page": None, "section": "Experience"},
                        {"source": "CV", "text": "Built Python APIs for reporting.", "page": None, "section": "Summary"},
                    ],
                }],
                "projects": [],
                "certifications": [],
            },
        }

        parsed = parse_evidence_response(json.dumps(response), resume)

        self.assertEqual(parsed["invalid_categories"], [])
        self.assertEqual(len(parsed["candidate_evidence"].skills[0].evidence), 1)
        self.assertEqual(len(parsed["job_fit_assessment"].skills[0].evidence), 1)
        self.assertEqual(parsed["job_fit_assessment"].skills[0].status, "MATCH")
        self.assertTrue(any(
            item["reason_code"] == "SOURCE_NOT_RESUME"
            for item in parsed["evidence_validation_diagnostics"]
        ))
        self.assertTrue(all("text" not in item for item in parsed["evidence_validation_diagnostics"]))

    def test_pdf_page_mismatch_recovers_unique_quote_and_preserves_valid_peer(self):
        resume = "Built Python APIs.\n\nBuilt Java microservices."
        pages = ["Built Python APIs.", "Built Java microservices."]
        response = {
            "candidate_evidence": {
                "skills": [
                    {"name": "Python", "evidence": [{"source": "Resume", "text": "Built Python APIs.", "page": 2, "section": "Skills"}]},
                    {"name": "Java", "evidence": [{"source": "Resume", "text": "Built Java microservices.", "page": 2, "section": "Projects"}]},
                ],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [
                    {"requirement": "Python", "status": "MATCH", "rationale": "Python APIs are present.", "evidence": [{"source": "Resume", "text": "Built Python APIs.", "page": 2, "section": "Skills"}]},
                    {"requirement": "Java", "status": "MATCH", "rationale": "Java microservices are present.", "evidence": [{"source": "Resume", "text": "Built Java microservices.", "page": 2, "section": "Projects"}]},
                ],
                "projects": [],
                "certifications": [],
            },
        }

        parsed = parse_evidence_response(json.dumps(response), resume, resume_pages=pages)

        self.assertEqual(parsed["job_fit_assessment"].skills[0].status, "MATCH")
        self.assertEqual(parsed["job_fit_assessment"].skills[1].status, "MATCH")
        self.assertEqual(parsed["job_fit_assessment"].skills[0].evidence[0].page, 1)
        self.assertEqual(len(parsed["job_fit_assessment"].skills[1].evidence), 1)
        self.assertTrue(any(
            item["reason_code"] == "PDF_PAGE_CITATION_RECOVERED"
            and item["requirement"] == "Python"
            and item["action"] == "PAGE_CITATION_CORRECTED"
            for item in parsed["evidence_validation_diagnostics"]
        ))

    def test_pdf_missing_page_is_recovered_and_non_positive_evidence_is_dropped(self):
        resume = "Built Python APIs. Built Java applications."
        response = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Resume",
                        "text": "Built Python APIs.",
                        "page": None,
                        "section": "Experience",
                    }],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [
                    {
                        "requirement": "Python",
                        "status": "MATCH",
                        "rationale": "Python API work is stated.",
                        "evidence": [{
                            "source": "Resume",
                            "text": "Built Python APIs.",
                            "page": None,
                            "section": "Experience",
                        }],
                    },
                    {
                        "requirement": "Java",
                        "status": "NO_MATCH",
                        "rationale": "No qualifying Java evidence is assessed.",
                        "evidence": [{
                            "source": "Resume",
                            "text": "Built Java applications.",
                            "page": 1,
                            "section": "Projects",
                        }],
                    },
                ],
                "projects": [],
                "certifications": [],
            },
        }

        parsed = parse_evidence_response(
            json.dumps(response),
            resume,
            resume_pages=["Built Python APIs. Built Java applications."],
        )

        assessments = parsed["job_fit_assessment"].skills
        self.assertEqual(assessments[0].status, "MATCH")
        self.assertEqual(assessments[0].evidence[0].page, 1)
        self.assertEqual(assessments[1].status, "NO_MATCH")
        self.assertEqual(assessments[1].evidence, [])
        reason_codes = {
            item["reason_code"]
            for item in parsed["evidence_validation_diagnostics"]
        }
        self.assertIn("PDF_PAGE_CITATION_RECOVERED", reason_codes)
        self.assertIn("UNEXPECTED_EVIDENCE_FOR_NON_POSITIVE_ASSESSMENT", reason_codes)

    def test_docx_citations_cannot_claim_unstable_physical_page_numbers(self):
        resume = "Built Python APIs."
        response = {
            "candidate_evidence": {
                "skills": [{
                    "name": "Python",
                    "evidence": [{
                        "source": "Resume",
                        "text": "Built Python APIs.",
                        "page": 1,
                        "section": "Experience",
                    }],
                }],
                "experience": None,
                "education": None,
                "projects": [],
                "certifications": [],
                "location": None,
            },
            "job_fit_assessment": {
                "skills": [{
                    "requirement": "Python",
                    "status": "MATCH",
                    "rationale": "Python API work is stated.",
                    "evidence": [{
                        "source": "Resume",
                        "text": "Built Python APIs.",
                        "page": 1,
                        "section": "Experience",
                    }],
                }],
                "projects": [],
                "certifications": [],
            },
        }

        parsed = parse_evidence_response(
            json.dumps(response),
            resume,
            resume_pages=[],
        )

        self.assertEqual(
            parsed["job_fit_assessment"].skills[0].status,
            "INSUFFICIENT_EVIDENCE",
        )
        self.assertTrue(any(
            item["reason_code"] == "PAGE_NOT_ALLOWED_FOR_DOCX"
            for item in parsed["evidence_validation_diagnostics"]
        ))

if __name__ == "__main":
    unittest.main()
