"""Authenticated Lambda context and deterministic result synchronization."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.internal_auth import verify_internal_signature
from app.db.session import get_db
from app.models.recruitment import Application, ApplicationEvent, ATSResult
from app.schemas.ats import ATSProcessingFailureRequest, ATSResultSyncRequest
from app.services.ats_scoring import (
    SCORING_VERSION,
    build_result_identity,
    is_hr_approved_config,
    validate_criteria_against_jd,
    validate_weighted_criteria_defined,
    normalize,
)


router = APIRouter(prefix="/api/v1/internal/ats", tags=["Internal ATS Integration"])



def _current_result_for_application(db: Session, application: Application) -> ATSResult | None:
    """Return only a result matching the currently approved evaluation inputs."""
    config = application.job.ats_config or {}
    criteria = config.get("criteria") or {}
    if not application.resume_sha256 or not is_hr_approved_config(config):
        return None
    try:
        config_version = int(config["version"])
        jd_version_number = int(config["jd_version_number"])
        jd_role = criteria["jd_role"]
        jd_content_sha256 = config["jd_content_sha256"]
        if not jd_role or not jd_content_sha256:
            return None
    except (KeyError, TypeError, ValueError):
        return None
    return (
        db.query(ATSResult)
        .filter(
            ATSResult.application_id == application.id,
            ATSResult.resume_fingerprint == application.resume_sha256,
            ATSResult.scoring_version == SCORING_VERSION,
            ATSResult.config_version == config_version,
            ATSResult.config_fingerprint == config["fingerprint"],
            ATSResult.jd_role == jd_role,
            ATSResult.jd_version_number == jd_version_number,
            ATSResult.jd_content_sha256 == jd_content_sha256,
        )
        .order_by(ATSResult.id.desc())
        .first()
    )


def _result_processing_status(result: ATSResult) -> str:
    if result.screening_status == "MANUAL_REVIEW":
        return "MANUAL_REVIEW"
    if result.overall_score is not None:
        return "COMPLETED"
    return "PENDING_EVIDENCE"


def _reconcile_application_processing_status(
    db: Session,
    application: Application,
    result: ATSResult,
) -> None:
    expected = _result_processing_status(result)
    if application.processing_status != expected:
        application.processing_status = expected
        db.add(ApplicationEvent(
            application_id=application.id,
            event_type="ATS_RESULT_STATE_RECONCILED",
            status=expected,
            message="Application screening state was reconciled with its current synchronized ATS result.",
            details={"result_identity": result.result_identity, "scoring_version": result.scoring_version},
        ))
        db.commit()


def _candidate_work_preferences(application: Application) -> dict:
    """Return the exact candidate work-preference inputs used by Lambda scoring."""
    return application.work_preferences or {
        "current_location": application.candidate.location if application.candidate else None,
        "willing_to_relocate": None,
        "preferred_locations": [],
    }


def _approved_config(application: Application) -> dict:
    config = application.job.ats_config or {}
    if not is_hr_approved_config(config):
        raise HTTPException(status_code=409, detail="An HR-approved ATS configuration is required.")
    return config


def _approved_jd_for_config(config: dict) -> dict:
    role = (config.get("criteria") or {}).get("jd_role")
    version_number = config.get("jd_version_number")
    if not role or not version_number:
        raise HTTPException(status_code=409, detail="The ATS configuration is not bound to an approved JD version.")
    try:
        from jd_routes import get_approved_jd_version
        from jd_versioning import calculate_content_hash

        jd = get_approved_jd_version(role, int(version_number))
        jd["content_sha256"] = jd.get("content_sha256") or calculate_content_hash(jd["content"])
        if jd["content_sha256"] != config.get("jd_content_sha256"):
            raise HTTPException(status_code=409, detail="The configured JD content fingerprint no longer matches the approved JD.")
        return jd
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="No approved JD is available for this ATS configuration.") from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="The approved JD could not be loaded.") from exc


@router.get("/applications/{application_id}/context", dependencies=[Depends(verify_internal_signature)])
def get_screening_context(application_id: int, db: Session = Depends(get_db)):
    application = db.query(Application).filter(Application.id == application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    if not application.resume_s3_key or not application.resume_sha256:
        raise HTTPException(status_code=409, detail="This application has no linked, fingerprinted resume object.")
    config = _approved_config(application)
    role = (config.get("criteria") or {}).get("jd_role")
    if not role:
        raise HTTPException(status_code=409, detail="The approved ATS configuration has no JD role.")
    jd = _approved_jd_for_config(config)
    try:
        validate_weighted_criteria_defined(config["criteria"], config.get("weights"))
        criteria = validate_criteria_against_jd(
            config["criteria"],
            jd["content"],
            config.get("weights"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="The saved ATS criteria no longer match the approved JD.") from exc

    # Mark the application as actively screening when Lambda requests its
    # validated context. Do not overwrite a result already synchronized for
    # this exact resume + configuration identity.
    existing_result = _current_result_for_application(db, application)
    if existing_result is None and application.processing_status != "PROCESSING":
        application.processing_status = "PROCESSING"
        db.add(ApplicationEvent(
            application_id=application.id,
            event_type="ATS_PROCESSING_STARTED",
            status="PROCESSING",
            message="Resume received by the screening worker; extraction and ATS evaluation started.",
            details={
                "resume_fingerprint": application.resume_sha256,
                "config_version": int(config["version"]),
                "jd_version_number": int(jd["version_number"]),
                "source": "aws_lambda",
            },
        ))
        db.commit()
    elif existing_result is not None:
        _reconcile_application_processing_status(db, application, existing_result)

    return {
        "application_id": application.id,
        "candidate_id": application.candidate_id,
        "job_id": application.job_id,
        "resume_s3_key": application.resume_s3_key,
        "resume_fingerprint": application.resume_sha256,
        "candidate_work_preferences": _candidate_work_preferences(application),
        "scoring_version": SCORING_VERSION,
        "ats_config": {
            "version": config["version"],
            "fingerprint": config["fingerprint"],
            "weights": config["weights"],
            "thresholds": config["thresholds"],
            "criteria": criteria.model_dump(),
        },
        "approved_jd": {
            "role": role,
            "version_number": int(jd["version_number"]),
            "content_sha256": jd.get("content_sha256"),
            "content": jd["content"],
        },
    }


@router.post("/results", dependencies=[Depends(verify_internal_signature)])
def synchronize_screening_result(payload: ATSResultSyncRequest, db: Session = Depends(get_db)):
    application = db.query(Application).filter(Application.id == payload.application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    if application.job_id != payload.job_id or application.candidate_id != payload.candidate_id:
        raise HTTPException(status_code=409, detail="The result identifiers do not match the application.")
    if not application.resume_sha256 or application.resume_sha256 != payload.resume_fingerprint:
        raise HTTPException(status_code=409, detail="The result resume fingerprint does not match the application upload.")

    config = _approved_config(application)
    if payload.scoring_version != SCORING_VERSION:
        raise HTTPException(status_code=409, detail="The result was produced by an unsupported scoring version.")
    if payload.config_version != config.get("version") or payload.config_fingerprint != config.get("fingerprint"):
        raise HTTPException(status_code=409, detail="The result was produced with a stale ATS configuration.")
    if payload.jd_role != (config.get("criteria") or {}).get("jd_role"):
        raise HTTPException(status_code=409, detail="The result JD role does not match the approved configuration.")
    configured_weights = config.get("weights") or {}
    for name, category in payload.category_scores.items():
        if name not in configured_weights or abs(category.weight - float(configured_weights[name])) > 0.0001:
            raise HTTPException(status_code=409, detail="The result category weights do not match the approved configuration.")
    applicable_weight = sum(
        item.weight for item in payload.category_scores.values()
        if item.evidence_status != "NOT_APPLICABLE"
    )
    # Match the scorer's denominator: every independently verified portion of
    # a category contributes to evidence coverage, including a MANUAL_REVIEW
    # semantic category with some supported requirements.
    verified_weight = sum(
        min(float(item.weight), float(item.verified_weight_pct))
        for item in payload.category_scores.values()
        if item.evidence_status != "NOT_APPLICABLE"
    )
    verified_points = sum(
        float(item.verified_weighted_points or 0.0)
        for item in payload.category_scores.values()
    )
    expected_coverage = (verified_weight / applicable_weight * 100) if applicable_weight else 0.0

    for name, item in payload.category_scores.items():
        if item.evidence_status == "NOT_APPLICABLE" and item.weight > 0.0001:
            raise HTTPException(status_code=409, detail=f"The {name} category cannot be NOT_APPLICABLE while it has a positive HR weight.")
        if item.evidence_status == "SCORED":
            if abs(item.verified_weight_pct - item.weight) > 0.02:
                raise HTTPException(status_code=409, detail=f"The {name} category is marked SCORED without verifying its full configured weight.")
            if item.weighted_points is None or abs(item.verified_weighted_points - item.weighted_points) > 0.02:
                raise HTTPException(status_code=409, detail=f"The {name} category's verified contribution does not match its weighted score.")
    if abs(payload.applicable_weight_pct - applicable_weight) > 0.02 or abs(payload.coverage_weight_pct - expected_coverage) > 0.02:
        raise HTTPException(status_code=409, detail="The result evidence coverage does not match its verified requirement contributions.")
    category_needs_review = any(
        item.evidence_status in {"INVALID_EVIDENCE", "MANUAL_REVIEW"}
        for item in payload.category_scores.values()
    )
    if payload.overall_score is not None:
        if verified_weight <= 0:
            raise HTTPException(status_code=409, detail="A score cannot be published without verified requirement weight.")
        expected_score = verified_points / (verified_weight / 100)
        if abs(payload.overall_score - expected_score) > 0.02:
            raise HTTPException(status_code=409, detail="The overall score does not match the deterministic verified requirement contributions.")
        thresholds = config.get("thresholds") or {}
        threshold_status = (
            "STRONG_MATCH" if expected_score >= float(thresholds.get("strong_match_score", 80))
            else "REVIEW_REQUIRED" if expected_score >= float(thresholds.get("minimum_score", 60))
            else "BELOW_THRESHOLD"
        )
        pending_category = any(
            item.weight > 0 and item.evidence_status == "PENDING_EVIDENCE"
            for item in payload.category_scores.values()
        )
        # A provisional score may be returned once evidence coverage meets
        # the configured threshold. Invalid evidence uses MANUAL_REVIEW;
        # unresolved but otherwise valid evidence uses REVIEW_REQUIRED.
        expected_status = (
            "MANUAL_REVIEW" if category_needs_review
            else "REVIEW_REQUIRED" if pending_category
            else threshold_status
        )
        if payload.screening_status != expected_status:
            raise HTTPException(status_code=409, detail="The screening status does not match the verified evidence and HR-approved thresholds.")
        if payload.coverage_weight_pct < float((config.get("thresholds") or {}).get("minimum_evidence_coverage", 80)):
            raise HTTPException(status_code=409, detail="The evidence coverage is below the approved minimum for publishing a score.")
    else:
        minimum_coverage = float((config.get("thresholds") or {}).get("minimum_evidence_coverage", 80))
        should_be_pending = bool(
            applicable_weight
            and (verified_weight <= 0 or expected_coverage < minimum_coverage)
            and not category_needs_review
        )
        expected_status = "PENDING_EVIDENCE" if should_be_pending else "MANUAL_REVIEW"
        if payload.screening_status != expected_status:
            raise HTTPException(status_code=409, detail="A result without an overall score must be pending evidence or manual review according to the verified coverage and category states.")

    jd = _approved_jd_for_config(config)
    try:
        criteria = validate_weighted_criteria_defined(
            config["criteria"],
            config.get("weights"),
        )
        validate_criteria_against_jd(
            criteria,
            jd["content"],
            config.get("weights"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="The saved ATS criteria no longer match the approved JD or supported role constraints.") from exc

    if payload.scoring_version == SCORING_VERSION:
        fit = payload.job_fit_assessment
        if fit is None:
            raise HTTPException(status_code=409, detail="The Gemini profile-fit assessments are missing.")
        expected_skills = (
            [item.name for item in criteria.required_skills]
            if criteria.required_skills else ["role-relevant technical skills"]
        )
        expected_projects = [
            "Role relevance",
            "Individual contribution",
            "Technical depth",
            "Problem-solving",
            "Outcomes",
        ]
        expected_certifications = (
            criteria.required_certifications
            if criteria.required_certifications
            else ["role-relevant certifications"]
        )
        for label, expected, received in (
            ("skills", expected_skills, [item.requirement for item in fit.skills]),
            ("projects", expected_projects, [item.requirement for item in fit.projects]),
            ("certifications", expected_certifications, [item.requirement for item in fit.certifications]),
        ):
            expected_keys = [normalize(item) for item in expected]
            received_keys = [normalize(item) for item in received]
            if sorted(expected_keys) != sorted(received_keys) or len(received_keys) != len(set(received_keys)):
                raise HTTPException(
                    status_code=409,
                    detail=f"The Gemini {label} assessments do not exactly cover the expected HR criteria or profile fallback.",
                )
    current_hash = jd.get("content_sha256")
    if payload.jd_version_number != int(jd["version_number"]) or payload.jd_content_sha256 != current_hash:
        raise HTTPException(status_code=409, detail="The result was produced with a stale approved JD version.")

    expected_identity = build_result_identity(
        application_id=application.id,
        resume_fingerprint=payload.resume_fingerprint,
        jd_role=payload.jd_role,
        jd_version_number=payload.jd_version_number,
        jd_content_sha256=payload.jd_content_sha256,
        scoring_version=payload.scoring_version,
        config_version=payload.config_version,
        config_fingerprint=payload.config_fingerprint,
        candidate_work_preferences=_candidate_work_preferences(application),
    )
    if payload.result_identity != expected_identity:
        raise HTTPException(status_code=409, detail="The result identity does not match its processing inputs.")

    existing = db.query(ATSResult).filter(ATSResult.result_identity == payload.result_identity).first()
    if existing:
        if existing.application_id != application.id:
            raise HTTPException(status_code=409, detail="This result identity is already attached to another application.")
        _reconcile_application_processing_status(db, application, existing)
        return {"status": "already_synchronized", "result_id": existing.id, "result_identity": existing.result_identity}

    evidence = {
        "categories": {name: value.model_dump().get("evidence", []) for name, value in payload.category_scores.items()},
        "category_evaluations": {name: value.model_dump() for name, value in payload.category_scores.items()},
        "evidence_based_reasoning": payload.evidence_based_reasoning,
        "result_s3_key": payload.result_s3_key,
        "jd_role": payload.jd_role,
        "jd_version_number": payload.jd_version_number,
        "jd_content_sha256": payload.jd_content_sha256,
        "candidate_evidence": (
            payload.candidate_evidence.model_dump()
            if payload.candidate_evidence is not None
            else None
        ),
        "job_fit_assessment": (
            payload.job_fit_assessment.model_dump()
            if payload.job_fit_assessment is not None
            else None
        ),
        "evidence_validation_diagnostics": [
            item.model_dump() for item in payload.evidence_validation_diagnostics
        ],
    }
    result = ATSResult(
        application_id=application.id,
        overall_score=payload.overall_score,
        screening_status=payload.screening_status,
        coverage_weight_pct=payload.coverage_weight_pct,
        applicable_weight_pct=payload.applicable_weight_pct,
        scoring_version=payload.scoring_version,
        config_version=payload.config_version,
        result_identity=payload.result_identity,
        resume_fingerprint=payload.resume_fingerprint,
        config_fingerprint=payload.config_fingerprint,
        jd_role=payload.jd_role,
        jd_version_number=payload.jd_version_number,
        jd_content_sha256=payload.jd_content_sha256,
        human_review_required=True,
        result_s3_key=payload.result_s3_key,
        category_scores={name: value.model_dump() for name, value in payload.category_scores.items()},
        matched_skills=payload.matched_skills,
        missing_skills=payload.missing_skills,
        evidence=evidence,
        explanation=payload.explanation,
        created_at=datetime.fromisoformat(payload.created_at.replace("Z", "+00:00")).replace(tzinfo=None),
    )
    db.add(result)
    application.processing_status = (
        "MANUAL_REVIEW" if payload.screening_status == "MANUAL_REVIEW"
        else "COMPLETED" if payload.overall_score is not None
        else "PENDING_EVIDENCE"
    )
    db.add(ApplicationEvent(
        application_id=application.id,
        event_type="ATS_RESULT_SYNCHRONIZED",
        status=payload.screening_status,
        message="Deterministic ATS result synchronized from the resume processing pipeline.",
        details={
            "result_identity": payload.result_identity,
            "scoring_version": payload.scoring_version,
            "config_version": payload.config_version,
            "jd_version_number": payload.jd_version_number,
        },
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(ATSResult).filter(ATSResult.result_identity == payload.result_identity).first()
        if existing and existing.application_id == application.id:
            _reconcile_application_processing_status(db, application, existing)
            return {"status": "already_synchronized", "result_id": existing.id, "result_identity": existing.result_identity}
        raise HTTPException(status_code=409, detail="The ATS result conflicts with an existing result identity.")
    db.refresh(result)
    return {"status": "synchronized", "result_id": result.id, "result_identity": result.result_identity}


@router.post("/failures", dependencies=[Depends(verify_internal_signature)])
def synchronize_processing_failure(payload: ATSProcessingFailureRequest, db: Session = Depends(get_db)):
    application = db.query(Application).filter(Application.id == payload.application_id).first()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    if payload.resume_fingerprint and payload.resume_fingerprint != application.resume_sha256:
        raise HTTPException(status_code=409, detail="The failure belongs to a different application resume version.")
    if payload.scoring_version is not None:
        config = application.job.ats_config or {}
        criteria = config.get("criteria") or {}
        current_identity_matches = (
            is_hr_approved_config(config)
            and payload.scoring_version == SCORING_VERSION
            and payload.config_version == config.get("version")
            and payload.config_fingerprint == config.get("fingerprint")
            and payload.jd_role == criteria.get("jd_role")
            and payload.jd_version_number == config.get("jd_version_number")
            and payload.jd_content_sha256 == config.get("jd_content_sha256")
            and payload.resume_fingerprint == application.resume_sha256
        )
        if not current_identity_matches:
            return {"status": "stale_failure_ignored", "application_id": application.id}
    completed = _current_result_for_application(db, application)
    if completed:
        _reconcile_application_processing_status(db, application, completed)
        return {"status": "result_already_synchronized", "result_id": completed.id}
    application.processing_status = "FAILED"
    db.add(ApplicationEvent(
        application_id=application.id,
        event_type="ATS_PROCESSING_FAILED",
        status=payload.failure_code,
        message=(
            "Temporary screening failure; the worker will retry this application."
            if payload.retryable
            else "Screening stopped because the resume or processing input needs correction; automatic retries were not scheduled."
        ),
        details={
            "failure_stage": payload.failure_stage,
            "failure_code": payload.failure_code,
            "retryable": payload.retryable,
        },
    ))
    db.commit()
    return {"status": "failure_recorded", "application_id": application.id}
