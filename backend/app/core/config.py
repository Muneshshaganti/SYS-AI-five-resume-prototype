import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


BACKEND_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_ROOT / ".env")

_DEVELOPMENT_ORIGINS = (
    "http://localhost:5174",
    "http://localhost:5173",
)


def get_frontend_origins() -> list[str]:
    """Return explicit browser origins, with safe localhost defaults for development."""
    environment = os.getenv("APP_ENV", "development").strip().lower()
    supported_environments = {"development", "test", "staging", "production"}
    if environment not in supported_environments:
        raise ValueError("APP_ENV must be development, test, staging, or production.")

    configured = os.getenv("FRONTEND_ORIGINS")

    if configured is None or not configured.strip():
        if environment in {"staging", "production"}:
            raise ValueError("FRONTEND_ORIGINS must be configured in staging and production.")
        return list(_DEVELOPMENT_ORIGINS)

    origins = list(dict.fromkeys(item.strip().rstrip("/") for item in configured.split(",") if item.strip()))
    if not origins:
        raise ValueError("FRONTEND_ORIGINS must contain at least one origin.")

    for origin in origins:
        parsed = urlsplit(origin)
        if "*" in origin:
            raise ValueError("Wildcard CORS origins are not allowed.")
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.path
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
        ):
            raise ValueError(f"Invalid frontend origin: {origin}")
        if environment in {"staging", "production"} and parsed.scheme != "https":
            raise ValueError("Staging and production frontend origins must use HTTPS.")

    return origins
