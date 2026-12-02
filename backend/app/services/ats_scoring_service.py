
import uuid

from sqlalchemy.orm import Session

from app.models.candidate_application import CandidateApplication
from app.models.ats_screening_result import ATSScreeningResult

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
        # 2. VALIDATE ROLE
        # ====================================================

        if application.role != request.role:
            raise ValueError(
                "Application role does not match request role."
            )

        # ====================================================
        # 3. GET APPROVED HR ATS CONFIGURATION
        # ====================================================

        config = get_approved_ats_configuration(
            db,
            request.role
        )

        candidate = request.candidate
        jd = request.job_requirements

        # ====================================================
        # 4. TECHNICAL SKILLS MATCHING
        # ====================================================

        skills_result = match_skills(
            jd.required_skills,
            candidate.skills
        )

        # ====================================================
        # 5. EXPERIENCE MATCHING
        # ====================================================

        experience_result = match_experience(
            jd.required_experience_years,
            candidate.experience_years
        )

        # ====================================================
        # 6. EDUCATION MATCHING
        # ====================================================

        education_result = match_education(
            jd.required_education,
            candidate.education
        )

        # ====================================================
        # 7. PROJECT RELEVANCE EVALUATION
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
        # 8. ADDITIONAL REQUIREMENTS
        # ====================================================
        # Current implementation uses required certifications
        # as the additional requirements category.

        certifications_result = match_certifications(
            jd.required_certifications,
            candidate.certifications
        )

        # ====================================================
        # 9. LOCATION MATCHING
        # ====================================================

        location_result = match_location(
            candidate.location,
            jd.required_location,
            jd.work_mode
        )

        # ====================================================
        # 10. BUILD SIX CATEGORY SCORES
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
                # A requirement not specified in the JD
                # receives a neutral score.
                category_scores[category] = 100.0

            elif evidence_status == "insufficient":
                # Missing candidate evidence requires HR review.
                category_scores[category] = None

            else:
                category_scores[category] = score

        # ====================================================
        # 11. CALCULATE WEIGHTED SCORE
        # ====================================================

        score_result = calculate_weighted_score(
            category_scores,
            config
        )

        # ====================================================
        # 12. DETERMINE SCREENING STATUS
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
        # 13. PREPARE SCORE BREAKDOWN AND EVIDENCE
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
        # 14. GENERATE RESULT ID
        # ====================================================

        result_id = str(uuid.uuid4())

        # ====================================================
        # 15. SAVE RESULT IN POSTGRESQL
        # ====================================================

        screening_result = ATSScreeningResult(
            id=result_id,
            application_id=application.id,
            ats_config_id=config.id,
            role=request.role,
            final_score=status_result["final_score"],
            minimum_threshold=config.minimum_threshold,
            screening_status=status_result["screening_status"],
            requires_hr_review=requires_hr_review,
            score_breakdown=score_breakdown,
            matched_skills=skills_result["matched_skills"],
            missing_skills=skills_result["missing_skills"],
        )

        db.add(screening_result)
        db.commit()
        db.refresh(screening_result)

        # ====================================================
        # 16. RETURN FINAL RESULT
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
