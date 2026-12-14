# SYS-AI Full-Stack Workflow Runbook

This runbook is for the integration branch `feat/live-analytics-capabilities-flow`.

## 1. Integrated application workflows

The existing application now has these connected flows:

| Area | Flow | Backend |
|---|---|---|
| Authentication | Login, JWT validation, role-based access, logout revocation | Existing auth routes |
| Jobs | Create, update, approve ATS configuration, publish, list open roles | Jobs and ATS routes |
| Candidate application | Public application, profile, document upload, receipt verification | Candidate routes |
| Resume screening | S3/SQS/Lambda processing, persisted deterministic ATS results, review evidence | ATS integration and candidate routes |
| Job description | Create, edit, approve, and version job descriptions | JD router |
| Assessments | Build blueprint, sections, questions, AI question generation, publish | Assessment routes |
| Candidate assessment | Invitation, consent, attempt start, question retrieval, answer autosave, submit, objective scoring | Candidate assessment routes |
| HR assessment review | Review submitted result, set HR review outcome and notes | Assessment routes |
| Interviews | Schedule against an application, select an interviewer, prevent overlapping times, update status, save scorecard | New interview routes |
| Dashboard | Live candidates, jobs, applications, ATS, assessment invitation, interview and decision counts | Dashboard routes |
| Analytics | Persisted application, processing, ATS, assessment and interview status aggregates | New platform routes |
| Integrations | Runtime capability status without exposing secret values | New platform routes |

## 2. Features that still require external infrastructure or are not implemented

The capability API reports these accurately. They must not be treated as enabled until implemented and tested:

- Webcam capture, browser telemetry, live proctoring sessions and proctoring evidence review.
- Sandboxed candidate code execution.
- External calendar synchronization.
- Automatic meeting provider or meeting-link creation. A meeting URL can be entered manually.
- SMTP, Meta WhatsApp, Gemini AI and private S3 integrations require deployment-specific credentials and permissions.

The candidate exam currently supports attempt expiry and answer autosave; it does not claim webcam monitoring or code execution.

## 3. Restore the integration branch locally

From the repository root:

```bash
git fetch origin
git checkout feat/live-analytics-capabilities-flow
git pull --ff-only origin feat/live-analytics-capabilities-flow
```

Check the working tree before proceeding:

```bash
git status --short
```

Preserve any unrelated local changes. Do not delete the existing `*.failed` migration investigation file until you have confirmed it is no longer needed.

## 4. Back up PostgreSQL before migrating

The database already contains application data. The assessment tables were previously reported empty, but the applications table contained one row. Keep that application and all other recruitment data.

Run this from `backend` after activating the virtual environment. The script reads `DATABASE_URL` from `backend/.env`, invokes `pg_dump` without printing the password, and writes a timestamped custom-format backup under `backend/backups/`.

```bash
cd backend
source .venv/bin/activate
mkdir -p backups

python - <<'PY'
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

load_dotenv(Path(".env"))
raw_url = os.getenv("DATABASE_URL")
if not raw_url:
    raise SystemExit("DATABASE_URL is missing from backend/.env")

url = make_url(raw_url)
if not url.drivername.startswith("postgresql"):
    raise SystemExit(f"Expected PostgreSQL DATABASE_URL, received driver: {url.drivername}")

backup = Path("backups") / (
    "sys-ai-before-integration-" +
    datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") +
    ".dump"
)

command = ["pg_dump", "--format=custom", "--file", str(backup)]
if url.host:
    command.extend(["--host", url.host])
if url.port:
    command.extend(["--port", str(url.port)])
if url.username:
    command.extend(["--username", url.username])
if url.database:
    command.extend(["--dbname", url.database])

env = os.environ.copy()
if url.password:
    env["PGPASSWORD"] = url.password

subprocess.run(command, env=env, check=True)
if not backup.exists() or backup.stat().st_size == 0:
    raise SystemExit("Backup did not produce a non-empty file.")

print(f"PostgreSQL backup created: {backup}")
print(f"Backup size: {backup.stat().st_size:,} bytes")
PY
```

Keep the backup outside Git and do not upload it into the repository.

## 5. Verify the migration graph before applying

From `backend` with `.venv` active:

```bash
alembic history
alembic heads
alembic current
python scripts/assessment_migration_preflight.py
```

The preflight is read-only. It checks the exact starting revision, presence of the nine assessment tables, required ORM columns (including known legacy aliases), table row counts, and required non-null values. **Stop if it reports BLOCKED.** A passed preflight is still not a replacement for a verified backup or a migration run on a staging copy.

Expected repository head: `f4a6c9d21b70`.

The existing local database was previously reported at `f2d3a1c4b809`. The restored historical baseline makes that revision resolvable. The next assessment migration is guarded: it reconciles the complete existing set of assessment tables rather than dropping and recreating them. It aborts if only a partial set is found or if a required legacy value cannot be safely populated.

**Do not proceed** if the current DB revision differs from the expected local starting revision, if `alembic current` still reports a missing revision, or if the backup failed.

## 6. Apply migrations

Only after verifying the backup and migration state:

```bash
alembic upgrade head
alembic current
```

Expected final revision: `f4a6c9d21b70`.

The assessment migration is forward-only and deliberately refuses destructive downgrade. Restore from the verified backup if the migration must be reversed.

## 7. Run backend and frontend checks

Backend:

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

Frontend:

```bash
cd ../frontend
npm ci
npm run lint
npm run build
```

## 8. Run the services locally

Backend, from `backend`:

For local automatic resume screening, add these settings to the ignored `backend/.env` file:

```dotenv
APP_ENV=development
LOCAL_ATS_WORKER_ENABLED=true
LOCAL_ATS_WORKER_INTERVAL_SECONDS=5
LOCAL_ATS_WORKER_BATCH_SIZE=10
```

The API starts the existing local polling worker during FastAPI startup and stops it during shutdown. The worker is permitted only in `APP_ENV=development` and only when `DATABASE_URL` points to localhost/127.0.0.1 PostgreSQL. It reads private resumes from the configured S3 bucket, uses the same Gemini extraction and deterministic ATS scorer, and persists results to local PostgreSQL. It does not update production AWS resources, S3 result objects, DynamoDB result tables, or call the Lambda result-sync endpoint. Leave the flag disabled for production and test environments.

```bash
source .venv/bin/activate
uvicorn main:app --reload --host 127.0.0.1 --port 8001
```

The worker logs appear in the backend terminal. If it is disabled, it will not start automatically; the standalone command remains available:

```bash
python scripts/run_local_ats_worker.py --interval 5 --batch-size 10
```

Frontend, from `frontend` in a second terminal:

```bash
npm run dev
```

Confirm the frontend API base URL targets `http://127.0.0.1:8001/api/v1` or the configured backend URL.

Health checks:

```bash
curl -i http://127.0.0.1:8001/api/v1/health
curl -i http://127.0.0.1:8001/api/v1/health/ready
```

## 9. End-to-end smoke test

Use test accounts and non-production candidate data:

1. Sign in as HR Admin.
2. Create a job, configure ATS criteria, obtain approval, and publish it.
3. Submit a candidate application through the public open-jobs flow.
4. Verify resume storage and screening. Confirm the ATS result is persisted and review its evidence.
5. Create an assessment blueprint, add sections and questions, review generated questions, and publish.
6. Create an assessment invitation for the saved application.
7. Open the candidate invitation, record consent, start the attempt, answer questions, verify autosave, and submit.
8. Review the submitted assessment result as HR.
9. Schedule an interview for the application and an active interviewer. Verify an overlapping booking is rejected.
10. Save the interview scorecard and confirm the submitter and timestamp are persisted.
11. Check Dashboard and Analytics counts after each workflow.
12. Check Platform Settings. External integrations should only show configured when their required settings are present.

## 10. CI verification on PR #30

The PR has checks for:
- Python compilation and unit tests.
- TypeScript type-check and Vite production build.
- ESLint.
- npm dependency vulnerability audit.

A green CI run does not replace the PostgreSQL backup, migration, and local end-to-end smoke test described above.
