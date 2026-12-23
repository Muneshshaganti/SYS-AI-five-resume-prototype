import logging
from contextlib import asynccontextmanager
from dotenv import load_dotenv

load_dotenv()
from fastapi import FastAPI, HTTPException, status

from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_frontend_origins
from app.api.auth_routes import router as auth_router
from app.api.admin_routes import router as admin_router
from app.api.job_routes import router as job_router
from app.api.ats_routes import router as ats_router
from app.api.ats_integration_routes import router as ats_integration_router
from app.api.candidate_routes import router as candidate_router
from app.api.dashboard_routes import router as dashboard_router
from app.api.assessment_routes import router as assessment_router, candidate_router as candidate_assessment_router
from app.api.interview_routes import router as interview_router
from app.api.platform_routes import router as platform_router
from app.api.final_scoring_routes import router as final_scoring_router
from app.api.webhook_routes import router as webhook_router
from jd_routes import router as jd_router
from app.db.session import engine
from app.services.local_ats_worker import LocalATSWorkerSupervisor


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Start the opt-in local ATS worker in development and stop it on shutdown."""
    supervisor = LocalATSWorkerSupervisor()
    supervisor.start()
    application.state.local_ats_worker_supervisor = supervisor
    try:
        yield
    finally:
        supervisor.stop()


app = FastAPI(
    title="SYS-AI Recruitment API",
    description="Backend API for the SYS-AI Recruitment Platform",
    version="1.1.0",
    lifespan=lifespan,
)

app.include_router(admin_router)
app.include_router(auth_router)
app.include_router(job_router)
app.include_router(ats_router)
app.include_router(ats_integration_router)
app.include_router(candidate_router)
app.include_router(dashboard_router)
app.include_router(assessment_router)
app.include_router(candidate_assessment_router)
app.include_router(interview_router)
app.include_router(platform_router)
app.include_router(final_scoring_router)
app.include_router(webhook_router)
app.include_router(jd_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_frontend_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health_check():
    return {"status": "success", "message": "SYS-AI Backend is running"}


@app.get("/api/v1/health/ready")
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "success", "database": "connected"}
    except SQLAlchemyError as error:
        logging.getLogger(__name__).warning("Database readiness check failed: %s", error)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "error", "database": "disconnected"},
        ) from error
