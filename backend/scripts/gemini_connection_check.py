"""Verify live Gemini API access without exposing credentials or resume data.

Local usage:
    cd backend
    source .venv/bin/activate
    python scripts/gemini_connection_check.py

The script reads GEMINI_API_KEY from backend/.env. If it is not set, it
tries the configured AWS Secrets Manager secret using the local AWS profile.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent

try:
    from dotenv import load_dotenv
except ImportError as exc:  # pragma: no cover - dependency installation issue
    raise SystemExit("python-dotenv is missing. Install backend/requirements.txt first.") from exc

load_dotenv(ROOT_DIR / ".env", override=False)
load_dotenv(BACKEND_DIR / ".env", override=False)


def _secret_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        return api_key.strip()

    try:
        import boto3
    except ImportError as exc:  # pragma: no cover - dependency installation issue
        raise RuntimeError(
            "GEMINI_API_KEY is not set and boto3 is unavailable for Secrets Manager lookup."
        ) from exc

    region = os.getenv("AWS_REGION", "ap-south-1")
    secret_id = os.getenv("GEMINI_SECRET_ID", "sys-ai/gemini-api-key")
    response = boto3.client("secretsmanager", region_name=region).get_secret_value(
        SecretId=secret_id
    )
    secret = response.get("SecretString", "")
    try:
        value = json.loads(secret)
    except json.JSONDecodeError:
        value = secret

    if isinstance(value, dict):
        api_key = value.get("GEMINI_API_KEY") or value.get("api_key")
    else:
        api_key = value

    if not isinstance(api_key, str) or not api_key.strip():
        raise RuntimeError(
            "The configured Gemini secret does not contain GEMINI_API_KEY or api_key."
        )
    return api_key.strip()


def main() -> int:
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    try:
        from google import genai

        client = genai.Client(api_key=_secret_api_key())
        response = client.models.generate_content(
            model=model,
            contents=(
                "This is a connectivity test. Reply with exactly "
                "GEMINI_CONNECTION_OK and no other text."
            ),
        )
        reply = (getattr(response, "text", None) or "").strip()
        if "GEMINI_CONNECTION_OK" not in reply:
            raise RuntimeError("Gemini returned a response, but not the expected test token.")

        print("Gemini connection: OK")
        print(f"Model: {model}")
        print("Credentials: loaded (value hidden)")
        print("API generation request: successful")
        return 0
    except Exception as exc:
        print(f"Gemini connection: FAILED ({type(exc).__name__})", file=sys.stderr)
        print(
            "Check GEMINI_API_KEY or AWS Secrets Manager access, AWS_REGION, "
            "GEMINI_SECRET_ID, and GEMINI_MODEL. The credential value was not printed.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
