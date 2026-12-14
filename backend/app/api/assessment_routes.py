from __future__ import annotations

import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.assessment import (
    AssessmentAnswer, AssessmentAttempt, AssessmentBlueprint, AssessmentInvitation,
    AssessmentQuestion, AssessmentQuestionVersion, AssessmentResult, AssessmentSection,
    NotificationDelivery, ProctoringEvent, ProctoringReviewAction,
)
from app.models.job import Job
from app.models.recruitment import Application, ApplicationEvent, Candidate
from app.models.user import User
from app.schemas.assessment import (
    AnswerSaveRequest, BlueprintCreate, BlueprintUpdate, ConsentRequest,
    HRReviewRequest, InvitationCreate, QuestionInput,
    ProctoringEventRequest, ProctoringReviewRequest, CodeExecutionRequest,
)
from app.services import assessment_notifications
from app.services.code_execution import (
    CodeExecutionNotConfigured, CodeExecutionProviderError, execute_candidate_code,
)


router = APIRouter(prefix="/api/v1/assessments", tags=["Assessments"])
candidate_router = APIRouter(prefix="/api/v1/candidate-assessments", tags=["Candidate Assessments"])
HR = ("HR Admin", "Recruiter")
REVIEWERS = ("HR Admin", "Recruiter", "Interviewer", "Reviewer")
PROCTORING_CONSENT_VERSION = "browser-telemetry-v1"


def _now() -> datetime:
    return datetime.utcnow()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _question_snapshot(question: AssessmentQuestion) -> dict:
    return {
        "question_text": question.question_text,
        "question_type": question.question_type,
        "difficulty": question.difficulty,
        "marks": question.marks,
        "options": question.options or [],
        "answer_key": question.answer_key,
        "rubric": question.rubric,
        "source": question.source,
    }


def _blueprint_payload(blueprint: AssessmentBlueprint, *, include_keys: bool = True) -> dict:
    sections = []
    for section in blueprint.sections:
        questions = []
        for question in section.questions:
            item = {
                "id": question.id,
                "question_text": question.question_text,
                "question_type": question.question_type,
                "difficulty": question.difficulty,
                "marks": question.marks,
                "options": question.options or [],
                "source": question.source,
                "version": question.version,
                "active": question.active,
            }
            if include_keys:
                item["answer_key"] = question.answer_key
                item["rubric"] = question.rubric
            questions.append(item)
        sections.append({
            "id": section.id, "name": section.name, "description": section.description,
            "position": section.position, "duration_minutes": section.duration_minutes,
            "questions": questions,
        })
    return {
        "id": blueprint.id, "job_id": blueprint.job_id, "title": blueprint.title,
        "description": blueprint.description, "duration_minutes": blueprint.duration_minutes,
        "passing_score": blueprint.passing_score, "status": blueprint.status,
        "version": blueprint.version, "published_at": blueprint.published_at,
        "created_at": blueprint.created_at, "sections": sections,
        "question_count": sum(len(section["questions"]) for section in sections),
    }


def _write_sections(db: Session, blueprint: AssessmentBlueprint, sections, actor_id: int) -> None:
    """Apply draft structure updates without deleting section/question history."""
    existing_sections = list(blueprint.sections)
    by_name = {section.name.strip().casefold(): section for section in existing_sections}

    # Move current positions out of the target range first to avoid the unique
    # (blueprint_id, position) constraint during section reordering.
    for section in existing_sections:
        section.position += 100000
    db.flush()

    requested_ids: set[int] = set()
    for position, section_data in enumerate(sections):
        normalized_name = section_data.name.strip().casefold()
        section = by_name.get(normalized_name)
        if section is None:
            section = AssessmentSection(
                blueprint_id=blueprint.id,
                name=section_data.name.strip(),
                description=section_data.description,
                position=position,
                duration_minutes=section_data.duration_minutes,
            )
            db.add(section)
            db.flush()
            existing_sections.append(section)
            by_name[normalized_name] = section
        else:
            section.name = section_data.name.strip()
            section.description = section_data.description
            section.duration_minutes = section_data.duration_minutes
            section.position = position
        requested_ids.add(section.id)

        active_questions = {
            question.question_text.strip().casefold(): question
            for question in section.questions
            if question.active
        }
        for question_data in section_data.questions:
            normalized_text = question_data.question_text.strip().casefold()
            question = active_questions.get(normalized_text)
            if question is None:
                question = AssessmentQuestion(
                    section_id=section.id,
                    question_text=question_data.question_text.strip(),
                    question_type=question_data.question_type,
                    difficulty=question_data.difficulty,
                    marks=question_data.marks,
                    options=question_data.options,
                    answer_key=question_data.answer_key,
                    rubric=question_data.rubric,
                    source=question_data.source,
                )
                db.add(question)
                db.flush()
                db.add(AssessmentQuestionVersion(
                    question_id=question.id,
                    version_number=1,
                    snapshot=_question_snapshot(question),
                    changed_by=actor_id,
                ))
                active_questions[normalized_text] = question
                continue

            previous_snapshot = _question_snapshot(question)
            question.question_text = question_data.question_text.strip()
            question.question_type = question_data.question_type
            question.difficulty = question_data.difficulty
            question.marks = question_data.marks
            question.options = question_data.options
            question.answer_key = question_data.answer_key
            question.rubric = question_data.rubric
            question.source = question_data.source
            current_snapshot = _question_snapshot(question)
            if current_snapshot != previous_snapshot:
                question.version += 1
                question.updated_at = _now()
                db.add(AssessmentQuestionVersion(
                    question_id=question.id,
                    version_number=question.version,
                    snapshot=current_snapshot,
                    changed_by=actor_id,
                ))

    # A section omitted from an update remains in the blueprint, with all its
    # questions and version rows intact. It is placed after explicitly ordered sections.
    next_position = len(sections)
    retained = [item for item in existing_sections if item.id not in requested_ids]
    for offset, section in enumerate(retained):
        section.position = next_position + offset


def _load_blueprint(db: Session, blueprint_id: int) -> AssessmentBlueprint:
    blueprint = (
        db.query(AssessmentBlueprint)
        .options(joinedload(AssessmentBlueprint.sections).joinedload(AssessmentSection.questions))
        .filter(AssessmentBlueprint.id == blueprint_id)
        .first()
    )
    if not blueprint:
        raise HTTPException(status_code=404, detail="Assessment blueprint not found.")
    return blueprint


def _public_invitation(db: Session, token: str) -> AssessmentInvitation:
    if not token or len(token) < 32 or len(token) > 256:
        raise HTTPException(status_code=404, detail="Invitation is invalid or unavailable.")
    invitation = (
        db.query(AssessmentInvitation)
        .options(
            joinedload(AssessmentInvitation.application).joinedload(Application.candidate),
            joinedload(AssessmentInvitation.application).joinedload(Application.job),
            joinedload(AssessmentInvitation.blueprint)
                .joinedload(AssessmentBlueprint.sections)
                .joinedload(AssessmentSection.questions),
            joinedload(AssessmentInvitation.attempt).joinedload(AssessmentAttempt.result),
        )
        .filter(AssessmentInvitation.token_hash == _token_hash(token))
        .first()
    )
    if not invitation or invitation.status in {"REVOKED", "EXPIRED", "DECLINED"}:
        raise HTTPException(status_code=404, detail="Invitation is invalid or unavailable.")
    if invitation.expires_at <= _now() and invitation.status not in {"SUBMITTED"}:
        # If the candidate already started, persist a final result before closing
        # the invitation so a later result lookup remains available.
        if invitation.attempt and invitation.attempt.status == "IN_PROGRESS":
            _submit_attempt(db, invitation, invitation.attempt)
        else:
            invitation.status = "EXPIRED"
        db.commit()
        raise HTTPException(
            status_code=410,
            detail="This assessment invitation has expired. Any active attempt was submitted automatically.",
        )
    return invitation


def _invitation_summary(invitation: AssessmentInvitation) -> dict:
    attempt = invitation.attempt
    return {
        "id": invitation.id,
        "status": invitation.status,
        "expires_at": invitation.expires_at,
        "consented_at": invitation.consented_at,
        "proctoring_enabled": invitation.proctoring_consented_at is not None,
        "proctoring_consent_version": invitation.proctoring_consent_version,
        "candidate_name": invitation.application.candidate.full_name,
        "job_title": invitation.application.job.title,
        "assessment_title": invitation.blueprint.title,
        "duration_minutes": invitation.blueprint.duration_minutes,
        "attempt_status": attempt.status if attempt else None,
        "submitted_at": attempt.submitted_at if attempt else None,
    }


def _record_delivery(
    db: Session,
    invitation: AssessmentInvitation,
    channel: str,
    recipient: str,
    invitation_url: str,
) -> dict:
    previous_attempt = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.invitation_id == invitation.id,
            NotificationDelivery.channel == channel,
        )
        .count()
    )
    attempt_number = previous_attempt + 1
    idem = hashlib.sha256(
        f"assessment-invitation:{invitation.id}:{channel}:{attempt_number}".encode()
    ).hexdigest()
    delivery_reference = secrets.token_urlsafe(24)
    if channel == "EMAIL":
        result = assessment_notifications.send_email(
            recipient,
            f"Assessment invitation: {invitation.blueprint.title}",
            f"Hello {invitation.application.candidate.full_name},\\n\\n"
            f"You are invited to complete {invitation.blueprint.title} for {invitation.application.job.title}.\\n"
            f"Open your secure assessment link: {invitation_url}\\n\\n"
            f"This link expires at {invitation.expires_at.isoformat()} UTC.",
            delivery_reference=delivery_reference,
        )
    else:
        result = assessment_notifications.send_whatsapp(
            recipient, invitation_url, delivery_reference=delivery_reference
        )
    delivery = NotificationDelivery(
        invitation_id=invitation.id,
        idempotency_key=idem,
        channel=channel,
        provider=result.get("provider", "UNKNOWN"),
        recipient=recipient,
        delivery_reference=delivery_reference,
        status=result["status"],
        provider_message_id=result.get("message_id"),
        response_code=result.get("status"),
        response_summary=result.get("summary", "Provider response recorded."),
        attempt_count=1,
    )
    db.add(delivery)
    return {
        "channel": channel,
        "status": delivery.status,
        "provider": delivery.provider,
        "summary": delivery.response_summary,
    }

def _create_invitation(
    db: Session,
    application: Application,
    blueprint: AssessmentBlueprint,
    actor: User,
    expires_in_hours: int,
    channels: list[str],
) -> tuple[AssessmentInvitation, list[dict], str]:
    existing = db.query(AssessmentInvitation).filter(
        AssessmentInvitation.application_id == application.id,
        AssessmentInvitation.blueprint_id == blueprint.id,
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Application {application.id} already has an invitation for this assessment.")
    token = secrets.token_urlsafe(48)
    invitation = AssessmentInvitation(
        application_id=application.id,
        blueprint_id=blueprint.id,
        token_hash=_token_hash(token),
        status="PENDING",
        expires_at=_now() + timedelta(hours=expires_in_hours),
        created_by=actor.id,
    )
    db.add(invitation)
    db.flush()
    base_url = os.getenv("FRONTEND_PUBLIC_URL", "http://127.0.0.1:5173").rstrip("/")
    invitation_url = f"{base_url}/candidate-view/invitation#token={token}"
    deliveries = []
    for channel in channels:
        recipient = application.candidate.email if channel == "EMAIL" else (application.candidate.phone or "")
        if not recipient:
            result = {"status": "NOT_CONFIGURED", "provider": "NONE", "summary": f"Candidate has no {channel.lower()} recipient."}
            count = db.query(NotificationDelivery).filter(
                NotificationDelivery.invitation_id == invitation.id,
                NotificationDelivery.channel == channel,
            ).count()
            db.add(NotificationDelivery(
                invitation_id=invitation.id,
                idempotency_key=hashlib.sha256(f"assessment-invitation:{invitation.id}:{channel}:{count+1}".encode()).hexdigest(),
                channel=channel,
                provider=result["provider"],
                recipient="",
                status=result["status"],
                response_code=result["status"],
                response_summary=result["summary"],
                attempt_count=1,
            ))
            deliveries.append({"channel": channel, **result})
        else:
            deliveries.append(_record_delivery(db, invitation, channel, recipient, invitation_url))
    if any(item["status"] == "ACCEPTED" for item in deliveries):
        invitation.status = "SENT"
        invitation.sent_at = _now()
    return invitation, deliveries, invitation_url


def _attempt_questions(blueprint: AssessmentBlueprint) -> list[dict]:
    result = []
    for section in blueprint.sections:
        for question in section.questions:
            if not question.active:
                continue
            result.append({
                "id": question.id,
                "section": section.name,
                "question_text": question.question_text,
                "question_type": question.question_type,
                "difficulty": question.difficulty,
                "marks": question.marks,
                "options": question.options or [],
            })
    return result


@router.post("/")
def create_blueprint(
    payload: BlueprintCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    blueprint = AssessmentBlueprint(
        job_id=job.id, title=payload.title.strip(), description=payload.description,
        duration_minutes=payload.duration_minutes, passing_score=payload.passing_score,
        status="DRAFT", version=1, created_by=actor.id,
    )
    db.add(blueprint)
    db.flush()
    _write_sections(db, blueprint, payload.sections, actor.id)
    db.commit()
    return _blueprint_payload(_load_blueprint(db, blueprint.id))


@router.get("/")
def list_blueprints(
    job_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEWERS)),
):
    query = db.query(AssessmentBlueprint)
    if job_id is not None:
        query = query.filter(AssessmentBlueprint.job_id == job_id)
    rows = query.order_by(AssessmentBlueprint.created_at.desc()).all()
    return {"total": len(rows), "assessments": [_blueprint_payload(_load_blueprint(db, row.id)) for row in rows]}


@router.get("/blueprint/{blueprint_id}")
def get_blueprint(
    blueprint_id: int,
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEWERS)),
):
    return _blueprint_payload(_load_blueprint(db, blueprint_id))


@router.put("/{blueprint_id}")
def update_blueprint(
    blueprint_id: int,
    payload: BlueprintUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    blueprint = _load_blueprint(db, blueprint_id)
    if blueprint.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only draft assessments can be edited.")
    for field in ("title", "description", "duration_minutes", "passing_score"):
        value = getattr(payload, field)
        if value is not None:
            setattr(blueprint, field, value.strip() if field == "title" else value)
    if payload.sections is not None:
        blueprint.version += 1
        _write_sections(db, blueprint, payload.sections, actor.id)
    db.commit()
    return _blueprint_payload(_load_blueprint(db, blueprint.id))


@router.post("/{blueprint_id}/publish")
def publish_blueprint(
    blueprint_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    blueprint = _load_blueprint(db, blueprint_id)
    if blueprint.status == "PUBLISHED":
        return {"status": "already_published", "assessment": _blueprint_payload(blueprint)}
    questions = [q for section in blueprint.sections for q in section.questions if q.active]
    if not questions:
        raise HTTPException(status_code=409, detail="Add at least one active question before publishing.")
    for question in questions:
        if question.question_type == "MCQ":
            options = question.options or []
            if (
                len(options) < 2
                or len(options) > 10
                or any(not isinstance(option, str) or not option.strip() for option in options)
                or len({option.strip().casefold() for option in options}) != len(options)
                or not isinstance(question.answer_key, str)
                or question.answer_key not in options
            ):
                raise HTTPException(status_code=409, detail=f"MCQ question {question.id} needs unique options and a correct answer that exactly matches one option.")
    blueprint.status = "PUBLISHED"
    blueprint.published_at = _now()
    db.commit()
    return {"status": "published", "assessment": _blueprint_payload(_load_blueprint(db, blueprint.id))}


@router.post("/{blueprint_id}/sections/{section_id}/questions")
def create_question(
    blueprint_id: int,
    section_id: int,
    payload: QuestionInput,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    """Persist a manually-authored question without replacing existing question history."""
    blueprint = _load_blueprint(db, blueprint_id)
    if blueprint.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Questions can only be added to a draft assessment.")
    section = db.query(AssessmentSection).filter(
        AssessmentSection.id == section_id,
        AssessmentSection.blueprint_id == blueprint.id,
    ).first()
    if not section:
        raise HTTPException(status_code=404, detail="Assessment section not found.")
    question = AssessmentQuestion(
        section_id=section.id,
        question_text=payload.question_text.strip(),
        question_type=payload.question_type,
        difficulty=payload.difficulty,
        marks=payload.marks,
        options=payload.options,
        answer_key=payload.answer_key,
        rubric=payload.rubric,
        source=payload.source,
    )
    db.add(question)
    db.flush()
    db.add(AssessmentQuestionVersion(
        question_id=question.id,
        version_number=1,
        snapshot=_question_snapshot(question),
        changed_by=actor.id,
    ))
    db.commit()
    return {
        "status": "created",
        "question_id": question.id,
        "version": question.version,
        "assessment": _blueprint_payload(_load_blueprint(db, blueprint.id)),
    }


@router.post("/{blueprint_id}/generate")
def generate_questions(
    blueprint_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    blueprint = _load_blueprint(db, blueprint_id)
    if blueprint.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Questions can only be generated for a draft assessment.")
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="GEMINI_API_KEY or GOOGLE_API_KEY is not configured for the FastAPI service.")
    job = db.query(Job).filter(Job.id == blueprint.job_id).first()
    prompt = {
        "task": "Generate interview assessment questions for the job. Return strict JSON only.",
        "job": {"title": job.title, "department": job.department, "description": job.description or "", "skills": job.skills or []},
        "assessment": {"title": blueprint.title, "sections": [{"name": s.name, "description": s.description} for s in blueprint.sections]},
        "schema": {"questions": [{"section_name": "section name", "question_text": "question", "question_type": "MCQ or SUBJECTIVE or SCENARIO", "difficulty": "Easy/Medium/Hard", "marks": 5, "options": ["A","B","C","D"], "correct_option": "A", "rubric": {"criteria": ["criterion"]}}]},
        "rules": ["Generate four choices and correct_option for MCQ.", "For subjective and scenario questions, include a rubric, but do not assign a candidate score.", "Do not include candidate personal data.", "Generate up to 5 questions per section."],
    }
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            contents=json.dumps(prompt, ensure_ascii=False),
            config={"response_mime_type": "application/json"},
        )
        generated = json.loads(response.text or "{}").get("questions", [])
    except Exception:
        raise HTTPException(status_code=502, detail="The configured AI provider did not return valid assessment questions.")
    sections_by_name = {section.name.casefold(): section for section in blueprint.sections}
    existing_text_by_section = {
        section.id: {question.question_text.strip().casefold() for question in section.questions if question.active}
        for section in blueprint.sections
    }
    generated_by_section: dict[int, int] = {}
    valid_candidates = 0
    saved = 0
    for item in generated:
        if not isinstance(item, dict):
            continue
        section = sections_by_name.get(str(item.get("section_name", "")).casefold())
        if not section or generated_by_section.get(section.id, 0) >= 5:
            continue
        question_text = item.get("question_text")
        if not isinstance(question_text, str):
            continue
        question_text = question_text.strip()
        if len(question_text) < 8 or len(question_text) > 5000:
            continue
        normalized_text = question_text.casefold()
        qtype = str(item.get("question_type", "SUBJECTIVE")).upper()
        if qtype not in {"MCQ", "SUBJECTIVE", "SCENARIO"}:
            qtype = "SUBJECTIVE"
        options = item.get("options", []) if qtype == "MCQ" else []
        if qtype == "MCQ":
            if (
                not isinstance(options, list)
                or len(options) < 2
                or len(options) > 10
                or any(not isinstance(option, str) or not option.strip() for option in options)
                or len({option.strip().casefold() for option in options}) != len(options)
            ):
                continue
            options = [option.strip() for option in options]
            answer_key = item.get("correct_option")
            if not isinstance(answer_key, str) or answer_key not in options:
                continue
        else:
            answer_key = None

        try:
            marks = float(item.get("marks", 5))
        except (TypeError, ValueError):
            continue
        if not 0 < marks <= 100:
            continue
        difficulty = str(item.get("difficulty", "Medium"))[:30]
        rubric = item.get("rubric") if isinstance(item.get("rubric"), dict) else None
        valid_candidates += 1
        if normalized_text in existing_text_by_section[section.id]:
            continue
        question = AssessmentQuestion(
            section_id=section.id,
            question_text=question_text,
            question_type=qtype,
            difficulty=difficulty,
            marks=marks,
            options=options,
            answer_key=answer_key,
            rubric=rubric,
            source="AI_GENERATED",
        )
        db.add(question)
        db.flush()
        db.add(AssessmentQuestionVersion(
            question_id=question.id, version_number=1,
            snapshot=_question_snapshot(question), changed_by=actor.id,
        ))
        existing_text_by_section[section.id].add(normalized_text)
        generated_by_section[section.id] = generated_by_section.get(section.id, 0) + 1
        saved += 1
    if not saved and not valid_candidates:
        db.rollback()
        raise HTTPException(status_code=502, detail="The AI provider returned no new valid questions for the configured sections.")
    db.commit()
    return {
        "status": "generated" if saved else "already_up_to_date",
        "generated_count": saved,
        "assessment": _blueprint_payload(_load_blueprint(db, blueprint.id)),
    }


@router.put("/questions/{question_id}")
def update_question(
    question_id: int,
    payload: QuestionInput,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    question = (
        db.query(AssessmentQuestion)
        .options(joinedload(AssessmentQuestion.section).joinedload(AssessmentSection.blueprint))
        .filter(AssessmentQuestion.id == question_id)
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Assessment question not found.")
    if question.section.blueprint.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Questions in a published assessment are immutable.")
    question.version += 1
    question.question_text = payload.question_text.strip()
    question.question_type = payload.question_type
    question.difficulty = payload.difficulty
    question.marks = payload.marks
    question.options = payload.options
    question.answer_key = payload.answer_key
    question.rubric = payload.rubric
    question.source = payload.source
    question.updated_at = _now()
    db.add(AssessmentQuestionVersion(
        question_id=question.id,
        version_number=question.version,
        snapshot=_question_snapshot(question),
        changed_by=actor.id,
    ))
    db.commit()
    return {"status": "updated", "question_id": question.id, "version": question.version}


@router.delete("/questions/{question_id}")
def deactivate_question(
    question_id: int,
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*HR)),
):
    question = (
        db.query(AssessmentQuestion)
        .options(joinedload(AssessmentQuestion.section).joinedload(AssessmentSection.blueprint))
        .filter(AssessmentQuestion.id == question_id)
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Assessment question not found.")
    if question.section.blueprint.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Questions in a published assessment are immutable.")
    question.active = False
    question.updated_at = _now()
    db.commit()
    return {"status": "deactivated", "question_id": question.id}



@router.get("/proctoring/events")
def list_proctoring_events(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEWERS)),
):
    rows = (
        db.query(ProctoringEvent)
        .order_by(ProctoringEvent.received_at.desc(), ProctoringEvent.id.desc())
        .limit(500)
        .all()
    )
    events = []
    for event in rows:
        invitation = event.invitation
        application = invitation.application
        actions = [
            {
                "id": action.id,
                "action": action.action,
                "reason": action.reason,
                "reviewer": action.reviewer.full_name if action.reviewer else None,
                "reviewed_at": action.created_at,
            }
            for action in event.review_actions
        ]
        events.append({
            "id": event.id,
            "attempt_id": event.attempt_id,
            "application_id": application.id,
            "candidate_name": application.candidate.full_name,
            "job_title": application.job.title,
            "assessment_title": invitation.blueprint.title,
            "event_type": event.event_type,
            "occurred_at": event.occurred_at,
            "received_at": event.received_at,
            "evidence_quality": "UNVERIFIED_CLIENT_REPORTED",
            "event_data": event.event_data,
            "review_actions": actions,
            "latest_action": actions[-1]["action"] if actions else "UNREVIEWED",
        })
    return {
        "total": len(events),
        "events": events,
        "evidence_note": "Browser events are client-reported indicators, not proof of misconduct. Webcam or microphone media is not collected.",
    }


@router.post("/proctoring/events/{event_id}/review")
def review_proctoring_event(
    event_id: int,
    payload: ProctoringReviewRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*REVIEWERS)),
):
    event = db.query(ProctoringEvent).filter(ProctoringEvent.id == event_id).first()
    if event is None:
        raise HTTPException(status_code=404, detail="Proctoring event not found.")
    action = ProctoringReviewAction(
        event_id=event.id,
        reviewer_id=actor.id,
        action=payload.action,
        reason=payload.reason,
    )
    db.add(action)
    db.commit()
    db.refresh(action)
    return {
        "status": "review_recorded",
        "event_id": event.id,
        "action_id": action.id,
        "action": action.action,
        "reviewed_at": action.created_at,
    }


@router.get("/monitoring/sessions")
def list_live_exam_sessions(
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEWERS)),
):
    """Return active exam-session metadata; never expose candidate answers or proctoring claims."""
    attempts = (
        db.query(AssessmentAttempt)
        .options(
            joinedload(AssessmentAttempt.invitation)
                .joinedload(AssessmentInvitation.application)
                .joinedload(Application.candidate),
            joinedload(AssessmentAttempt.invitation)
                .joinedload(AssessmentInvitation.application)
                .joinedload(Application.job),
            joinedload(AssessmentAttempt.invitation)
                .joinedload(AssessmentInvitation.blueprint)
                .joinedload(AssessmentBlueprint.sections)
                .joinedload(AssessmentSection.questions),
            joinedload(AssessmentAttempt.answers)
                .joinedload(AssessmentAnswer.question),
        )
        .filter(AssessmentAttempt.status == "IN_PROGRESS")
        .order_by(AssessmentAttempt.started_at.desc(), AssessmentAttempt.id.desc())
        .all()
    )
    observed_at = _now()
    sessions = []
    for attempt in attempts:
        invitation = attempt.invitation
        application = invitation.application
        candidate = application.candidate
        job = application.job
        blueprint = invitation.blueprint
        total_questions = sum(
            1
            for section in blueprint.sections
            for question in section.questions
            if question.active
        )
        answered_ids = {
            answer.question_id
            for answer in attempt.answers
            if answer.question is not None and answer.question.active
        }
        answered_count = min(len(answered_ids), total_questions)
        expired = attempt.expires_at <= observed_at
        sessions.append({
            "attempt_id": attempt.id,
            "invitation_id": invitation.id,
            "application_id": application.id,
            "candidate_name": candidate.full_name if candidate else "Unknown candidate",
            "candidate_email": candidate.email if candidate else None,
            "job_id": job.id if job else None,
            "job_title": job.title if job else "Unknown job",
            "assessment_title": blueprint.title,
            "status": "TIME_EXPIRED" if expired else "IN_PROGRESS",
            "started_at": attempt.started_at,
            "expires_at": attempt.expires_at,
            "last_saved_at": attempt.last_saved_at,
            "last_activity_at": attempt.last_saved_at or attempt.started_at,
            "answered_questions": answered_count,
            "total_questions": total_questions,
            "progress_pct": round(answered_count / total_questions * 100, 1) if total_questions else 0.0,
        })
    return {
        "observed_at": observed_at,
        "total": len(sessions),
        "active_count": sum(item["status"] == "IN_PROGRESS" for item in sessions),
        "expired_count": sum(item["status"] == "TIME_EXPIRED" for item in sessions),
        "sessions": sessions,
    }


@router.get("/provider-status")
def provider_status(_actor: User = Depends(require_roles(*REVIEWERS))):
    smtp_ready = bool(os.getenv("SMTP_HOST", "").strip() and os.getenv("SMTP_FROM", "").strip())
    whatsapp_ready = bool(
        os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
        and os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
        and os.getenv("WHATSAPP_TEMPLATE_NAME", "").strip()
    )
    gemini_ready = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    return {
        "email": "CONFIGURED" if smtp_ready else "NOT_CONFIGURED",
        "whatsapp": "CONFIGURED" if whatsapp_ready else "NOT_CONFIGURED",
        "assessment_ai": "CONFIGURED" if gemini_ready else "NOT_CONFIGURED",
        "proctoring": "NOT_CONFIGURED",
        "code_execution": "NOT_CONFIGURED",
    }


@router.post("/invitations")
def issue_invitations(
    payload: InvitationCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    blueprint = _load_blueprint(db, payload.blueprint_id)
    if blueprint.status != "PUBLISHED":
        raise HTTPException(status_code=409, detail="Publish the assessment before inviting candidates.")
    if len(set(payload.application_ids)) != len(payload.application_ids):
        raise HTTPException(status_code=422, detail="Application IDs must be unique.")
    applications = (
        db.query(Application).options(joinedload(Application.candidate), joinedload(Application.job))
        .filter(Application.id.in_(payload.application_ids)).all()
    )
    by_id = {application.id: application for application in applications}
    missing = sorted(set(payload.application_ids) - set(by_id))
    if missing:
        raise HTTPException(status_code=404, detail=f"Application records not found: {missing}")
    for application in applications:
        if application.job_id != blueprint.job_id:
            raise HTTPException(status_code=409, detail=f"Application {application.id} belongs to a different job.")
        if application.status in {"REJECTED", "WITHDRAWN"}:
            raise HTTPException(status_code=409, detail=f"Application {application.id} is not eligible for assessment.")
    created = []
    try:
        for application in applications:
            invitation, deliveries, invitation_url = _create_invitation(
                db, application, blueprint, actor, payload.expires_in_hours, payload.channels,
            )
            created.append({"invitation_id": invitation.id, "application_id": application.id, "status": invitation.status, "candidate_invitation_url": invitation_url, "deliveries": deliveries})
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="One or more applications already have invitations for this assessment.")
    return {"total": len(created), "invitations": created}


@router.get("/invitations")
def list_invitations(
    blueprint_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEWERS)),
):
    query = db.query(AssessmentInvitation).options(
        joinedload(AssessmentInvitation.application).joinedload(Application.candidate),
        joinedload(AssessmentInvitation.blueprint),
        joinedload(AssessmentInvitation.notifications),
        joinedload(AssessmentInvitation.attempt),
    )
    if blueprint_id:
        query = query.filter(AssessmentInvitation.blueprint_id == blueprint_id)
    items = query.order_by(AssessmentInvitation.created_at.desc()).all()
    return {
        "total": len(items),
        "invitations": [{
            "id": item.id, "application_id": item.application_id,
            "candidate_name": item.application.candidate.full_name,
            "candidate_email": item.application.candidate.email,
            "assessment_title": item.blueprint.title,
            "status": item.status, "expires_at": item.expires_at,
            "attempt_status": item.attempt.status if item.attempt else None,
            "deliveries": [{
                "id": d.id, "channel": d.channel, "provider": d.provider,
                "status": d.status, "attempt_count": d.attempt_count,
                "summary": d.response_summary, "created_at": d.created_at,
            } for d in item.notifications],
        } for item in items],
    }


@router.post("/invitations/{invitation_id}/retry")
def retry_invitation_delivery(
    invitation_id: int,
    channel: str = Query(..., pattern="^(EMAIL|WHATSAPP)$"),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    invitation = (
        db.query(AssessmentInvitation)
        .options(
            joinedload(AssessmentInvitation.application).joinedload(Application.candidate),
            joinedload(AssessmentInvitation.application).joinedload(Application.job),
            joinedload(AssessmentInvitation.blueprint),
        )
        .filter(AssessmentInvitation.id == invitation_id)
        .first()
    )
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found.")

    # Serialize token rotation for this invitation. A retry reissues one fresh
    # token through every channel previously used, keeping all sent links valid.
    invitation = (
        db.query(AssessmentInvitation)
        .populate_existing()
        .with_for_update()
        .filter(AssessmentInvitation.id == invitation_id)
        .first()
    )
    if invitation.status in {"SUBMITTED", "REVOKED", "EXPIRED", "DECLINED"} or invitation.expires_at <= _now():
        raise HTTPException(status_code=409, detail="This invitation cannot be redelivered.")

    candidate = invitation.application.candidate
    requested_recipient = candidate.email if channel == "EMAIL" else (candidate.phone or "")
    if not requested_recipient:
        raise HTTPException(status_code=409, detail=f"Candidate has no {channel.lower()} recipient.")

    previous_channels = {
        item[0] for item in db.query(NotificationDelivery.channel)
        .filter(NotificationDelivery.invitation_id == invitation.id)
        .distinct()
        .all()
    }
    channels_to_resend = sorted(previous_channels | {channel})
    token = secrets.token_urlsafe(48)
    invitation.token_hash = _token_hash(token)
    invitation.status = "PENDING"
    base_url = os.getenv("FRONTEND_PUBLIC_URL", "http://127.0.0.1:5173").rstrip("/")
    invitation_url = f"{base_url}/candidate-view/invitation#token={token}"

    deliveries = []
    for resend_channel in channels_to_resend:
        recipient = candidate.email if resend_channel == "EMAIL" else (candidate.phone or "")
        if not recipient:
            deliveries.append({
                "channel": resend_channel,
                "status": "NOT_CONFIGURED",
                "provider": "NONE",
                "summary": f"Candidate has no {resend_channel.lower()} recipient; no message was sent.",
            })
            continue
        deliveries.append(_record_delivery(
            db, invitation, resend_channel, recipient, invitation_url,
        ))

    if any(item["status"] == "ACCEPTED" for item in deliveries):
        invitation.status = "SENT"
        invitation.sent_at = _now()
    db.commit()
    requested_delivery = next(item for item in deliveries if item["channel"] == channel)
    return {
        "status": requested_delivery["status"],
        "delivery": requested_delivery,
        "deliveries": deliveries,
        "invitation_status": invitation.status,
        "candidate_invitation_url": invitation_url,
        "token_rotated": True,
    }


@router.post("/invitations/{invitation_id}/revoke")
def revoke_invitation(
    invitation_id: int,
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*HR)),
):
    invitation = db.query(AssessmentInvitation).filter(AssessmentInvitation.id == invitation_id).first()
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    if invitation.status == "SUBMITTED":
        raise HTTPException(status_code=409, detail="A submitted assessment cannot be revoked.")
    invitation.status = "REVOKED"
    db.commit()
    return {"status": "revoked", "invitation_id": invitation.id}


@router.get("/results")
def list_assessment_results(
    blueprint_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*REVIEWERS)),
):
    query = db.query(AssessmentResult).join(AssessmentAttempt).join(AssessmentInvitation).options(
        joinedload(AssessmentResult.attempt)
            .joinedload(AssessmentAttempt.invitation)
            .joinedload(AssessmentInvitation.application)
            .joinedload(Application.candidate),
    )
    if blueprint_id:
        query = query.filter(AssessmentInvitation.blueprint_id == blueprint_id)
    rows = query.order_by(AssessmentResult.created_at.desc()).all()
    return {"total": len(rows), "results": [{
        "id": result.id, "attempt_id": result.attempt_id,
        "candidate_name": result.attempt.invitation.application.candidate.full_name,
        "candidate_email": result.attempt.invitation.application.candidate.email,
        "application_id": result.attempt.invitation.application_id,
        "assessment_title": result.attempt.invitation.blueprint.title,
        "auto_score": result.auto_score, "total_marks": result.total_marks,
        "percentage": result.percentage, "breakdown": result.breakdown,
        "requires_hr_review": result.requires_hr_review, "review_status": result.review_status,
        "hr_score": result.hr_score, "hr_review_notes": result.hr_review_notes,
        "created_at": result.created_at,
    } for result in rows]}


@router.post("/results/{result_id}/review")
def review_assessment_result(
    result_id: int,
    payload: HRReviewRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR)),
):
    result = db.query(AssessmentResult).filter(AssessmentResult.id == result_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="Assessment result not found.")
    if result.review_status == "REVIEWED":
        raise HTTPException(status_code=409, detail="This result has already been reviewed.")
    result.hr_score = payload.score
    result.hr_review_notes = payload.notes
    result.review_status = "REVIEWED"
    result.reviewed_by = actor.id
    result.reviewed_at = _now()
    db.commit()
    return {"status": "reviewed", "result_id": result.id, "hr_score": result.hr_score, "reviewed_at": result.reviewed_at}


@candidate_router.get("/invitation")
def candidate_invitation_status(
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    return _invitation_summary(invitation)


@candidate_router.post("/invitation/consent")
def candidate_consent(
    payload: ConsentRequest,
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    if not payload.consent:
        invitation.status = "DECLINED"
        db.commit()
        raise HTTPException(status_code=403, detail="Assessment consent was declined.")
    if invitation.attempt and invitation.attempt.status == "SUBMITTED":
        raise HTTPException(status_code=409, detail="This assessment has already been submitted.")
    invitation.consented_at = _now()
    if payload.proctoring_consent:
        invitation.proctoring_consented_at = _now()
        invitation.proctoring_consent_version = PROCTORING_CONSENT_VERSION
    else:
        invitation.proctoring_consented_at = None
        invitation.proctoring_consent_version = None
    invitation.status = "CONSENTED"
    db.commit()
    return {"status": "consented", "invitation": _invitation_summary(invitation)}



@candidate_router.post("/monitoring/events", status_code=201)
def record_proctoring_event(
    payload: ProctoringEventRequest,
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    attempt = invitation.attempt
    if invitation.proctoring_consented_at is None:
        raise HTTPException(status_code=403, detail="Optional browser telemetry consent was not recorded.")
    if not attempt or attempt.status != "IN_PROGRESS" or attempt.expires_at <= _now():
        raise HTTPException(status_code=409, detail="An active assessment attempt is required.")
    existing = db.query(ProctoringEvent).filter(
        ProctoringEvent.attempt_id == attempt.id,
        ProctoringEvent.client_event_id == payload.client_event_id,
    ).first()
    if existing:
        return {"status": "duplicate", "event_id": existing.id}
    if db.query(ProctoringEvent).filter(ProctoringEvent.attempt_id == attempt.id).count() >= 1000:
        raise HTTPException(status_code=429, detail="The telemetry event limit for this attempt has been reached.")
    occurred_at = payload.occurred_at
    if occurred_at.tzinfo is not None:
        from datetime import timezone
        occurred_at = occurred_at.astimezone(timezone.utc).replace(tzinfo=None)
    if abs((_now() - occurred_at).total_seconds()) > 86400:
        raise HTTPException(status_code=422, detail="Client event timestamp is outside the accepted time window.")
    event = ProctoringEvent(
        attempt_id=attempt.id,
        invitation_id=invitation.id,
        client_event_id=payload.client_event_id,
        event_type=payload.event_type,
        occurred_at=occurred_at,
        event_data={"source": "browser_client", "client_reported": True},
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return {"status": "recorded", "event_id": event.id, "received_at": event.received_at}


@candidate_router.post("/invitation/execute")
def run_candidate_code(
    payload: CodeExecutionRequest,
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    attempt = invitation.attempt
    if not attempt or attempt.status != "IN_PROGRESS" or attempt.expires_at <= _now():
        raise HTTPException(status_code=409, detail="An active assessment attempt is required.")
    question = (
        db.query(AssessmentQuestion).join(AssessmentSection)
        .filter(
            AssessmentQuestion.id == payload.question_id,
            AssessmentSection.blueprint_id == invitation.blueprint_id,
            AssessmentQuestion.active.is_(True),
        )
        .first()
    )
    if question is None:
        raise HTTPException(status_code=404, detail="Question does not belong to this assessment.")
    if question.question_type != "CODING":
        raise HTTPException(status_code=422, detail="Code execution is only available for CODING questions.")
    try:
        result = execute_candidate_code(
            source_code=payload.source_code,
            language=payload.language,
            stdin=payload.stdin,
        )
    except CodeExecutionNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except CodeExecutionProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"question_id": question.id, **result}


@candidate_router.post("/invitation/start")
def start_attempt(
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    if not invitation.consented_at or invitation.status not in {"CONSENTED", "IN_PROGRESS"}:
        raise HTTPException(status_code=409, detail="Record assessment consent before starting.")
    if invitation.blueprint.status != "PUBLISHED":
        raise HTTPException(status_code=409, detail="This assessment is no longer published.")
    if invitation.attempt:
        if invitation.attempt.status == "SUBMITTED":
            raise HTTPException(status_code=409, detail="This assessment has already been submitted.")
        if invitation.attempt.expires_at <= _now():
            _submit_attempt(db, invitation, invitation.attempt)
            db.commit()
            raise HTTPException(status_code=410, detail="The assessment time limit expired. The attempt was submitted automatically.")
        return {"attempt_id": invitation.attempt.id, "status": invitation.attempt.status, "expires_at": invitation.attempt.expires_at, "questions": _attempt_questions(invitation.blueprint), "proctoring_enabled": invitation.proctoring_consented_at is not None}
    attempt = AssessmentAttempt(
        invitation_id=invitation.id,
        status="IN_PROGRESS",
        expires_at=min(invitation.expires_at, _now() + timedelta(minutes=invitation.blueprint.duration_minutes)),
    )
    db.add(attempt)
    invitation.status = "IN_PROGRESS"
    db.commit()
    db.refresh(attempt)
    return {"attempt_id": attempt.id, "status": attempt.status, "expires_at": attempt.expires_at, "questions": _attempt_questions(invitation.blueprint), "proctoring_enabled": invitation.proctoring_consented_at is not None}


@candidate_router.get("/invitation/questions")
def get_attempt_questions(
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    attempt = invitation.attempt
    if not attempt or attempt.status != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail="No active assessment attempt exists.")
    if attempt.expires_at <= _now():
        _submit_attempt(db, invitation, attempt)
        db.commit()
        raise HTTPException(status_code=410, detail="The assessment time limit expired. Your saved answers were submitted automatically.")
    saved = {answer.question_id: answer.answer_payload for answer in attempt.answers}
    return {"attempt_id": attempt.id, "expires_at": attempt.expires_at, "questions": _attempt_questions(invitation.blueprint), "answers": saved}


@candidate_router.put("/invitation/answers")
def save_answer(
    payload: AnswerSaveRequest,
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    attempt = invitation.attempt
    if not attempt or attempt.status != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail="No active assessment attempt is available.")
    if attempt.expires_at <= _now():
        _submit_attempt(db, invitation, attempt)
        db.commit()
        raise HTTPException(status_code=410, detail="The assessment time limit expired. Your saved answers were submitted automatically.")
    if len(_answer_text(payload.answer)) > 20000:
        raise HTTPException(status_code=422, detail="Answer is too long. Maximum 20,000 characters.")
    question = (
        db.query(AssessmentQuestion).join(AssessmentSection)
        .filter(AssessmentQuestion.id == payload.question_id, AssessmentSection.blueprint_id == invitation.blueprint_id, AssessmentQuestion.active.is_(True))
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Question does not belong to this assessment.")
    answer = db.query(AssessmentAnswer).filter(
        AssessmentAnswer.attempt_id == attempt.id,
        AssessmentAnswer.question_id == question.id,
    ).first()
    if answer is None:
        answer = AssessmentAnswer(attempt_id=attempt.id, question_id=question.id)
        db.add(answer)
    answer.answer_payload = payload.answer
    attempt.last_saved_at = _now()
    db.commit()
    return {"status": "saved", "question_id": question.id, "saved_at": answer.saved_at}


def _answer_text(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return "" if value is None else str(value)


def _objective_match(question: AssessmentQuestion, answer: Any) -> bool:
    key = question.answer_key
    if isinstance(key, dict):
        key = key.get("correct_option", key.get("answer", key.get("correct_answer")))
    return _answer_text(answer).strip().casefold() == _answer_text(key).strip().casefold()


def _submit_attempt(db: Session, invitation: AssessmentInvitation, attempt: AssessmentAttempt) -> AssessmentResult:
    if attempt.status == "SUBMITTED" and attempt.result:
        return attempt.result
    answers = {item.question_id: item.answer_payload for item in attempt.answers}
    questions = [
        question for section in invitation.blueprint.sections for question in section.questions
        if question.active
    ]
    total_marks = sum(float(question.marks) for question in questions)
    objective_max = 0.0
    auto_score = 0.0
    requires_review = False
    breakdown = []
    for question in questions:
        answer = answers.get(question.id)
        if question.question_type == "MCQ" and question.answer_key not in (None, "", [], {}):
            objective_max += float(question.marks)
            awarded = float(question.marks) if _objective_match(question, answer) else 0.0
            auto_score += awarded
            breakdown.append({"question_id": question.id, "question_type": question.question_type, "marks": question.marks, "awarded": awarded, "grading": "OBJECTIVE"})
        else:
            requires_review = True
            breakdown.append({"question_id": question.id, "question_type": question.question_type, "marks": question.marks, "awarded": None, "grading": "MANUAL_REVIEW"})
    percentage = round(auto_score / objective_max * 100, 2) if objective_max and not requires_review else None
    result = AssessmentResult(
        attempt_id=attempt.id,
        auto_score=auto_score,
        total_marks=total_marks,
        percentage=percentage,
        breakdown={"questions": breakdown, "objective_max_marks": objective_max, "auto_score": auto_score},
        requires_hr_review=requires_review,
        review_status="PENDING" if requires_review else "AUTO_GRADED",
        scoring_version="objective-v1",
    )
    db.add(result)
    attempt.status = "SUBMITTED"
    attempt.submitted_at = _now()
    invitation.status = "SUBMITTED"
    db.add(ApplicationEvent(
        application_id=invitation.application_id,
        event_type="ASSESSMENT_SUBMITTED",
        status="SUBMITTED",
        message="Candidate submitted the assessment attempt.",
        details={"attempt_id": attempt.id, "requires_hr_review": requires_review},
    ))
    db.flush()
    return result


@candidate_router.post("/invitation/submit")
def submit_attempt(
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    attempt = invitation.attempt
    if not attempt:
        raise HTTPException(status_code=409, detail="Start the assessment before submitting.")
    if attempt.status == "SUBMITTED":
        if attempt.result:
            return {"status": "already_submitted", "submitted_at": attempt.submitted_at, "result_status": attempt.result.review_status}
        raise HTTPException(status_code=409, detail="Assessment result is not yet persisted.")
    expired = attempt.expires_at <= _now()
    result = _submit_attempt(db, invitation, attempt)
    db.commit()
    return {
        "status": "time_expired_submitted" if expired else "submitted",
        "submitted_at": attempt.submitted_at,
        "review_status": result.review_status,
        "score_available": result.percentage is not None,
    }


@candidate_router.get("/invitation/result")
def candidate_result(
    token: str = Header(..., alias="X-Assessment-Token"),
    db: Session = Depends(get_db),
):
    invitation = _public_invitation(db, token)
    attempt = invitation.attempt
    if not attempt or attempt.status != "SUBMITTED" or not attempt.result:
        raise HTTPException(status_code=409, detail="Assessment result is not available yet.")
    result = attempt.result
    if result.review_status == "REVIEWED":
        return {"status": "reviewed", "score": result.hr_score, "notes": None}
    if result.percentage is not None:
        return {"status": "auto_graded", "score": result.percentage, "notes": None}
    return {"status": "pending_hr_review", "score": None, "notes": None}
