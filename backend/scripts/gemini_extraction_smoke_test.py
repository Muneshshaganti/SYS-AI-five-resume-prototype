"""Call Gemini with the production ATS prompt and verify all six evidence categories.

Use only the synthetic resume below. This script sends its text to Gemini but
does not upload a resume, write to AWS, or create an ATS screening result.

    cd backend
    source .venv/bin/activate
    python scripts/gemini_extraction_smoke_test.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from app.schemas.ats import ATSJobCriteria, SkillRequirement  # noqa: E402
from lambda_function import (  # noqa: E402
    _result_schema,
    build_evidence_extraction_prompt,
    get_gemini_client,
    parse_response,
)


SYNTHETIC_RESUME = """
Candidate Profile
Location: Hyderabad, Telangana.

Technical Skills
Python, FastAPI, PostgreSQL, Docker, AWS Lambda, Amazon S3, LangChain.

Professional Experience
Python Developer at Example Systems from January 2022 to December 2024.
Three years of full-time experience building Python REST APIs and backend services.
Responsibilities included API development, PostgreSQL integration, and Docker deployments.

Education
B.Tech in Computer Science and Engineering from Example Institute of Technology.
Graduation year: 2021.

Projects
Project: Resume Intelligence Platform.
Built a resume parsing and candidate screening platform using Python, FastAPI,
PostgreSQL, and retrieval-augmented generation.

Certifications
Certification earned: AWS Certified Developer - Associate.
"""

APPROVED_JD = """
Java Developer Intern role.
Required skill: Python.
The role requires backend API development and PostgreSQL.
Work location: Hyderabad.
"""


def main() -> int:
    criteria = ATSJobCriteria(
        jd_role="java_developer_intern",
        required_skills=[SkillRequirement(name="Python", importance=5)],
    )
    prompt = build_evidence_extraction_prompt(criteria, APPROVED_JD, SYNTHETIC_RESUME)

    try:
        response = get_gemini_client().models.generate_content(
            model=__import__("os").getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            contents=prompt,
            config={
                "response_mime_type": "application/json",
                "response_json_schema": _result_schema(),
            },
        )
        if not getattr(response, "text", None):
            raise RuntimeError("Gemini returned an empty response.")

        parsed = parse_response(response.text, SYNTHETIC_RESUME, APPROVED_JD)
        evidence = parsed["candidate_evidence"]
        invalid = parsed["invalid_categories"]
        if invalid:
            raise RuntimeError(
                "Gemini returned evidence citations that failed source validation: "
                + ", ".join(invalid)
            )

        checks = {
            "technical_skills": bool(evidence.skills),
            "experience": bool(evidence.experience and evidence.experience.positions),
            "education": bool(evidence.education and evidence.education.records),
            "projects": bool(evidence.projects),
            "certifications": bool(evidence.certifications),
            "location": bool(evidence.location),
        }
        failed = [name for name, passed in checks.items() if not passed]
        for name, passed in checks.items():
            print(f"{name}: {'OK' if passed else 'MISSING'}")

        if failed:
            raise RuntimeError("One or more required extraction categories were empty: " + ", ".join(failed))

        print("Gemini live extraction: OK")
        print(f"Scoring version: {__import__('app.services.ats_scoring', fromlist=['SCORING_VERSION']).SCORING_VERSION}")
        print("Citation validation: OK")
        print("All six categories were extracted from the synthetic resume.")
        return 0
    except Exception as exc:
        print(f"Gemini live extraction: FAILED ({type(exc).__name__})", file=sys.stderr)
        print(str(exc), file=sys.stderr)
        print(
            "Check GEMINI_API_KEY in backend/.env or AWS Secrets Manager access, "
            "GEMINI_MODEL, and API quota. No credential was printed.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
