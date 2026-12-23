# ATS Lambda packaging and deployment checklist

This checklist describes the existing S3 → SQS → Lambda workflow and its integration with the FastAPI recruitment API. Code changes in this branch do not deploy or modify AWS resources.

## Data flow and invariants

- Public application intake stores resume objects at `applications/{application_id}/resumes/{uuid}.{pdf|docx}`. Identity-reference photos use `applications/{application_id}/identity-photo/…` and must not be sent through ATS screening.
- S3 event notifications should cover the private application documents bucket. Lambda ignores identity-photo events, generated screening-result objects, and unlinked legacy uploads.
- Lambda calls the HTTPS `ATS_API_BASE_URL` internal context endpoint to load the PostgreSQL application, its HR-approved ATS config, and the pinned approved JD version. The API reads that exact approved version from the existing JD DynamoDB table.
- Gemini returns the factual candidate profile plus semantic MATCH/PARTIAL/NO_MATCH/INSUFFICIENT_EVIDENCE assessments for configured skill, project and certification requirements. When HR has not entered category-specific sub-criteria, Gemini uses the fixed JD-fit labels for role-relevant skills, project work and certifications. The shared deterministic service validates cited excerpts, applies HR importance weights (MATCH=100%, PARTIAL=50%, NO_MATCH=0%), and computes final category/overall scores in Python. It does not accept Gemini-generated numeric scores. HR's six percentages are preserved exactly and must total 100%; no missing category requirement silently zeroes or redistributes a weight. Experience, Education and Location require explicit HR-approved criteria whenever their weights are positive: experience needs a years/months target, education needs a minimum qualification or relevant field, and location needs eligible regions. Without the rule, configuration is rejected and the scorer will never award presence-only points. Set a category to 0% when it is not assessed. Invalid categories are excluded from a provisional score only when the evidence-coverage threshold allows one; otherwise no numeric score is published. All outcomes require human review. The current scorer version is `2.15.0`. Balanced outer citation quotation marks are stripped before validation only when the inner text still occurs as an exact resume excerpt; paraphrased evidence remains rejected. Candidate Detail shows verified MATCH, PARTIAL and NO_MATCH skill requirements separately from unresolved evidence.
- Results are written to private S3 and the existing role-specific results table, then synchronized to PostgreSQL through a timestamped HMAC request. A result identity includes application ID, resume SHA-256, JD role/version/hash, scorer version, and ATS configuration version/fingerprint.
- On retry, Lambda checks the S3 result for that exact identity, retries DynamoDB persistence and API synchronization, then acknowledges the message only after those writes succeed. SQS partial batch responses must be enabled so failed messages are retried individually.
- S3, DynamoDB, and PostgreSQL writes are separate operations. S3 result storage and DynamoDB storage are replayable; monitor and reconcile a prolonged API/database outage.

## Resume ingestion and evidence controls

- Upload intake validates PDF/DOCX signatures, MIME type and size. DOCX is a ZIP container, so validation also limits member count, total expanded size, individual member size and extreme compression ratios; duplicate/missing core parts and encrypted members are rejected.
- PDF extraction is page-aware. Gemini receives explicit physical page boundaries; evidence citations must match both the full resume and the cited 1-based physical PDF page. DOCX physical page numbers are not stable, so DOCX excerpts must use `page=null`.
- The worker rejects password-protected, damaged, empty, scanned/image-only, over-page-limit and over-text-limit documents with explicit failure codes. It does not silently truncate a resume. OCR for scanned documents is not part of this release.
- A quotation must be sourced as `Resume`, must exist in the resume text, and for PDFs must be on the cited page. Unsupported categories are excluded from display/scoring rather than represented as zero matched and zero missing requirements.
- The local reprocessor uses the same extraction function, no-truncation rules and page-aware citation validator as Lambda. Local and AWS results must use the same scorer version.

## Environment and secrets

Lambda requires:

- `AWS_REGION` (default `ap-south-1`)
- `S3_BUCKET_NAME` (the private candidate document bucket)
- `IDEMPOTENCY_TABLE_NAME` (default `sys-ai-resume-idempotency`)
- `GEMINI_SECRET_ID` (default `sys-ai/gemini-api-key`; raw key or JSON `GEMINI_API_KEY` / `api_key`)
- `ATS_API_BASE_URL` (private, reachable HTTPS FastAPI base URL)
- `ATS_SYNC_SECRET_ID` (default `sys-ai/ats-sync-secret`; raw secret or JSON `ATS_SYNC_SECRET` / `secret`, at least 32 characters)
- `GEMINI_MODEL` (default `gemini-2.5-flash`)
- `RESULT_PREFIX` (default `screening-results/`)
- `MAX_TEXT_CHARS` (default 100,000; the worker rejects larger extracted documents rather than silently truncating them)
- `MAX_PDF_PAGES` (default 100; PDF documents above this limit fail closed)
- `PROCESSING_LEASE_SECONDS` (default 960 seconds; longer than the maximum Lambda execution time)

FastAPI requires the same `ATS_SYNC_SECRET` value in its environment. Timestamped signatures expire after five minutes, so both hosts need synchronized clocks. Do not place either secret in source code, event payloads, or logs.

## Existing DynamoDB schemas

- `sys-ai-jd-versions`: partition key `PK`, sort key `SK`; items contain role, version, approval status, content, and content SHA-256.
- `sys-ai-resume-idempotency`: String partition key `processing_id`. Lambda uses conditional claims and state/lease attributes to prevent duplicate work and recover released or expired claims.
- Role-specific results tables retain the existing names: `sys-ai-java-results`, `sys-ai-devops-results`, `sys-ai-ai-tester-results`, `sys-ai-manual-automation-results`, and `sys-ai-ui-ux-results`. Each table must already exist with String partition key `resume_id`. Lambda only calls `PutItem`; it does not create or alter tables.

Confirm that these tables and their IAM policies exist before deployment. No AWS resource creation is performed by the package script.

## Required permissions

Lambda execution role needs narrowly scoped:

- S3 `GetObject` for application resume prefixes and `PutObject` for the screening-result prefix.
- DynamoDB `GetItem`, `PutItem`, and `UpdateItem` on the idempotency table; `PutItem` on the role-specific results tables.
- Secrets Manager `GetSecretValue` for the Gemini and ATS synchronization secrets. Add `kms:Decrypt` only if the secrets use a customer-managed key.
- Network access to the private HTTPS FastAPI endpoint and Gemini API.

The FastAPI role needs S3 `PutObject`, `DeleteObject` for failed-upload cleanup, and `GetObject` for presigned resume access; DynamoDB `GetItem`/`Query` on the JD-version table. Scope all permissions to the specific resources and prefixes.

## SQS and retry setup

- Configure the Lambda event source mapping for `ReportBatchItemFailures`.
- Set the queue visibility timeout longer than the Lambda timeout and configure an approved redrive policy/DLQ.
- Keep the processing lease longer than the maximum Lambda execution time. The lease has no heartbeat; a killed worker may block the same identity until expiry.
- Retryable Gemini/AWS/network/5xx synchronization failures return the SQS message as failed for retry. Permanent file/configuration/response-contract/scoring failures are recorded with a safe stage and code, the processing claim is released, and the SQS event is acknowledged instead of cycling an unfixable file through the DLQ. If the failure-reporting API itself is unavailable, the message remains retryable. Raw resume text, secrets, and raw exception messages are never sent to the failure history.
- Confirm S3 notification filters do not loop screening-result writes back into the queue. The handler also ignores keys under `RESULT_PREFIX`.

## Packaging

Run `scripts/package_lambda.sh` from any directory to create a ZIP under a fresh temporary directory. It installs `backend/requirements_s3.txt` using wheels selected for the configured Lambda CPython version and architecture, then copies the Lambda entry point, JD versioning helper, ATS schema, and shared Python scorer. Set `LAMBDA_PYTHON_VERSION` and `LAMBDA_ARCH` to match the live function configuration. The last recorded deployment snapshot (2026-11-27) was Python 3.14 on x86_64; always verify live settings before packaging. The ZIP remains outside the repository and is not deployed by the script.

Configure the Lambda handler as `lambda_function.lambda_handler`. For a ZIP above 50 MB, upload it to a private S3 bucket in the same Region and pass the bucket/key to `aws lambda update-function-code`; do not try to send a large package directly through the Lambda API.

## Weighted criteria and evidence integrity (ATS scorer 2.12.0)

- Weighted Experience requires a minimum years/months target; for fresher roles HR can set a practical-experience target and include internships/trainee roles. An absent target does not award 100% for any relevant-looking role.
- Weighted Education requires a minimum qualification or one or more relevant fields. A resume containing any degree is not automatically awarded full marks.
- Weighted Location requires explicit eligible locations/regions, including for remote roles. A stated current location or willingness to relocate is not automatically a match unless it satisfies the approved geography.
- Project assessment evidence must be present in the candidate's extracted project records. Technical-skill excerpts alone cannot be reused as project proof. The five project dimensions remain separate from the Technical Skills category.
- Resume excerpts are Unicode-normalized, PDF line-break hyphenation is handled conservatively, and token boundaries prevent partial-word citations (for example `Java` matching inside `JavaScript`). Unsupported evidence is removed from the published result and routes the affected category to verification.
- A possible role mismatch is shown only when source-backed candidate skills have been verified and the configured technical requirements have all been assessed as `NO_MATCH`. Missing/invalid evidence is shown as “role alignment cannot be determined”; it is never treated as proof of mismatch.
- The candidate detail page summarizes verified strengths/gaps for HR. A rejection requires an HR-entered reason unless a source-backed, verified screening summary is available. The ATS never changes the application decision automatically.

## Education evidence (retained in ATS scorer 2.12.0)

- Education scoring uses source-validated resume excerpts. Recognized degree abbreviations (for example B.Des, B.Tech, B.Sc, M.Tech and MCA) may be mapped to a qualification band only when the abbreviation appears in a verbatim, validated resume excerpt.
- Composite minimum qualifications written as alternatives (for example "Any Graduate / Diploma / Degree") are interpreted as the lowest explicitly listed acceptable level, not the highest option.
- A valid resume excerpt whose qualification cannot be mapped is labelled `MANUAL_REVIEW`, not `INVALID_EVIDENCE`. A fabricated or unsupported excerpt remains `INVALID_EVIDENCE` and is excluded from the score.
- When verified evidence coverage meets the HR-approved threshold, the result includes a provisional score calculated over verified categories while retaining `MANUAL_REVIEW`. When coverage is below threshold, the overall score remains withheld.
- Scorer upgrades do not silently replace prior ATS results. Run the version-aware local reprocessor for local PostgreSQL or the production SQS backfill utility after deploying the matching API and Lambda packages.

## Gemini evidence profile and ATS scorer 2.12.0

- Gemini is instructed to extract all six categories regardless of their HR scoring weight: technical skills, employment history, education records, projects, earned certifications, and explicitly stated location. A 0% weight disables scoring only; it does not disable extraction.
- Experience positions and education records are persisted with verbatim excerpts. Relevant employment, internships, apprenticeships, contracts, freelance roles, and trainee roles count when their cited excerpts match the job requirements. Python calculates duration from month-level dates supported by that role's own excerpts; overlapping periods count once. Unrelated roles remain visible to HR but do not inflate relevant experience. Year-only dates remain pending rather than guessing months.
- Zero-weight categories remain in the extracted candidate profile and appear as `NOT_APPLICABLE` in scoring. They do not block approved-JD validation, evidence coverage, or score publication.
- Lambda sends `candidate_evidence` and `job_fit_assessment` to the signed FastAPI result-sync endpoint. The PostgreSQL ATS result stores the extracted profile and semantic requirement assessments in its existing JSON evidence column. Candidate Detail shows matched skills, partial/missing requirements, project relevance, evidence citations, category breakdowns, candidate strengths and gaps, and manual-review reasons.
- API and Lambda must run the same `SCORING_VERSION` (`2.15.0`). Deploy the matching FastAPI version and Lambda package as a coordinated release. A local API at `127.0.0.1` on a developer Mac is not reachable from AWS Lambda; `ATS_API_BASE_URL` must be the deployed HTTPS API endpoint.
- When HR does not configure separate project keywords, project scoring is a holistic Gemini assessment against the approved JD; technical skills are not reused as project criteria. The project rubric considers relevance, personal contribution, approach, depth, completion and evidenced outcomes.
- Projects use a separate five-dimension Gemini assessment: role relevance (25%), individual contribution (25%), technical depth (20%), problem-solving (15%), and outcomes (15%). Python applies MATCH/PARTIAL/NO_MATCH with deterministic importance weights, then applies HR's configured Projects category percentage. Technical skill matches are never reused as project scores.
- Positive HR weights are retained when category-specific target lists are blank. Gemini assesses skill, project and certification relevance to the pinned approved JD; Python scores source-backed experience, education and location profile evidence. A readable resume with no evidence in a weighted category receives zero points, not an implicit 0% weight. Optional fresher experience without a qualifying role contributes zero points while retaining the HR-configured experience weight.

## Operational limitations

- Scanned/image-only PDFs are not OCR-processed; processing fails without assigning a score.
- The FastAPI service must be privately reachable from Lambda over HTTPS. A database outage or unavailable network prevents PostgreSQL synchronization and leaves the SQS message retryable.
## Assessment workflow status in this branch

The assessment module now persists blueprints, sections, questions and question-version snapshots, invitations, attempts, answers, assessment results, and notification-delivery records in PostgreSQL through Alembic migrations. HR endpoints manage draft blueprints, generation/manual questions, publishing, invitations, retries/revocation and manual review. Candidate invitation, consent, attempt, autosave, submission and result endpoints are token-protected.

- Objective MCQ items are graded in the API. Subjective, scenario, situational, debugging and coding responses require HR review; candidate code is stored as text and is never executed by the API server.
- SMTP and Meta WhatsApp adapters return `NOT_CONFIGURED` when required credentials are missing. `ACCEPTED` means the provider accepted the request, not that the candidate received it. Provider webhook delivery confirmations are not implemented.
- Candidate application receipt capabilities are returned once to the applicant, stored as hashes, and expire after 30 days. Assessment invitation tokens are stored as hashes and are carried in URL fragments before being transferred to the candidate API header.
- This branch has not verified an actual SMTP/WhatsApp account, a live Gemini assessment-generation call, provider delivery webhooks, concurrent multi-worker load, or a full browser candidate session. Apply migrations and run the documented test suite in the isolated development environment before accepting the workflow.
- Proctoring, webcam identity matching, screen recording, and code execution remain `NOT_CONFIGURED`; the UI must not represent them as active.


- Validate IAM, existing table schemas, API routing/networking, secret configuration, SQS visibility/redrive settings, and one controlled end-to-end test before production rollout. This checklist does not indicate deployed AWS resources have been verified.


## ATS practical experience and location preferences (2.12.0)

- Fresher and internship profiles may use a practical-experience target in months instead of a full-time-years target. HR selects which role types qualify and whether experience is mandatory.
- Internship, apprenticeship, trainee, employment, freelance and contract experience is credited only when the role type and role relevance are supported by verbatim resume excerpts.
- Python calculates experience from cited month-level date ranges, merges overlapping periods once, and uses the lower bound of an explicitly cited duration range when dates are unavailable. Year-only dates remain pending for HR review.
- Unrelated roles remain visible to HR but do not inflate role-relevant experience. When practical experience has a positive HR-selected weight and no relevant role is evidenced, the Experience category receives 0 points and keeps its weight in the denominator; optional experience does not automatically disqualify the candidate.
- Each application may include current location, preferred work locations and willingness to relocate. A positive HR Location weight requires explicit eligible countries/regions, including for remote roles. Geographic matching is specificity-aware: a country-only candidate location does not satisfy a city-only restriction. Willingness to relocate outside the allowed region earns 50% partial credit and is cited from the application form; unknown willingness remains pending; an explicit refusal receives zero when there is no current eligible match. A preferred location alone does not override an explicit refusal to relocate.
- The Candidate Detail view exposes the six category results, experience-type evidence and application work preferences. Human review remains required for all recommendations.


## Partial evidence scoring and HR display (ATS scorer 2.12.0)

- Each determinately assessed requirement keeps its own share of the category importance. MATCH receives full credit, PARTIAL receives half credit, and NO_MATCH receives zero. INSUFFICIENT_EVIDENCE and missing/duplicate/extra assessment items remain unresolved; they do not become NO_MATCH and do not erase independently verified requirements.
- An incomplete category remains `MANUAL_REVIEW` and has no published category score. Its verified-weight share and verified weighted contribution are stored separately for transparent coverage accounting. The overall score is withheld until the approved minimum evidence-coverage threshold is met; a partial contribution subtotal is never represented as an ATS score.
- When the threshold is met despite unresolved criteria, the result is labelled provisional/manual review, only determinate verified weight is used in the normalized provisional score, and the unresolved items remain visible for HR verification.
- Candidate Management shows `Score withheld` when no overall ATS score exists. Candidate Detail does not render verified contribution points in the score ring. Neither a withheld score nor missing/invalid evidence is a rejection signal. HR remains responsible for the final decision.
- Before using the 2.12.0 results, reprocess applications with the local reprocessor after the API/worker code versions are aligned. New results use a distinct scorer identity and preserve historical results.

## Granular source-evidence validation (ATS scorer 2.15.0)

- Gemini is instructed and schema-constrained to use the exact citation source label `Resume`, verbatim resume excerpts, and the physical 1-based PDF page. DOCX citations use `page=null`.
- Candidate-profile citations are checked independently. Unsupported citations are removed individually; valid excerpts and supported records remain available. A wholly unsupported weighted evidence object still fails closed.
- Each positive skill, project and certification assessment is validated independently. If all of its citations fail source/page/project-link checks, only that assessment is changed to `INSUFFICIENT_EVIDENCE`; valid peer requirements retain their assessment and weight share.
- Project and certification assessments must remain linked to a separately extracted, source-verified project or credential excerpt. PDF page verification remains strict; matching text elsewhere in the PDF does not repair a wrong page citation.
- Safe diagnostic metadata records category, requirement, citation index, failure reason and action. Resume excerpts are not copied into diagnostic records. Diagnostics are retained with the ATS result and exposed in candidate details.
- Unsupported month-level experience dates are cleared individually while the source-verified role and any independently supported date remain intact. The normal evidence-coverage threshold and HR approval requirements are unchanged.
- Reprocess old results only after the API and worker both run scorer `2.15.0`. Historical result records are preserved under their previous result identities.

- PDF page-citation recovery is limited to an exact normalized quote found on one unique physical page. Repeated excerpts are never assigned a guessed page; diagnostics record correction or ambiguity without storing resume text.
