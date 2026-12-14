"""Remote, resource-limited code-execution adapter. The API process never executes candidate code."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request


class CodeExecutionNotConfigured(RuntimeError):
    pass


class CodeExecutionProviderError(RuntimeError):
    pass


MAX_SOURCE_CHARS = 20_000
MAX_STDIN_CHARS = 4_000
MAX_OUTPUT_CHARS = 12_000


def _settings() -> tuple[str, str, dict[str, int]]:
    base_url = os.getenv("CODE_EXECUTION_API_URL", "").strip().rstrip("/")
    api_key = os.getenv("CODE_EXECUTION_API_KEY", "").strip()
    raw_ids = os.getenv("CODE_EXECUTION_LANGUAGE_IDS", "").strip()
    if not base_url or not api_key or not raw_ids:
        raise CodeExecutionNotConfigured(
            "A remote isolated code runner, API key and language ID map must be configured."
        )
    parsed = urllib.parse.urlsplit(base_url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise CodeExecutionNotConfigured("The code runner URL must be an HTTPS endpoint.")
    try:
        language_ids = json.loads(raw_ids)
    except json.JSONDecodeError as exc:
        raise CodeExecutionNotConfigured("CODE_EXECUTION_LANGUAGE_IDS must be valid JSON.") from exc
    if not isinstance(language_ids, dict) or not language_ids:
        raise CodeExecutionNotConfigured("At least one approved code-execution language is required.")
    normalized: dict[str, int] = {}
    for language, value in language_ids.items():
        if language not in {"python", "java", "javascript", "cpp"}:
            raise CodeExecutionNotConfigured("Only approved language keys are allowed.")
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise CodeExecutionNotConfigured("Language IDs must be positive integers.")
        normalized[language] = value
    return base_url, api_key, normalized


def execute_candidate_code(*, source_code: str, language: str, stdin: str = "") -> dict:
    """Submit code to a Judge0-compatible isolated runner; never fall back to local execution."""
    if not isinstance(source_code, str) or not source_code.strip() or len(source_code) > MAX_SOURCE_CHARS:
        raise ValueError(f"Code must contain 1 to {MAX_SOURCE_CHARS} characters.")
    if not isinstance(stdin, str) or len(stdin) > MAX_STDIN_CHARS:
        raise ValueError(f"Standard input cannot exceed {MAX_STDIN_CHARS} characters.")

    base_url, api_key, language_ids = _settings()
    language_key = language.strip().lower()
    if language_key not in language_ids:
        raise ValueError("This programming language is not enabled by the configured runner.")

    payload = {
        "source_code": source_code,
        "language_id": language_ids[language_key],
        "stdin": stdin,
        "cpu_time_limit": 3,
        "cpu_extra_time": 1,
        "wall_time_limit": 5,
        "memory_limit": 131072,
        "stack_limit": 32768,
        "max_processes_and_or_threads": 32,
        "enable_per_process_and_thread_time_limit": True,
    }
    url = base_url if base_url.endswith("/submissions") else f"{base_url}/submissions"
    request = urllib.request.Request(
        url + "?base64_encoded=false&wait=true",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise CodeExecutionProviderError(
            f"Code runner rejected the request (HTTP {exc.code})."
        ) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise CodeExecutionProviderError("The isolated code runner did not return a valid result.") from exc

    if not isinstance(result, dict):
        raise CodeExecutionProviderError("The isolated code runner returned an invalid response.")
    status = result.get("status") or {}
    return {
        "status": str(status.get("description") or "Unknown"),
        "stdout": str(result.get("stdout") or "")[:MAX_OUTPUT_CHARS],
        "stderr": str(result.get("stderr") or "")[:MAX_OUTPUT_CHARS],
        "compile_output": str(result.get("compile_output") or "")[:MAX_OUTPUT_CHARS],
        "message": str(result.get("message") or "")[:2000],
        "time_seconds": result.get("time"),
        "memory_kb": result.get("memory"),
        "execution_provider": "REMOTE_ISOLATED_RUNNER",
        "scoring": "NOT_GRADED",
    }
