"""Call Gemini with the production ATS prompt and verify all six evidence categories.

Use only the synthetic resume below. This script sends its text to Gemini but
does not upload a resume, write to AWS, or create an ATS screening result.

    cd backend
    source .venv/bin/activate
    python scripts/gemini_extraction_smoke_test.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent

for import_root in (ROOT_DIR, BACKEND_DIR):
    import_path = str(import_root)
    if import_path not in sys.path:
        sys.path.insert(0, import_path)

from app.schemas.ats import ATSJobCriteria, SkillRequirement  # noqa: E402
from app.services.ats_scoring import SCORING_VERSION  # noqa: E402
from lambda_function import (  # noqa: E402
    _result_schema,
    build_evidence_extraction_prompt,
    generate_evidence_content,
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

Internship Experience
Java Developer Intern at Example Labs from June 2021 to August 2021.
Built Java REST endpoints and integrated PostgreSQL during the internship.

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
        response = generate_evidence_content(
            prompt, model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        )
        if not getattr(response, "text", None):
            raise RuntimeError("Gemini returned an empty response.")

        parsed = parse_response(
            response.text, SYNTHETIC_RESUME, APPROVED_JD,
            criteria=criteria, project_weight=20,
        )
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
            "internship_experience": bool(
                evidence.experience
                and any(
                    "intern" in (position.role_title + " " + " ".join(q.text for q in position.evidence)).lower()
                    for position in evidence.experience.positions
                )
            ),
            "education": bool(evidence.education and evidence.education.records),
            "projects": bool(evidence.projects),
            "certifications": bool(evidence.certifications),
            "location": bool(evidence.location),
        }
        internship_positions = [
            position for position in (evidence.experience.positions if evidence.experience else [])
            if "intern" in position.role_title.lower()
        ]
        checks["internship_type"] = any(
            position.experience_type == "internship" for position in internship_positions
        )
        checks["internship_dates"] = any(
            position.start_date and position.end_date
            and all(
                token in " ".join(quote.text for quote in position.evidence)
                for token in ("June 2021", "August 2021")
            )
            for position in internship_positions
        )
        failed = [name for name, passed in checks.items() if not passed]
        for name, passed in checks.items():
            print(f"{name}: {'OK' if passed else 'MISSING'}")

        if failed:
            raise RuntimeError("One or more required extraction categories were empty: " + ", ".join(failed))

        print("Gemini live extraction: OK")
        print(f"Scoring version: {SCORING_VERSION}")
        print("Citation validation: OK")
        print("All evidence categories, including internship type and source-backed dates, were extracted from the synthetic resume.")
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
