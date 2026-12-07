# SYS-AI Local Management Demo Runbook

This runbook starts the local FastAPI backend, PostgreSQL service already used by the developer checkout, and React/Vite frontend. It does not deploy to AWS or modify production resources.

## 1. Create a separate demo worktree safely

The original developer checkout may contain local edits or an unfinished merge. Do not switch its branch or discard its work just to test this demo branch.

From the existing repository:

```bash
cd ~/Downloads/SYS-AI-five-resume-prototype
git status --short --branch
git fetch origin
git worktree add -b fix/management-demo-workflows ../SYS-AI-five-resume-prototype-demo origin/fix/management-demo-workflows
```

The new working copy will be:

```text
~/Downloads/SYS-AI-five-resume-prototype-demo
```

The original checkout remains unchanged. If Git says the local branch or target folder already exists, stop and inspect `git worktree list` before making any changes.

The new worktree does not contain ignored local files such as `backend/.env` or `.venv`. Copy the local development environment file into the new worktree (do not copy it into Git):

```bash
cp ~/Downloads/SYS-AI-five-resume-prototype/backend/.env ~/Downloads/SYS-AI-five-resume-prototype-demo/backend/.env
```

You can reuse the existing local virtual environment interpreter without copying its folder:

```bash
source ~/Downloads/SYS-AI-five-resume-prototype/backend/.venv/bin/activate
```

## 2. Start PostgreSQL

This project uses the existing local container named `sysai-postgres`, mapped to host port `5433`.

```bash
docker ps -a --filter name=sysai-postgres
```

If the existing container is stopped, start it without deleting or recreating it:

```bash
docker start sysai-postgres
```

Check database readiness:

```bash
cd ~/Downloads/SYS-AI-five-resume-prototype/backend
curl -i http://127.0.0.1:8001/api/v1/health/ready
```

The readiness endpoint checks the backend's configured database connection. A healthy response is HTTP 200 with `{"status":"success","database":"connected"}`.

## 3. Start the FastAPI backend

Open Terminal tab 1:

```bash
cd ~/Downloads/SYS-AI-five-resume-prototype-demo/backend
source ~/Downloads/SYS-AI-five-resume-prototype/backend/.venv/bin/activate
PYTHONPATH=.. python -m uvicorn main:app --host 127.0.0.1 --port 8001 --reload
```

Keep this terminal running. API documentation is available at:

- `http://127.0.0.1:8001/docs`
- `http://127.0.0.1:8001/api/v1/health`
- `http://127.0.0.1:8001/api/v1/health/ready`

If port 8001 is already occupied by the correct backend, do not start a second copy. Verify it using the health endpoints.

## 4. Start the React frontend

Open Terminal tab 2:

```bash
cd ~/Downloads/SYS-AI-five-resume-prototype-demo/frontend
npm ci
npm run lint
npm run build
npm run dev -- --host 127.0.0.1 --port 5173
```

Keep this terminal running. Open `http://127.0.0.1:5173/login` in the browser.

The local Vite proxy forwards `/api` requests to `http://127.0.0.1:8001`. Avoid setting a different `VITE_API_URL` for this local setup unless the backend is intentionally hosted elsewhere.

## 5. HR Admin demo flow

Use the provisioned HR Admin account. Do not put its password in a command or source file.

1. Sign in through the frontend.
2. Open Dashboard and verify real API metrics render.
3. Open Manage Jobs. Confirm the saved draft jobs appear.
4. Open ATS Configuration for the intended job. Confirm the saved, HR-approved configuration is loaded.
5. From Manage Jobs, select **Publish Job** for a draft with approved ATS configuration. The backend rejects publishing without an explicit, fingerprint-valid HR approval.
6. Open the public candidate portal at `http://127.0.0.1:5173/candidate-view`. Confirm that the published job appears.
7. Use a designated test candidate identity and a synthetic/non-sensitive resume for the application flow. Do not use real candidate personal data for a management demo unless authorized.

## 6. What the current demo does and does not prove

The core job-management route is intended to demonstrate:

- HR Admin login and authenticated profile
- Job creation and HR job listing
- Versioned JD approval
- Per-job ATS configuration with HR approval
- HR-authorized publishing after ATS approval
- Public open-job listing and candidate application submission
- Evidence-based ATS processing where the AWS worker, credentials, storage, and network integration are configured and verified

Some later-stage portal sections are not yet fully backed by persistent API workflows. Assessment generation/attempt storage and reporting, interview persistence, proctoring event collection, and audit-log APIs remain separate integration work. Do not present those as live/production-ready until their endpoints, persistence, permissions, and end-to-end tests are complete.

The dashboard intentionally reports assessment and interview counts as unavailable when their persistence/reporting APIs are not connected. Zero candidate/application metrics mean no corresponding records are present in the local database; they are not demo-generated values.

## 7. Troubleshooting

- **401 Unauthorized:** Sign out and sign in again. The frontend uses a browser-stored bearer token; never share it in screenshots or logs.
- **Jobs page shows an API error:** Confirm the browser is on port 5173 and the backend is listening on port 8001. Check `/api/v1/health/ready`. The jobs UI calls the canonical `/api/v1/jobs/` route.
- **No candidate job appears:** The job must be `open` and have an HR-approved ATS configuration. A saved draft remains private.
- **Publish returns 409:** Save/approve a valid ATS configuration first, then retry from Manage Jobs.
- **Port already in use:** Verify the existing process using the health endpoint before starting another server.

Never remove the PostgreSQL volume, recreate the database container, reset Git history, force-push, or commit `.env`, credentials, test resumes, or reports as part of routine demo startup.
