# ATS Gemini and AWS Lambda Release Runbook

This release updates the existing S3 → SQS → Lambda → Gemini → deterministic Python ATS pipeline. It also adds full resume evidence to the PostgreSQL ATS result so HR can inspect all six extracted categories.

## Release contract

The FastAPI backend and Lambda worker must run the same ATS scoring version. This branch uses `2.3.0`.

- Gemini extracts evidence only. It does not return candidate scores or hiring recommendations.
- Extraction always covers technical skills, experience history, education records, projects, certifications, and explicitly stated location, regardless of category scoring weight.
- Every reported item must include a verbatim resume excerpt. Unsupported citations invalidate that category and are not published as evidence.
- A category at 0% weight is retained in the extracted candidate profile but marked `NOT_APPLICABLE` in scoring. It cannot make the candidate score pending or invalid.
- Experience dates are retained as employment history. Total years are scored only when a total is explicitly stated and supported by a quoted excerpt; years are not invented by subtracting dates.
- Fresher / Internship profiles can instead use a minimum relevant-practical-experience target in months. Internship, apprenticeship, trainee, employment, freelance and contract roles are classified only when their type is explicitly stated in cited resume text and included in the HR-approved experience policy. Duration ranges use the lower bound; dates alone are never converted into duration, and overlapping roles are not summed.
- Practical experience can be optional. When a fresher has no qualifying experience entry, that category is excluded from the applicable scoring denominator rather than scored zero. When the role requires it, absence is scored according to the approved mandatory policy.
- Candidate application intake stores work preferences per application: current location, preferred locations, and optional willingness to relocate. Location mismatches with no relocation answer remain pending HR confirmation, not an automatic zero. An explicit refusal to relocate with no preferred-location match is scored zero. Remote roles do not score location.
- The current Fresher / Internship preset is Skills 35%, Relevant Experience 15%, Education 15%, Projects 25%, Certifications 5%, and Location 5%. HR must confirm onsite/hybrid/remote expectations and location requirements in the approved JD.
- Python calculates the score from HR-approved weights. Gemini never scores or recommends hiring.
- Scanned/image-only PDFs are not OCR-processed by this worker. They remain a processing failure until a separately tested OCR path is deployed.

## 1. Verify the FastAPI side first

Lambda calls the internal ATS API over HTTPS. A FastAPI process running at `127.0.0.1:8001` on a developer Mac is not reachable from AWS Lambda.

Before updating Lambda, deploy the matching FastAPI branch to the existing HTTPS API host and verify:

- Apply the new application-preferences migration in the non-production database first: from `backend/`, run `alembic upgrade head`; confirm `alembic current` reports `f3a9c6d12e80`. Back up the production database and use the normal migration approval process before production.
- `SCORING_VERSION` is `2.3.0`.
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
