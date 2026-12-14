"""Lifecycle supervisor for the opt-in local ATS polling worker.

This worker is for local development only. Production screening remains the
S3 -> SQS -> Lambda pipeline and must never be started from the API process.
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys

from sqlalchemy.engine import make_url
from pathlib import Path

logger = logging.getLogger(__name__)
BACKEND_ROOT = Path(__file__).resolve().parents[2]
WORKER_SCRIPT = BACKEND_ROOT / "scripts" / "run_local_ats_worker.py"


class LocalATSWorkerSupervisor:
    """Own one local polling-worker subprocess for the FastAPI lifespan."""

    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None

    @property
    def process(self) -> subprocess.Popen | None:
        return self._process

    def start(self) -> bool:
        enabled = os.getenv("LOCAL_ATS_WORKER_ENABLED", "false").strip().lower()
        if enabled not in {"1", "true", "yes", "on"}:
            logger.info("Local ATS worker is disabled; no polling subprocess started.")
            return False

        environment = os.getenv("APP_ENV", "development").strip().lower()
        if environment != "development":
            logger.error(
                "LOCAL_ATS_WORKER_ENABLED is only valid with APP_ENV=development; "
                "the local worker was not started."
            )
            return False

        if self._process is not None and self._process.poll() is None:
            logger.info("Local ATS worker is already running (pid=%s).", self._process.pid)
            return True

        if not WORKER_SCRIPT.is_file():
            raise RuntimeError(f"Local ATS worker script was not found: {WORKER_SCRIPT}")

        try:
            interval = float(os.getenv("LOCAL_ATS_WORKER_INTERVAL_SECONDS", "5"))
            batch_size = int(os.getenv("LOCAL_ATS_WORKER_BATCH_SIZE", "10"))
        except ValueError as exc:
            raise RuntimeError(
                "Local ATS worker interval and batch size must be valid numbers."
            ) from exc

        if interval < 1:
            raise RuntimeError("LOCAL_ATS_WORKER_INTERVAL_SECONDS must be at least 1.")
        if not 1 <= batch_size <= 200:
            raise RuntimeError("LOCAL_ATS_WORKER_BATCH_SIZE must be between 1 and 200.")

        database_url = os.getenv("DATABASE_URL", "").strip()
        if not database_url:
            raise RuntimeError("DATABASE_URL must be configured before starting the local ATS worker.")
        try:
            database_host = make_url(database_url).host
        except Exception as exc:
            raise RuntimeError("DATABASE_URL is invalid; the local ATS worker was not started.") from exc
        if database_host not in {"localhost", "127.0.0.1"}:
            raise RuntimeError(
                "The local ATS worker only writes to localhost/127.0.0.1 PostgreSQL."
            )

        command = [
            sys.executable,
            "-u",
            str(WORKER_SCRIPT),
            "--interval",
            str(interval),
            "--batch-size",
            str(batch_size),
        ]
        self._process = subprocess.Popen(
            command,
            cwd=str(BACKEND_ROOT),
            env=os.environ.copy(),
        )
        logger.info(
            "Started local ATS worker (pid=%s, poll_interval=%ss, batch_size=%s).",
            self._process.pid,
            interval,
            batch_size,
        )
        return True

    def stop(self) -> None:
        process = self._process
        self._process = None
        if process is None or process.poll() is not None:
            return

        logger.info("Stopping local ATS worker (pid=%s).", process.pid)
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            logger.warning("Local ATS worker did not stop within 10 seconds; killing it.")
            process.kill()
            process.wait(timeout=5)
