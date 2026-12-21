import csv
import io
import json
from pathlib import Path
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.assessment import Assessment
from app.models.campaign import Campaign
from app.models.candidate import Candidate
from app.models.email_log import EmailLog
from app.models.evaluation import Evaluation
from app.models.recruiter import Recruiter

MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMPORT_ROWS = 500
ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".json"}


def _normalize_key(key: Any) -> str:
    return str(key or "").strip().lower().replace(" ", "_").replace("-", "_")


def _clamp_score(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        num = float(str(value).strip().rstrip("%"))
    except (TypeError, ValueError):
        return default
    return max(0, min(100, int(round(num))))


def _pick(row: dict[str, Any], *aliases: str) -> Any:
    for alias in aliases:
        if alias in row and row[alias] not in (None, ""):
            return row[alias]
    return None


def _read_raw_rows(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is too large. Maximum allowed size is 5 MB.",
        )

    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Upload a .csv, .xlsx, .xls, or .json file.",
        )

    try:
        if ext == ".csv":
            text = raw_bytes.decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            return [
                {_normalize_key(k): v for k, v in r.items() if k is not None}
                for r in reader
            ]

        if ext == ".json":
            payload = json.loads(raw_bytes.decode("utf-8-sig"))
            if isinstance(payload, dict):
                rows = payload.get("candidates") or payload.get("assessments") or payload.get("results") or [payload]
            elif isinstance(payload, list):
                rows = payload
            else:
                raise ValueError("JSON must be an array of candidate records or an object containing a list.")
            return [
                {_normalize_key(k): v for k, v in r.items()}
                for r in rows
                if isinstance(r, dict)
            ]

        # Excel (.xlsx / .xls)
        import pandas as pd

        df = pd.read_excel(io.BytesIO(raw_bytes))
        df = df.where(pd.notna(df), None)
        return [
            {_normalize_key(k): v for k, v in r.items()}
            for r in df.to_dict(orient="records")
        ]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not parse import file: {exc}",
        )


def _get_owned_campaign(db: Session, campaign_id: int, company_id: int) -> Campaign:
    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.company_id == company_id)
        .first()
    )
    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found",
        )
    return campaign


def bulk_import_assessments_service(
    db: Session,
    campaign_id: int,
    recruiter: Recruiter,
    filename: str,
    raw_bytes: bytes,
) -> dict[str, Any]:
    campaign = _get_owned_campaign(db, campaign_id, recruiter.company_id)
    raw_rows = _read_raw_rows(filename, raw_bytes)

    if not raw_rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file contains no candidate rows.",
        )
    if len(raw_rows) > MAX_IMPORT_ROWS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Too many rows ({len(raw_rows)}). Maximum allowed per import is {MAX_IMPORT_ROWS}.",
        )

    imported_candidates = 0
    created_assessments = 0
    updated_assessments = 0
    skipped_rows = 0
    errors: list[str] = []

    for idx, row in enumerate(raw_rows, start=1):
        name_val = _pick(row, "name", "candidate_name", "full_name")
        email_val = _pick(row, "email", "candidate_email")

        name = str(name_val).strip() if name_val is not None else ""
        email = str(email_val).strip().lower() if email_val is not None else ""

        if not name or not email or "@" not in email:
            skipped_rows += 1
            errors.append(f"Row {idx}: missing valid name or email.")
            continue

        coding_score = _clamp_score(_pick(row, "coding_score", "coding", "dsa_score"))
        mcq_score = _clamp_score(_pick(row, "mcq_score", "mcq", "sql_score", "core_score"))
        problem_solving_score = _clamp_score(
            _pick(row, "problem_solving_score", "problem_solving", "problem_score", "problem")
        )
        communication_score = _clamp_score(
            _pick(row, "communication_score", "communication", "comm_score", "comm")
        )

        overall_raw = _pick(row, "overall_score", "overall", "total_score", "score")
        if overall_raw is not None and str(overall_raw).strip() != "":
            overall_score = _clamp_score(overall_raw)
        else:
            overall_score = int(
                round((coding_score + mcq_score + problem_solving_score + communication_score) / 4)
            )

        round_raw = _pick(row, "assessment_round", "round", "assessment_name")
        assessment_round = str(round_raw).strip()[:100] if round_raw else "Online Assessment"

        source_raw = _pick(row, "assessment_source", "source")
        assessment_source = (
            str(source_raw).strip()[:100]
            if source_raw
            else (campaign.assessment_source or "CSV Import")[:100]
        )

        duration_raw = _pick(row, "duration_minutes", "duration", "time_minutes")
        try:
            duration_minutes = max(0, int(float(duration_raw))) if duration_raw not in (None, "") else 45
        except (TypeError, ValueError):
            duration_minutes = 45

        resume_raw = _pick(row, "resume_url", "resume", "resume_link")
        resume_url = str(resume_raw).strip()[:500] if resume_raw else None

        candidate = (
            db.query(Candidate)
            .filter(
                Candidate.campaign_id == campaign.id,
                func.lower(Candidate.email) == email,
            )
            .first()
        )
        if not candidate:
            candidate = Candidate(
                campaign_id=campaign.id,
                name=name[:255],
                email=email[:255],
                resume_url=resume_url,
                status="Completed",
            )
            db.add(candidate)
            db.flush()
            imported_candidates += 1
        else:
            if resume_url and not candidate.resume_url:
                candidate.resume_url = resume_url
            if candidate.status == "Pending":
                candidate.status = "Completed"

        existing_assessment = (
            db.query(Assessment)
            .filter(
                Assessment.candidate_id == candidate.id,
                Assessment.assessment_round == assessment_round,
            )
            .first()
        )
        if existing_assessment:
            existing_assessment.assessment_source = assessment_source
            existing_assessment.coding_score = coding_score
            existing_assessment.mcq_score = mcq_score
            existing_assessment.problem_solving_score = problem_solving_score
            existing_assessment.communication_score = communication_score
            existing_assessment.overall_score = overall_score
            existing_assessment.duration_minutes = duration_minutes
            existing_assessment.status = "Completed"
            updated_assessments += 1
        else:
            assessment = Assessment(
                candidate_id=candidate.id,
                assessment_round=assessment_round,
                assessment_source=assessment_source,
                status="Completed",
                coding_score=coding_score,
                mcq_score=mcq_score,
                problem_solving_score=problem_solving_score,
                communication_score=communication_score,
                overall_score=overall_score,
                duration_minutes=duration_minutes,
            )
            db.add(assessment)
            created_assessments += 1

    db.commit()

    return {
        "campaign_id": campaign.id,
        "total_rows": len(raw_rows),
        "imported_candidates": imported_candidates,
        "created_assessments": created_assessments,
        "updated_assessments": updated_assessments,
        "skipped_rows": skipped_rows,
        "errors": errors[:10],
    }


def get_campaign_comparison_service(
    db: Session,
    campaign_id: int,
    recruiter: Recruiter,
) -> dict[str, Any]:
    campaign = _get_owned_campaign(db, campaign_id, recruiter.company_id)

    rubric = campaign.evaluation_rubric or {}
    min_scores = rubric.get("minimum_scores") or {}
    min_coding = int(min_scores.get("coding", 70) or 0)
    min_overall = int(min_scores.get("overall", 70) or 0)

    candidates = (
        db.query(Candidate)
        .filter(Candidate.campaign_id == campaign.id)
        .order_by(Candidate.id.asc())
        .all()
    )

    candidate_ids = [c.id for c in candidates]
    assessments_by_candidate: dict[int, Assessment] = {}
    evaluations_by_candidate: dict[int, Evaluation] = {}
    evaluations_by_assessment: dict[int, Evaluation] = {}
    latest_email_by_candidate: dict[int, EmailLog] = {}

    if candidate_ids:
        email_logs = (
            db.query(EmailLog)
            .filter(
                EmailLog.candidate_id.in_(candidate_ids),
                EmailLog.company_id == recruiter.company_id,
            )
            .order_by(EmailLog.id.desc())
            .all()
        )
        for el in email_logs:
            latest_email_by_candidate.setdefault(el.candidate_id, el)
        assessments = (
            db.query(Assessment)
            .filter(Assessment.candidate_id.in_(candidate_ids))
            .order_by(Assessment.id.desc())
            .all()
        )
        for a in assessments:
            assessments_by_candidate.setdefault(a.candidate_id, a)

        assessment_ids = [a.id for a in assessments]
        eval_query = db.query(Evaluation)
        if assessment_ids:
            evals = (
                eval_query.filter(
                    (Evaluation.candidate_id.in_(candidate_ids))
                    | (Evaluation.assessment_id.in_(assessment_ids))
                )
                .order_by(Evaluation.id.desc())
                .all()
            )
        else:
            evals = (
                eval_query.filter(Evaluation.candidate_id.in_(candidate_ids))
                .order_by(Evaluation.id.desc())
                .all()
            )
        for ev in evals:
            if ev.candidate_id is not None:
                evaluations_by_candidate.setdefault(ev.candidate_id, ev)
            if ev.assessment_id is not None:
                evaluations_by_assessment.setdefault(ev.assessment_id, ev)

    rows: list[dict[str, Any]] = []
    overall_scores: list[int] = []
    meets_threshold_count = 0
    evaluated_count = 0

    for cand in candidates:
        assessment = assessments_by_candidate.get(cand.id)
        evaluation = evaluations_by_candidate.get(cand.id)
        if not evaluation and assessment:
            evaluation = evaluations_by_assessment.get(assessment.id)

        coding = assessment.coding_score if assessment else None
        mcq = assessment.mcq_score if assessment else None
        problem_solving = assessment.problem_solving_score if assessment else None
        communication = assessment.communication_score if assessment else None
        overall = assessment.overall_score if assessment else None

        if overall is not None:
            overall_scores.append(overall)

        meets_threshold: bool | None = None
        if assessment:
            score_ok = (coding or 0) >= min_coding and (overall or 0) >= min_overall
            if evaluation is not None:
                meets_threshold = score_ok and bool(evaluation.mandatory_requirements_met)
            else:
                meets_threshold = score_ok
            if meets_threshold:
                meets_threshold_count += 1

        if evaluation is not None:
            evaluated_count += 1

        latest_email = latest_email_by_candidate.get(cand.id)
        rows.append(
            {
                "candidate_id": cand.id,
                "name": cand.name,
                "email": cand.email,
                "status": cand.status or "Pending",
                "has_resume": bool(cand.resume_url),
                "invitation_status": latest_email.status if latest_email else "not_sent",
                "last_email_at": latest_email.sent_at.isoformat() if latest_email and latest_email.sent_at else None,
                "assessment_id": assessment.id if assessment else None,
                "assessment_round": assessment.assessment_round if assessment else None,
                "coding_score": coding,
                "mcq_score": mcq,
                "problem_solving_score": problem_solving,
                "communication_score": communication,
                "overall_score": overall,
                "match_percentage": float(evaluation.match_percentage) if evaluation else None,
                "recommendation": evaluation.recommendation if evaluation else None,
                "confidence_score": float(evaluation.confidence_score) if evaluation else None,
                "mandatory_requirements_met": bool(evaluation.mandatory_requirements_met) if evaluation else None,
                "meets_threshold": meets_threshold,
            }
        )

    rows.sort(
        key=lambda r: (
            -(r["overall_score"] if r["overall_score"] is not None else -1),
            -(r["match_percentage"] if r["match_percentage"] is not None else -1),
            r["name"].lower(),
        )
    )

    for idx, r in enumerate(rows, start=1):
        r["rank"] = idx

    avg_overall = round(sum(overall_scores) / len(overall_scores), 1) if overall_scores else 0.0
    top_candidate_name = rows[0]["name"] if rows and rows[0]["overall_score"] is not None else None

    return {
        "campaign_id": campaign.id,
        "campaign_title": campaign.title,
        "minimum_scores": {"coding": min_coding, "overall": min_overall},
        "summary": {
            "total_candidates": len(rows),
            "assessed_count": len(overall_scores),
            "evaluated_count": evaluated_count,
            "avg_overall_score": avg_overall,
            "top_candidate_name": top_candidate_name,
            "meets_threshold_count": meets_threshold_count,
        },
        "candidates": rows,
    }
