from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
SCRIPTS_DIR = Path(__file__).resolve().parent

for path in (REPO_ROOT, BACKEND_DIR, SCRIPTS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

load_dotenv(BACKEND_DIR / ".env", override=False)


def validate_local_environment():
    environment = os.getenv("APP_ENV", "development").strip().lower()

    if environment not in {"development", "test"}:
        raise RuntimeError("Worker only supports development or test environments.")

    database_url = os.getenv("DATABASE_URL", "").strip()

    if not database_url:
        raise RuntimeError("DATABASE_URL is missing from backend/.env.")

    host = make_url(database_url).host

    if host not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("Worker can only write to local PostgreSQL.")


def get_pending_applications(limit):
    from app.db.session import SessionLocal
    from app.models.job import Job
    from app.models.recruitment import Application

    db = SessionLocal()

    try:
        rows = (
            db.query(Application.id)
            .filter(Application.processing_status == "PENDING")
            .order_by(Application.created_at.asc(), Application.id.asc())
            .limit(limit)
            .all()
        )

        return [int(row[0]) for row in rows]

    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--interval", type=float, default=5)
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--once", action="store_true")

    args = parser.parse_args()

    if args.interval < 1:
        parser.error("--interval must be at least 1 second.")

    if not 1 <= args.batch_size <= 200:
        parser.error("--batch-size must be between 1 and 200.")

    validate_local_environment()

    from process_pending_application import (
        ApplicationAlreadyProcessing,
        process_application,
    )

    print("LOCAL ATS WORKER STARTED")
    print("Database: Local PostgreSQL")
    print("Processor: process_pending_application.py")
    print("Polling interval:", args.interval, "seconds")
    print("Press Ctrl+C to stop.")

    processed = 0
    failed = 0

    try:
        while True:
            application_ids = get_pending_applications(args.batch_size)

            if not application_ids:
                if args.once:
                    print("No pending applications found.")
                    break

                time.sleep(args.interval)
                continue

            print("\nPending applications:", application_ids)

            for application_id in application_ids:
                print("\nProcessing application:", application_id)

                try:
                    process_application(application_id)
                    processed += 1

                except ApplicationAlreadyProcessing:
                    print("Another worker already owns this application.")

                except Exception as exc:
                    failed += 1
                    print(
                        "Application failed:",
                        application_id,
                        type(exc).__name__,
                    )

            if args.once:
                break

        print("\nLOCAL ATS WORKER SUMMARY")
        print("Processed:", processed)
        print("Failed:", failed)

        return 1 if failed else 0

    except KeyboardInterrupt:
        print("\nWorker stopped.")
        print("Processed:", processed)
        print("Failed:", failed)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
