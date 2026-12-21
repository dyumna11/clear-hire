from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.recruiter import Recruiter
from app.services.auth_service import get_current_recruiter
from app.schemas.candidate import (
    CandidateCreate,
    CandidateResponse,
    CandidateUpdate,
)
from app.services.candidate_service import (
    create_candidate_service,
    delete_candidate_service,
    get_candidate_service,
    get_candidates_service,
    update_candidate_service,
)

router = APIRouter(prefix="/candidates", tags=["Candidates"])


@router.post("/", response_model=CandidateResponse)
def create_candidate(
    candidate: CandidateCreate,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    result = create_candidate_service(
        db,
        candidate,
        recruiter,
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Campaign not found",
        )

    return result


@router.get(
    "/campaign/{campaign_id}",
    response_model=list[CandidateResponse],
)
def get_candidates(
    campaign_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return get_candidates_service(
        db,
        campaign_id,
        recruiter,
    )


@router.get(
    "/{candidate_id}",
    response_model=CandidateResponse,
)
def get_candidate(
    candidate_id: int,
    campaign_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    candidate = get_candidate_service(
        db,
        candidate_id,
        campaign_id,
        recruiter,
    )

    if not candidate:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found",
        )

    return candidate


@router.put(
    "/{candidate_id}",
    response_model=CandidateResponse,
)
def update_candidate(
    candidate_id: int,
    campaign_id: int,
    candidate: CandidateUpdate,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    result = update_candidate_service(
        db,
        candidate_id,
        campaign_id,
        candidate,
        recruiter,
    )

    if not result:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found",
        )

    return result


@router.delete("/{candidate_id}")
def delete_candidate(
    candidate_id: int,
    campaign_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    success = delete_candidate_service(
        db,
        candidate_id,
        campaign_id,
        recruiter,
    )

    if not success:
        raise HTTPException(
            status_code=404,
            detail="Candidate not found",
        )

    return {"success": True}


@router.get(
    "/{candidate_id}/interviews",
    response_model=list,
)
def get_candidate_interviews(
    candidate_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    from app.services.interview_service import get_interviews_by_candidate_service
    return get_interviews_by_candidate_service(
        db,
        candidate_id,
        recruiter,
    )


@router.post("/{candidate_id}/assessment-link")
def get_or_create_candidate_assessment_link(
    candidate_id: int,
    request: Request,
    force_regenerate: bool = False,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    from app.services.candidate_token_service import (
        get_or_create_candidate_link_service,
        resolve_safe_frontend_base_url,
    )
    return get_or_create_candidate_link_service(
        db,
        candidate_id,
        recruiter,
        force_regenerate=force_regenerate,
        base_url=resolve_safe_frontend_base_url(request.headers.get("origin")),
    )