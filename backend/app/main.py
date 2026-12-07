
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.routes.resume_intake_routes import router as resume_intake_router
from app.api.auth_routes import router as auth_router
from jd_routes import router as jd_router
from app.db.session import engine
from app.api.admin_routes import router as admin_router
from app.api.job_routes import router as job_router
from app.api.ats_routes import router as ats_router
from app.api.ats_scoring_routes import router as ats_scoring_router

app = FastAPI(
    title="SYS-AI Recruitment API",
    description="Backend API for the SYS-AI Recruitment Platform",
    version="1.0.0"
)
app.include_router(resume_intake_router)
app.include_router(admin_router)
app.include_router(auth_router)
app.include_router(job_router)
app.include_router(ats_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5175",
        "http://localhost:5176",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5175",
        "http://127.0.0.1:5176",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(ats_scoring_router)
app.include_router(jd_router)


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "success",
        "message": "SYS-AI Backend is running"
    }


@app.get("/api/v1/health/ready")
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "success",
            "database": "connected"
        }

    except Exception:
        return {
            "status": "error",
            "database": "disconnected"
        }
