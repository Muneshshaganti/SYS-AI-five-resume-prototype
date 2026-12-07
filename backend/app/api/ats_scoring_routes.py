
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ats_scoring import (
    ATSScoringRequest,
    ATSScoringResponse,
)
from app.services.ats_scoring_service import score_candidate


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/v1/ats-scoring",
    tags=["ATS Scoring"]
)


@router.post(
    "/score",
    response_model=ATSScoringResponse
)
def create_ats_score(
    request: ATSScoringRequest,
    db: Session = Depends(get_db)
):
    try:
        result = score_candidate(db, request)
        return result

    except ValueError as exc:
        db.rollback()
        logger.exception("ATS scoring validation failed")

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        db.rollback()
        logger.exception("ATS scoring failed with an unexpected error")

        raise HTTPException(
            status_code=500,
            detail="ATS scoring failed. Check backend logs."
        )
