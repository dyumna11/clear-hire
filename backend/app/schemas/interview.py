from datetime import date, datetime
from typing import Literal, Optional, List
from pydantic import BaseModel, ConfigDict, Field


ALLOWED_INTERVIEW_TYPES = (
    "HR Screening",
    "Technical Round 1",
    "Technical Round 2",
    "System Design",
    "Behavioural",
    "Other",
)

InterviewTypeLiteral = Literal[
    "HR Screening",
    "Technical Round 1",
    "Technical Round 2",
    "System Design",
    "Behavioural",
    "Other",
]

MAX_INTERVIEWS_PER_CANDIDATE_CAMPAIGN = 5
MIN_TRANSCRIPT_CHARS = 10
MAX_TRANSCRIPT_CHARS = 50000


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
    interview_type: InterviewTypeLiteral = "Other"
    interview_date: Optional[date] = None
    transcript: str = Field(..., min_length=MIN_TRANSCRIPT_CHARS, max_length=MAX_TRANSCRIPT_CHARS, description="Interview transcript")


class InterviewUpdate(BaseModel):
    interview_type: Optional[InterviewTypeLiteral] = None
    interview_date: Optional[date] = None
    transcript: Optional[str] = Field(None, min_length=MIN_TRANSCRIPT_CHARS, max_length=MAX_TRANSCRIPT_CHARS)
    status: Optional[str] = None


class InterviewResponse(BaseModel):
    id: int
    candidate_id: int
    campaign_id: int
    interview_type: str = "Other"
    interview_date: Optional[date] = None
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
