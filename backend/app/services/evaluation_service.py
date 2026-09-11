from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload
from app.services.ai_evaluation_service import generate_evaluation, generate_external_evaluation

from app.models.assessment import Assessment
from app.models.campaign import Campaign
from app.models.candidate import Candidate
from app.models.evaluation import Evaluation
from app.models.recruiter import Recruiter
from app.models.external_assessment import ExternalAssessment

from app.repositories.evaluation_repository import (
    create_evaluation,
    get_evaluations,
    get_evaluation_by_id,
    update_evaluation,
    delete_evaluation,
)

from app.schemas.evaluation import (
    EvaluationCreate,
    EvaluationUpdate,
)
from app.services.ai_evaluation_service import (
    generate_evaluation,
    generate_external_evaluation,
    generate_multi_source_evaluation,
)
from app.models.interview import Interview


def create_new_evaluation(
    db: Session,
    evaluation: EvaluationCreate,
    recruiter: Recruiter,
):
    candidate = None
    campaign = None
    target_assessment = None
    target_interview = None

    # 1. Resolve Candidate, Campaign, Assessment, Interview from input IDs
    if evaluation.candidate_id:
        candidate = (
            db.query(Candidate)
            .options(joinedload(Candidate.campaign))
            .join(Campaign)
            .filter(
                Candidate.id == evaluation.candidate_id,
                Campaign.company_id == recruiter.company_id,
            )
            .first()
        )
        if not candidate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Candidate not found or unauthorized",
            )
        campaign = candidate.campaign

    elif evaluation.assessment_id:
        target_assessment = (
            db.query(Assessment)
            .options(joinedload(Assessment.candidate).joinedload(Candidate.campaign))
            .join(Candidate)
            .join(Campaign)
            .filter(
                Assessment.id == evaluation.assessment_id,
                Campaign.company_id == recruiter.company_id,
            )
            .first()
        )
        if not target_assessment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assessment not found",
            )
        candidate = target_assessment.candidate
        campaign = candidate.campaign if candidate else None

    elif evaluation.interview_id:
        target_interview = (
            db.query(Interview)
            .options(joinedload(Interview.candidate).joinedload(Candidate.campaign))
            .join(Candidate)
            .join(Campaign)
            .filter(
                Interview.id == evaluation.interview_id,
                Campaign.company_id == recruiter.company_id,
            )
            .first()
        )
        if not target_interview:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Interview not found",
            )
        candidate = target_interview.candidate
        campaign = candidate.campaign if candidate else None
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either candidate_id, assessment_id, or interview_id must be provided.",
        )

    if not candidate or not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate or associated campaign not found.",
        )

    # 2. Check if hiring rubric exists and is approved on the campaign
    if not campaign.evaluation_rubric:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hiring rubric has not been generated for this campaign yet. Please generate the rubric first.",
        )
    if campaign.rubric_status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hiring rubric has not been approved for this campaign yet. Please approve the rubric first.",
        )

    # 3. Fetch candidate's assessments and interviews
    assessments = (
        db.query(Assessment)
        .filter(Assessment.candidate_id == candidate.id)
        .order_by(Assessment.created_at.desc())
        .all()
    )
    if target_assessment and target_assessment not in assessments:
        assessments.insert(0, target_assessment)

    interviews = (
        db.query(Interview)
        .filter(Interview.candidate_id == candidate.id)
        .order_by(Interview.created_at.desc())
        .all()
    )
    if target_interview and target_interview not in interviews:
        interviews.insert(0, target_interview)

    # Determine primary assessment_id and interview_id to associate
    primary_assessment_id = target_assessment.id if target_assessment else (assessments[0].id if assessments else None)
    primary_interview_id = target_interview.id if target_interview else (interviews[0].id if interviews else None)

    # 4. Generate evaluation: multi-source if interview is present, or legacy if assessment-only
    sources_used = []
    if candidate.resume_url:
        sources_used.append("Resume")
    if assessments:
        sources_used.append("Assessment")
    if interviews:
        sources_used.append("Interview")

    if interviews or not assessments:
        generated = generate_multi_source_evaluation(campaign, candidate, assessments, interviews)
        sources_used = generated.get("sources_used", sources_used)
        evidence_summary = [
            item if isinstance(item, dict) else item.model_dump()
            for item in generated.get("evidence_summary", [])
        ]
    elif assessments and assessments[0].assessment_source == "External":
        ext_assess = (
            db.query(ExternalAssessment)
            .filter(ExternalAssessment.assessment_id == assessments[0].id)
            .first()
        )
        if not ext_assess:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="External assessment details not found.",
            )
        generated = generate_external_evaluation(assessments[0], ext_assess)
        evidence_summary = []
    else:
        generated = generate_evaluation(assessments[0])
        evidence_summary = []

    rubric_version = campaign.rubric_version or 0

    # 5. Check if evaluation record already exists for candidate/assessment to update or create
    existing = None
    if primary_assessment_id:
        existing = db.query(Evaluation).filter(Evaluation.assessment_id == primary_assessment_id).first()
    if not existing:
        existing = db.query(Evaluation).filter(Evaluation.candidate_id == candidate.id).first()

    if existing:
        existing.technical_rating = generated["technical_rating"]
        existing.problem_solving_rating = generated["problem_solving_rating"]
        existing.communication_rating = generated["communication_rating"]
        existing.strengths = generated["strengths"]
        existing.weaknesses = generated["weaknesses"]
        existing.recommendation = generated["recommendation"]
        existing.reasoning = generated["reasoning"]
        existing.confidence_score = generated["confidence_score"]
        existing.match_percentage = generated.get("match_percentage", 0.0)
        existing.matched_skills = generated.get("matched_skills", [])
        existing.missing_skills = generated.get("missing_skills", [])
        existing.mandatory_requirements_met = generated.get("mandatory_requirements_met", True)
        existing.rubric_version = rubric_version
        existing.personalized_feedback = generated.get("personalized_feedback")
        existing.suggested_topics = generated.get("suggested_topics", [])
        existing.candidate_id = candidate.id
        if primary_assessment_id:
            existing.assessment_id = primary_assessment_id
        if primary_interview_id:
            existing.interview_id = primary_interview_id
        existing.sources_used = sources_used
        existing.evidence_summary = evidence_summary
        return update_evaluation(db, existing)

    new_evaluation = Evaluation(
        candidate_id=candidate.id,
        assessment_id=primary_assessment_id,
        interview_id=primary_interview_id,
        sources_used=sources_used,
        evidence_summary=evidence_summary,
        technical_rating=generated["technical_rating"],
        problem_solving_rating=generated["problem_solving_rating"],
        communication_rating=generated["communication_rating"],
        strengths=generated["strengths"],
        weaknesses=generated["weaknesses"],
        recommendation=generated["recommendation"],
        reasoning=generated["reasoning"],
        confidence_score=generated["confidence_score"],
        match_percentage=generated.get("match_percentage", 0.0),
        matched_skills=generated.get("matched_skills", []),
        missing_skills=generated.get("missing_skills", []),
        mandatory_requirements_met=generated.get("mandatory_requirements_met", True),
        rubric_version=rubric_version,
        personalized_feedback=generated.get("personalized_feedback"),
        suggested_topics=generated.get("suggested_topics", []),
    )

    return create_evaluation(db, new_evaluation)
def get_all_evaluations(
    db: Session,
    recruiter: Recruiter,
):
    return get_evaluations(db, recruiter.company_id)
def get_single_evaluation(
    db: Session,
    evaluation_id: int,
    recruiter: Recruiter,
):
    evaluation = get_evaluation_by_id(
        db,
        evaluation_id,
        recruiter.company_id,
    )

    if not evaluation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation not found",
        )

    return evaluation
def update_existing_evaluation(
    db: Session,
    evaluation_id: int,
    evaluation_update: EvaluationUpdate,
    recruiter: Recruiter,
):
    evaluation = get_evaluation_by_id(
        db,
        evaluation_id,
        recruiter.company_id,
    )

    if not evaluation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation not found",
        )

    for key, value in evaluation_update.model_dump(
        exclude_unset=True
    ).items():
        setattr(evaluation, key, value)

    return update_evaluation(db, evaluation)
def delete_existing_evaluation(
    db: Session,
    evaluation_id: int,
    recruiter: Recruiter,
):
    evaluation = get_evaluation_by_id(
        db,
        evaluation_id,
        recruiter.company_id,
    )

    if not evaluation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation not found",
        )

    delete_evaluation(db, evaluation)