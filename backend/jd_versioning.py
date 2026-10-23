"""Utilities for identifying and validating immutable JD versions."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def calculate_content_hash(content: str) -> str:
    """Return a SHA-256 hash for the exact normalized JD content."""
    normalized = content.strip()
    if not normalized:
        raise ValueError("Job description content must not be empty.")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def build_jd_version(
    role: str,
    content: str,
    version_number: int,
    status: str = "draft",
) -> dict[str, Any]:
    """Build metadata for a JD revision without modifying older versions."""
    if not role.strip():
        raise ValueError("Role must not be empty.")

    if (
        isinstance(version_number, bool)
        or not isinstance(version_number, int)
        or version_number < 1
    ):
        raise ValueError("Version number must be a positive integer.")

    allowed_statuses = {"draft", "approved", "archived"}
    if status not in allowed_statuses:
        raise ValueError("Status must be draft, approved, or archived.")

    normalized_content = content.strip()
    content_hash = calculate_content_hash(normalized_content)

    return {
        "role": role.strip(),
        "version_number": version_number,
        "status": status,
        "content": normalized_content,
        "content_sha256": content_hash,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

def save_jd_version(
    registry_path: Path,
    version: dict[str, Any],
) -> None:
    """Append a JD revision to a JSON registry without replacing prior versions."""
    registry_path = Path(registry_path)
    registry_path.parent.mkdir(parents=True, exist_ok=True)

    versions = []
    if registry_path.exists():
        try:
            versions = json.loads(registry_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError("JD registry contains invalid JSON.") from exc

    if not isinstance(versions, list):
        raise ValueError("JD registry must contain a JSON array.")

    role_versions = [
        item for item in versions
        if item.get("role") == version["role"]
    ]

    if any(
        item.get("version_number") == version["version_number"]
        for item in role_versions
    ):
        raise ValueError(
            "That version number already exists for this role."
        )

    expected_next = max(
        (item["version_number"] for item in role_versions),
        default=0,
    ) + 1

    if version["version_number"] != expected_next:
        raise ValueError(
            f"Next version for this role must be {expected_next}."
        )

    versions.append(version)
    registry_path.write_text(
        json.dumps(versions, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
def get_or_create_jd_version(
    registry_path: Path,
    role: str,
    content: str,
) -> dict[str, Any]:
    """Reuse an exact-content version or register the next draft version."""
    registry_path = Path(registry_path)
    normalized_content = content.strip()
    content_hash = calculate_content_hash(normalized_content)
    normalized_role = role.strip()

    versions: list[dict[str, Any]] = []

    if registry_path.exists():
        try:
            loaded = json.loads(
                registry_path.read_text(encoding="utf-8")
            )
        except json.JSONDecodeError as exc:
            raise ValueError("JD registry contains invalid JSON.") from exc

        if not isinstance(loaded, list):
            raise ValueError("JD registry must contain a JSON array.")

        if not all(isinstance(item, dict) for item in loaded):
            raise ValueError("JD registry entries must be JSON objects.")

        versions = loaded

    for item in versions:
        if (
            item.get("role") == normalized_role
            and item.get("content_sha256") == content_hash
            and item.get("content") == normalized_content
        ):
            return item

    role_versions = [
        item for item in versions
        if item.get("role") == normalized_role
    ]

    for item in role_versions:
        number = item.get("version_number")
        if (
            isinstance(number, bool)
            or not isinstance(number, int)
            or number < 1
        ):
            raise ValueError(
                "JD registry contains invalid version metadata."
            )

    next_version = max(
        (item["version_number"] for item in role_versions),
        default=0,
    ) + 1

    version = build_jd_version(
        role=normalized_role,
        content=normalized_content,
        version_number=next_version,
        status="draft",
    )

    save_jd_version(registry_path, version)
    return version

def approve_jd_version(
    registry_path: Path,
    role: str,
    version_number: int,
    approver: str,
) -> dict[str, Any]:
    """Approve a draft JD version and archive any prior approved version."""
    registry_path = Path(registry_path)
    normalized_role = role.strip()
    normalized_approver = approver.strip()

    if not normalized_role:
        raise ValueError("Role must not be empty.")
    if not normalized_approver:
        raise ValueError("Approver must not be empty.")
    if (
        isinstance(version_number, bool)
        or not isinstance(version_number, int)
        or version_number < 1
    ):
        raise ValueError("Version number must be a positive integer.")
    if not registry_path.exists():
        raise ValueError("JD registry does not exist.")

    try:
        versions = json.loads(registry_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("JD registry contains invalid JSON.") from exc

    if not isinstance(versions, list):
        raise ValueError("JD registry must contain a JSON array.")
    if not all(isinstance(item, dict) for item in versions):
        raise ValueError("JD registry entries must be JSON objects.")

    matches = [
        item for item in versions
        if item.get("role") == normalized_role
        and type(item.get("version_number")) is int
        and item.get("version_number") == version_number
    ]
    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one matching JD version in the registry."
        )

    selected = matches[0]
    content = selected.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Selected JD version has invalid content.")

    expected_hash = calculate_content_hash(content)
    if selected.get("content_sha256") != expected_hash:
        raise ValueError(
            "JD content hash mismatch; approval has been blocked."
        )

    if selected.get("status") == "archived":
        raise ValueError("Archived JD versions cannot be approved.")
    if selected.get("status") == "approved":
        return selected
    if selected.get("status") != "draft":
        raise ValueError("Only draft JD versions can be approved.")

    approved_at = datetime.now(timezone.utc).isoformat()

    for item in versions:
        if (
            item is not selected
            and item.get("role") == normalized_role
            and item.get("status") == "approved"
        ):
            item["status"] = "archived"
            item["archived_at"] = approved_at
            item["archived_by"] = normalized_approver

    selected["status"] = "approved"
    selected["approved_at"] = approved_at
    selected["approved_by"] = normalized_approver

    temp_path = registry_path.with_name(registry_path.name + ".tmp")
    try:
        temp_path.write_text(
            json.dumps(versions, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(registry_path)
    finally:
        if temp_path.exists():
            temp_path.unlink()

    return selected
