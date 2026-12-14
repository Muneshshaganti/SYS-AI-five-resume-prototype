"""Signed provider callbacks for notification-delivery audit records."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.assessment import NotificationDelivery, NotificationDeliveryEvent


router = APIRouter(prefix="/api/v1/webhooks", tags=["Provider Webhooks"])
ALLOWED_STATUSES = {"SENT", "DELIVERED", "READ", "FAILED", "BOUNCED"}
STATUS_ORDER = {"ACCEPTED": 0, "SENT": 1, "DELIVERED": 2, "READ": 3}


def _parse_time(value) -> datetime:
    if not value:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _apply_delivery_event(
    db: Session,
    *,
    provider: str,
    event_id: str,
    status: str,
    occurred_at: datetime,
    delivery_reference: str | None = None,
    message_id: str | None = None,
    summary: str = "Provider delivery status received.",
) -> bool:
    status_value = status.upper()
    if status_value not in ALLOWED_STATUSES:
        raise HTTPException(status_code=422, detail="Unsupported delivery status.")
    existing = db.query(NotificationDeliveryEvent).filter(
        NotificationDeliveryEvent.provider == provider,
        NotificationDeliveryEvent.provider_event_id == event_id,
    ).first()
    if existing:
        return False
    query = db.query(NotificationDelivery)
    delivery = None
    if delivery_reference:
        delivery = query.filter(NotificationDelivery.delivery_reference == delivery_reference).first()
    if delivery is None and message_id:
        delivery = query.filter(NotificationDelivery.provider_message_id == message_id).first()
    if delivery is None or delivery.provider != provider:
        return False

    db.add(NotificationDeliveryEvent(
        delivery_id=delivery.id,
        provider=provider,
        provider_event_id=event_id,
        status=status_value,
        occurred_at=occurred_at,
        summary=summary[:500],
    ))
    previous_time = delivery.last_provider_status_at
    if previous_time is None or occurred_at >= previous_time:
        current = (delivery.status or "").upper()
        if status_value in {"FAILED", "BOUNCED"} or STATUS_ORDER.get(status_value, -1) >= STATUS_ORDER.get(current, -1):
            delivery.status = status_value
            delivery.last_provider_status_at = occurred_at
            delivery.response_code = status_value
            delivery.response_summary = summary[:500]
    db.commit()
    return True


@router.post("/notification-delivery/{channel}")
async def normalized_delivery_webhook(
    channel: str,
    request: Request,
    x_delivery_signature: str | None = Header(default=None, alias="X-Delivery-Signature"),
):
    """Accept a provider-adapter payload signed as HMAC-SHA256 over the exact request body."""
    normalized_channel = channel.strip().lower()
    if normalized_channel not in {"email", "whatsapp"}:
        raise HTTPException(status_code=404, detail="Unknown delivery channel.")
    secret_name = "EMAIL_DELIVERY_WEBHOOK_SECRET" if normalized_channel == "email" else "WHATSAPP_DELIVERY_WEBHOOK_SECRET"
    secret = os.getenv(secret_name, "")
    if len(secret) < 32:
        raise HTTPException(status_code=503, detail="Delivery webhook verification is not configured.")
    body = await request.body()
    if len(body) > 64_000:
        raise HTTPException(status_code=413, detail="Webhook payload is too large.")
    expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    supplied = (x_delivery_signature or "").removeprefix("sha256=").strip()
    if not supplied or not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="Invalid delivery webhook signature.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid delivery webhook payload.") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="Webhook payload must be an object.")

    provider = "SMTP" if normalized_channel == "email" else "META_WHATSAPP"
    event_id = str(payload.get("event_id") or "").strip()
    status = str(payload.get("status") or "").strip().upper()
    reference = str(payload.get("delivery_reference") or "").strip() or None
    message_id = str(payload.get("message_id") or "").strip() or None
    if not event_id or len(event_id) > 160 or not (reference or message_id):
        raise HTTPException(status_code=422, detail="event_id and delivery_reference or message_id are required.")
    with SessionLocal() as db:
        applied = _apply_delivery_event(
            db,
            provider=provider,
            event_id=event_id,
            status=status,
            occurred_at=_parse_time(payload.get("occurred_at")),
            delivery_reference=reference,
            message_id=message_id,
            summary=str(payload.get("summary") or "Provider delivery status received."),
        )
    return {"status": "recorded" if applied else "duplicate_or_unmatched"}


@router.get("/meta/whatsapp")
def verify_meta_whatsapp_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    verify_token = os.getenv("WHATSAPP_WEBHOOK_VERIFY_TOKEN", "")
    if not verify_token or mode != "subscribe" or not token or not hmac.compare_digest(token, verify_token):
        raise HTTPException(status_code=403, detail="Webhook verification failed.")
    return PlainTextResponse(challenge or "")


@router.post("/meta/whatsapp")
async def receive_meta_whatsapp_webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
):
    app_secret = os.getenv("WHATSAPP_APP_SECRET", "")
    if len(app_secret) < 16:
        raise HTTPException(status_code=503, detail="Meta webhook signature verification is not configured.")
    body = await request.body()
    expected = "sha256=" + hmac.new(app_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not x_hub_signature_256 or not hmac.compare_digest(expected, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid Meta webhook signature.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Invalid Meta webhook payload.") from exc

    processed = 0
    with SessionLocal() as db:
        for entry in payload.get("entry", []) if isinstance(payload, dict) else []:
            for change in entry.get("changes", []):
                value = change.get("value") or {}
                for item in value.get("statuses", []) or []:
                    message_id = str(item.get("id") or "").strip()
                    status_value = str(item.get("status") or "").upper()
                    if not message_id or status_value not in {"SENT", "DELIVERED", "READ", "FAILED"}:
                        continue
                    event_id = hashlib.sha256(
                        f"{message_id}:{status_value}:{item.get('timestamp', '')}:{item.get('recipient_id', '')}".encode()
                    ).hexdigest()
                    try:
                        occurred_at = datetime.fromtimestamp(
                            int(item.get("timestamp") or 0), tz=timezone.utc
                        ).replace(tzinfo=None)
                    except (TypeError, ValueError, OSError):
                        occurred_at = datetime.now(timezone.utc).replace(tzinfo=None)
                    processed += int(_apply_delivery_event(
                        db,
                        provider="META_WHATSAPP",
                        event_id=event_id,
                        status=status_value,
                        occurred_at=occurred_at,
                        message_id=message_id,
                        summary=f"Meta WhatsApp status: {status_value.lower()}.",
                    ))
    return {"status": "ok", "events_recorded": processed}
