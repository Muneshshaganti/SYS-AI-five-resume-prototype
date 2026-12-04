import unittest

from response_validator import validate_screening_result


def valid_result():
    return {
        "candidate_evidence": {
            "skills": [], "experience": None, "education": None,
            "projects": [], "certifications": [], "location": None,
        },
        "evidence_based_reasoning": "Extraction completed using the resume text.",
    }


class TestResponseValidator(unittest.TestCase):
    def test_accepts_valid_result(self):
        result = valid_result()
        self.assertEqual(validate_screening_result(result), result)

    def test_rejects_missing_required_field(self):
        result = valid_result()
        del result["evidence_based_reasoning"]
        with self.assertRaisesRegex(ValueError, "Legacy or unexpected"):
            validate_screening_result(result)

    def test_rejects_legacy_model_score_payload(self):
        result = valid_result()
        result["match_score_0_to_100"] = 85
        with self.assertRaisesRegex(ValueError, "Legacy or unexpected"):
            validate_screening_result(result)

    def test_rejects_unexpected_category_score_field(self):
        result = valid_result()
        result["score"] = 90
        with self.assertRaisesRegex(ValueError, "Legacy or unexpected"):
            validate_screening_result(result)

    def test_rejects_missing_candidate_evidence_fields(self):
        result = valid_result()
        del result["candidate_evidence"]["location"]
        with self.assertRaisesRegex(ValueError, "six candidate evidence categories"):
            validate_screening_result(result)

    def test_rejects_empty_reasoning(self):
        result = valid_result()
        result["evidence_based_reasoning"] = " "
        with self.assertRaisesRegex(ValueError, "non-empty string"):
            validate_screening_result(result)

    def test_rejects_non_object_response(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            validate_screening_result(["not", "an", "object"])


if __name__ == "__main__":
    unittest.main()
