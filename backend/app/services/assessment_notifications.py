"""Explicit provider adapters. Missing settings are reported, never simulated."""
from __future__ import annotations

import json
import os
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage


def send_email(recipient: str, subject: str, body: str, delivery_reference: str | None = None) -> dict:
    host = os.getenv("SMTP_HOST", "").strip()
    sender = os.getenv("SMTP_FROM", "").strip()
    if not host or not sender:
        return {"status": "NOT_CONFIGURED", "provider": "SMTP", "summary": "SMTP_HOST and SMTP_FROM are required."}
    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.getenv("SMTP_USERNAME", "")
    password = os.getenv("SMTP_PASSWORD", "")
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    if delivery_reference:
        message["X-SysAI-Delivery-Reference"] = delivery_reference
        message["Message-ID"] = f"<{delivery_reference}@sysai.local>"
    message.set_content(body)
    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.starttls()
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
        return {"status": "ACCEPTED", "provider": "SMTP", "message_id": str(message.get("Message-ID") or "").strip("<>") or None, "summary": "Accepted by the configured SMTP relay; final delivery requires a provider callback."}
    except Exception:
        return {"status": "FAILED", "provider": "SMTP", "summary": "SMTP provider rejected or could not accept the message."}


def send_whatsapp(recipient: str, invitation_url: str, delivery_reference: str | None = None) -> dict:
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    template = os.getenv("WHATSAPP_TEMPLATE_NAME", "").strip()
    language = os.getenv("WHATSAPP_TEMPLATE_LANGUAGE", "en").strip()
    version = os.getenv("WHATSAPP_API_VERSION", "v21.0").strip()
    if not all((token, phone_id, template)):
        return {"status": "NOT_CONFIGURED", "provider": "META_WHATSAPP", "summary": "WhatsApp access token, phone number ID, and approved template are required."}
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "template",
        "template": {
            "name": template,
            "language": {"code": language},
            "components": [{
                "type": "body",
                "parameters": [{"type": "text", "text": invitation_url}],
            }],
        },
    }
    request = urllib.request.Request(
        f"https://graph.facebook.com/{version}/{phone_id}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
        messages = result.get("messages") or []
        message_id = messages[0].get("id") if messages else None
        if not message_id:
            return {"status": "FAILED", "provider": "META_WHATSAPP", "summary": "Provider response did not include a message ID."}
        return {"status": "ACCEPTED", "provider": "META_WHATSAPP", "message_id": message_id, "summary": "Accepted by Meta WhatsApp API; recipient delivery is not yet confirmed."}
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return {"status": "FAILED", "provider": "META_WHATSAPP", "summary": "Meta WhatsApp API did not accept the message."}
