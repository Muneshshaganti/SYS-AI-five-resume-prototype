import unittest

from scripts.apply_fresher_ats_profile import (
    COUNTED_EXPERIENCE_TYPES,
    FRESHER_WEIGHTS,
    build_fresher_payload,
    infer_java_jd_role,
)


class FresherATSProfileRepairTests(unittest.TestCase):
    def setUp(self):
        self.current_config = {
            "weights": {
                "skills": 90,
                "experience": 0,
                "education": 0,
                "projects": 0,
                "certifications": 0,
                "location": 10,
            },
            "thresholds": {
                "minimum_score": 60,
                "strong_match_score": 80,
                "minimum_evidence_coverage": 80,
            },
            "criteria": {
                "jd_role": "java_developer_intern",
                "required_skills": [
                    {"name": "Java", "aliases": [], "importance": 5},
                ],
                "minimum_experience_years": None,
                "minimum_relevant_experience_months": None,
                "experience_required": False,
                "counted_experience_types": [],
                "minimum_education_level": "B.Tech",
                "relevant_education_fields": ["Computer Science"],
                "project_keywords": ["REST API"],
                "required_certifications": ["AWS Certified Developer"],
                "location": "Hyderabad",
                "allowed_locations": ["Hyderabad"],
                "remote_allowed": False,
            },
        }
        self.approved_jd = {
            "role": "java_developer",
            "status": "approved",
            "version_number": "4",
            "content": (
                "Java Developer role. Required skill Java. "
                "Minimum 3 months relevant practical experience through "
                "internships, apprenticeships, trainee roles or other "
                "hands-on work. Minimum qualification B.Tech. "
                "Relevant education field Computer Science. "
                "Project requirement REST API. "
                "Required certification AWS Certified Developer. "
                "Work location Hyderabad."
            ),
        }

    def test_non_intern_java_developer_uses_general_jd_role(self):
        self.assertEqual(
            infer_java_jd_role("Java developer", "full_time"),
            "java_developer",
        )

    def test_internship_java_developer_uses_intern_jd_role(self):
        self.assertEqual(
            infer_java_jd_role("Java Developer", "internship"),
            "java_developer_intern",
        )

    def test_repair_changes_legacy_weights_and_practical_experience(self):
        payload = build_fresher_payload(
            job_title="Java developer",
            employment_type="full_time",
            job_location="Hyderabad",
            current_config=self.current_config,
            approved_jd=self.approved_jd,
        )

        self.assertEqual(payload["recruitment_profile"], "fresher_internship")
        self.assertEqual(payload["weights"], FRESHER_WEIGHTS)
        self.assertEqual(payload["weights"]["certifications"], 10.0)
        self.assertEqual(sum(payload["weights"].values()), 100.0)
        self.assertEqual(
            payload["criteria"]["jd_role"],
            "java_developer",
        )
        self.assertEqual(
            payload["criteria"]["minimum_relevant_experience_months"],
            3,
        )
        self.assertFalse(payload["criteria"]["experience_required"])
        self.assertEqual(
            payload["criteria"]["counted_experience_types"],
            COUNTED_EXPERIENCE_TYPES,
        )
        self.assertEqual(payload["criteria"]["allowed_locations"], ["Hyderabad"])

    def test_repair_rejects_wrong_approved_jd_role(self):
        wrong_jd = {**self.approved_jd, "role": "java_developer_intern"}
        with self.assertRaisesRegex(ValueError, "requires 'java_developer'"):
            build_fresher_payload(
                job_title="Java developer",
                employment_type="full_time",
                job_location="Hyderabad",
                current_config=self.current_config,
                approved_jd=wrong_jd,
            )

    def test_repair_preserves_fresher_location_weight_for_remote_job(self):
        remote_config = {
            **self.current_config,
            "criteria": {
                **self.current_config["criteria"],
                "remote_allowed": True,
                "location": "India",
                "allowed_locations": ["India"],
            },
        }
        remote_jd = {
            **self.approved_jd,
            "content": self.approved_jd["content"] + " Remote work is available to candidates located in India.",
        }
        payload = build_fresher_payload(
            job_title="Java developer",
            employment_type="remote",
            job_location=None,
            current_config=remote_config,
            approved_jd=remote_jd,
        )
        self.assertTrue(payload["criteria"]["remote_allowed"])
        self.assertEqual(payload["criteria"]["allowed_locations"], ["India"])
        self.assertEqual(payload["weights"]["location"], 10.0)

    def test_repair_rejects_missing_location(self):
        config = {
            **self.current_config,
            "criteria": {
                **self.current_config["criteria"],
                "location": None,
                "allowed_locations": [],
            },
        }
        with self.assertRaisesRegex(ValueError, "No eligible work region"):
            build_fresher_payload(
                job_title="Java developer",
                employment_type="full_time",
                job_location=None,
                current_config=config,
                approved_jd=self.approved_jd,
            )


if __name__ == "__main__":
    unittest.main()
