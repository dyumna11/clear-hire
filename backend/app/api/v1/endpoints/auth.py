import secrets
import threading
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import rate_limit_by_ip
from app.models.recruiter import Recruiter
from app.services.auth_service import (
    get_current_recruiter,
    register_recruiter,
    login_recruiter,
)
from app.schemas.auth import (
    OnboardingUpdate,
    RecruiterRegister,
    RecruiterResponse,
    RecruiterLogin,
    Token,
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=Token,
    dependencies=[Depends(rate_limit_by_ip("auth_register", settings.REGISTER_RATE_LIMIT_PER_MINUTE))],
)
def register(
    recruiter: RecruiterRegister,
    db: Session = Depends(get_db),
):
    return register_recruiter(
        db,
        recruiter,
    )


LEGACY_DEMO_COMPANY_NAME = "OpenAI"
SEEDED_DEMO_CAMPAIGN_NOTE = "Seeded demo campaign."
_demo_seed_lock = threading.Lock()

DEMO_CANDIDATE_SEEDS = [
    {
        "name": "Alice Johnson",
        "email": "candidate.alice@example.com",
        "coding_score": 85,
        "mcq_score": 80,
        "problem_solving_score": 90,
        "communication_score": 75,
        "overall_score": 83,
        "duration_minutes": 45,
        "technical_rating": 8.0,
        "problem_solving_rating": 9.0,
        "communication_rating": 7.0,
        "strengths": "Strong understanding of core DSA concepts, clean code organization, optimal complexity.",
        "weaknesses": "Minor optimization in recursive state handling.",
        "recommendation": "Proceed",
        "confidence_score": 90.0,
        "match_percentage": 85.0,
        "mandatory_requirements_met": True,
        "reasoning": "Alice demonstrates solid problem solving skills and excellent technical accuracy in DSA.",
        "personalized_feedback": "You did great on the coding section, resolving all recursive test cases optimally. Focus on optimizing recursive depth.",
        "suggested_topics": ["Recursion optimization", "FastAPI setup"],
    },
    {
        "name": "Marcus Chen",
        "email": "candidate.marcus@example.com",
        "coding_score": 94,
        "mcq_score": 89,
        "problem_solving_score": 92,
        "communication_score": 88,
        "overall_score": 91,
        "duration_minutes": 38,
        "technical_rating": 9.5,
        "problem_solving_rating": 9.2,
        "communication_rating": 8.8,
        "strengths": "Exceptional Python fluency, optimal graph traversal solutions, and crisp technical communication.",
        "weaknesses": "Could expand on distributed caching trade-offs during follow-up.",
        "recommendation": "Strong Hire",
        "confidence_score": 96.0,
        "match_percentage": 93.0,
        "mandatory_requirements_met": True,
        "reasoning": "Marcus exceeds every mandatory rubric threshold with top-decile coding and problem-solving scores.",
        "personalized_feedback": "Outstanding algorithmic efficiency and test coverage. Reviewing distributed caching strategies will round out your system design profile.",
        "suggested_topics": ["Distributed caching", "System design trade-offs"],
    },
    {
        "name": "Priya Nair",
        "email": "candidate.priya@example.com",
        "coding_score": 79,
        "mcq_score": 86,
        "problem_solving_score": 88,
        "communication_score": 92,
        "overall_score": 86,
        "duration_minutes": 42,
        "technical_rating": 8.0,
        "problem_solving_rating": 8.8,
        "communication_rating": 9.2,
        "strengths": "Clear structured explanations, strong edge-case reasoning, and dependable backend fundamentals.",
        "weaknesses": "Slightly slower runtime optimization on the final DP task.",
        "recommendation": "Proceed",
        "confidence_score": 89.0,
        "match_percentage": 87.0,
        "mandatory_requirements_met": True,
        "reasoning": "Priya shows balanced engineering maturity with standout communication and strong algorithmic decomposition.",
        "personalized_feedback": "Great job walking through edge cases clearly. Practicing bottom-up dynamic programming patterns will boost speed.",
        "suggested_topics": ["Dynamic programming", "Time-space optimization"],
    },
    {
        "name": "Daniel Park",
        "email": "candidate.daniel@example.com",
        "coding_score": 72,
        "mcq_score": 68,
        "problem_solving_score": 74,
        "communication_score": 70,
        "overall_score": 71,
        "duration_minutes": 52,
        "technical_rating": 6.8,
        "problem_solving_rating": 7.2,
        "communication_rating": 7.0,
        "strengths": "Working brute-force solutions and solid willingness to iterate on hints.",
        "weaknesses": "Missed overall pass threshold (75) and struggled with time complexity reductions.",
        "recommendation": "Hold",
        "confidence_score": 81.0,
        "match_percentage": 68.0,
        "mandatory_requirements_met": False,
        "reasoning": "Daniel passed the coding minimum (70) but fell below the mandatory overall threshold (75).",
        "personalized_feedback": "You built correct working baselines. Focus on moving from brute-force to optimal hash-map and sliding-window approaches.",
        "suggested_topics": ["Sliding window", "Complexity analysis"],
    },
    {
        "name": "Sofia Martinez",
        "email": "candidate.sofia@example.com",
        "coding_score": 62,
        "mcq_score": 65,
        "problem_solving_score": 60,
        "communication_score": 78,
        "overall_score": 66,
        "duration_minutes": 58,
        "technical_rating": 5.8,
        "problem_solving_rating": 6.0,
        "communication_rating": 7.8,
        "strengths": "Articulate communication and good debugging attitude.",
        "weaknesses": "Below both mandatory coding (70) and overall (75) rubric thresholds.",
        "recommendation": "No Hire",
        "confidence_score": 87.0,
        "match_percentage": 59.0,
        "mandatory_requirements_met": False,
        "reasoning": "Sofia did not meet mandatory coding or overall rubric thresholds for this cohort.",
        "personalized_feedback": "Your explanations were clear and collaborative. Strengthening core Python data structures and timed problem practice will help most next round.",
        "suggested_topics": ["Core DSA", "Trees & graphs"],
    },
]


DEMO_INTERVIEW_SEEDS = [
    {
        "candidate_name": "Alice Johnson",
        "interview_type": "HR Screening",
        "interview_date": date(2026, 12, 8),
        "status": "analyzed",
        "transcript": (
            "Interviewer: Hi Alice, thanks for joining today. What interests you about this SDE Internship?\n"
            "Candidate: I love building clean Python APIs and want to contribute to explainable software systems.\n"
            "Interviewer: Tell us about your collaboration style on team projects.\n"
            "Candidate: I write clear documentation, share early prototypes for feedback, and communicate blockers quickly."
        ),
        "interview_analysis": {
            "technical_rating": 7,
            "problem_solving_rating": 8,
            "communication_rating": 8,
            "role_fit_rating": 9,
            "overall_interview_score": 81,
            "strengths": ["Clear motivation and ownership", "Strong collaborative communication"],
            "areas_to_improve": ["Probe deeper on production debugging under load"],
            "skills_demonstrated": ["Python", "Communication", "Collaboration"],
            "skills_not_demonstrated": ["System Design"],
            "evidence": [
                {
                    "competency": "Communication",
                    "observation": "Articulated clear workflow habits around documentation and proactive blocker escalation.",
                    "assessment": "demonstrated",
                }
            ],
            "concerns": [],
            "follow_up_questions": ["Walk through a challenging debugging incident from start to finish."],
            "summary": "Strong cultural and role alignment with articulate communication.",
        },
    },
    {
        "candidate_name": "Alice Johnson",
        "interview_type": "Technical Round 1",
        "interview_date": date(2026, 12, 11),
        "status": "analyzed",
        "transcript": (
            "Interviewer: Given a stream of events, how would you detect duplicate IDs efficiently in Python?\n"
            "Candidate: For bounded windows I would use a deque paired with a hash set for O(1) lookups and eviction. "
            "At scale across workers, I would move deduplication into Redis with TTL keys.\n"
            "Interviewer: What about recursion depth limits on a deep tree traversal?\n"
            "Candidate: I would rewrite DFS iteratively using an explicit stack to avoid RecursionError and keep memory predictable."
        ),
        "interview_analysis": {
            "technical_rating": 9,
            "problem_solving_rating": 9,
            "communication_rating": 8,
            "role_fit_rating": 8,
            "overall_interview_score": 88,
            "strengths": ["Optimal data-structure selection (deque + hash set)", "Clean iterative conversion to avoid stack overflow"],
            "areas_to_improve": ["Could detail distributed clock-skew edge cases"],
            "skills_demonstrated": ["Python", "Algorithms", "Data Structures", "Redis"],
            "skills_not_demonstrated": ["FastAPI"],
            "evidence": [
                {
                    "competency": "Algorithms & DSA",
                    "observation": "Selected O(1) amortized deduplication structure and iterative DFS trade-offs accurately.",
                    "assessment": "demonstrated",
                }
            ],
            "concerns": [],
            "follow_up_questions": ["How would you handle Redis failover without allowing duplicate processing?"],
            "summary": "Strong technical round demonstrating crisp DSA fluency and practical scaling instincts.",
        },
    },
    {
        "candidate_name": "Marcus Chen",
        "interview_type": "System Design",
        "interview_date": date(2026, 12, 12),
        "status": "analyzed",
        "transcript": (
            "Interviewer: Design a notification service supporting email and webhook retries at 50k events/min.\n"
            "Candidate: I would decouple ingestion via Kafka, store idempotency keys in PostgreSQL, "
            "use exponential backoff queues with dead-letter topics for poison messages, and enforce per-tenant rate limits."
        ),
        "interview_analysis": {
            "technical_rating": 10,
            "problem_solving_rating": 9,
            "communication_rating": 9,
            "role_fit_rating": 9,
            "overall_interview_score": 93,
            "strengths": ["End-to-end reliability thinking (idempotency, DLQ, backoff)", "Strong multi-tenant rate-limiting awareness"],
            "areas_to_improve": ["Briefly skim over webhook signature verification details"],
            "skills_demonstrated": ["System Design", "Kafka", "PostgreSQL", "Python"],
            "skills_not_demonstrated": [],
            "evidence": [
                {
                    "competency": "System Architecture",
                    "observation": "Designed fault-tolerant queue architecture with DLQ and per-tenant throttling.",
                    "assessment": "demonstrated",
                }
            ],
            "concerns": [],
            "follow_up_questions": ["How would you cryptographically sign outgoing webhooks?"],
            "summary": "Exceptional system design depth well above internship bar.",
        },
    },
    {
        "candidate_name": "Marcus Chen",
        "interview_type": "Behavioural",
        "interview_date": date(2026, 12, 15),
        "status": "draft",
        "transcript": (
            "Interviewer: Tell us about a time you disagreed with a technical decision on your team.\n"
            "Candidate: A teammate proposed storing large JSON blobs inside our hot user table. "
            "I benchmarked index bloat on staging, shared the query latency impact, and we agreed to split it into a separate table."
        ),
        "interview_analysis": None,
    },
]


def _ensure_demo_interviews(db: Session, campaign, candidate_model, interview_model) -> bool:
    """Idempotently seed sample multi-round interview transcripts without duplicating existing rounds."""
    candidates = (
        db.query(candidate_model)
        .filter(candidate_model.campaign_id == campaign.id)
        .all()
    )
    by_name = {c.name.strip().lower(): c for c in candidates}
    added = False

    for seed in DEMO_INTERVIEW_SEEDS:
        cand = by_name.get(seed["candidate_name"].strip().lower())
        if not cand:
            continue
        exists = (
            db.query(interview_model.id)
            .filter(
                interview_model.candidate_id == cand.id,
                interview_model.campaign_id == campaign.id,
                interview_model.interview_type == seed["interview_type"],
            )
            .first()
        )
        if exists:
            continue

        db.add(
            interview_model(
                candidate_id=cand.id,
                campaign_id=campaign.id,
                interview_type=seed["interview_type"],
                interview_date=seed["interview_date"],
                transcript=seed["transcript"],
                status=seed["status"],
                interview_analysis=seed["interview_analysis"],
            )
        )
        added = True

    return added


def _ensure_demo_candidates(
    db: Session,
    campaign,
    candidate_model,
    assessment_model,
    evaluation_model,
) -> bool:
    """Idempotently seed diverse sample candidates for comparison without duplicating existing rows."""
    existing = (
        db.query(candidate_model)
        .filter(candidate_model.campaign_id == campaign.id)
        .all()
    )
    existing_emails = {c.email.lower() for c in existing}
    existing_names = {c.name.strip().lower() for c in existing}
    added = False

    for seed in DEMO_CANDIDATE_SEEDS:
        if seed["email"].lower() in existing_emails or seed["name"].strip().lower() in existing_names:
            continue

        candidate = candidate_model(
            campaign_id=campaign.id,
            name=seed["name"],
            email=seed["email"],
            status="Completed",
        )
        db.add(candidate)
        db.flush()

        assessment = assessment_model(
            candidate_id=candidate.id,
            assessment_round="Online Assessment",
            assessment_source="ClearHire Coding Assessment",
            status="Completed",
            coding_score=seed["coding_score"],
            mcq_score=seed["mcq_score"],
            problem_solving_score=seed["problem_solving_score"],
            communication_score=seed["communication_score"],
            overall_score=seed["overall_score"],
            duration_minutes=seed["duration_minutes"],
        )
        db.add(assessment)
        db.flush()

        evaluation = evaluation_model(
            candidate_id=candidate.id,
            assessment_id=assessment.id,
            rubric_version=1,
            technical_rating=seed["technical_rating"],
            problem_solving_rating=seed["problem_solving_rating"],
            communication_rating=seed["communication_rating"],
            strengths=seed["strengths"],
            weaknesses=seed["weaknesses"],
            recommendation=seed["recommendation"],
            confidence_score=seed["confidence_score"],
            match_percentage=seed["match_percentage"],
            mandatory_requirements_met=seed["mandatory_requirements_met"],
            reasoning=seed["reasoning"],
            personalized_feedback=seed["personalized_feedback"],
            suggested_topics=seed["suggested_topics"],
        )
        db.add(evaluation)
        existing_emails.add(seed["email"].lower())
        existing_names.add(seed["name"].strip().lower())
        added = True

    return added


def _is_allowed_demo_company(db: Session, company, campaign_model) -> bool:
    if company is None:
        return False
    if company.name == settings.DEMO_COMPANY_NAME:
        return True
    # Reuse legacy demo workspaces seeded by earlier versions of ClearHire
    # without modifying, deleting, or duplicating existing PostgreSQL rows.
    if company.name == LEGACY_DEMO_COMPANY_NAME:
        return (
            db.query(campaign_model.id)
            .filter(
                campaign_model.company_id == company.id,
                campaign_model.hiring_notes == SEEDED_DEMO_CAMPAIGN_NOTE,
            )
            .first()
            is not None
        )
    return False


def _resolve_existing_demo_recruiter(db: Session, company_model, campaign_model, get_recruiter_by_email):
    recruiter = get_recruiter_by_email(db, settings.DEMO_RECRUITER_EMAIL)
    if not recruiter:
        return None
    existing_company = (
        db.query(company_model)
        .filter(company_model.id == recruiter.company_id)
        .first()
    )
    if not _is_allowed_demo_company(db, existing_company, campaign_model):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Demo login is unavailable because the configured demo email "
                "already belongs to a non-demo workspace."
            ),
        )
    return recruiter


@router.post(
    "/demo-login",
    response_model=Token,
    dependencies=[Depends(rate_limit_by_ip("auth_demo_login", settings.DEMO_LOGIN_RATE_LIMIT_PER_MINUTE))],
)
def demo_login(
    db: Session = Depends(get_db),
):
    if not settings.DEMO_LOGIN_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo login is disabled",
        )

    from app.models.recruiter import Recruiter
    from app.models.company import Company
    from app.models.campaign import Campaign
    from app.models.candidate import Candidate
    from app.models.assessment import Assessment
    from app.models.evaluation import Evaluation
    from app.models.interview import Interview
    from app.core.security import hash_password, create_access_token
    from app.repositories.auth_repository import get_recruiter_by_email

    # 1. Fast path: reuse an already-seeded demo recruiter (current or legacy demo company)
    #    before touching or creating any Company rows.
    recruiter = _resolve_existing_demo_recruiter(db, Company, Campaign, get_recruiter_by_email)

    # Idempotently enrich the seeded demo campaign with comparison candidates & interview transcripts
    if recruiter:
        seeded_campaign = (
            db.query(Campaign)
            .filter(
                Campaign.company_id == recruiter.company_id,
                Campaign.hiring_notes == SEEDED_DEMO_CAMPAIGN_NOTE,
            )
            .first()
        )
        if seeded_campaign:
            with _demo_seed_lock:
                changed = _ensure_demo_candidates(db, seeded_campaign, Candidate, Assessment, Evaluation)
                if _ensure_demo_interviews(db, seeded_campaign, Candidate, Interview):
                    changed = True
                if changed:
                    db.commit()

    # 2. First-time atomic, concurrency-safe seeding.
    if not recruiter:
        with _demo_seed_lock:
            db.expire_all()
            recruiter = _resolve_existing_demo_recruiter(db, Company, Campaign, get_recruiter_by_email)
            if not recruiter:
                try:
                    demo_company = (
                        db.query(Company)
                        .filter(Company.name == settings.DEMO_COMPANY_NAME)
                        .first()
                    )
                    if not demo_company:
                        demo_company = Company(
                            name=settings.DEMO_COMPANY_NAME,
                            industry="Technology",
                            website="https://clear-hire-pied.vercel.app",
                        )
                        db.add(demo_company)
                        db.flush()

                    demo_password = settings.DEMO_RECRUITER_PASSWORD or secrets.token_urlsafe(32)
                    recruiter = Recruiter(
                        company_id=demo_company.id,
                        name=settings.DEMO_RECRUITER_NAME,
                        email=settings.DEMO_RECRUITER_EMAIL,
                        password_hash=hash_password(demo_password),
                        role="recruiter",
                    )
                    db.add(recruiter)
                    db.flush()

                    # Seed sample demo campaign & 5 diverse candidates for side-by-side comparison
                    campaign = Campaign(
                        company_id=demo_company.id,
                        title="SDE Internship",
                        department="Engineering",
                        assessment_source="ClearHire Coding Assessment",
                        status="Active",
                        job_description=(
                            "We are looking for a Software Development Engineer Intern. "
                            "Requirements: Python, algorithms, data structures."
                        ),
                        hiring_notes=SEEDED_DEMO_CAMPAIGN_NOTE,
                        evaluation_rubric={
                            "weights": {"technical": 40, "problem_solving": 35, "communication": 15, "projects": 10},
                            "minimum_scores": {"coding": 70, "overall": 75},
                            "mandatory_skills": ["Python", "Algorithms"],
                            "preferred_skills": ["FastAPI"],
                            "evaluation_guidelines": "Verify coding ability and communication skills.",
                        },
                        rubric_status="approved",
                        rubric_version=1,
                    )
                    db.add(campaign)
                    db.flush()

                    _ensure_demo_candidates(db, campaign, Candidate, Assessment, Evaluation)
                    _ensure_demo_interviews(db, campaign, Candidate, Interview)
                    db.commit()
                    db.refresh(recruiter)
                except IntegrityError:
                    # Another concurrent worker created the demo recruiter first; reuse it safely.
                    db.rollback()
                    recruiter = _resolve_existing_demo_recruiter(db, Company, Campaign, get_recruiter_by_email)
                    if not recruiter:
                        raise HTTPException(
                            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail="Could not initialize demo workspace. Please try again.",
                        )

    token = create_access_token(
        {
            "sub": recruiter.email,
            "id": recruiter.id,
            "is_demo": True,
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
    }


@router.post(
    "/login",
    response_model=Token,
    dependencies=[Depends(rate_limit_by_ip("auth_login", settings.AUTH_RATE_LIMIT_PER_MINUTE))],
)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    recruiter = RecruiterLogin(
        email=form_data.username,
        password=form_data.password,
    )

    return login_recruiter(
        db,
        recruiter,
    )



@router.get(
    "/me",
    response_model=RecruiterResponse,
)
def me(
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return recruiter


@router.patch(
    "/me/onboarding",
    response_model=RecruiterResponse,
)
def update_onboarding(
    payload: OnboardingUpdate,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    recruiter.onboarding_status = payload.status
    recruiter.onboarding_step = payload.step
    recruiter.onboarding_updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(recruiter)
    return recruiter