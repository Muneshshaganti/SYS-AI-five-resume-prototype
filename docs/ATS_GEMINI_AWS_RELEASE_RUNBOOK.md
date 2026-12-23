# ATS Gemini and AWS Lambda Release Runbook

This release updates the existing S3 → SQS → Lambda → Gemini → deterministic Python ATS pipeline. It adds semantic skill, project and certification profile assessments and persists the full candidate profile and source evidence in the PostgreSQL ATS result.

## Release contract

HR may configure any weight distribution for each job across the six supported ATS categories. The weights must total 100%, and the saved distribution is preserved exactly; the UI and backend never silently redistribute a percentage. Skills and Certifications can use fixed source-backed JD-fit rubrics when HR has not entered named criteria; Projects use the mandatory five-dimension rubric. Experience, Education and Location require explicit HR-approved targets whenever their weights are positive: experience requires a years/months target, education requires a minimum qualification or relevant field, and location requires eligible regions (including remote roles). Configuration is rejected when any of these rules is missing; setting the category to 0% disables its scoring. Profile presence alone never earns points. The scoring service uses the approved configuration version and fingerprint for each candidate result.

The FastAPI backend and Lambda worker must run the same ATS scoring version. This branch uses `2.13.0`.

- Gemini extracts the full candidate profile and semantically assesses configured skill/project/certification requirements. For categories with no named criteria, it uses the exact fallback labels `role-relevant technical skills`, `role-relevant project work`, and `role-relevant certifications`. Gemini does not return numeric scores or hiring recommendations.
- Extraction always covers technical skills, experience history, education records, projects, certifications, and explicitly stated location, regardless of category scoring weight.
- Every reported item must include a verbatim resume excerpt sourced as `Resume`. Each quote is validated independently against the complete extracted resume; a bad quote is discarded without erasing a valid sibling quote. For PDFs, every accepted quote must include a 1-based physical page and occur on that cited page. DOCX citations must use `page=null` because page layout is not stable. A positive skill/project/certification assessment with no remaining valid citation is downgraded individually to `INSUFFICIENT_EVIDENCE`. Non-positive assessments must have empty evidence; unexpected citations are removed.
- PDF/DOCX extraction does not silently truncate documents. Password-protected/damaged PDFs, image-only/scanned pages, page-limit and text-limit violations, and malformed DOCX containers receive explicit failure stages/codes. DOCX archive expansion is bounded to defend against ZIP bombs.
- Permanent invalid-input/configuration/contract failures are recorded with a safe processing stage/code and are not repeatedly retried. Temporary Gemini, AWS, network and retryable API failures return to SQS for retry; if failure reporting itself is unavailable, the event remains retryable.
- A category at 0% weight is retained in the extracted candidate profile but marked `NOT_APPLICABLE` in scoring. It cannot make the candidate score pending or invalid.
- Relevant employment, internships, apprenticeships, contracts, freelance roles, and trainee roles count toward experience when the role evidence matches the job. Python calculates duration only from month-level dates supported by that role's verbatim excerpt; overlapping periods count once. Unrelated roles remain visible to HR but do not inflate role-relevant experience. A fresher with no work history receives 0 experience points, not an automatic rejection. Year-only dates remain pending for HR review rather than guessing months.
- Project fit must contain exactly five named assessments: Role relevance (25%), Individual contribution (25%), Technical depth (20%), Problem-solving (15%), and Outcomes (15%). When HR has configured project keywords, Gemini considers them within these five dimensions rather than turning technical-skill matches into project credit. Python applies the dimension weights first and then the HR Projects category weight.
- Every positive project assessment citation must be contained in an extracted project-record citation, not just somewhere in the resume. A skill-section quote cannot be reused as project evidence. Resume quote matching normalizes PDF line-end hyphenation and Unicode punctuation while enforcing token boundaries (for example, `Java` must not match `JavaScript`).
- Python validates source excerpts and calculates the score from HR-approved weights: MATCH receives full credit, PARTIAL receives half credit, NO_MATCH receives zero, and INSUFFICIENT_EVIDENCE contributes no points until HR verifies the evidence. The API independently recomputes coverage and score from the same verified requirement weights and contribution points; it does not recompute only from fully scored categories. Experience, Education and Location cannot receive presence-only points: their explicit criteria are required before the configuration can be approved. Gemini never returns numeric scores or makes hiring decisions.
- The ATS result contains evidence, category scores, overall score and screening status only. It does not generate or persist a hiring recommendation. ATS synchronization updates `processing_status` only and must never change `Application.status`; only the HR Admin/Recruiter decision endpoint records a hiring decision.
- Failure callbacks that occur after the worker has loaded a validated context carry the complete scorer/configuration/JD identity. The API ignores delayed failures from superseded runs instead of allowing them to overwrite the current application's processing state. Context-fetch failures, where no identity exists yet, remain reportable without a run identity.
- A duplicate result synchronization is idempotent and reconciles a stuck processing status from the already-persisted result. It never changes the application hiring decision.
- Safe evidence diagnostics contain category, requirement, quote index, reason code and action only. They never persist or log the candidate's resume excerpt.
- Candidate Detail presents a concise source-verified snapshot of skills, experience/internships, projects, education and earned certifications. Candidate Management shows a potential role-mismatch hint only when verified resume skills exist and every configured technical requirement is assessed as `NO_MATCH`.
- Invalid skill citations never appear as `0 matched / 0 missing`. The UI states that assessment cannot be completed until source verification succeeds; a readable resume with no stated skills is distinguished from an unavailable or invalid extraction.
- A rejection summary is suggested only from verified evidence or a published below-threshold result. It remains editable and HR makes the final decision.
- Scanned/image-only PDFs are not OCR-processed by this worker. They remain a processing failure until a separately tested OCR path is deployed.

## 1. Verify the FastAPI side first

Lambda calls the internal ATS API over HTTPS. A FastAPI process running at `127.0.0.1:8001` on a developer Mac is not reachable from AWS Lambda.

Before updating Lambda, deploy the matching FastAPI branch to the existing HTTPS API host and verify:

- `SCORING_VERSION` is `2.13.0`.
- `ATS_SYNC_SECRET` matches the value stored in the Lambda synchronization secret.
- The API can read the pinned approved JD version from the existing JD-version DynamoDB table.
- The API database is reachable and the readiness endpoint is healthy.
- The ATS API host is reachable from the Lambda network over HTTPS.

Keep API secrets out of logs, command history, screenshots, and Git.

## 2. Verify the live Gemini connection locally

The Lambda code now supports two credential paths:

- Local development: `GEMINI_API_KEY` loaded from the ignored `backend/.env` file.
- AWS Lambda: `GEMINI_API_KEY` remains unset; the worker reads the key from the Secrets Manager secret named by `GEMINI_SECRET_ID`.

Do not commit `.env`, paste the key into chat, or add the raw API key to Lambda environment variables.

From the feature-branch checkout:

```bash
cd ~/Downloads/SYS-AI-five-resume-prototype/backend
source .venv/bin/activate

# Check the model can accept a real generation request.
python scripts/gemini_connection_check.py

# Use the same production JSON schema and extraction prompt to check all six categories.
# This sends only the built-in synthetic resume to Gemini; it does not upload to AWS.
python scripts/gemini_extraction_smoke_test.py
```

Both commands must pass before packaging. The first verifies authentication and model access. The second verifies that the real model returns skills, employment history, education, projects, certifications and location with excerpts that pass exact-source validation. If the model returns a category as missing or an invented citation, do not deploy that result; inspect the model output and extraction prompt first.

The local extraction test does not prove AWS Secrets Manager access or Lambda networking. Those are checked by the controlled AWS upload after deployment.

## 3. Confirm the active AWS function configuration

The repository snapshot captured on November 27, 2026 records Python 3.14, x86_64, handler `lambda_function.lambda_handler`, 120-second timeout, and 1024 MB memory. Treat that snapshot as a reference only; query the live function before packaging.

Open Terminal at the repository root:

```bash
cd ~/Downloads/SYS-AI-five-resume-prototype

export AWS_REGION=ap-south-1
export FUNCTION_NAME=sys-ai-resume-processor

aws sts get-caller-identity

aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  --query '{PackageType:PackageType,Runtime:Runtime,Architectures:Architectures,Handler:Handler,Timeout:Timeout,MemorySize:MemorySize,LastUpdateStatus:LastUpdateStatus,CodeSha256:CodeSha256,RevisionId:RevisionId}' \
  --output table

# This displays variable names only; it does not print their values.
aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  --query 'keys(Environment.Variables)' \
  --output text

aws lambda list-aliases \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  --output table

aws lambda list-event-source-mappings \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  --query 'EventSourceMappings[].{UUID:UUID,FunctionArn:FunctionArn,State:State,EventSourceArn:EventSourceArn}' \
  --output table
```

Stop if the AWS account, Region, runtime, architecture, handler, or event source mapping is not the expected one. Also check whether the SQS event source mapping targets an alias rather than the unqualified function; alias-based deployments need a published version and a deliberate alias update.

## 4. Build a Lambda-compatible ZIP on the Mac

The packaging script now resolves binary wheels for the selected Lambda runtime and architecture instead of using the Mac's native architecture. The recorded deployment snapshot is Python 3.14 on x86_64, so the example below uses those values. Replace them with the live values returned in Step 2 if they differ.

```bash
set -o pipefail
LAMBDA_PYTHON_VERSION=3.14 LAMBDA_ARCH=x86_64 \
  bash ./scripts/package_lambda.sh | tee /tmp/sys-ai-lambda-package.log

ZIP_PATH="$(sed -n 's/^ZIP_PATH=//p' /tmp/sys-ai-lambda-package.log | tail -n 1)"
ZIP_SHA256_BASE64="$(sed -n 's/^ZIP_SHA256_BASE64=//p' /tmp/sys-ai-lambda-package.log | tail -n 1)"

test -f "$ZIP_PATH"
printf 'Package: %s\nSHA256 (base64): %s\n' "$ZIP_PATH" "$ZIP_SHA256_BASE64"
unzip -t "$ZIP_PATH"
```

The package script only builds the ZIP. It does not upload or deploy it.

## 5. Upload the artifact to S3 and update Lambda

A ZIP larger than 50 MB should be uploaded to S3 and referenced by `UpdateFunctionCode`. Use an existing private deployment-artifact bucket in the same Region as the Lambda function. Do not make the bucket public. If using the existing resume bucket, use a dedicated `deployments/` prefix and confirm that the deployment identity has `s3:PutObject` and `s3:GetObject` permission for that object.

```bash
# Use an existing private bucket in ap-south-1 that the deployment identity can access.
export DEPLOYMENT_BUCKET=sys-ai-resumes
DEPLOYMENT_KEY="deployments/sys-ai-resume-processor-$(date +%Y%m%d%H%M%S).zip"

aws s3 cp "$ZIP_PATH" "s3://$DEPLOYMENT_BUCKET/$DEPLOYMENT_KEY" \
  --region "$AWS_REGION"

REVISION_ID="$(aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  --query RevisionId --output text)"

aws lambda update-function-code \
  --function-name "$FUNCTION_NAME" \
  --s3-bucket "$DEPLOYMENT_BUCKET" \
  --s3-key "$DEPLOYMENT_KEY" \
  --revision-id "$REVISION_ID" \
  --region "$AWS_REGION"

aws lambda wait function-updated-v2 \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"

aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  --query '{Runtime:Runtime,Architectures:Architectures,Handler:Handler,LastUpdateStatus:LastUpdateStatus,LastUpdateStatusReason:LastUpdateStatusReason,CodeSha256:CodeSha256}' \
  --output table
```

Compare AWS `CodeSha256` with the package script's `ZIP_SHA256_BASE64`. Do not proceed if the update did not complete successfully. If the event source mapping targets an alias, do not assume updating `$LATEST` changes the active worker; publish a new version, test it, and only then move the alias after checking its current target.

## 6. Verify Gemini and end-to-end processing

Confirm the Lambda configuration has these non-secret settings:

- `AWS_REGION=ap-south-1`
- `S3_BUCKET_NAME` points to the private candidate document bucket
- `GEMINI_SECRET_ID` points to the existing Gemini API key secret
- `GEMINI_MODEL=gemini-2.5-flash`
- `ATS_API_BASE_URL` is the deployed HTTPS FastAPI base URL
- `ATS_SYNC_SECRET_ID` points to the shared HMAC secret

The Lambda execution role must be able to read the Gemini and ATS synchronization secrets, access application resume objects, write screening-result objects, and use the existing idempotency and role-result DynamoDB tables. Never put the Gemini API key or ATS sync secret in the source code or the Lambda event payload.

Run one controlled test with a synthetic, selectable-text PDF or DOCX that explicitly contains a skill, one or more work-history entries, education, a project, a certification, and a location. Submit it through the candidate application flow so the normal S3 → SQS trigger is exercised.

Verify each stage:

1. S3 contains the new private resume object.
2. SQS delivers the event and Lambda completes without a retry/failure.
3. CloudWatch logs show the expected Gemini model and successful processing without logging resume text or secrets.
4. A result JSON is written under the configured screening-result prefix.
5. The role-specific DynamoDB results table receives the result.
6. The FastAPI application history becomes completed (or a clearly explained pending/manual-review state).
7. The HR Candidate Detail page shows all six extracted categories and their evidence excerpts, including categories with 0% scoring weight.
8. The overall score uses only active weighted categories and the saved approved configuration version.

For the 90% skills / 10% location test configuration, experience, education, projects, and certifications should appear in the extracted profile while their scoring categories show `NOT_APPLICABLE` with weight 0%.

## 7. Keep Git main unchanged until AWS validation is complete

This feature branch and its pull request are intended for review and deployment testing. Do not merge it into `main` until:

- Python Tests, Frontend CI, and Frontend Build are green.
- The matching FastAPI scorer version is deployed.
- Lambda has the matching package and version.
- A controlled AWS end-to-end test has passed.
- The HR candidate detail page displays the complete evidence profile.

After those checks, merge the pull request and update the Mac checkout from `origin/main`.

## Rollback

Keep the previous ZIP object and record the previous Lambda `CodeSha256`, `RevisionId`, and alias target before deployment. For an unqualified function, restore the previous artifact with `update-function-code` using its S3 object. For an alias-based deployment, point the alias back to its previous published version. Do not delete the previous artifact until the release has passed operational verification.


### Reprocessing applications after a scorer upgrade

Deploy the FastAPI service and Lambda package with the same `SCORING_VERSION` before replaying old applications. For production, set `RESUME_QUEUE_URL` and `S3_BUCKET_NAME`, run `python scripts/requeue_stale_ats_applications.py` to inspect stale application IDs, then run it again with `--apply` to enqueue normal S3-shaped SQS events. The Lambda's existing idempotency identity includes scorer version, resume SHA-256, approved JD version/hash and ATS configuration fingerprint, so the new scorer creates a new result without overwriting the prior history. The API context, candidate list/detail, receipt, CSV export and dashboard endpoints must expose only the result matching the current resume fingerprint, scorer version, HR-approved configuration fingerprint and approved JD role/version/content hash. Older results remain available in history. A replay must not be blocked by a result from a previous scorer/configuration.

For local development, use `APP_ENV=development LOCAL_ATS_WORKER_ENABLED=true` for new pending submissions, and use `python scripts/process_pending_application.py --all-stale` followed by `--all-stale --apply` to reprocess older local results. Do not run the local polling worker against a production database or alongside the AWS production pipeline.

### Local validation before deployment

- Confirm FastAPI and Lambda both report `SCORING_VERSION` `2.13.0`.
- Run `PYTHONPATH="$PWD" python -m pytest tests/test_ats_scoring.py tests/test_lambda_handler.py tests/test_candidate_ats_flow.py -v` from `backend/`.
- Run `PYTHONPATH="$PWD:$PWD/.." python scripts/gemini_extraction_smoke_test.py` with the local Gemini key configured.
- Apply the new migration locally and confirm the application work-preferences field is persisted.
- Approve a new JD version containing the same practical-experience month target and location policy saved in ATS Configuration. Reprocess a test application; do not overwrite prior result history.
- Verify category breakdown and evidence in Candidate Detail before any AWS deployment.


## ATS scorer 2.14.0: granular evidence validation and score publication

- PDF citations with a missing or incorrect page are repaired only when the exact normalized excerpt occurs on one unique physical page. Repeated or otherwise ambiguous excerpts remain unresolved; no page is guessed.
- The scorer validates every MATCH/PARTIAL requirement independently. A malformed source, missing PDF page, wrong cited page, or unlinked project/certification excerpt removes only that quote; a requirement with no remaining valid evidence becomes `INSUFFICIENT_EVIDENCE`. Other verified requirements and citations are preserved. Evidence attached to `NO_MATCH` or `INSUFFICIENT_EVIDENCE` is stripped.
- Incomplete categories do not publish a full category score. Their determinately verified requirement weight and weighted contribution are tracked separately. Once verified coverage reaches the unchanged 80% gate, an overall provisional score may be published using only verified requirement contributions; unresolved/invalid evidence keeps the result in `REVIEW_REQUIRED` or `MANUAL_REVIEW` as appropriate.
- The evidence-coverage threshold gates overall score publication. Below the gate, the API returns no overall score; it must not display a verified contribution subtotal as an ATS score. If sufficient coverage exists while some requirements remain unresolved, the normalized verified-only score is explicitly provisional and HR review remains required.
- HR must not treat a withheld score or invalid/missing evidence as an automatic rejection. Review source evidence, the saved JD/configuration version and processing history before recording a decision.
- The extraction parser now recovers only explicit, source-verifiable education qualifications and month-dated work/internship entries when the model omits those structured sections. It does not infer degree completion, employers, dates, duration, skills or outcomes.


## ATS scorer 2.13.0 — requirement-level citation validation

The worker keeps independently source-verified skill, project and certification requirements when another requirement has an invalid excerpt. The affected requirement is converted to `INSUFFICIENT_EVIDENCE`, its unsupported excerpt is removed, and it receives no match credit. FastAPI uses the same verified requirement-weight and contribution fields as the Python scorer when validating evidence coverage and provisional overall scores.

Do not merge or deploy until the new parser and API synchronization regression tests pass. Deploy the matching FastAPI and Lambda artifacts together at `2.13.0`, then dry-run the local reprocessor before applying it to the intended development database.
