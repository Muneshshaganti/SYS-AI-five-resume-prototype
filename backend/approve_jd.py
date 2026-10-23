"""Approve a specific job description version in the local registry."""

import argparse
import sys
from pathlib import Path

from jd_versioning import approve_jd_version

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_REGISTRY = BASE_DIR / "jd_versions.json"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Approve a reviewed job description version."
    )
    parser.add_argument(
        "--role",
        required=True,
        help="Exact role key, e.g. devops_engineer_intern",
    )
    parser.add_argument(
        "--version",
        required=True,
        type=int,
        help="JD version number to approve",
    )
    parser.add_argument(
        "--approver",
        required=True,
        help="Name to record as the approver",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=DEFAULT_REGISTRY,
        help="Registry JSON path (defaults to backend/jd_versions.json)",
    )
    parser.epilog = (
        "Local prototype only: the approver name is recorded but is not "
        "independently authenticated."
    )
    args = parser.parse_args()

    try:
        version = approve_jd_version(
            registry_path=args.registry,
            role=args.role,
            version_number=args.version,
            approver=args.approver,
        )
    except (OSError, ValueError) as exc:
        print(f"Approval failed: {exc}", file=sys.stderr)
        return 1

    print("JD version approved successfully.")
    print(f"Role: {version['role']}")
    print(f"Version: {version['version_number']}")
    print(f"SHA-256: {version['content_sha256']}")
    print(f"Approved by: {version['approved_by']}")
    print(f"Approved at: {version['approved_at']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
