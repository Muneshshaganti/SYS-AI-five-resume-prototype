# SYS-AI Recruitment Platform
## Phase 1 – REST API Design

### 1. Objective

Design REST APIs for the SYS-AI Recruitment Platform using Python FastAPI.

The backend will act as the central communication layer between the React frontend, Aurora PostgreSQL and AWS services.

### 2. API Base URL

Local development:

http://127.0.0.1:8000/api/v1

Production (planned):

https://api.your-domain.com/api/v1

API documentation:

- Swagger: /docs
- OpenAPI: /openapi.json

### 3. API Groups

| API Group | Responsibilities |
|---|---|
| /auth | Authentication, login, logout and user profiles |
| /jobs | Job creation, retrieval, updating, publishing and closing |
| /candidates | Candidate management and application information |
| /ats | ATS configuration and screening management |
| /resumes | Resume uploads, processing status and screening results |
| /assessments | Assessment creation, generation and publishing |
| /questions | Question creation, updating and version management |
| /invitations | Assessment invitations and delivery tracking |
| /exam | Exam sessions, answers and submissions |
| /proctoring | Proctoring events and review management |
| /interviews | Interview scheduling and evaluations |
| /decisions | HR decisions and candidate selection |
| /notifications | Email notifications and delivery status |
| /analytics | Recruitment dashboards and reports |
| /audit | Audit history and activity tracking |
| /admin | User, role and system administration |

### 4. Detailed API Endpoints

#### A. Authentication APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /auth/login | User login |
| POST | /auth/logout | User logout |
| POST | /auth/refresh | Refresh access token |
| GET | /auth/me | Retrieve logged-in user |
| GET | /auth/validate | Validate current access token |
| POST | /auth/forgot-password | Request password reset |
| POST | /auth/reset-password | Reset password |

#### B. Job Management APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /jobs/ | Create job |
| GET | /jobs/ | List jobs |
| GET | /jobs/{job_id} | Retrieve job details |
| PUT | /jobs/{job_id} | Update job |
| PATCH | /jobs/{job_id}/publish | Publish job |
| PATCH | /jobs/{job_id}/close | Close job |
| POST | /jobs/{job_id}/jds | Create JD version |
| GET | /jobs/{job_id}/jds | Retrieve JD versions |
| POST | /jobs/{job_id}/jds/{version_id}/approve | Approve JD version |
| GET | /jobs/{job_id}/ats-config | Retrieve ATS configuration |
| PUT | /jobs/{job_id}/ats-config | Update ATS configuration |

#### C. Candidate APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /candidates/ | Register candidate |
| GET | /candidates/ | List candidates |
| GET | /candidates/{candidate_id} | Candidate details |
| PUT | /candidates/{candidate_id} | Update candidate |
| GET | /candidates/{candidate_id}/applications | Candidate applications |
| POST | /candidates/{candidate_id}/photo | Upload candidate photo |

#### D. ATS APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /ats/configurations/{job_id} | Retrieve scoring configuration |
| PUT | /ats/configurations/{job_id} | Update scoring weights |
| POST | /ats/{job_id}/screening | Initiate screening workflow |
| GET | /ats/{job_id}/results | Retrieve screening results |

#### E. Resume APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /resumes/upload | Upload resume |
| GET | /resumes/{resume_id} | Resume details |
| GET | /resumes/{resume_id}/status | Processing status |
| GET | /resumes/{resume_id}/results | Screening results |

#### F. Assessment APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /assessments/ | Create assessment |
| GET | /assessments/ | List assessments |
| GET | /assessments/{assessment_id} | Assessment details |
| PUT | /assessments/{assessment_id} | Update assessment |
| POST | /assessments/dynamic-generate | Generate questions |
| POST | /assessments/{assessment_id}/publish | Publish assessment |

#### G. Question APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /questions/ | Create question |
| GET | /questions/ | List questions |
| GET | /questions/{question_id} | Retrieve question |
| PUT | /questions/{question_id} | Update question |
| POST | /questions/{question_id}/versions | Create question version |

#### H. Invitation APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /invitations/ | Send invitation |
| GET | /invitations/ | List invitations |
| POST | /invitations/{invitation_id}/resend | Resend invitation |
| POST | /invitations/{invitation_id}/revoke | Revoke invitation |
| GET | /invitations/{invitation_id} | Invitation status |

#### I. Exam APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /exam/start | Start exam |
| POST | /exam/{attempt_id}/answer | Save answer |
| GET | /exam/{attempt_id} | Retrieve exam session |
| POST | /exam/{attempt_id}/submit | Submit exam |
| POST | /exam/{attempt_id}/lockdown-event | Record lockdown event |

#### J. Proctoring APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /proctoring/events | Record proctoring event |
| GET | /proctoring/sessions/{session_id} | Retrieve session events |
| GET | /proctoring/events/{event_id} | Retrieve event details |
| PATCH | /proctoring/events/{event_id}/review | Review event |

#### K. Interview APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /interviews/ | Schedule interview |
| GET | /interviews/ | List interviews |
| GET | /interviews/{interview_id} | Interview details |
| PUT | /interviews/{interview_id} | Update interview |
| POST | /interviews/{interview_id}/evaluations | Submit evaluation |

#### L. HR Decision APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /decisions/ | Record HR decision |
| GET | /decisions/{application_id} | Retrieve application decision |
| PUT | /decisions/{decision_id} | Update decision |

#### M. Notification APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /notifications/send | Send notification |
| GET | /notifications/ | List notifications |
| GET | /notifications/{notification_id} | Delivery status |

#### N. Analytics APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /analytics/dashboard | Dashboard metrics |
| GET | /analytics/jobs | Job statistics |
| GET | /analytics/candidates | Candidate statistics |
| GET | /analytics/screening | Screening reports |

#### O. Audit APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /audit/logs | Retrieve audit logs |
| GET | /audit/logs/{log_id} | Retrieve audit details |

#### P. Administration APIs

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /admin/users | Create user |
| GET | /admin/users | List users |
| PUT | /admin/users/{user_id} | Update user |
| GET | /admin/roles | List roles |
| GET | /admin/permissions | List permissions |

### 5. Health Check APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Check application health |
| GET | /health/ready | Check database and required service readiness |

### 6. API Communication Flow

1. React sends an HTTP request to FastAPI.
2. FastAPI validates the request and JWT.
3. RBAC checks the user's permissions.
4. Business logic processes the request.
5. SQLAlchemy communicates with Aurora PostgreSQL.
6. AWS integrations communicate with S3, SQS and DynamoDB when required.
7. FastAPI returns a structured JSON response.
8. React updates the user interface.

### 7. API Security

- JWT-based authentication.
- Role-based authorization.
- Request validation using Pydantic.
- Password hashing.
- Secure file upload validation.
- Rate limiting for sensitive endpoints.
- Consistent error responses.
- Audit logging.
- HTTPS communication.

### 8. API Response Standards

Successful response example:

{
  "status": "success",
  "message": "Request completed successfully",
  "data": {}
}

Error response example:

{
  "status": "error",
  "message": "Resource not found",
  "detail": {}
}

### 9. API Development Priority

1. Authentication and authorization.
2. Organizations, users and roles.
3. Jobs and JD management.
4. Candidates and applications.
5. ATS configuration and resume uploads.
6. Screening results integration.
7. Assessments and questions.
8. Invitations and exams.
9. Proctoring.
10. Interviews and HR decisions.
11. Notifications and analytics.
12. Audit and administration.

### 10. Expected Deliverables

- Complete REST API inventory.
- HTTP methods and endpoint definitions.
- Request and response contracts.
- Frontend-to-backend integration plan.
- Authentication and authorization requirements.
- AWS service integration requirements.