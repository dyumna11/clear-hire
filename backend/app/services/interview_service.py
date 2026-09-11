from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models.interview import Interview
from app.models.candidate import Candidate
from app.models.campaign import Campaign
from app.models.assessment import Assessment
from app.models.recruiter import Recruiter
from app.schemas.interview import InterviewCreate, InterviewUpdate
from app.repositories.interview_repository import (
    create_interview,
    get_interview_by_id_and_company,
    get_interviews_by_candidate,
    update_interview,
    delete_interview,
)
from app.services.ai_evaluation_service import generate_interview_analysis


def create_interview_service(
    db: Session,
    interview_data: InterviewCreate,
    recruiter: Recruiter,
) -> Interview:
    # 1. Verify candidate exists and belongs to a campaign owned by recruiter's company
    candidate = (
        db.query(Candidate)
        .join(Campaign, Candidate.campaign_id == Campaign.id)
        .filter(
            Candidate.id == interview_data.candidate_id,
            Campaign.company_id == recruiter.company_id,
        )
        .first()
    )

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or unauthorized",
        )

    # 2. Validate transcript content
    transcript = interview_data.transcript.strip()
    if len(transcript) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transcript must be at least 10 characters long.",
        )
    if len(transcript) > 50000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transcript exceeds maximum length of 50,000 characters.",
        )

    # 3. Create interview record
    new_interview = Interview(
        candidate_id=candidate.id,
        campaign_id=candidate.campaign_id,
        transcript=transcript,
        status="draft",
        interview_analysis=None,
    )

    return create_interview(db, new_interview)


def get_interview_service(
    db: Session,
    interview_id: int,
    recruiter: Recruiter,
) -> Interview:
    interview = get_interview_by_id_and_company(db, interview_id, recruiter.company_id)
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found or unauthorized",
        )
    return interview


def get_interviews_by_candidate_service(
    db: Session,
    candidate_id: int,
    recruiter: Recruiter,
) -> list[Interview]:
    # Check that candidate belongs to recruiter's company
    candidate = (
        db.query(Candidate)
        .join(Campaign, Candidate.campaign_id == Campaign.id)
        .filter(
            Candidate.id == candidate_id,
            Campaign.company_id == recruiter.company_id,
        )
        .first()
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or unauthorized",
        )

    return get_interviews_by_candidate(db, candidate_id, recruiter.company_id)


def update_interview_service(
    db: Session,
    interview_id: int,
    update_data: InterviewUpdate,
    recruiter: Recruiter,
) -> Interview:
    interview = get_interview_by_id_and_company(db, interview_id, recruiter.company_id)
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found or unauthorized",
        )

    if update_data.transcript is not None:
        cleaned = update_data.transcript.strip()
        if len(cleaned) < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transcript must be at least 10 characters long.",
            )
        interview.transcript = cleaned
        # If transcript was edited, reset status to draft if not explicitly set
        if update_data.status is None:
            interview.status = "draft"

    if update_data.status is not None:
        interview.status = update_data.status

    return update_interview(db, interview)


def delete_interview_service(
    db: Session,
    interview_id: int,
    recruiter: Recruiter,
) -> bool:
    interview = get_interview_by_id_and_company(db, interview_id, recruiter.company_id)
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found or unauthorized",
        )
    delete_interview(db, interview)
    return True


def analyze_interview_service(
    db: Session,
    interview_id: int,
    recruiter: Recruiter,
) -> Interview:
    interview = get_interview_by_id_and_company(db, interview_id, recruiter.company_id)
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found or unauthorized",
        )

    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == interview.campaign_id, Campaign.company_id == recruiter.company_id)
        .first()
    )
    if not campaign or not campaign.evaluation_rubric:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hiring rubric has not been generated for this campaign yet. Please generate the rubric first.",
        )
    if campaign.rubric_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hiring rubric has not been approved for this campaign yet. Please approve the rubric first.",
        )

    candidate = db.query(Candidate).filter(Candidate.id == interview.candidate_id).first()
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found.",
        )

    # Fetch any assessments for context
    assessments = (
        db.query(Assessment)
        .filter(Assessment.candidate_id == candidate.id)
        .order_by(Assessment.created_at.desc())
        .all()
    )

    # Call AI analysis
    analysis_result = generate_interview_analysis(interview, campaign, candidate, assessments)

    # Update interview record
    interview.interview_analysis = analysis_result
    interview.status = "analyzed"

    return update_interview(db, interview)
