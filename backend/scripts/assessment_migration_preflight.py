"""Read-only preflight for the legacy assessment schema before Alembic upgrade.

Run from backend/ after activating the project virtual environment:
    python scripts/assessment_migration_preflight.py

This script does not write to the database or print candidate/application data.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Running a file inside backend/scripts/ puts that directory, not backend/,
# on sys.path. Add the backend root so the project's "app" package resolves
# regardless of the caller's current working directory.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import engine


EXPECTED_REVISION = "f2d3a1c4b809"
EXPECTED_HEAD = "f4a6c9d21b70"

# ORM-required columns, with known legacy aliases and fields added by d710.
SCHEMA = {
    "assessment_blueprints": {
        "required": {
            "id", "job_id", "title", "description", "duration_minutes",
            "passing_score", "status", "version", "created_by",
            "published_at", "created_at", "updated_at",
        },
        "added": {"version"},
        "aliases": {},
    },
    "assessment_sections": {
        "required": {
            "id", "blueprint_id", "name", "description",
            "position", "duration_minutes", "created_at",
        },
        "added": {"duration_minutes"},
        "aliases": {"name": "title", "description": "instructions"},
    },
    "assessment_questions": {
        "required": {
            "id", "section_id", "question_text", "question_type",
            "difficulty", "marks", "options", "answer_key", "rubric",
            "source", "version", "active", "created_at", "updated_at",
        },
        "added": {"rubric", "source", "version"},
        "aliases": {
            "question_text": "prompt",
            "marks": "points",
            "options": "choices",
            "active": "is_active",
        },
    },
    "assessment_question_versions": {
        "required": {
            "id", "question_id", "version_number", "snapshot",
            "changed_by", "created_at",
        },
        "added": set(),
        "aliases": {"changed_by": "created_by"},
    },
    "assessment_invitations": {
        "required": {
            "id", "application_id", "blueprint_id", "token_hash",
            "status", "expires_at", "consented_at", "created_by",
            "created_at", "sent_at", "updated_at",
        },
        "added": {"sent_at"},
        "aliases": {"created_by": "invited_by"},
    },
    "assessment_attempts": {
        "required": {
            "id", "invitation_id", "status", "started_at",
            "expires_at", "submitted_at", "last_saved_at",
        },
        "added": {"last_saved_at"},
        "aliases": {},
    },
    "assessment_answers": {
        "required": {
            "id", "attempt_id", "question_id", "answer_payload", "saved_at",
        },
        "added": set(),
        "aliases": {"answer_payload": "answer_value"},
    },
    "assessment_results": {
        "required": {
            "id", "attempt_id", "auto_score", "total_marks", "percentage",
            "breakdown", "requires_hr_review", "review_status", "hr_score",
            "hr_review_notes", "reviewed_by", "reviewed_at",
            "scoring_version", "created_at",
        },
        "added": {
            "auto_score", "total_marks", "percentage",
            "requires_hr_review", "review_status", "hr_score",
            "hr_review_notes", "scoring_version",
        },
        "aliases": {
            "auto_score": "objective_points_earned",
            "total_marks": "total_points_possible",
            "percentage": "score_percentage",
            "requires_hr_review": "manual_review_required",
            "hr_review_notes": "review_notes",
        },
    },
    "notification_deliveries": {
        "required": {
            "id", "invitation_id", "idempotency_key", "channel",
            "provider", "recipient", "status", "provider_message_id",
            "response_code", "response_summary", "attempt_count",
            "created_at", "updated_at",
        },
        "added": {"recipient", "response_code", "response_summary", "updated_at"},
        "aliases": {},
    },
}


def main() -> int:
    print("SYS-AI assessment migration preflight (read-only)")
    print(f"Expected starting revision: {EXPECTED_REVISION}")
    print(f"Expected target head:        {EXPECTED_HEAD}")
    print(f"Database dialect:            {engine.dialect.name}")

    if engine.dialect.name != "postgresql":
        print("BLOCKED: this preflight expects PostgreSQL, matching the migration target.")
        return 2

    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())

        if "alembic_version" not in tables:
            print("BLOCKED: alembic_version table is missing.")
            return 2

        with engine.connect() as connection:
            revisions = [
                row[0]
                for row in connection.execute(
                    text("SELECT version_num FROM alembic_version ORDER BY version_num")
                ).all()
            ]

            print("Current Alembic revision(s): " + (", ".join(revisions) or "<none>"))
            if revisions != [EXPECTED_REVISION]:
                print(
                    "BLOCKED: database revision does not match the expected single "
                    f"starting revision {EXPECTED_REVISION}. Do not run upgrade head."
                )
                return 2

            missing_tables = sorted(set(SCHEMA) - tables)
            existing_tables = sorted(set(SCHEMA) & tables)
            print(f"Assessment tables present: {len(existing_tables)}/{len(SCHEMA)}")

            if missing_tables and existing_tables:
                print("BLOCKED: partial assessment schema detected.")
                print("Missing tables: " + ", ".join(missing_tables))
                return 2

            if not existing_tables:
                print("No assessment tables exist. d710 will use its fresh-schema path.")
            else:
                blocked = False
                for table in sorted(SCHEMA):
                    actual = {
                        column["name"]
                        for column in inspector.get_columns(table)
                    }
                    specification = SCHEMA[table]
                    missing = set()
                    for required in specification["required"]:
                        if required in actual:
                            continue
                        alias = specification["aliases"].get(required)
                        if alias and alias in actual:
                            continue
                        if required in specification["added"]:
                            continue
                        missing.add(required)

                    row_count = connection.execute(
                        text(f'SELECT COUNT(*) FROM "{table}"')
                    ).scalar_one()
                    if missing:
                        blocked = True
                        status = "BLOCKED"
                        print(
                            f"{status}: {table} rows={row_count}; missing columns after "
                            "known reconciliation: " + ", ".join(sorted(missing))
                        )
                    else:
                        print(f"OK: {table} rows={row_count}; required columns accounted for")

                # d710 sets these fields NOT NULL and will abort if old rows contain NULL.
                required_non_null = {
                    "assessment_blueprints": ("created_by",),
                    "assessment_invitations": ("created_by",),
                    "notification_deliveries": ("recipient",),
                }
                for table, columns in required_non_null.items():
                    actual = {
                        column_info["name"]
                        for column_info in inspector.get_columns(table)
                    }
                    for column in columns:
                        if column not in actual:
                            print(
                                f"NULL check deferred: {table}.{column} will be added "
                                "and backfilled by the migration."
                            )
                            continue
                        null_count = connection.execute(
                            text(
                                f'SELECT COUNT(*) FROM "{table}" '
                                f'WHERE "{column}" IS NULL'
                            )
                        ).scalar_one()
                        print(f"NULL check: {table}.{column} = {null_count}")
                        if null_count:
                            blocked = True

                if blocked:
                    print(
                        "BLOCKED: the current reconciliation does not account for all "
                        "required schema/data conditions. Do not apply migrations yet."
                    )
                    return 2

        print("PRECHECK PASSED: schema columns and revision match the known migration assumptions.")
        print("This is not a substitute for a verified pg_dump backup.")
        return 0

    except SQLAlchemyError as error:
        print(f"BLOCKED: database inspection failed ({type(error).__name__}).")
        return 2


if __name__ == "__main__":
    sys.exit(main())
