# SYS-AI Recruitment Platform
## Phase 1 – AWS Services Mapping

### 1. Objective

Define the AWS services required for the SYS-AI Recruitment Platform, their responsibilities, and how they communicate with the FastAPI backend and React frontend.

### 2. AWS Services and Responsibilities

| AWS Service | Responsibility | Usage in Project |
|---|---|---|
| Amazon VPC | Network isolation | Host application and database resources securely |
| Public Subnet | Public network resources | Application load balancer |
| Private Subnet | Private network resources | FastAPI containers and Aurora database |
| Internet Gateway | Internet connectivity | Allow permitted public traffic |
| NAT Gateway | Outbound internet access | Allow private resources to access external services when required |
| Security Groups | Network access control | Restrict communication between services |
| Amazon Route 53 | DNS management | Application domain |
| Application Load Balancer | Traffic distribution | Route requests to FastAPI containers |
| Amazon ECS | Container orchestration | Run FastAPI backend |
| AWS Fargate | Serverless container compute | Run backend containers |
| Amazon ECR | Container image storage | Store Docker images |
| Amazon Aurora PostgreSQL | Main application database | Store recruitment records |
| Amazon S3 | Object storage | Store resumes, photos and reports |
| Amazon SQS | Message queue | Queue resume processing events |
| AWS Lambda | Event-driven processing | Execute resume screening workflow |
| Amazon DynamoDB | NoSQL database | Store existing screening results and processing records |
| AWS IAM | Identity and permissions | Control access to AWS resources |
| AWS KMS | Encryption key management | Encrypt supported data and resources |
| AWS Secrets Manager | Secret storage | Store database and Gemini credentials |
| Amazon CloudWatch | Monitoring and logging | Monitor API, Lambda and application logs |
| AWS CloudTrail | API activity auditing | Record AWS account activity |
| AWS Budgets | Cost monitoring | Monitor project spending |

### 3. Resume Screening Workflow

**Step 1: Resume Upload**
- Candidate uploads a resume through React.
- FastAPI validates the upload.
- Resume is stored in Amazon S3.

**Step 2: Event Processing**
- S3 generates an object-created event.
- The event is delivered to Amazon SQS.
- SQS triggers the existing Lambda worker.

**Step 3: AI Evaluation**
- Lambda identifies the job role.
- Retrieves the applicable approved JD.
- Extracts resume text.
- Sends the resume and JD information to Gemini.
- Receives structured evaluation results.

**Step 4: Result Storage**
- Screening metadata and results are saved in DynamoDB.
- Detailed reports are stored in S3.

**Step 5: Frontend Result Retrieval**
- React requests screening results through FastAPI.
- FastAPI retrieves the results from DynamoDB and S3.
- HR views the candidate's screening results.

### 4. Application Deployment Workflow

1. Develop FastAPI backend locally.
2. Create a Docker image.
3. Push the image to Amazon ECR.
4. Deploy the container using ECS with Fargate.
5. Configure an Application Load Balancer.
6. Connect the application securely to Aurora PostgreSQL.
7. Configure Route 53 for application DNS.

### 5. Security and Networking

- Use a dedicated VPC.
- Deploy Aurora PostgreSQL in private subnets.
- Restrict database access to authorized application resources.
- Use security groups with least-privilege rules.
- Use IAM roles for AWS service access.
- Store credentials in AWS Secrets Manager.
- Enable encryption for supported services.
- Use HTTPS for frontend-to-backend communication.
- Enable CloudWatch logging and CloudTrail auditing.

### 6. Cost Monitoring

Use AWS Budgets to define project spending limits.

Monitor:
- Aurora database usage.
- ECS and Fargate compute.
- S3 storage.
- SQS requests.
- Lambda execution.
- NAT Gateway and data transfer.
- CloudWatch logs.

### 7. Existing Infrastructure to Reuse

The following services are already part of the resume screening prototype:

- S3 bucket: sys-ai-resumes
- SQS queue: sys-ai-resume-queue
- Lambda function: sys-ai-resume-processor
- Dead-letter queue: sys-ai-resume-dlq
- DynamoDB JD versions table: sys-ai-jd-versions
- DynamoDB idempotency table: sys-ai-resume-idempotency
- Gemini model: gemini-2.5-flash

The existing infrastructure should be preserved and integrated with the new REST API.

### 8. Phase 1 Deliverable

A documented AWS architecture showing:
- AWS service responsibilities.
- Service-to-service communication.
- Resume processing workflow.
- Application deployment approach.
- Security and networking requirements.
- Cost monitoring approach.