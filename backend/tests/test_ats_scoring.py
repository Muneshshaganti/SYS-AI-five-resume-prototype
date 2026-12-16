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
)
from app.services.ats_scoring import (
    build_result_identity,
    calculate_ats_score,
    configuration_fingerprint,
    is_hr_approved_config,
    validate_criteria_against_jd,
    validate_weighted_criteria_defined,
)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ats_scoring_core import parse_evidence_response


def quote(text):
    return EvidenceQuote(source="Resume", text=text)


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

    def test_optional_fresher_experience_is_excluded_not_scored_zero(self):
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
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "NOT_APPLICABLE")
        self.assertIsNone(result["category_scores"]["experience"]["score"])
        self.assertEqual(result["applicable_weight_pct"], 85.0)
        self.assertEqual(result["overall_score"], 100.0)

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
        self.assertEqual(willing["category_scores"]["location"]["score"], 100.0)
        self.assertEqual(not_willing["category_scores"]["location"]["score"], 0.0)

    def test_preferred_location_can_match_job_location(self):
        criteria = ATSJobCriteria(allowed_locations=["Hyderabad"])
        weights = ATSWeights(skills=0, experience=0, education=0, projects=0, certifications=0, location=100)
        result = calculate_ats_score(
            criteria, CandidateEvidence(), weights,
            candidate_work_preferences=CandidateWorkPreferences(
                current_location="Pune",
                willing_to_relocate=False,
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
            education=20,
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
        result = calculate_ats_score(
            criteria,
            evidence,
            weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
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
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["projects"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["projects"]["evidence_status"], "SCORED")
        self.assertEqual(result["overall_score"], 80.0)

    def test_weighted_project_scoring_requires_project_keywords_or_required_skills(self):
        criteria = ATSJobCriteria()
        weights = ATSWeights(
            skills=0, experience=0, education=0, projects=100, certifications=0, location=0,
        )
        with self.assertRaisesRegex(ValueError, "Projects has 100% weight"):
            validate_weighted_criteria_defined(criteria, weights)
    def test_unmatched_projects_score_zero_and_unconfigured_certifications_are_excluded(self):
        criteria = ATSJobCriteria(
            required_skills=[SkillRequirement(name="Figma")],
            minimum_education_level="Bachelor",
            allowed_locations=["Hyderabad"],
        )
        weights = ATSWeights(
            skills=40,
            experience=0,
            education=20,
            projects=10,
            certifications=10,
            location=20,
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
        self.assertEqual(result["applicable_weight_pct"], 90.0)
        self.assertAlmostEqual(result["overall_score"], 88.89, places=2)
    def test_project_extraction_pending_withholds_score_and_unconfigured_certifications_are_excluded(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Figma")])
        weights = ATSWeights(
            skills=80,
            experience=0,
            education=0,
            projects=10,
            certifications=10,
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
        self.assertAlmostEqual(result["coverage_weight_pct"], 88.89, places=2)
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
        result = calculate_ats_score(criteria, evidence, thresholds=ATSThresholds(minimum_evidence_coverage=0))
        self.assertEqual(result["category_scores"]["projects"]["score"], 100)
        self.assertEqual(result["category_scores"]["certifications"]["score"], 100)
        self.assertEqual(result["category_scores"]["location"]["score"], 100)

    def test_remote_location_is_not_applicable_and_denominator_is_normalized(self):
        criteria = ATSJobCriteria(required_skills=[SkillRequirement(name="Python")], remote_allowed=True)
        weights = ATSWeights(
            skills=95, experience=0, education=0, projects=0,
            certifications=0, location=5,
        )
        evidence = CandidateEvidence(skills=[SkillEvidence(name="Python", evidence=[quote("Python development")])])
        result = calculate_ats_score(criteria, evidence, weights)
        self.assertEqual(result["category_scores"]["location"]["evidence_status"], "NOT_APPLICABLE")
        self.assertEqual(result["category_scores"]["location"]["weight"], 5)
        self.assertEqual(result["applicable_weight_pct"], 95)
        self.assertEqual(result["coverage_weight_pct"], 100)
        self.assertEqual(result["overall_score"], 100)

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

        result = calculate_ats_score(
            criteria,
            evidence,
            weights,
            thresholds=ATSThresholds(minimum_evidence_coverage=80),
            invalid_categories=["education"],
        )

        self.assertAlmostEqual(result["coverage_weight_pct"], 84.21, places=2)
        self.assertEqual(result["applicable_weight_pct"], 95.0)
        self.assertEqual(result["assessed_weight_pct"], 80.0)
        self.assertEqual(result["category_scores"]["education"]["evidence_status"], "INVALID_EVIDENCE")
        self.assertIsNone(result["category_scores"]["education"]["score"])
        self.assertEqual(result["category_scores"]["skills"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["projects"]["score"], 0.0)
        self.assertEqual(result["category_scores"]["certifications"]["evidence_status"], "NOT_APPLICABLE")
        self.assertIsNone(result["category_scores"]["certifications"]["score"])
        self.assertEqual(result["category_scores"]["location"]["score"], 100.0)
        self.assertAlmostEqual(result["overall_score"], 12.5, places=2)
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
        self.assertIn("provisional score is withheld", result["explanation"])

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
        self.assertEqual(invalid["invalid_categories"], ["education"])
        self.assertIsNone(invalid["candidate_evidence"].education)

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
        with self.assertRaisesRegex(ValueError, "may return"):
            parse_evidence_response(json.dumps(response), "A long enough resume source text.")

    def test_free_form_model_reasoning_is_rejected(self):
        response = {
            "candidate_evidence": {"skills": [], "experience": None, "education": None, "projects": [], "certifications": [], "location": None, "relevance_assessments": []},
            "evidence_based_reasoning": "The candidate looks promising.",
        }
        with self.assertRaisesRegex(ValueError, "candidate_evidence only"):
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
            education=20,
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

    def test_other_positive_weights_still_require_explicit_criteria(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer",
            required_skills=[SkillRequirement(name="Python")],
        )
        with self.assertRaisesRegex(ValueError, "Experience has 25% weight"):
            validate_weighted_criteria_defined(criteria, ATSWeights())

        skills_only = ATSWeights(
            skills=100, experience=0, education=0, projects=0,
            certifications=0, location=0,
        )
        validated = validate_weighted_criteria_defined(criteria, skills_only)
        self.assertEqual(validated.required_skills[0].name, "Python")

    def test_remote_role_must_not_allocate_positive_weight_to_location(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer",
            required_skills=[SkillRequirement(name="Python")],
            remote_allowed=True,
        )
        weights = ATSWeights(
            skills=95, experience=0, education=0, projects=0,
            certifications=0, location=5,
        )
        with self.assertRaisesRegex(ValueError, "remote roles"):
            validate_weighted_criteria_defined(criteria, weights)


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

    def test_remote_location_is_not_required_in_approved_jd(self):
        criteria = ATSJobCriteria(
            jd_role="java_developer_intern",
            required_skills=[SkillRequirement(name="Python")],
            location="Hyderabad",
            allowed_locations=["Hyderabad"],
            remote_allowed=True,
        )
        validate_criteria_against_jd(criteria, "Java Developer role requiring Python experience. Remote role.")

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
        self.assertEqual(result["category_scores"]["experience"]["evidence_status"], "NOT_APPLICABLE")
        self.assertIsNone(result["category_scores"]["experience"]["score"])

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

if __name__ == "__main":
    unittest.main()
