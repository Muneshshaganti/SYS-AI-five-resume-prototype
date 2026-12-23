
"""Remote code-execution adapter using OnlineCompiler.io.
The API process never executes candidate code locally.
"""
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

COMPILER_IDS = {
    "python": "python-3.14",
    "bash": "bash-5.2",
    "java": "openjdk-25",
    "javascript": "nodejs-24",
    "cpp": "g++-15",
}


def _settings() -> tuple[str, str]:
    base_url = os.getenv(
        "CODE_EXECUTION_API_URL",
        "https://api.onlinecompiler.io/api/run-code-sync/",
    ).strip()

    api_key = os.getenv("CODE_EXECUTION_API_KEY", "").strip()

    if not api_key:
        raise CodeExecutionNotConfigured(
            "OnlineCompiler API key is not configured."
        )

    parsed = urllib.parse.urlsplit(base_url)

    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.username
        or parsed.password
    ):
        raise CodeExecutionNotConfigured(
            "Code runner URL must be an HTTPS endpoint."
        )

    return base_url, api_key


def execute_candidate_code(
    *,
    source_code: str,
    language: str,
    stdin: str = "",
) -> dict:
    """Execute candidate code remotely and return normalized results."""

    if (
        not isinstance(source_code, str)
        or not source_code.strip()
        or len(source_code) > MAX_SOURCE_CHARS
    ):
        raise ValueError(
            f"Code must contain 1 to {MAX_SOURCE_CHARS} characters."
        )

    if not isinstance(stdin, str) or len(stdin) > MAX_STDIN_CHARS:
        raise ValueError(
            f"Standard input cannot exceed {MAX_STDIN_CHARS} characters."
        )

    if not isinstance(language, str) or not language.strip():
        raise ValueError("Programming language is required.")

    language_key = language.strip().lower()

    if language_key not in COMPILER_IDS:
        raise ValueError(
            "This programming language is not enabled."
        )

    base_url, api_key = _settings()

    payload = {
        "compiler": COMPILER_IDS[language_key],
        "code": source_code,
        "input": stdin,
        "time_limit": 5,
    }

    request = urllib.request.Request(
        base_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=60,
        ) as response:
            response_body = response.read().decode("utf-8")
            result = json.loads(response_body)

    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode(
            "utf-8",
            errors="replace",
        )

        raise CodeExecutionProviderError(
            f"OnlineCompiler request failed (HTTP {exc.code}). "
            f"Details: {error_body[:1000]}"
        ) from exc

    except (
        urllib.error.URLError,
        TimeoutError,
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as exc:
        raise CodeExecutionProviderError(
            "OnlineCompiler did not return a valid result."
        ) from exc

    if not isinstance(result, dict):
        raise CodeExecutionProviderError(
            "OnlineCompiler returned an invalid response."
        )

    status = str(result.get("status") or "unknown").strip().lower()

    output = str(result.get("output") or "")
    error = str(result.get("error") or "")

    exit_code = result.get("exit_code")

    return {
        "status": status,
        "stdout": output[:MAX_OUTPUT_CHARS],
        "stderr": error[:MAX_OUTPUT_CHARS],
        "compile_output": error[:MAX_OUTPUT_CHARS],
        "message": error[:2000],
        "time_seconds": result.get("time"),
        "memory_kb": result.get("memory"),
        "exit_code": exit_code,
        "execution_provider": "ONLINECOMPILER",
        "scoring": "NOT_GRADED",
    }
