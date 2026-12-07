
import uuid

from sqlalchemy.orm import Session

from app.models.candidate_application import CandidateApplication
from app.models.ats_screening_result import ATSScreeningResult
from app.models.job import Job

from app.schemas.ats_scoring import (
    CandidateProfile,
    JobRequirements,
)

from app.services.s3_service import get_candidate_profile_from_s3

from app.services.ats_scoring_engine import (
    get_approved_ats_configuration,
    match_skills,
    match_experience,
    match_education,
    evaluate_projects,
    match_certifications,
    match_location,
    calculate_weighted_score,
    determine_screening_status,
)


def _convert_to_list(value):
    """Convert database values into a list of strings."""

    if value is None:
        return []

    if isinstance(value, list):
        result = []

        for item in value:
            if isinstance(item, dict):
                name = item.get("name")

                if name:
                    result.append(str(name).strip())

            elif item:
                result.append(str(item).strip())

        return result

    if isinstance(value, str):
        return [
            item.strip()
            for item in value.replace(";", "\n").splitlines()
            if item.strip()
        ]

    return [str(value).strip()]


def score_candidate(db: Session, request):

    try:
        # ====================================================
        # 1. FIND CANDIDATE APPLICATION
        # ====================================================

        application = (
            db.query(CandidateApplication)
            .filter(
                CandidateApplication.resume_s3_key
                == request.resume_s3_key
            )
            .first()
        )

        if not application:
            raise ValueError(
                "Candidate application not found for this S3 resume key."
            )

        # ====================================================
        # 2. VALIDATE JOB LINK
        # ====================================================

        if not application.job_id:
            raise ValueError(
                "Candidate application is not linked to a job."
            )

        job = (
            db.query(Job)
            .filter(Job.id == application.job_id)
            .first()
        )

        if not job:
            raise ValueError(
                "Job details not found for this candidate application."
            )

        if job.role_code and job.role_code != application.role:
            raise ValueError(
                "Candidate application role does not match the job role."
            )

        role = application.role

        # ====================================================
        # 3. RETRIEVE CANDIDATE PROFILE FROM S3
        # ====================================================

        profile_data = get_candidate_profile_from_s3(
            application.resume_s3_key
        )

        candidate = CandidateProfile.model_validate(profile_data)

        # ====================================================
        # 4. BUILD JOB REQUIREMENTS FROM POSTGRESQL
        # ====================================================

        jd = JobRequirements(
            required_skills=_convert_to_list(job.skills),
            required_experience_years=job.experience_min,
            required_education=_convert_to_list(job.education),
            required_certifications=_convert_to_list(
                job.required_certifications
            ),
            required_location=job.location,
            work_mode=job.work_mode,
            responsibilities=_convert_to_list(
                job.responsibilities
            ),
        )

        # ====================================================
        # 5. GET APPROVED HR ATS CONFIGURATION
        # ====================================================

        config = get_approved_ats_configuration(
            db,
            role
        )

        # ====================================================
        # 6. TECHNICAL SKILLS MATCHING
        # ====================================================

        skills_result = match_skills(
            jd.required_skills,
            candidate.skills
        )

        # ====================================================
        # 7. EXPERIENCE MATCHING
        # ====================================================

        experience_result = match_experience(
            jd.required_experience_years,
            candidate.experience_years
        )

        # ====================================================
        # 8. EDUCATION MATCHING
        # ====================================================

        education_result = match_education(
            jd.required_education,
            candidate.education
        )

        # ====================================================
        # 9. PROJECT RELEVANCE EVALUATION
        # ====================================================

        candidate_projects = [
            project.model_dump()
            for project in candidate.projects
        ]

        projects_result = evaluate_projects(
            jd.required_skills,
            jd.responsibilities,
            candidate_projects
        )

        # ====================================================
        # 10. ADDITIONAL REQUIREMENTS
        # ====================================================

        certifications_result = match_certifications(
            jd.required_certifications,
            candidate.certifications
        )

        # ====================================================
        # 11. LOCATION MATCHING
        # ====================================================

        location_result = match_location(
            candidate.location,
            jd.required_location,
            jd.work_mode
        )

        # ====================================================
        # 12. BUILD SIX CATEGORY SCORES
        # ====================================================

        category_results = {
            "technical_skills": skills_result,
            "experience": experience_result,
            "education": education_result,
            "projects": projects_result,
            "additional_requirements": certifications_result,
            "location_suitability": location_result,
        }

        category_scores = {}

        for category, result in category_results.items():

            score = result.get("score")
            evidence_status = result.get("evidence_status")

            if evidence_status == "not_applicable":
                category_scores[category] = 100.0

            elif evidence_status == "insufficient":
                category_scores[category] = None

            else:
                category_scores[category] = score

        # ====================================================
        # 13. CALCULATE WEIGHTED SCORE
        # ====================================================

        score_result = calculate_weighted_score(
            category_scores,
            config
        )

        # ====================================================
        # 14. DETERMINE SCREENING STATUS
        # ====================================================

        status_result = determine_screening_status(
            score_result,
            config
        )

        requires_hr_review = (
            score_result["requires_hr_review"]
            or status_result["screening_status"] == "MANUAL_REVIEW"
        )

        # ====================================================
        # 15. PREPARE SCORE BREAKDOWN AND EVIDENCE
        # ====================================================

        score_breakdown = score_result["score_breakdown"].copy()

        score_breakdown["category_evaluations"] = category_results
        score_breakdown["candidate_evidence"] = candidate.evidence
        score_breakdown["candidate_location"] = candidate.location

        score_breakdown["relevant_experience"] = (
            experience_result.get("explanation", "")
        )

        score_breakdown["project_evaluation"] = projects_result

        score_breakdown["certification_evaluation"] = (
            certifications_result
        )

        score_breakdown["decision_note"] = (
            status_result["decision_note"]
        )

        # ====================================================
        # 16. GENERATE RESULT ID
        # ====================================================

        result_id = str(uuid.uuid4())

        # ====================================================
        # 17. SAVE RESULT IN POSTGRESQL
        # ====================================================

        screening_result = ATSScreeningResult(
            id=result_id,
            application_id=application.id,
            ats_config_id=config.id,
            role=role,
            final_score=status_result["final_score"],
            minimum_threshold=config.minimum_threshold,
            screening_status=status_result["screening_status"],
            requires_hr_review=requires_hr_review,
            score_breakdown=score_breakdown,
            matched_skills=skills_result["matched_skills"],
            missing_skills=skills_result["missing_skills"],
        )

        db.add(screening_result)

        application.screening_result_id = result_id

        db.commit()
        db.refresh(screening_result)

        # ====================================================
        # 18. RETURN FINAL RESULT
        # ====================================================

        return {
            "screening_result_id": screening_result.id,
            "application_id": screening_result.application_id,
            "role": screening_result.role,
            "final_score": screening_result.final_score,
            "minimum_threshold": screening_result.minimum_threshold,
            "screening_status": screening_result.screening_status,
            "requires_hr_review": screening_result.requires_hr_review,
            "score_breakdown": screening_result.score_breakdown,
            "matched_skills": screening_result.matched_skills,
            "missing_skills": screening_result.missing_skills,
        }

    except Exception:
        db.rollback()
        raise
