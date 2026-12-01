# SYS-AI Recruitment Platform
## Phase 1 – Database Design

### 1. Objective

Design a relational database schema using Amazon Aurora PostgreSQL for the SYS-AI Recruitment Platform.

The database will manage organizations, users, jobs, candidates, applications, assessments, interviews and HR decisions.

Amazon S3 will store documents, while existing DynamoDB tables will continue supporting the resume screening worker during integration.

### 2. Database Technology

| Component | Technology |
|---|---|
| Database Engine | PostgreSQL |
| AWS Database Service | Amazon Aurora PostgreSQL |
| ORM | SQLAlchemy |
| Database Migration | Alembic |
| Database Driver | Psycopg |
| Local Development | PostgreSQL-compatible environment |
| Production | Amazon Aurora PostgreSQL |

### 3. Database Tables

#### A. Organization and User Management

| Table | Important Columns | Purpose |
|---|---|---|
| organizations | id, name, status, created_at | Store organization details |
| users | id, organization_id, name, email, password_hash, status | Store user accounts |
| roles | id, name, description | Store system roles |
| permissions | id, name, description | Store permissions |
| user_roles | user_id, role_id | Assign roles to users |
| role_permissions | role_id, permission_id | Map permissions to roles |

Supported roles:
1. Super Admin
2. HR Admin
3. Recruiter
4. Interviewer
5. Reviewer
6. Candidate

#### B. Job Management

| Table | Important Columns | Purpose |
|---|---|---|
| jobs | id, organization_id, title, department, location, employment_type, status | Store job details |
| job_description_versions | id, job_id, version_number, content, content_hash, status, created_at, approved_at | Maintain JD versions |
| ats_configurations | id, job_id, weights, minimum_score, created_at | Store ATS scoring configuration |

JD statuses:
- Draft
- Pending Approval
- Approved
- Archived

Each job can have multiple JD versions.

#### C. Candidate and Application Management

| Table | Important Columns | Purpose |
|---|---|---|
| candidates | id, organization_id, full_name, email, phone, location | Store candidate details |
| candidate_documents | id, candidate_id, document_type, s3_key, uploaded_at | Store document references |
| applications | id, candidate_id, job_id, status, applied_at | Track job applications |

A candidate can apply for multiple jobs.

Each application belongs to one candidate and one job.

#### D. Resume Screening

| Table | Important Columns | Purpose |
|---|---|---|
| resume_processing | id, application_id, s3_key, processing_status, created_at | Track processing workflow |
| screening_results | id, application_id, jd_version_id, match_score, recommendation, result_reference | Store application-level screening reference |

Detailed screening results and processing records currently stored in DynamoDB remain there during the integration phase.

The FastAPI backend will retrieve the worker's results and expose them to React.

#### E. Assessment Management

| Table | Important Columns | Purpose |
|---|---|---|
| assessment_blueprints | id, job_id, title, status, created_at | Store assessment blueprints |
| assessment_questions | id, blueprint_id, question_text, question_type, marks | Store questions |
| question_versions | id, question_id, version_number, content | Maintain question versions |
| assessment_invitations | id, application_id, blueprint_id, status, sent_at | Track assessment invitations |
| exam_sessions | id, invitation_id, started_at, submitted_at, status | Track exam attempts |
| exam_answers | id, session_id, question_id, answer, saved_at | Store candidate answers |
| exam_submissions | id, session_id, submitted_at, total_score | Store submitted assessments |
| proctoring_events | id, session_id, event_type, event_data, created_at | Record proctoring events |

#### F. Interview and Decision Management

| Table | Important Columns | Purpose |
|---|---|---|
| interviews | id, application_id, interviewer_id, scheduled_at, status | Schedule interviews |
| interview_evaluations | id, interview_id, interviewer_id, score, feedback | Store interview feedback |
| final_scores | id, application_id, assessment_score, interview_score, overall_score | Store final evaluation |
| hr_decisions | id, application_id, decision, comments, decided_by, decided_at | Store HR decisions |

#### G. Notifications and Audit

| Table | Important Columns | Purpose |
|---|---|---|
| notifications | id, user_id, type, message, delivery_status, created_at | Track notifications |
| audit_events | id, user_id, action, resource_type, resource_id, created_at | Track important system actions |

### 4. Main Database Relationships

- One organization can have multiple users.
- One organization can create multiple jobs.
- One job can have multiple JD versions.
- One job can have ATS configurations.
- One candidate can have multiple applications.
- One application belongs to one job and one candidate.
- One application can have multiple resume processing attempts.
- One application can have screening results.
- One job can have multiple assessment blueprints.
- One assessment blueprint can have multiple questions.
- One invitation can have exam sessions.
- One exam session can have multiple answers and proctoring events.
- One application can have multiple interviews.
- One interview can have multiple evaluations.
- One application can have an HR decision.

### 5. Data Ownership

| Data | Authoritative Storage |
|---|---|
| Organizations | Aurora PostgreSQL |
| Users and roles | Aurora PostgreSQL |
| Jobs and JD versions | Aurora PostgreSQL |
| ATS configurations | Aurora PostgreSQL |
| Candidates and applications | Aurora PostgreSQL |
| Assessment and interview records | Aurora PostgreSQL |
| HR decisions | Aurora PostgreSQL |
| Resume files | Amazon S3 |
| Candidate documents | Amazon S3 |
| Existing worker processing records | DynamoDB |
| Existing screening results | DynamoDB |

### 6. Database Constraints and Indexes

Use the following database rules:

- Primary keys for all tables.
- Foreign keys to maintain relationships.
- Unique constraint on organization-specific user email.
- Unique constraint on job ID and JD version number.
- Unique constraint on candidate email within an organization, subject to account requirements.
- Unique constraint on application ID where duplicate applications are not allowed.
- Timestamps for record creation and updates.
- Status fields for workflow tracking.
- Indexes on frequently searched fields.

Recommended indexes:
- users.email
- jobs.organization_id
- jobs.status
- candidates.email
- applications.job_id
- applications.candidate_id
- applications.status
- interviews.scheduled_at
- exam_sessions.status

### 7. Database Integration

FastAPI will use SQLAlchemy to communicate with Aurora PostgreSQL.

Alembic will manage schema migrations.

The existing Lambda worker will continue using its current DynamoDB integration until a safe migration is implemented.

Approved JD versions must be synchronized reliably to DynamoDB while the existing Lambda depends on that table.

Screening results will be retrieved through FastAPI and mapped to the corresponding application records using stable identifiers.

### 8. Phase 1 Deliverables

- Database table inventory.
- Entity relationships.
- Primary and foreign key design.
- Unique constraints and indexes.
- Data ownership decisions.
- Aurora PostgreSQL integration plan.
- DynamoDB and S3 integration plan.