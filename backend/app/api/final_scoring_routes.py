from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.assessment import AssessmentAttempt, AssessmentInvitation, AssessmentResult
from app.models.final_scoring import FinalScoringPolicy, FinalScoringPolicyAudit
from app.models.interview import Interview
from app.models.recruitment import Application, ATSResult
from app.models.user import User
from app.schemas.final_scoring import FinalScoringPolicyApproval, FinalScoringPolicyCreate


router = APIRouter(prefix="/api/v1/final-scoring", tags=["Final Scoring"])
HR_ADMIN = ("HR Admin",)
REVIEW_ROLES = ("HR Admin", "Recruiter", "Interviewer", "Reviewer", "Super Admin")


def _serialize_policy(policy: FinalScoringPolicy | None):
    if policy is None:
        return None
    return {
        "id": policy.id,
        "version": policy.version,
        "name": policy.name,
        "weights": policy.weights,
        "status": policy.status,
        "created_by": policy.created_by,
        "approved_by": policy.approved_by,
        "approved_at": policy.approved_at,
        "created_at": policy.created_at,
    }


def _approved_policy(db: Session):
    return (
        db.query(FinalScoringPolicy)
        .filter(FinalScoringPolicy.status == "APPROVED")
        .order_by(FinalScoringPolicy.version.desc())
        .first()
    )


def _application_score(db: Session, application: Application, policy: FinalScoringPolicy | None) -> dict:
    latest_ats = (
        db.query(ATSResult)
        .filter(ATSResult.application_id == application.id)
        .order_by(ATSResult.created_at.desc(), ATSResult.id.desc())
        .first()
    )
    assessment_result = (
        db.query(AssessmentResult)
        .join(AssessmentAttempt, AssessmentResult.attempt_id == AssessmentAttempt.id)
        .join(AssessmentInvitation, AssessmentAttempt.invitation_id == AssessmentInvitation.id)
        .filter(AssessmentInvitation.application_id == application.id)
        .order_by(AssessmentResult.created_at.desc(), AssessmentResult.id.desc())
        .first()
    )
    interview = (
        db.query(Interview)
        .filter(
            Interview.application_id == application.id,
            Interview.status == "COMPLETED",
            Interview.scorecard_submitted_at.isnot(None),
            Interview.overall_score.isnot(None),
        )
        .order_by(Interview.scorecard_submitted_at.desc(), Interview.id.desc())
        .first()
    )

    ats_score = float(latest_ats.overall_score) if latest_ats and latest_ats.overall_score is not None else None
    if assessment_result is None:
        assessment_score = None
    elif assessment_result.review_status == "REVIEWED" and assessment_result.hr_score is not None:
        assessment_score = float(assessment_result.hr_score)
    elif not assessment_result.requires_hr_review and assessment_result.percentage is not None:
        assessment_score = float(assessment_result.percentage)
    else:
        assessment_score = None
    interview_score = float(interview.overall_score) if interview else None

    components = {
        "ats": {"score": ats_score, "source_id": latest_ats.id if latest_ats else None},
        "assessment": {"score": assessment_score, "source_id": assessment_result.id if assessment_result else None},
        "interview": {"score": interview_score, "source_id": interview.id if interview else None},
    }
    if policy is None:
        return {
            "application_id": application.id,
            "candidate_name": application.candidate.full_name,
            "job_title": application.job.title,
            "policy": None,
            "components": components,
            "final_score": None,
            "status": "POLICY_NOT_APPROVED",
            "missing_components": ["HR approval of a final scoring policy"],
        }

    missing = [
        key for key, weight in policy.weights.items()
        if float(weight) > 0 and components[key]["score"] is None
    ]
    available_weight = sum(
        float(policy.weights[key]) for key in policy.weights
        if components[key]["score"] is not None
    )
    final_score = None
    if not missing:
        final_score = round(sum(
            float(components[key]["score"]) * float(weight) / 100
            for key, weight in policy.weights.items()
            if float(weight) > 0
        ), 2)
    return {
        "application_id": application.id,
        "candidate_name": application.candidate.full_name,
        "job_title": application.job.title,
        "policy": {"id": policy.id, "version": policy.version, "name": policy.name, "weights": policy.weights},
        "components": components,
        "available_weight_pct": round(available_weight, 2),
        "final_score": final_score,
        "status": "COMPLETE" if final_score is not None else "INCOMPLETE",
        "missing_components": missing,
    }


@router.get("/policy")
def get_active_policy(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEW_ROLES)),
):
    return {"policy": _serialize_policy(_approved_policy(db))}


@router.get("/policies")
def list_policies(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*HR_ADMIN)),
):
    rows = db.query(FinalScoringPolicy).order_by(FinalScoringPolicy.version.desc()).limit(50).all()
    return {"policies": [_serialize_policy(item) for item in rows]}


@router.post("/policies", status_code=201)
def create_policy(
    payload: FinalScoringPolicyCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR_ADMIN)),
):
    version = (db.query(func.max(FinalScoringPolicy.version)).scalar() or 0) + 1
    weights = {
        "ats": payload.ats_weight,
        "assessment": payload.assessment_weight,
        "interview": payload.interview_weight,
    }
    policy = FinalScoringPolicy(
        version=version,
        name=payload.name,
        weights=weights,
        status="DRAFT",
        created_by=actor.id,
    )
    db.add(policy)
    db.flush()
    db.add(FinalScoringPolicyAudit(
        policy_id=policy.id,
        actor_user_id=actor.id,
        action="CREATED",
        reason=payload.reason,
        details={"weights": weights},
    ))
    db.commit()
    db.refresh(policy)
    return {"policy": _serialize_policy(policy)}


@router.post("/policies/{policy_id}/approve")
def approve_policy(
    policy_id: int,
    payload: FinalScoringPolicyApproval,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR_ADMIN)),
):
    policy = db.query(FinalScoringPolicy).filter(FinalScoringPolicy.id == policy_id).first()
    if policy is None:
        raise HTTPException(status_code=404, detail="Final scoring policy not found.")
    if policy.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only a draft scoring policy can be approved.")
    previous = _approved_policy(db)
    if previous:
        previous.status = "RETIRED"
    policy.status = "APPROVED"
    policy.approved_by = actor.id
    policy.approved_at = datetime.utcnow()
    db.add(FinalScoringPolicyAudit(
        policy_id=policy.id,
        actor_user_id=actor.id,
        action="APPROVED",
        reason=payload.reason,
        details={"replaced_policy_id": previous.id if previous else None},
    ))
    db.commit()
    db.refresh(policy)
    return {"policy": _serialize_policy(policy)}


@router.get("/applications")
def list_application_final_scores(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEW_ROLES)),
):
    policy = _approved_policy(db)
    applications = (
        db.query(Application)
        .options(joinedload(Application.candidate), joinedload(Application.job))
        .order_by(Application.created_at.desc(), Application.id.desc())
        .limit(250)
        .all()
    )
    return {
        "policy": _serialize_policy(policy),
        "total": len(applications),
        "applications": [_application_score(db, item, policy) for item in applications],
    }


@router.get("/applications/{application_id}")
def get_application_final_score(
    application_id: int,
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEW_ROLES)),
):
    application = (
        db.query(Application)
        .options(joinedload(Application.candidate), joinedload(Application.job))
        .filter(Application.id == application_id)
        .first()
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    return _application_score(db, application, _approved_policy(db))
