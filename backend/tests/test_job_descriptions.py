import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class TestJobDescriptionFiles(unittest.TestCase):
    def test_ai_tester_file_contains_only_ai_tester_job(self):
        path = ROOT / "backend" / "job_description_ai_tester.txt"
        content = path.read_text(encoding="utf-8")

        self.assertEqual(content.count("# Job Title:"), 1)
        self.assertIn("# Job Title: AI Tester Intern", content)
        self.assertNotIn("# Job Title: Manual & Automation Testing Intern", content)

    def test_all_seeded_job_descriptions_are_non_empty(self):
        paths = (
            ROOT / "backend" / "job_description.txt",
            ROOT / "backend" / "job_description_ai_tester.txt",
            ROOT / "backend" / "job_description_devops.txt",
        )
        for path in paths:
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file())
                self.assertTrue(path.read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    unittest.main()
