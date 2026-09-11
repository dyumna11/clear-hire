from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from app.models.interview import Interview
from app.models.candidate import Candidate
from app.models.campaign import Campaign


def create_interview(db: Session, interview: Interview) -> Interview:
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview


def get_interview_by_id(db: Session, interview_id: int) -> Optional[Interview]:
    return db.query(Interview).filter(Interview.id == interview_id).first()


def get_interview_by_id_and_company(db: Session, interview_id: int, company_id: int) -> Optional[Interview]:
    return (
        db.query(Interview)
        .options(joinedload(Interview.candidate), joinedload(Interview.campaign))
        .join(Candidate, Interview.candidate_id == Candidate.id)
        .join(Campaign, Candidate.campaign_id == Campaign.id)
        .filter(Interview.id == interview_id, Campaign.company_id == company_id)
        .first()
    )


def get_interviews_by_candidate(db: Session, candidate_id: int, company_id: int) -> List[Interview]:
    return (
        db.query(Interview)
        .join(Candidate, Interview.candidate_id == Candidate.id)
        .join(Campaign, Candidate.campaign_id == Campaign.id)
        .filter(Interview.candidate_id == candidate_id, Campaign.company_id == company_id)
        .order_by(Interview.created_at.desc())
        .all()
    )


def get_interviews_by_campaign(db: Session, campaign_id: int, company_id: int) -> List[Interview]:
    return (
        db.query(Interview)
        .join(Campaign, Interview.campaign_id == Campaign.id)
        .filter(Interview.campaign_id == campaign_id, Campaign.company_id == company_id)
        .order_by(Interview.created_at.desc())
        .all()
    )


def update_interview(db: Session, interview: Interview) -> Interview:
    db.commit()
    db.refresh(interview)
    return interview


def delete_interview(db: Session, interview: Interview) -> None:
    db.delete(interview)
    db.commit()
