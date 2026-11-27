import unittest

from response_validator import validate_screening_result


def valid_result():
    return {
        "match_score_0_to_100": 85,
        "matched_skills": ["Python", "API testing"],
        "missing_or_weak_skills": ["Performance testing"],
        "relevant_experience": "Relevant internship experience.",
        "evidence_based_reasoning": "The resume supports several required skills.",
        "recommendation": "Shortlist for human review",
    }


class TestResponseValidator(unittest.TestCase):
    def test_accepts_valid_result(self):
        result = valid_result()
        self.assertEqual(validate_screening_result(result), result)

    def test_accepts_score_boundaries(self):
        for score in (0, 100):
            with self.subTest(score=score):
                result = valid_result()
                result["match_score_0_to_100"] = score
                self.assertEqual(
                    validate_screening_result(result)["match_score_0_to_100"],
                    score,
                )

    def test_rejects_missing_required_field(self):
        result = valid_result()
        del result["evidence_based_reasoning"]
        with self.assertRaisesRegex(ValueError, "missing required fields"):
            validate_screening_result(result)

    def test_rejects_out_of_range_score(self):
        for score in (-1, 101):
            with self.subTest(score=score):
                result = valid_result()
                result["match_score_0_to_100"] = score
                with self.assertRaisesRegex(ValueError, "between 0 and 100"):
                    validate_screening_result(result)

    def test_rejects_string_score(self):
        result = valid_result()
        result["match_score_0_to_100"] = "85"
        with self.assertRaisesRegex(ValueError, "must be a number"):
            validate_screening_result(result)

    def test_rejects_boolean_score(self):
        result = valid_result()
        result["match_score_0_to_100"] = True
        with self.assertRaisesRegex(ValueError, "must be a number"):
            validate_screening_result(result)

    def test_rejects_non_finite_scores(self):
        for score in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(score=score):
                result = valid_result()
                result["match_score_0_to_100"] = score
                with self.assertRaisesRegex(ValueError, "finite number"):
                    validate_screening_result(result)

    def test_rejects_unsupported_recommendation(self):
        result = valid_result()
        result["recommendation"] = "Hire immediately"
        with self.assertRaisesRegex(ValueError, "supported screening outcomes"):
            validate_screening_result(result)

    def test_rejects_non_array_skills(self):
        result = valid_result()
        result["matched_skills"] = "Python"
        with self.assertRaisesRegex(ValueError, "must be a JSON array"):
            validate_screening_result(result)

    def test_rejects_non_string_skill_items(self):
        result = valid_result()
        result["matched_skills"] = ["Python", 123]
        with self.assertRaisesRegex(ValueError, "must be a string"):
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
