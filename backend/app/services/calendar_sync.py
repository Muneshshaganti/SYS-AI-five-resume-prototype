"""Optional Google Calendar integration. Local scheduling remains available when unconfigured."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta


SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


class CalendarProviderError(RuntimeError):
    pass


def _credentials():
    raw = os.getenv("GOOGLE_CALENDAR_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        return None
    try:
        info = json.loads(raw)
        from google.auth.transport.requests import Request as GoogleAuthRequest
        from google.oauth2.service_account import Credentials
        credentials = Credentials.from_service_account_info(info, scopes=SCOPES)
        subject = os.getenv("GOOGLE_CALENDAR_IMPERSONATED_USER", "").strip()
        if subject:
            credentials = credentials.with_subject(subject)
        credentials.refresh(GoogleAuthRequest())
        return credentials
    except Exception as exc:
        raise CalendarProviderError("Google Calendar credentials could not be validated.") from exc


def _request(method: str, url: str, body: dict | None = None) -> dict:
    credentials = _credentials()
    if credentials is None:
        raise CalendarProviderError("Google Calendar is not configured.")
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={
            "Authorization": f"Bearer {credentials.token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raise CalendarProviderError(f"Google Calendar returned HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise CalendarProviderError("Google Calendar could not complete the request.") from exc


def _base_url() -> str:
    calendar_id = urllib.parse.quote(os.getenv("GOOGLE_CALENDAR_ID", "primary").strip() or "primary", safe="")
    return f"https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"


def _event_body(*, summary: str, description: str, start_at, duration_minutes: int, attendees: list[str]) -> dict:
    end_at = start_at + timedelta(minutes=duration_minutes)
    event = {
        "summary": summary[:250],
        "description": description[:4000],
        "start": {"dateTime": start_at.isoformat()},
        "end": {"dateTime": end_at.isoformat()},
        "attendees": [{"email": item} for item in sorted(set(attendees)) if item and "@" in item],
    }
    if os.getenv("GOOGLE_CALENDAR_CREATE_MEET", "true").strip().lower() == "true":
        import uuid
        event["conferenceData"] = {
            "createRequest": {
                "requestId": uuid.uuid4().hex,
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        }
    return event


def create_event(*, summary: str, description: str, start_at, duration_minutes: int, attendees: list[str]) -> dict:
    if not os.getenv("GOOGLE_CALENDAR_SERVICE_ACCOUNT_JSON", "").strip():
        return {"status": "NOT_CONFIGURED", "summary": "Google Calendar service-account access is not configured."}
    body = _event_body(
        summary=summary, description=description, start_at=start_at,
        duration_minutes=duration_minutes, attendees=attendees,
    )
    url = _base_url() + "?sendUpdates=all&conferenceDataVersion=1"
    event = _request("POST", url, body)
    conference = event.get("conferenceData") or {}
    entry_points = conference.get("entryPoints") or []
    meet_url = event.get("hangoutLink") or next(
        (point.get("uri") for point in entry_points if point.get("entryPointType") == "video"),
        None,
    )
    return {
        "status": "CREATED" if event.get("id") else "FAILED",
        "provider": "GOOGLE_CALENDAR",
        "event_id": event.get("id"),
        "meeting_url": meet_url,
        "summary": "Calendar event created; meeting link is pending." if event.get("id") and not meet_url else "Calendar event and meeting link created.",
    }


def update_event(*, event_id: str, summary: str, description: str, start_at, duration_minutes: int, attendees: list[str]) -> dict:
    encoded_id = urllib.parse.quote(event_id, safe="")
    event = _request(
        "PATCH",
        _base_url() + f"/{encoded_id}?sendUpdates=all&conferenceDataVersion=1",
        _event_body(summary=summary, description=description, start_at=start_at, duration_minutes=duration_minutes, attendees=attendees),
    )
    conference = event.get("conferenceData") or {}
    entry_points = conference.get("entryPoints") or []
    meet_url = event.get("hangoutLink") or next(
        (point.get("uri") for point in entry_points if point.get("entryPointType") == "video"),
        None,
    )
    return {"status": "UPDATED", "meeting_url": meet_url, "summary": "Calendar event updated."}


def delete_event(*, event_id: str) -> dict:
    encoded_id = urllib.parse.quote(event_id, safe="")
    _request("DELETE", _base_url() + f"/{encoded_id}?sendUpdates=all")
    return {"status": "CANCELLED", "summary": "Calendar event cancelled."}
