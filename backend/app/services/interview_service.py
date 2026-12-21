import threading
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.assessment import Assessment
from app.models.campaign import Campaign
from app.models.candidate import Candidate
from app.models.interview import Interview
from app.models.recruiter import Recruiter
from app.repositories.interview_repository import (
    create_interview,
    delete_interview,
    get_interview_by_id_and_company,
    get_interviews_by_candidate,
    update_interview,
)
from app.schemas.interview import (
    ALLOWED_INTERVIEW_TYPES,
    MAX_INTERVIEWS_PER_CANDIDATE_CAMPAIGN,
    MAX_TRANSCRIPT_CHARS,
    MIN_TRANSCRIPT_CHARS,
    InterviewCreate,
    InterviewUpdate,
)
from app.services.ai_evaluation_service import generate_interview_analysis

_interview_limit_lock = threading.Lock()

# Round relevance weights for non-blind multi-round synthesis.
# Technical & design rounds carry more signal on core technical competencies,
# while HR / behavioural rounds carry stronger weight on communication & role fit.
ROUND_WEIGHTS: dict[str, dict[str, float]] = {
    "HR Screening": {"overall": 0.7, "technical": 0.4, "problem_solving": 0.5, "communication": 1.2, "role_fit": 1.2},
    "Technical Round 1": {"overall": 1.3, "technical": 1.4, "problem_solving": 1.4, "communication": 0.9, "role_fit": 0.9},
    "Technical Round 2": {"overall": 1.5, "technical": 1.6, "problem_solving": 1.5, "communication": 1.0, "role_fit": 1.0},
    "System Design": {"overall": 1.5, "technical": 1.5, "problem_solving": 1.6, "communication": 1.1, "role_fit": 1.1},
    "Behavioural": {"overall": 0.9, "technical": 0.4, "problem_solving": 0.6, "communication": 1.4, "role_fit": 1.4},
    "Other": {"overall": 1.0, "technical": 1.0, "problem_solving": 1.0, "communication": 1.0, "role_fit": 1.0},
}


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        text = str(raw or "").strip()
        if not text:
            continue
        key = text.lower()
        if key not in seen:
            seen.add(key)
            out.append(text)
    return out


def _weighted_avg(pairs: list[tuple[float, float]]) -> float | None:
    total_weight = sum(w for _, w in pairs if w > 0)
    if total_weight <= 0:
        return None
    return sum(val * w for val, w in pairs if w > 0) / total_weight


def build_multi_round_assessment(interviews: list[Interview]) -> dict[str, Any]:
    """Synthesize completed interview rounds without blindly averaging scores.

    - Weights each round by interview type and competency relevance.
    - Explicitly flags score divergence, weak rounds, and pending/unevaluated rounds.
    """
    total_count = len(interviews)
    analyzed = [
        i for i in interviews if i.status == "analyzed" and isinstance(i.interview_analysis, dict)
    ]
    pending = [i for i in interviews if i not in analyzed]

    if not analyzed:
        summary_msg = (
            "No interview transcripts uploaded yet."
            if total_count == 0
            else f"{total_count} interview round{'s' if total_count != 1 else ''} saved, but none have been evaluated against the rubric yet."
        )
        return {
            "total_rounds": total_count,
            "evaluated_rounds": 0,
            "pending_rounds": len(pending),
            "has_pending_rounds": len(pending) > 0,
            "weighted_score": None,
            "lowest_round_score": None,
            "highest_round_score": None,
            "score_spread": None,
            "consistency": None,
            "technical_rating": None,
            "problem_solving_rating": None,
            "communication_rating": None,
            "role_fit_rating": None,
            "strengths": [],
            "areas_to_improve": [],
            "skills_demonstrated": [],
            "skills_not_demonstrated": [],
            "concerns": [],
            "round_breakdown": [],
            "summary": summary_msg,
        }

    overall_pairs: list[tuple[float, float]] = []
    tech_pairs: list[tuple[float, float]] = []
    prob_pairs: list[tuple[float, float]] = []
    comm_pairs: list[tuple[float, float]] = []
    fit_pairs: list[tuple[float, float]] = []

    round_scores: list[int] = []
    round_breakdown: list[dict[str, Any]] = []
    all_strengths: list[str] = []
    all_improvements: list[str] = []
    all_skills_demo: list[str] = []
    all_skills_not_demo: list[str] = []
    all_concerns: list[str] = []

    for i in analyzed:
        a = i.interview_analysis or {}
        r_type = i.interview_type or "Other"
        weights = ROUND_WEIGHTS.get(r_type, ROUND_WEIGHTS["Other"])

        raw_score = a.get("overall_interview_score")
        if raw_score is None:
            raw_score = a.get("interview_score")
        score = int(round(float(raw_score))) if raw_score is not None else None
        if score is not None:
            round_scores.append(score)
            overall_pairs.append((float(score), weights["overall"]))

        if a.get("technical_rating") is not None:
            tech_pairs.append((float(a["technical_rating"]), weights["technical"]))
        if a.get("problem_solving_rating") is not None:
            prob_pairs.append((float(a["problem_solving_rating"]), weights["problem_solving"]))
        if a.get("communication_rating") is not None:
            comm_pairs.append((float(a["communication_rating"]), weights["communication"]))
        if a.get("role_fit_rating") is not None:
            fit_pairs.append((float(a["role_fit_rating"]), weights["role_fit"]))

        all_strengths.extend(a.get("strengths") or [])
        all_improvements.extend(a.get("areas_to_improve") or [])
        all_skills_demo.extend(a.get("skills_demonstrated") or [])
        all_skills_not_demo.extend(a.get("skills_not_demonstrated") or [])
        all_concerns.extend(a.get("concerns") or [])

        round_breakdown.append(
            {
                "interview_id": i.id,
                "interview_type": r_type,
                "interview_date": i.interview_date.isoformat() if i.interview_date else None,
                "score": score,
                "weight": weights["overall"],
                "technical_rating": a.get("technical_rating"),
                "problem_solving_rating": a.get("problem_solving_rating"),
                "communication_rating": a.get("communication_rating"),
                "role_fit_rating": a.get("role_fit_rating"),
            }
        )

    weighted_score_raw = _weighted_avg(overall_pairs)
    weighted_score = round(weighted_score_raw) if weighted_score_raw is not None else None

    lowest = min(round_scores) if round_scores else None
    highest = max(round_scores) if round_scores else None
    spread = (highest - lowest) if (lowest is not None and highest is not None) else 0

    if len(round_scores) == 1:
        consistency = "Single Round"
    elif spread <= 12:
        consistency = "Consistent"
    elif spread <= 22:
        consistency = "Mixed"
    else:
        consistency = "Divergent"

    concerns = _dedupe_preserve_order(all_concerns)

    # Penalize/surface risk transparently rather than masking a weak round inside an average
    if len(round_scores) >= 2 and spread > 22:
        concerns.append(
            f"Wide score divergence across rounds ({lowest}/100 to {highest}/100) — review individual round notes before deciding."
        )
    if lowest is not None and lowest < 60 and weighted_score is not None and weighted_score >= 70:
        concerns.append(
            f"At least one evaluated round scored below 60 ({lowest}/100) despite a higher overall weighted score."
        )
    if pending:
        pending_labels = ", ".join(p.interview_type or "Other" for p in pending)
        concerns.append(
            f"{len(pending)} round{'s' if len(pending) != 1 else ''} pending evaluation ({pending_labels}) — not yet factored into this overall assessment."
        )

    # Apply a mild downward cap awareness if a weak technical round exists? We keep the weighted score exact
    # and report lowest/spread/consistency clearly so recruiters retain full judgment.
    summary_parts = [
        f"Synthesized {len(analyzed)} of {total_count} interview round{'s' if total_count != 1 else ''} using round-relevance weighting"
        + (f" (weighted score: {weighted_score}/100, range {lowest}–{highest})." if weighted_score is not None else ".")
    ]
    if consistency in {"Mixed", "Divergent"}:
        summary_parts.append(f"Signal across rounds is {consistency.lower()} — inspect weak rounds carefully.")
    if pending:
        summary_parts.append(
            f"{len(pending)} pending round{'s have' if len(pending) != 1 else ' has'} not yet been evaluated."
        )

    return {
        "total_rounds": total_count,
        "evaluated_rounds": len(analyzed),
        "pending_rounds": len(pending),
        "has_pending_rounds": len(pending) > 0,
        "weighted_score": weighted_score,
        "lowest_round_score": lowest,
        "highest_round_score": highest,
        "score_spread": spread,
        "consistency": consistency,
        "technical_rating": round(_weighted_avg(tech_pairs), 1) if tech_pairs else None,
        "problem_solving_rating": round(_weighted_avg(prob_pairs), 1) if prob_pairs else None,
        "communication_rating": round(_weighted_avg(comm_pairs), 1) if comm_pairs else None,
        "role_fit_rating": round(_weighted_avg(fit_pairs), 1) if fit_pairs else None,
        "strengths": _dedupe_preserve_order(all_strengths)[:8],
        "areas_to_improve": _dedupe_preserve_order(all_improvements)[:8],
        "skills_demonstrated": _dedupe_preserve_order(all_skills_demo),
        "skills_not_demonstrated": _dedupe_preserve_order(all_skills_not_demo),
        "concerns": concerns,
        "round_breakdown": round_breakdown,
        "summary": " ".join(summary_parts),
    }


def _validate_interview_type(interview_type: str | None) -> str:
    value = (interview_type or "Other").strip()
    if value not in ALLOWED_INTERVIEW_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid interview type. Allowed values: {', '.join(ALLOWED_INTERVIEW_TYPES)}.",
        )
    return value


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

    if interview_data.campaign_id is not None and interview_data.campaign_id != candidate.campaign_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Candidate does not belong to the specified campaign.",
        )

    # 2. Validate transcript content & type
    interview_type = _validate_interview_type(interview_data.interview_type)
    transcript = interview_data.transcript.strip()
    if len(transcript) < MIN_TRANSCRIPT_CHARS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transcript must be at least {MIN_TRANSCRIPT_CHARS} characters long.",
        )
    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transcript exceeds maximum length of {MAX_TRANSCRIPT_CHARS:,} characters.",
        )

    # 3. Enforce max 5 transcripts per candidate per campaign (concurrency-safe)
    with _interview_limit_lock:
        current_count = (
            db.query(Interview)
            .filter(
                Interview.candidate_id == candidate.id,
                Interview.campaign_id == candidate.campaign_id,
            )
            .count()
        )
        if current_count >= MAX_INTERVIEWS_PER_CANDIDATE_CAMPAIGN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Maximum of {MAX_INTERVIEWS_PER_CANDIDATE_CAMPAIGN} interview transcripts "
                    "allowed per candidate per campaign."
                ),
            )

        new_interview = Interview(
            candidate_id=candidate.id,
            campaign_id=candidate.campaign_id,
            interview_type=interview_type,
            interview_date=interview_data.interview_date,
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


def get_candidate_interviews_summary_service(
    db: Session,
    candidate_id: int,
    recruiter: Recruiter,
) -> dict[str, Any]:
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

    interviews = get_interviews_by_candidate(db, candidate_id, recruiter.company_id)
    overall = build_multi_round_assessment(interviews)
    used = len(interviews)

    return {
        "candidate_id": candidate.id,
        "campaign_id": candidate.campaign_id,
        "max_allowed": MAX_INTERVIEWS_PER_CANDIDATE_CAMPAIGN,
        "total_count": used,
        "remaining_slots": max(0, MAX_INTERVIEWS_PER_CANDIDATE_CAMPAIGN - used),
        "evaluated_count": overall["evaluated_rounds"],
        "pending_count": overall["pending_rounds"],
        "overall_assessment": overall,
    }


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

    if update_data.interview_type is not None:
        interview.interview_type = _validate_interview_type(update_data.interview_type)

    if "interview_date" in update_data.model_fields_set:
        interview.interview_date = update_data.interview_date

    if update_data.transcript is not None:
        cleaned = update_data.transcript.strip()
        if len(cleaned) < MIN_TRANSCRIPT_CHARS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Transcript must be at least {MIN_TRANSCRIPT_CHARS} characters long.",
            )
        if len(cleaned) > MAX_TRANSCRIPT_CHARS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Transcript exceeds maximum length of {MAX_TRANSCRIPT_CHARS:,} characters.",
            )
        content_changed = cleaned != interview.transcript
        interview.transcript = cleaned
        # Reset analysis only if transcript content actually changed
        if content_changed and update_data.status is None:
            interview.status = "draft"
            interview.interview_analysis = None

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

    assessments = (
        db.query(Assessment)
        .filter(Assessment.candidate_id == candidate.id)
        .order_by(Assessment.created_at.desc())
        .all()
    )

    analysis_result = generate_interview_analysis(interview, campaign, candidate, assessments)
    interview.interview_analysis = analysis_result
    interview.status = "analyzed"

    return update_interview(db, interview)
