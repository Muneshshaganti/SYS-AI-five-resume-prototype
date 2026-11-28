# SYS-AI Recruitment Platform
## Phase 1 – System Architecture

### 1. Project Overview

The SYS-AI Recruitment Platform is designed to manage the complete recruitment lifecycle, including job creation, candidate applications, AI-based resume screening, assessments, interviews and HR decisions.

The platform consists of a React frontend, FastAPI backend, Amazon Aurora PostgreSQL database and AWS services for document storage and asynchronous AI processing.

### 2. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React + TypeScript |
| Backend | Python + FastAPI |
| Authentication | JWT + RBAC |
| Main Application Database | Amazon Aurora PostgreSQL |
| Document Storage | Amazon S3 |
| Message Queue | Amazon SQS |
| Resume Processing | AWS Lambda |
| AI Evaluation | Google Gemini |
| Worker Records | Amazon DynamoDB |
| API Documentation | Swagger / OpenAPI |
| Deployment | AWS ECS / Fargate (planned) |

### 3. High-Level Architecture

React Frontend  
↓  
FastAPI REST API  
↓  
Amazon Aurora PostgreSQL + Amazon S3  
↓  
S3 Event → SQS → Lambda → Gemini  
↓  
DynamoDB + S3 Screening Results  
↓  
FastAPI Results API  
↓  
React HR Dashboard

### 4. Component Responsibilities

**React + TypeScript**
- HR and recruiter dashboards.
- Job creation and management.
- Candidate registration and applications.
- Resume uploads and screening results.
- Assessment and interview interfaces.

**FastAPI Backend**
- Exposes REST APIs to the frontend.
- Handles authentication and authorization.
- Implements recruitment business logic.
- Manages database operations.
- Integrates with S3, SQS and DynamoDB.
- Retrieves screening results for the frontend.

**Amazon Aurora PostgreSQL**
- Organizations and users.
- Roles and permissions.
- Jobs and job description versions.
- ATS configurations.
- Candidates and applications.
- Assessments and questions.
- Interviews and evaluations.
- HR decisions and audit records.

**Amazon S3**
- Resume documents.
- Candidate documents and photos.
- Screening reports and other files.

**Amazon SQS**
- Queues resume processing events for asynchronous execution.

**AWS Lambda**
- Processes resume events.
- Retrieves the applicable approved JD.
- Invokes Gemini for resume evaluation.
- Stores screening results.

**Amazon DynamoDB**
- Existing JD records during the transition.
- Resume processing and idempotency records.
- Existing screening result records.

**Google Gemini**
- Resume analysis.
- JD-to-resume matching.
- Evidence-based skill evaluation.
- Screening score generation.

### 5. Database Ownership

| Data | Authoritative Storage |
|---|---|
| Organizations and users | Aurora PostgreSQL |
| Roles and permissions | Aurora PostgreSQL |
| Jobs and JD versions | Aurora PostgreSQL |
| Candidates and applications | Aurora PostgreSQL |
| ATS configurations | Aurora PostgreSQL |
| Assessments and interviews | Aurora PostgreSQL |
| HR decisions | Aurora PostgreSQL |
| Resume files | Amazon S3 |
| Screening reports | Amazon S3 |
| Processing and idempotency records | DynamoDB |
| Existing screening results | DynamoDB |

**JD integration note:** Aurora PostgreSQL will become the authoritative source for JD versions. The existing Lambda currently reads approved JDs from DynamoDB. Until the worker is adapted, FastAPI must maintain a reliable, validated synchronization of approved JD versions to DynamoDB.

### 6. Resume Screening Workflow

1. HR creates a job and approves its JD.
2. Candidate uploads a resume through the frontend.
3. FastAPI validates the request and stores the resume in S3.
4. S3 sends an event to SQS.
5. SQS triggers the existing Lambda worker.
6. Lambda retrieves the approved JD.
7. Gemini evaluates the resume against the JD.
8. Lambda stores screening results in DynamoDB and detailed reports in S3.
9. FastAPI retrieves the results.
10. React displays screening results to HR.

### 7. Security

- JWT-based authentication.
- Role-based access control.
- Password hashing.
- Protected backend endpoints.
- Secure S3 access.
- IAM least-privilege permissions.
- Secrets Manager for credentials.
- TLS for database and service connections.
- Audit logging for important recruitment actions.

### 8. Deployment Architecture

**Development**
- React and FastAPI run locally.
- FastAPI connects to Amazon Aurora PostgreSQL.
- AWS services are accessed using configured IAM credentials.

**Production (planned)**
- React frontend hosted on AWS.
- FastAPI deployed using ECS with Fargate.
- Aurora PostgreSQL as the application database.
- S3, SQS, Lambda and DynamoDB for document and AI processing workflows.

### 9. Phase 1 Objective

Establish the complete architecture, database ownership, API design and AWS service integration. Validate the existing resume screening workflow with sample resumes before expanding the platform to assessments, interviews and other recruitment workflows.