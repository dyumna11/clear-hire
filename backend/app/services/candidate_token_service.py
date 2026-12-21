import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.core.config import settings
from app.models.candidate_access_token import CandidateAccessToken
from app.models.assessment import Assessment
from app.models.candidate import Candidate
from app.models.campaign import Campaign
from app.models.recruiter import Recruiter


from app.models.interview import Interview


def _get_fernet() -> Fernet:
    key_bytes = hashlib.sha256(
        f"{settings.SECRET_KEY}:clearhire-link-enc".encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(key_bytes))


def encrypt_token(raw_token: str) -> str:
    return _get_fernet().encrypt(raw_token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted: str | None) -> str | None:
    if not encrypted:
        return None
    try:
        return _get_fernet().decrypt(encrypted.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None


def resolve_safe_frontend_base_url(origin: str | None = None) -> str:
    """Return the configured public frontend base URL (never emitting localhost origins)."""
    return settings.FRONTEND_BASE_URL.rstrip("/")


def build_candidate_portal_url(
    raw_token: str,
    assessment_id: int | None = None,
    base_url: str | None = None,
) -> str:
    base = (base_url or settings.FRONTEND_BASE_URL).rstrip("/")
    if assessment_id:
        return f"{base}/candidate/assessments/{assessment_id}/feedback?token={raw_token}"
    return f"{base}/candidate/feedback?token={raw_token}"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _find_active_token_for_candidate(
    db: Session,
    candidate_id: int,
    assessment_id: int | None = None,
    interview_id: int | None = None,
) -> CandidateAccessToken | None:
    now = datetime.now(timezone.utc)
    q = db.query(CandidateAccessToken).filter(CandidateAccessToken.candidate_id == candidate_id)
    if assessment_id is not None:
        q = q.filter(CandidateAccessToken.assessment_id == assessment_id)
    elif interview_id is not None:
        q = q.filter(CandidateAccessToken.interview_id == interview_id)
    tokens = q.order_by(CandidateAccessToken.id.desc()).all()
    for t in tokens:
        expires_at = t.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at > now:
            return t
    return None


def get_or_create_candidate_link_service(
    db: Session,
    candidate_id: int,
    recruiter: Recruiter,
    force_regenerate: bool = False,
    base_url: str | None = None,
) -> dict:
    """Return the candidate's active portal URL, reusing a valid existing token whenever possible."""
    candidate = (
        db.query(Candidate)
        .join(Campaign, Candidate.campaign_id == Campaign.id)
        .filter(Candidate.id == candidate_id, Campaign.company_id == recruiter.company_id)
        .first()
    )
    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )

    latest_assessment = (
        db.query(Assessment)
        .filter(Assessment.candidate_id == candidate.id)
        .order_by(Assessment.id.desc())
        .first()
    )
    latest_interview = (
        db.query(Interview)
        .filter(Interview.candidate_id == candidate.id)
        .order_by(Interview.id.desc())
        .first()
    )

    assessment_id = latest_assessment.id if latest_assessment else None
    interview_id = None if assessment_id else (latest_interview.id if latest_interview else None)

    if not force_regenerate:
        active = _find_active_token_for_candidate(
            db,
            candidate.id,
            assessment_id=assessment_id,
            interview_id=interview_id,
        )
        if active:
            raw_existing = decrypt_token(active.encrypted_token)
            if raw_existing:
                return {
                    "candidate_id": candidate.id,
                    "assessment_id": active.assessment_id,
                    "interview_id": active.interview_id,
                    "has_active_link": True,
                    "reused": True,
                    "expires_at": active.expires_at,
                    "assessment_url": build_candidate_portal_url(raw_existing, active.assessment_id, base_url=base_url),
                }

    # Revoke expired/previous tokens for this target and mint a fresh one
    revoke_q = db.query(CandidateAccessToken).filter(CandidateAccessToken.candidate_id == candidate.id)
    if assessment_id is not None:
        revoke_q = revoke_q.filter(CandidateAccessToken.assessment_id == assessment_id)
    elif interview_id is not None:
        revoke_q = revoke_q.filter(CandidateAccessToken.interview_id == interview_id)
    revoke_q.delete()

    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    db_token = CandidateAccessToken(
        candidate_id=candidate.id,
        assessment_id=assessment_id,
        interview_id=interview_id,
        token_hash=hash_token(raw_token),
        encrypted_token=encrypt_token(raw_token),
        expires_at=expires_at,
    )
    db.add(db_token)
    db.commit()

    return {
        "candidate_id": candidate.id,
        "assessment_id": assessment_id,
        "interview_id": interview_id,
        "has_active_link": True,
        "reused": False,
        "expires_at": expires_at,
        "assessment_url": build_candidate_portal_url(raw_token, assessment_id, base_url=base_url),
    }


def generate_feedback_token_service(
    db: Session,
    assessment_id: int,
    recruiter: Recruiter
) -> dict:
    # Verify that assessment exists and belongs to the recruiter's company
    assessment = (
        db.query(Assessment)
        .join(Candidate)
        .join(Campaign)
        .filter(
            Assessment.id == assessment_id,
            Campaign.company_id == recruiter.company_id
        )
        .first()
    )
    if not assessment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found"
        )

    # Invalidate/revoke any previous tokens for this assessment
    db.query(CandidateAccessToken).filter(
        CandidateAccessToken.assessment_id == assessment_id
    ).delete()

    # Generate secure random token
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)

    # Set expiration to 7 days from now
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    db_token = CandidateAccessToken(
        candidate_id=assessment.candidate_id,
        assessment_id=assessment_id,
        token_hash=token_hash,
        encrypted_token=encrypt_token(raw_token),
        expires_at=expires_at
    )
    db.add(db_token)
    db.commit()

    return {
        "assessment_id": assessment_id,
        "token": raw_token,
        "expires_at": expires_at
    }


def generate_interview_feedback_token_service(
    db: Session,
    interview_id: int,
    recruiter: Recruiter
) -> dict:
    interview = (
        db.query(Interview)
        .join(Campaign, Interview.campaign_id == Campaign.id)
        .filter(
            Interview.id == interview_id,
            Campaign.company_id == recruiter.company_id
        )
        .first()
    )
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found"
        )

    # Invalidate any previous token for this interview
    db.query(CandidateAccessToken).filter(
        CandidateAccessToken.interview_id == interview_id
    ).delete()

    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    db_token = CandidateAccessToken(
        candidate_id=interview.candidate_id,
        interview_id=interview_id,
        assessment_id=None,
        token_hash=token_hash,
        encrypted_token=encrypt_token(raw_token),
        expires_at=expires_at
    )
    db.add(db_token)
    db.commit()

    return {
        "interview_id": interview_id,
        "token": raw_token,
        "expires_at": expires_at
    }


def verify_feedback_token_service(
    db: Session,
    assessment_id: int,
    raw_token: str
) -> CandidateAccessToken:
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized candidate feedback access"
        )

    token_hash = hash_token(raw_token)

    db_token = (
        db.query(CandidateAccessToken)
        .filter(CandidateAccessToken.token_hash == token_hash)
        .first()
    )

    if not db_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized candidate feedback access"
        )

    if db_token.assessment_id is not None and db_token.assessment_id != assessment_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Unauthorized candidate feedback access"
        )

    expires_at = db_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized candidate feedback access"
        )

    return db_token


def verify_token_only_service(
    db: Session,
    raw_token: str
) -> CandidateAccessToken:
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized candidate feedback access"
        )

    token_hash = hash_token(raw_token)

    db_token = (
        db.query(CandidateAccessToken)
        .filter(CandidateAccessToken.token_hash == token_hash)
        .first()
    )

    if not db_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized candidate feedback access"
        )

    expires_at = db_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized candidate feedback access"
        )

    return db_token
