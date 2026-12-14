from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.core.auth import require_roles
from app.db.session import get_db
from app.models.interview import Interview
from app.models.recruitment import Application
from app.models.user import User
from app.schemas.interview import InterviewCreate, InterviewScorecard, InterviewUpdate
from app.services import calendar_sync
from app.services.calendar_sync import CalendarProviderError


router = APIRouter(prefix="/api/v1/interviews", tags=["Interviews"])
HR_ROLES = ("HR Admin", "Recruiter", "Interviewer", "Reviewer")


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _serialize(item: Interview) -> dict:
    application = item.application
    candidate = application.candidate if application else None
    job = application.job if application else None
    interviewer = item.interviewer
    creator = item.creator
    submitter = item.scorecard_submitter
    return {
        "id": item.id,
        "application_id": item.application_id,
        "candidate_name": candidate.full_name if candidate else None,
        "candidate_email": candidate.email if candidate else None,
        "job_title": job.title if job else None,
        "interviewer_id": item.interviewer_id,
        "interviewer_name": interviewer.full_name if interviewer else None,
        "created_by": item.created_by,
        "created_by_name": creator.full_name if creator else None,
        "interview_type": item.interview_type,
        "scheduled_at": _utc(item.scheduled_at),
        "duration_minutes": item.duration_minutes,
        "meeting_url": item.meeting_url,
        "calendar_provider": item.calendar_provider,
        "calendar_event_id": item.calendar_event_id,
        "calendar_status": item.calendar_status or "NOT_CONFIGURED",
        "calendar_last_error": item.calendar_last_error,
        "status": item.status,
        "overall_score": item.overall_score,
        "recommendation": item.recommendation,
        "strengths": item.strengths or [],
        "scorecard_notes": item.scorecard_notes,
        "scorecard_submitted_by": item.scorecard_submitted_by,
        "scorecard_submitted_by_name": submitter.full_name if submitter else None,
        "scorecard_submitted_at": item.scorecard_submitted_at,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


def _load(db: Session, interview_id: int) -> Interview:
    item = (
        db.query(Interview)
        .options(
            joinedload(Interview.application).joinedload(Application.candidate),
            joinedload(Interview.application).joinedload(Application.job),
            joinedload(Interview.interviewer),
            joinedload(Interview.creator),
            joinedload(Interview.scorecard_submitter),
        )
        .filter(Interview.id == interview_id)
        .first()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Interview not found.")
    return item


def _sync_calendar_create(db: Session, item: Interview) -> None:
    application = item.application
    try:
        result = calendar_sync.create_event(
            summary=f"{item.interview_type.title()} interview · {application.candidate.full_name} · {application.job.title}",
            description=f"SYS-AI interview for application #{application.id}. Interviewer: {item.interviewer.full_name}.",
            start_at=_utc(item.scheduled_at),
            duration_minutes=item.duration_minutes,
            attendees=[application.candidate.email, item.interviewer.email],
        )
        item.calendar_status = result.get("status", "FAILED")
        item.calendar_provider = result.get("provider", "GOOGLE_CALENDAR")
        item.calendar_event_id = result.get("event_id")
        if result.get("meeting_url"):
            item.meeting_url = result["meeting_url"]
        if item.calendar_status == "FAILED":
            item.calendar_last_error = result.get("summary", "Calendar event creation failed.")[:500]
    except CalendarProviderError as exc:
        item.calendar_status = "FAILED"
        item.calendar_provider = "GOOGLE_CALENDAR"
        item.calendar_last_error = str(exc)[:500]
    db.commit()


def _sync_calendar_update(db: Session, item: Interview, *, cancelled: bool = False) -> None:
    if not item.calendar_event_id:
        return
    try:
        if cancelled:
            result = calendar_sync.delete_event(event_id=item.calendar_event_id)
            item.calendar_status = result.get("status", "FAILED")
        else:
            application = item.application
            result = calendar_sync.update_event(
                event_id=item.calendar_event_id,
                summary=f"{item.interview_type.title()} interview · {application.candidate.full_name} · {application.job.title}",
                description=f"SYS-AI interview for application #{application.id}. Interviewer: {item.interviewer.full_name}.",
                start_at=_utc(item.scheduled_at),
                duration_minutes=item.duration_minutes,
                attendees=[application.candidate.email, item.interviewer.email],
            )
            item.calendar_status = result.get("status", "FAILED")
            if result.get("meeting_url"):
                item.meeting_url = result["meeting_url"]
        item.calendar_last_error = None
    except CalendarProviderError as exc:
        item.calendar_status = "FAILED"
        item.calendar_last_error = str(exc)[:500]
    db.commit()


def _check_conflict(
    db: Session,
    *,
    interviewer_id: int,
    scheduled_at: datetime,
    duration_minutes: int,
    exclude_id: int | None = None,
) -> None:
    start = _utc(scheduled_at)
    end = start + timedelta(minutes=duration_minutes)
    query = db.query(Interview).filter(
        Interview.interviewer_id == interviewer_id,
        Interview.status.in_(("SCHEDULED", "CONFIRMED")),
    )
    if exclude_id is not None:
        query = query.filter(Interview.id != exclude_id)
    for existing in query.all():
        existing_start = _utc(existing.scheduled_at)
        existing_end = existing_start + timedelta(minutes=existing.duration_minutes)
        if start < existing_end and existing_start < end:
            raise HTTPException(
                status_code=409,
                detail=f"The interviewer already has an interview scheduled during this time (interview {existing.id}).",
            )


@router.get("/")
def list_interviews(
    application_id: int | None = Query(default=None, gt=0),
    status: str | None = Query(default=None, min_length=3, max_length=24),
    interviewer_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*HR_ROLES)),
):
    query = (
        db.query(Interview)
        .options(
            joinedload(Interview.application).joinedload(Application.candidate),
            joinedload(Interview.application).joinedload(Application.job),
            joinedload(Interview.interviewer),
            joinedload(Interview.creator),
            joinedload(Interview.scorecard_submitter),
        )
    )
    if application_id is not None:
        query = query.filter(Interview.application_id == application_id)
    if status:
        query = query.filter(Interview.status == status.upper())
    if interviewer_id is not None:
        query = query.filter(Interview.interviewer_id == interviewer_id)
    items = query.order_by(Interview.scheduled_at.asc(), Interview.id.asc()).all()
    return {"total": len(items), "interviews": [_serialize(item) for item in items]}


@router.post("/", status_code=201)
def create_interview(
    payload: InterviewCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*HR_ROLES)),
):
    application = (
        db.query(Application)
        .options(joinedload(Application.candidate), joinedload(Application.job))
        .filter(Application.id == payload.application_id)
        .first()
    )
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    interviewer = db.query(User).filter(User.id == payload.interviewer_id).first()
    if interviewer is None or not interviewer.is_active:
        raise HTTPException(status_code=404, detail="Active interviewer account not found.")
    if interviewer.role.name not in HR_ROLES:
        raise HTTPException(status_code=422, detail="Selected user is not permitted to conduct interviews.")
    scheduled_at = _utc(payload.scheduled_at)
    if scheduled_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=422, detail="Interview must be scheduled in the future.")
    _check_conflict(
        db,
        interviewer_id=payload.interviewer_id,
        scheduled_at=scheduled_at,
        duration_minutes=payload.duration_minutes,
    )
    item = Interview(
        application_id=payload.application_id,
        interviewer_id=payload.interviewer_id,
        created_by=actor.id,
        interview_type=payload.interview_type,
        scheduled_at=scheduled_at,
        duration_minutes=payload.duration_minutes,
        meeting_url=payload.meeting_url,
        status="SCHEDULED",
    )
    db.add(item)
    db.commit()
    item = _load(db, item.id)
    _sync_calendar_create(db, item)
    return _serialize(_load(db, item.id))


@router.get("/{interview_id}")
def get_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*HR_ROLES)),
):
    return _serialize(_load(db, interview_id))


@router.patch("/{interview_id}")
def update_interview(
    interview_id: int,
    payload: InterviewUpdate,
    db: Session = Depends(get_db),
    _actor: User = Depends(require_roles(*HR_ROLES)),
):
    item = _load(db, interview_id)
    if item.status in {"COMPLETED", "CANCELLED", "NO_SHOW"}:
        raise HTTPException(status_code=409, detail="Completed or closed interviews cannot be rescheduled.")
    updates = payload.model_dump(exclude_unset=True)
    proposed_at = _utc(updates.get("scheduled_at") or item.scheduled_at)
    proposed_duration = updates.get("duration_minutes") or item.duration_minutes
    if proposed_at <= datetime.now(timezone.utc) and "scheduled_at" in updates:
        raise HTTPException(status_code=422, detail="Rescheduled interview must be in the future.")
    _check_conflict(
        db,
        interviewer_id=item.interviewer_id,
        scheduled_at=proposed_at,
        duration_minutes=proposed_duration,
        exclude_id=item.id,
    )
    for field, value in updates.items():
        if field == "scheduled_at" and value is not None:
            value = _utc(value)
        setattr(item, field, value)
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    item = _load(db, item.id)
    if item.status == "CANCELLED":
        _sync_calendar_update(db, item, cancelled=True)
    elif "scheduled_at" in updates or "duration_minutes" in updates:
        _sync_calendar_update(db, item)
    return _serialize(_load(db, item.id))


@router.post("/{interview_id}/scorecard")
def save_scorecard(
    interview_id: int,
    payload: InterviewScorecard,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("HR Admin", "Recruiter", "Interviewer")),
):
    item = _load(db, interview_id)
    if item.status == "CANCELLED":
        raise HTTPException(status_code=409, detail="Cancelled interviews cannot receive scorecards.")
    item.overall_score = payload.overall_score
    item.recommendation = payload.recommendation
    item.strengths = payload.strengths
    item.scorecard_notes = payload.notes.strip()
    item.scorecard_submitted_by = actor.id
    item.scorecard_submitted_at = datetime.now(timezone.utc)
    item.status = "COMPLETED"
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return {"status": "saved", "interview": _serialize(_load(db, item.id))}
