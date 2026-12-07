
from sqlalchemy.orm import Session

from app.models.ats_configuration import ATSConfiguration


# ============================================================
# 1. GET APPROVED ATS CONFIGURATION
# ============================================================

def get_approved_ats_configuration(
    db: Session,
    role: str
) -> ATSConfiguration:

    config = (
        db.query(ATSConfiguration)
        .filter(
            ATSConfiguration.role == role,
            ATSConfiguration.status == "approved"
        )
        .order_by(
            ATSConfiguration.version_number.desc()
        )
        .first()
    )

    if not config:
        raise ValueError(
            f"No approved ATS configuration found for role: {role}"
        )

    weights = {
        "technical_skills": config.technical_skills,
        "experience": config.experience,
        "education": config.education,
        "projects": config.projects,
        "additional_requirements": config.additional_requirements,
        "location_suitability": config.location_suitability,
    }

    if any(weight < 0 for weight in weights.values()):
        raise ValueError("ATS weights cannot be negative.")

    if round(sum(weights.values()), 2) != 100:
        raise ValueError("ATS configuration weights must total 100.")

    if not 0 <= config.minimum_threshold <= 100:
        raise ValueError("Minimum threshold must be between 0 and 100.")

    return config


# ============================================================
# 2. SKILLS MATCHING
# ============================================================


def match_skills(
    required_skills: list[str],
    candidate_skills: list[str]
) -> dict:

    def normalize(skill) -> str:
        if isinstance(skill, dict):
            skill = skill.get("name", "")

        return str(skill).strip().lower()

    required = {}

    for skill in required_skills:
        normalized = normalize(skill)

        if normalized:
            original = (
                skill.get("name")
                if isinstance(skill, dict)
                else skill
            )

            required[normalized] = str(original).strip()

    candidate = {
        normalize(skill)
        for skill in candidate_skills
        if normalize(skill)
    }

    matched_skills = [
        original
        for normalized, original in required.items()
        if normalized in candidate
    ]

    missing_skills = [
        original
        for normalized, original in required.items()
        if normalized not in candidate
    ]

    total_required = len(required)

    score = (
        (len(matched_skills) / total_required) * 100
        if total_required > 0
        else None
    )

    return {
        "score": round(score, 2) if score is not None else None,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "total_required_skills": total_required,
        "total_matched_skills": len(matched_skills)
    }

# ============================================================
# 3. EXPERIENCE MATCHING
# ============================================================

def match_experience(
    required_years: float | None,
    candidate_years: float | None
) -> dict:

    if required_years is None:
        return {
            "score": None,
            "evidence_status": "not_applicable",
            "explanation": "The JD does not specify required experience."
        }

    if candidate_years is None:
        return {
            "score": None,
            "evidence_status": "insufficient",
            "explanation": "Candidate experience could not be determined."
        }

    if required_years < 0 or candidate_years < 0:
        raise ValueError("Experience years cannot be negative.")

    if required_years == 0:
        score = 100.0
    else:
        score = min(
            (candidate_years / required_years) * 100,
            100.0
        )

    return {
        "score": round(score, 2),
        "evidence_status": "available",
        "required_years": required_years,
        "candidate_years": candidate_years,
        "experience_met": candidate_years >= required_years,
        "explanation": (
            f"Candidate has {candidate_years} years of experience; "
            f"the JD requires {required_years} years."
        )
    }


# ============================================================
# 4. EDUCATION MATCHING
# ============================================================

def match_education(
    required_education: list[str],
    candidate_education: list[str]
) -> dict:

    def normalize(value: str) -> str:
        return value.strip().lower()

    required = {
        normalize(item): item
        for item in required_education
        if item and item.strip()
    }

    candidate = {
        normalize(item)
        for item in candidate_education
        if item and item.strip()
    }

    if not required:
        return {
            "score": None,
            "matched_education": [],
            "missing_education": [],
            "evidence_status": "not_applicable"
        }

    matched = [
        original
        for normalized, original in required.items()
        if normalized in candidate
    ]

    missing = [
        original
        for normalized, original in required.items()
        if normalized not in candidate
    ]

    score = (len(matched) / len(required)) * 100

    return {
        "score": round(score, 2),
        "matched_education": matched,
        "missing_education": missing,
        "evidence_status": (
            "available" if candidate else "insufficient"
        )
    }


# ============================================================
# 5. PROJECT RELEVANCE EVALUATION
# ============================================================

def evaluate_projects(
    required_skills: list[str],
    responsibilities: list[str],
    candidate_projects: list[dict]
) -> dict:

    if not candidate_projects:
        return {
            "score": None,
            "matched_skills": [],
            "missing_skills": required_skills,
            "relevant_projects": [],
            "evidence_status": "insufficient"
        }

    def normalize(value: str) -> str:
        return value.strip().lower()

    project_text = " ".join(
        (
            f"{project.get('name', '')} "
            f"{project.get('description', '')} "
            f"{' '.join(project.get('technologies', []))}"
        )
        for project in candidate_projects
    ).lower()

    matched_skills = []
    missing_skills = []

    for skill in required_skills:

        if normalize(skill) in project_text:
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    relevant_projects = []

    for project in candidate_projects:

        project_name = project.get("name", "")
        technologies = project.get("technologies", [])
        description = project.get("description", "")

        searchable_text = (
            f"{project_name} "
            f"{description} "
            f"{' '.join(technologies)}"
        ).lower()

        matched_responsibilities = [
            responsibility
            for responsibility in responsibilities
            if normalize(responsibility) in searchable_text
        ]

        relevant_projects.append({
            "project_name": project_name,
            "technologies": technologies,
            "matched_responsibilities": matched_responsibilities
        })

    total = len(required_skills)

    score = (
        (len(matched_skills) / total) * 100
        if total > 0
        else None
    )

    return {
        "score": round(score, 2) if score is not None else None,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "relevant_projects": relevant_projects,
        "evidence_status": (
            "available" if score is not None else "insufficient"
        )
    }


# ============================================================
# 6. CERTIFICATION MATCHING
# ============================================================

def match_certifications(
    required_certifications: list[str],
    candidate_certifications: list[str]
) -> dict:

    def normalize(value: str) -> str:
        return value.strip().lower()

    required = {
        normalize(item): item
        for item in required_certifications
        if item and item.strip()
    }

    candidate = {
        normalize(item)
        for item in candidate_certifications
        if item and item.strip()
    }

    if not required:
        return {
            "score": None,
            "matched_certifications": [],
            "missing_certifications": [],
            "evidence_status": "not_applicable"
        }

    matched = [
        original
        for normalized, original in required.items()
        if normalized in candidate
    ]

    missing = [
        original
        for normalized, original in required.items()
        if normalized not in candidate
    ]

    score = (len(matched) / len(required)) * 100

    return {
        "score": round(score, 2),
        "matched_certifications": matched,
        "missing_certifications": missing,
        "evidence_status": (
            "available" if candidate else "insufficient"
        )
    }


# ============================================================
# 7. LOCATION MATCHING
# ============================================================

def match_location(
    candidate_location: str | None,
    required_location: str | None,
    work_mode: str | None
) -> dict:

    if not required_location and not work_mode:
        return {
            "score": None,
            "evidence_status": "not_applicable",
            "explanation": "The JD does not specify location or work mode."
        }

    if not candidate_location:
        return {
            "score": None,
            "evidence_status": "insufficient",
            "explanation": "Candidate location is not specified in the resume."
        }

    candidate = candidate_location.strip().lower()
    required = (required_location or "").strip().lower()
    mode = (work_mode or "").strip().lower()

    if mode == "remote":
        score = 100
        explanation = "The JD allows remote work."

    elif required and candidate == required:
        score = 100
        explanation = "Candidate location matches the JD location."

    elif mode == "hybrid":
        score = None
        explanation = "Hybrid location compatibility requires HR verification."

    elif mode == "onsite":
        score = None
        explanation = "Onsite availability needs confirmation."

    else:
        score = None
        explanation = "Location compatibility cannot be determined."

    return {
        "score": score,
        "evidence_status": (
            "available" if score is not None else "insufficient"
        ),
        "candidate_location": candidate_location,
        "required_location": required_location,
        "work_mode": work_mode,
        "explanation": explanation
    }


# ============================================================
# 8. WEIGHTED SCORE CALCULATION
# ============================================================

def calculate_weighted_score(
    category_scores: dict,
    config: ATSConfiguration
) -> dict:

    weights = {
        "technical_skills": config.technical_skills,
        "experience": config.experience,
        "education": config.education,
        "projects": config.projects,
        "additional_requirements": config.additional_requirements,
        "location_suitability": config.location_suitability,
    }

    if any(weight < 0 for weight in weights.values()):
        raise ValueError("ATS weights cannot be negative.")

    if round(sum(weights.values()), 2) != 100:
        raise ValueError("ATS weights must total 100.")

    weighted_total = 0.0
    available_weight = 0.0
    breakdown = {}

    for category, weight in weights.items():

        score = category_scores.get(category)

        if score is not None and not 0 <= score <= 100:
            raise ValueError(
                f"Invalid score for {category}: {score}"
            )

        contribution = None

        if score is not None:
            contribution = score * weight / 100
            weighted_total += contribution
            available_weight += weight

        breakdown[category] = {
            "weight_percent": weight,
            "category_score": score,
            "weighted_contribution": (
                round(contribution, 2)
                if contribution is not None
                else None
            )
        }

    if available_weight == 0:
        return {
            "final_score": None,
            "available_weight_percent": 0,
            "requires_hr_review": True,
            "score_breakdown": breakdown
        }

    final_score = (
        weighted_total / available_weight
    ) * 100

    return {
        "final_score": round(final_score, 2),
        "available_weight_percent": round(available_weight, 2),
        "requires_hr_review": available_weight < 100,
        "score_breakdown": breakdown
    }


# ============================================================
# 9. SCREENING STATUS
# ============================================================

def determine_screening_status(
    score_result: dict,
    config: ATSConfiguration
) -> dict:

    final_score = score_result.get("final_score")

    requires_hr_review = score_result.get(
        "requires_hr_review",
        True
    )

    threshold = config.minimum_threshold

    if not 0 <= threshold <= 100:
        raise ValueError(
            "Minimum threshold must be between 0 and 100."
        )

    if final_score is None or requires_hr_review:
        status = "MANUAL_REVIEW"
        meets_threshold = None

    elif final_score >= threshold:
        status = "SHORTLISTED"
        meets_threshold = True

    else:
        status = "NOT_SHORTLISTED"
        meets_threshold = False

    return {
        "final_score": final_score,
        "minimum_threshold": threshold,
        "meets_threshold": meets_threshold,
        "screening_status": status,
        "decision_note": (
            "ATS screening recommendation only. "
            "The final selection decision belongs to HR."
        )
    }
