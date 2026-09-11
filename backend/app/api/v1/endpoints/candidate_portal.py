from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.assessment import Assessment
from app.models.candidate import Candidate
from app.models.evaluation import Evaluation
from app.models.interview import Interview
from app.schemas.evaluation import CandidateFeedbackResponse
from app.schemas.interview import CandidateSafeInterviewFeedback
from app.services.candidate_token_service import (
    verify_feedback_token_service,
    verify_token_only_service,
)

router = APIRouter(prefix="/candidate", tags=["Candidate Portal"])


def _extract_safe_interview_feedback(interview: Optional[Interview]) -> Optional[CandidateSafeInterviewFeedback]:
    if not interview or not interview.interview_analysis:
        return None
    analysis = interview.interview_analysis
    
    # Extract only constructive observations without recruiter-confidential notes
    comm_obs = []
    prob_obs = []
    for ev in analysis.get("evidence", []):
        comp = ev.get("competency", "").lower()
        obs = ev.get("observation", "")
        if "comm" in comp and obs:
            comm_obs.append(obs)
        elif ("problem" in comp or "algo" in comp or "logic" in comp) and obs:
            prob_obs.append(obs)

    comm_feedback = "; ".join(comm_obs) if comm_obs else "Demonstrated clear, collaborative communication during discussion."
    prob_feedback = "; ".join(prob_obs) if prob_obs else "Demonstrated structured approach to decomposing problems."

    return CandidateSafeInterviewFeedback(
        skills_demonstrated=analysis.get("skills_demonstrated", []),
        communication_feedback=comm_feedback,
        problem_solving_feedback=prob_feedback,
        technical_areas_to_improve=analysis.get("areas_to_improve", []),
        personalized_suggestions=[
            f"Deepen proficiency in: {', '.join(analysis.get('areas_to_improve', [])[:2])}" if analysis.get("areas_to_improve") else "Continue refining end-to-end technical explanations."
        ],
    )


@router.get(
    "/assessments/{assessment_id}/feedback",
    response_model=CandidateFeedbackResponse,
)
def get_candidate_feedback(
    assessment_id: int,
    token: str,
    db: Session = Depends(get_db),
):
    # Verify candidate token (valid, not expired, belongs to assessment)
    token_record = verify_feedback_token_service(db, assessment_id, token)

    # Fetch assessment
    assessment = db.query(Assessment).filter(Assessment.id == assessment_id).first()
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    # Ensure token candidate matches the assessment candidate
    if token_record.candidate_id != assessment.candidate_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized candidate feedback access",
        )

    # Fetch evaluation
    evaluation = (
        db.query(Evaluation)
        .filter(
            (Evaluation.assessment_id == assessment_id) | (Evaluation.candidate_id == assessment.candidate_id)
        )
        .first()
    )
    if not evaluation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feedback is not available yet",
        )

    # Fetch interview for candidate if present
    interview = (
        db.query(Interview)
        .filter(Interview.candidate_id == assessment.candidate_id, Interview.status == "analyzed")
        .first()
    )
    safe_interview_feedback = _extract_safe_interview_feedback(interview)

    sources = ["Assessment"]
    if safe_interview_feedback:
        sources.append("Interview")

    # Return strictly candidate-safe feedback (omit recommendations, recruiter notes, thresholds, reasoning)
    return CandidateFeedbackResponse(
        overall_score=assessment.overall_score,
        score_breakdown={
            "coding": assessment.coding_score,
            "problem_solving": assessment.problem_solving_score,
            "mcq": assessment.mcq_score,
            "communication": assessment.communication_score,
        },
        strengths=evaluation.strengths,
        areas_for_improvement=evaluation.weaknesses,
        personalized_feedback=evaluation.personalized_feedback or "No feedback available.",
        suggested_topics=evaluation.suggested_topics or [],
        interview_feedback=safe_interview_feedback,
        sources_evaluated=sources,
    )


@router.get(
    "/feedback",
    response_model=CandidateFeedbackResponse,
)
def get_candidate_feedback_by_token(
    token: str,
    db: Session = Depends(get_db),
):
    token_record = verify_token_only_service(db, token)
    candidate_id = token_record.candidate_id

    candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )

    # Fetch evaluation
    evaluation = (
        db.query(Evaluation)
        .filter(Evaluation.candidate_id == candidate_id)
        .first()
    )
    if not evaluation and token_record.assessment_id:
        evaluation = (
            db.query(Evaluation)
            .filter(Evaluation.assessment_id == token_record.assessment_id)
            .first()
        )

    if not evaluation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feedback is not available yet",
        )

    # Fetch assessment if available
    assessment = None
    if token_record.assessment_id:
        assessment = db.query(Assessment).filter(Assessment.id == token_record.assessment_id).first()
    if not assessment:
        assessment = db.query(Assessment).filter(Assessment.candidate_id == candidate_id).first()

    # Fetch interview if available
    interview = None
    if token_record.interview_id:
        interview = db.query(Interview).filter(Interview.id == token_record.interview_id).first()
    if not interview:
        interview = (
            db.query(Interview)
            .filter(Interview.candidate_id == candidate_id, Interview.status == "analyzed")
            .first()
        )

    safe_interview_feedback = _extract_safe_interview_feedback(interview)

    sources = []
    score_breakdown = {}
    overall_score = 0

    if assessment:
        sources.append("Assessment")
        overall_score = assessment.overall_score
        score_breakdown = {
            "coding": assessment.coding_score,
            "problem_solving": assessment.problem_solving_score,
            "mcq": assessment.mcq_score,
            "communication": assessment.communication_score,
        }
    elif interview and interview.interview_analysis:
        overall_score = interview.interview_analysis.get("overall_interview_score", 0)

    if safe_interview_feedback:
        sources.append("Interview")

    return CandidateFeedbackResponse(
        overall_score=overall_score,
        score_breakdown=score_breakdown,
        strengths=evaluation.strengths,
        areas_for_improvement=evaluation.weaknesses,
        personalized_feedback=evaluation.personalized_feedback or "No feedback available.",
        suggested_topics=evaluation.suggested_topics or [],
        interview_feedback=safe_interview_feedback,
        sources_evaluated=sources,
    )

