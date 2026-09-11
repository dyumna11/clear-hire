from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class InterviewEvidenceItem(BaseModel):
    competency: str = Field(..., description="Competency evaluated against the rubric")
    observation: str = Field(..., description="Observation or quote from the interview transcript")
    assessment: str = Field(..., description="Outcome: demonstrated, not demonstrated, or insufficient evidence")


class InterviewAnalysisSchema(BaseModel):
    technical_rating: int = Field(..., ge=1, le=10, description="Rating from 1 to 10")
    problem_solving_rating: int = Field(..., ge=1, le=10, description="Rating from 1 to 10")
    communication_rating: int = Field(..., ge=1, le=10, description="Rating from 1 to 10")
    role_fit_rating: int = Field(..., ge=1, le=10, description="Rating from 1 to 10")
    overall_interview_score: int = Field(..., ge=0, le=100, description="Score from 0 to 100")

    strengths: List[str] = []
    areas_to_improve: List[str] = []
    skills_demonstrated: List[str] = []
    skills_not_demonstrated: List[str] = []
    evidence: List[InterviewEvidenceItem] = []
    concerns: List[str] = []
    follow_up_questions: List[str] = []
    summary: str = ""


class InterviewCreate(BaseModel):
    candidate_id: int
    campaign_id: Optional[int] = None
    transcript: str = Field(..., min_length=10, max_length=50000, description="Interview transcript")


class InterviewUpdate(BaseModel):
    transcript: Optional[str] = Field(None, min_length=10, max_length=50000)
    status: Optional[str] = None


class InterviewResponse(BaseModel):
    id: int
    candidate_id: int
    campaign_id: int
    transcript: str
    status: str
    interview_analysis: Optional[dict] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CandidateSafeInterviewFeedback(BaseModel):
    skills_demonstrated: List[str] = []
    communication_feedback: str = ""
    problem_solving_feedback: str = ""
    technical_areas_to_improve: List[str] = []
    personalized_suggestions: List[str] = []
