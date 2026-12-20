from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import rate_limit_by_user
from app.models.recruiter import Recruiter
from app.schemas.interview import (
    InterviewCreate,
    InterviewUpdate,
    InterviewResponse,
)
from app.services.auth_service import get_current_recruiter
from app.services.interview_service import (
    create_interview_service,
    get_interview_service,
    get_interviews_by_candidate_service,
    update_interview_service,
    delete_interview_service,
    analyze_interview_service,
)
from app.services.candidate_token_service import generate_interview_feedback_token_service

router = APIRouter(prefix="/interviews", tags=["Interviews"])


@router.post("/", response_model=InterviewResponse)
def create_interview(
    interview: InterviewCreate,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return create_interview_service(db, interview, recruiter)


@router.get("/{interview_id}", response_model=InterviewResponse)
def get_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return get_interview_service(db, interview_id, recruiter)


@router.get("/candidate/{candidate_id}", response_model=List[InterviewResponse])
def get_candidate_interviews(
    candidate_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return get_interviews_by_candidate_service(db, candidate_id, recruiter)


@router.put("/{interview_id}", response_model=InterviewResponse)
def update_interview(
    interview_id: int,
    interview: InterviewUpdate,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return update_interview_service(db, interview_id, interview, recruiter)


@router.delete("/{interview_id}")
def delete_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    delete_interview_service(db, interview_id, recruiter)
    return {"message": "Interview deleted successfully"}


@router.post(
    "/{interview_id}/analyze",
    response_model=InterviewResponse,
    dependencies=[Depends(rate_limit_by_user("ai_interview", settings.AI_RATE_LIMIT_PER_MINUTE))],
)
def analyze_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return analyze_interview_service(db, interview_id, recruiter)


@router.post("/{interview_id}/feedback-token")
def generate_interview_feedback_token(
    interview_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return generate_interview_feedback_token_service(db, interview_id, recruiter)
