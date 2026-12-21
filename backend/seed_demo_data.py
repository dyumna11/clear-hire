"""Idempotently populate the ClearHire demo workspace with realistic dummy data.

Usage (from backend/):
    venv/bin/python seed_demo_data.py

Safety guarantees:
- Only touches the demo workspace belonging to ``DEMO_RECRUITER_EMAIL`` (default: alice@example.com)
  when that workspace is an allowed demo company (DEMO_COMPANY_NAME or legacy seeded OpenAI workspace).
- Never deletes or overwrites existing candidates, assessments, evaluations, interviews, or email logs.
- Never sends real emails; seeded email history rows are strictly database records using @example.com addresses.
- Safe to run multiple times (idempotent).
"""

from datetime import date, datetime, timedelta, timezone

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.assessment import Assessment
from app.models.campaign import Campaign
from app.models.candidate import Candidate
from app.models.company import Company
from app.models.email_log import EmailLog
from app.models.evaluation import Evaluation
from app.models.interview import Interview
from app.models.recruiter import Recruiter


CAMPAIGN_ENRICHMENTS = {
    "SDE Internship": {
        "job_description": (
            "We are hiring Software Development Engineer Interns to build backend APIs, data pipelines, "
            "and developer tooling using Python and FastAPI. Responsibilities include designing REST endpoints, "
            "writing automated tests, debugging production issues, and collaborating in code reviews. "
            "Requirements: strong Python fundamentals, Data Structures & Algorithms, SQL basics, and clear communication."
        ),
        "hiring_notes": (
            "Focus on coding accuracy, algorithmic efficiency, and clean problem decomposition. "
            "Minimum coding score 70 and overall score 75."
        ),
        "evaluation_parameters": {
            "must_have_skills": ["Python", "Data Structures & Algorithms", "SQL"],
            "nice_to_have_skills": ["FastAPI", "Git", "Unit Testing"],
            "priority_weights": {"technical": 40, "problem_solving": 35, "communication": 15, "projects": 10},
        },
        "evaluation_rubric": {
            "weights": {"technical": 40, "problem_solving": 35, "communication": 15, "projects": 10},
            "minimum_scores": {"coding": 70, "overall": 75},
            "mandatory_skills": ["Python", "Data Structures & Algorithms", "SQL"],
            "preferred_skills": ["FastAPI", "Unit Testing", "Git"],
            "evaluation_guidelines": "Evaluate core coding correctness, complexity trade-offs, and clarity of technical explanation.",
            "version": 1,
        },
        "rubric_status": "approved",
        "rubric_version": 1,
    },
    "Senior Software Engineer": {
        "job_description": (
            "Lead architecture and delivery of scalable distributed backend services powering ClearHire's "
            "evaluation engine. Responsibilities include API design, PostgreSQL performance tuning, multi-tenant "
            "security, observability, and mentoring engineers. Requirements: 5+ years in Python/Go/TypeScript, "
            "distributed systems, relational database optimization, and system design leadership."
        ),
        "hiring_notes": (
            "Emphasize production reliability, multi-tenant security awareness, and concrete system design trade-offs."
        ),
        "evaluation_parameters": {
            "must_have_skills": ["Python", "System Design", "PostgreSQL", "Distributed Systems"],
            "nice_to_have_skills": ["Kafka", "Kubernetes", "Security Architecture"],
            "priority_weights": {"technical": 40, "problem_solving": 30, "communication": 15, "projects": 15},
        },
        "evaluation_rubric": {
            "weights": {"technical": 40, "problem_solving": 30, "communication": 15, "projects": 15},
            "minimum_scores": {"coding": 75, "overall": 78},
            "mandatory_skills": ["Python", "System Design", "PostgreSQL"],
            "preferred_skills": ["Distributed Systems", "Kubernetes", "Observability"],
            "evaluation_guidelines": "Prioritize architecture trade-offs, database scaling patterns, and mentorship readiness.",
            "version": 1,
        },
        "rubric_status": "approved",
        "rubric_version": 1,
    },
    "SWE Internship 2027": {
        "job_description": (
            "Summer 2027 Software Engineering Internship for undergraduate and master's students. "
            "Work alongside product engineers on full-stack features using React, TypeScript, Python, and PostgreSQL. "
            "Requirements: strong CS fundamentals, object-oriented programming, data structures, and curiosity to learn."
        ),
        "hiring_notes": (
            "Great opportunity to evaluate early-career potential. Rubric kept in Draft so recruiters can edit or regenerate."
        ),
        "evaluation_parameters": {
            "must_have_skills": ["Data Structures", "Python or TypeScript", "Problem Solving"],
            "nice_to_have_skills": ["React", "PostgreSQL", "Open Source"],
            "priority_weights": {"technical": 35, "problem_solving": 35, "communication": 20, "projects": 10},
        },
        "evaluation_rubric": {
            "weights": {"technical": 35, "problem_solving": 35, "communication": 20, "projects": 10},
            "minimum_scores": {"coding": 65, "overall": 70},
            "mandatory_skills": ["Data Structures", "Problem Solving", "Python or TypeScript"],
            "preferred_skills": ["React", "PostgreSQL"],
            "evaluation_guidelines": "Look for learning velocity, structured thinking, and clean fundamentals.",
            "version": 0,
        },
        "rubric_status": "draft",
        "rubric_version": 0,
    },
    "Software Engineer Intern": {
        "job_description": (
            "Join our core engineering team as a Software Engineer Intern to design, implement, and test API "
            "services and web features. Requirements: DSA fundamentals, OOP, SQL, and collaborative communication."
        ),
        "hiring_notes": "Coding ability is top priority. Prefer hackathon or open-source experience.",
        "evaluation_parameters": {
            "must_have_skills": ["DSA", "OOP", "SQL", "Core Coding Ability"],
            "nice_to_have_skills": ["Hackathon Participation", "Open Source", "Communication"],
            "priority_weights": {"technical": 50, "problem_solving": 30, "communication": 10, "projects": 10},
        },
        "evaluation_rubric": {
            "weights": {"technical": 50, "problem_solving": 30, "communication": 10, "projects": 10},
            "minimum_scores": {"coding": 80, "overall": 75},
            "mandatory_skills": ["Data Structures & Algorithms", "OOP", "SQL"],
            "preferred_skills": ["Hackathon Participation", "Open Source"],
            "evaluation_guidelines": "Prioritize coding accuracy and algorithmic problem solving.",
            "version": 0,
        },
        "rubric_status": "draft",
        "rubric_version": 0,
    },
}


CANDIDATE_POOLS = {
    "SDE Internship": [
        {
            "name": "Marcus Chen",
            "email": "marcus.chen@example.com",
            "coding_score": 94,
            "mcq_score": 89,
            "problem_solving_score": 92,
            "communication_score": 88,
            "overall_score": 91,
            "duration_minutes": 38,
            "technical_rating": 9.4,
            "problem_solving_rating": 9.2,
            "communication_rating": 8.8,
            "strengths": "Optimal graph algorithms, crisp Python code, and clear complexity analysis.",
            "weaknesses": "Brief coverage of distributed caching trade-offs.",
            "recommendation": "Strong Hire",
            "confidence_score": 95.0,
            "match_percentage": 93.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Python", "Data Structures & Algorithms", "SQL", "FastAPI"],
            "missing_skills": [],
            "reasoning": "Exceeds all mandatory thresholds with top-decile coding and problem-solving.",
            "personalized_feedback": "Strong algorithmic efficiency and readable code. Reviewing caching patterns will round out your backend skills.",
            "suggested_topics": ["Distributed caching", "System design trade-offs"],
            "interviews": [
                {
                    "interview_type": "Technical Round 1",
                    "interview_date": date(2026, 12, 12),
                    "status": "analyzed",
                    "transcript": (
                        "Interviewer: How would you implement rate limiting for a multi-user FastAPI endpoint?\n"
                        "Candidate: I'd use a sliding window counter backed by Redis so counts are atomic across workers, "
                        "returning HTTP 429 with Retry-After headers."
                    ),
                    "interview_analysis": {
                        "technical_rating": 9,
                        "problem_solving_rating": 9,
                        "communication_rating": 9,
                        "role_fit_rating": 9,
                        "overall_interview_score": 91,
                        "strengths": ["Practical rate-limiting design", "Clear HTTP semantics"],
                        "areas_to_improve": ["Discuss Redis failover behavior"],
                        "skills_demonstrated": ["Python", "FastAPI", "Redis"],
                        "skills_not_demonstrated": [],
                        "evidence": [{"competency": "API Design", "observation": "Proposed atomic sliding-window counter with Retry-After.", "assessment": "demonstrated"}],
                        "concerns": [],
                        "follow_up_questions": ["How would you degrade gracefully if Redis goes down?"],
                        "summary": "Excellent technical clarity and practical backend instincts.",
                    },
                }
            ],
        },
        {
            "name": "Priya Nair",
            "email": "priya.nair@example.com",
            "coding_score": 82,
            "mcq_score": 86,
            "problem_solving_score": 88,
            "communication_score": 92,
            "overall_score": 86,
            "duration_minutes": 42,
            "technical_rating": 8.2,
            "problem_solving_rating": 8.8,
            "communication_rating": 9.2,
            "strengths": "Structured reasoning, thoughtful edge-case handling, standout communication.",
            "weaknesses": "Slightly slower optimization on dynamic programming task.",
            "recommendation": "Proceed",
            "confidence_score": 89.0,
            "match_percentage": 87.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Python", "Data Structures & Algorithms", "SQL"],
            "missing_skills": ["FastAPI"],
            "reasoning": "Balanced engineering fundamentals meeting all mandatory rubric criteria.",
            "personalized_feedback": "Clear edge-case thinking and SQL fluency. Practicing bottom-up DP will boost timed speed.",
            "suggested_topics": ["Dynamic programming", "FastAPI routing"],
            "interviews": [
                {
                    "interview_type": "HR Screening",
                    "interview_date": date(2026, 12, 10),
                    "status": "analyzed",
                    "transcript": (
                        "Interviewer: What kind of engineering environment helps you do your best work?\n"
                        "Candidate: Collaborative teams that review code constructively and tie technical work back to user impact."
                    ),
                    "interview_analysis": {
                        "technical_rating": 7,
                        "problem_solving_rating": 8,
                        "communication_rating": 9,
                        "role_fit_rating": 9,
                        "overall_interview_score": 84,
                        "strengths": ["Clear communicator", "User-focused mindset"],
                        "areas_to_improve": ["Probe technical depth in next round"],
                        "skills_demonstrated": ["Communication", "Collaboration"],
                        "skills_not_demonstrated": ["FastAPI"],
                        "evidence": [{"competency": "Communication", "observation": "Articulated clear collaboration preferences.", "assessment": "demonstrated"}],
                        "concerns": [],
                        "follow_up_questions": ["Share an example of resolving feedback on a PR."],
                        "summary": "Strong culture fit and communication; advance to technical round.",
                    },
                }
            ],
        },
        {
            "name": "Daniel Park",
            "email": "daniel.park@example.com",
            "coding_score": 73,
            "mcq_score": 69,
            "problem_solving_score": 74,
            "communication_score": 71,
            "overall_score": 72,
            "duration_minutes": 52,
            "technical_rating": 7.0,
            "problem_solving_rating": 7.3,
            "communication_rating": 7.1,
            "strengths": "Solid working baselines and good receptiveness to hints.",
            "weaknesses": "Fell slightly below mandatory overall threshold (75).",
            "recommendation": "Hold",
            "confidence_score": 81.0,
            "match_percentage": 69.0,
            "mandatory_requirements_met": False,
            "matched_skills": ["Python", "SQL"],
            "missing_skills": ["Data Structures & Algorithms", "FastAPI"],
            "reasoning": "Passed coding minimum (70) but below overall minimum (75).",
            "personalized_feedback": "Good baseline implementations. Practice optimizing brute-force solutions with hash maps and sliding windows.",
            "suggested_topics": ["Sliding window", "Time complexity"],
            "interviews": [
                {
                    "interview_type": "Technical Round 1",
                    "interview_date": date(2026, 12, 14),
                    "status": "draft",
                    "transcript": (
                        "Interviewer: Walk us through how you debugged a slow SQL query in a recent project.\n"
                        "Candidate: I ran EXPLAIN ANALYZE, noticed a sequential scan on the foreign key column, "
                        "and added a B-tree index which cut latency from 420ms to 18ms."
                    ),
                    "interview_analysis": None,
                }
            ],
        },
        {
            "name": "Sofia Martinez",
            "email": "sofia.martinez@example.com",
            "coding_score": 62,
            "mcq_score": 65,
            "problem_solving_score": 60,
            "communication_score": 79,
            "overall_score": 66,
            "duration_minutes": 58,
            "technical_rating": 5.9,
            "problem_solving_rating": 6.0,
            "communication_rating": 7.9,
            "strengths": "Articulate explanations and calm debugging attitude.",
            "weaknesses": "Below mandatory coding (70) and overall (75) thresholds.",
            "recommendation": "No Hire",
            "confidence_score": 87.0,
            "match_percentage": 59.0,
            "mandatory_requirements_met": False,
            "matched_skills": ["Git"],
            "missing_skills": ["Python", "Data Structures & Algorithms", "SQL"],
            "reasoning": "Did not meet mandatory coding or overall rubric scores for this cohort.",
            "personalized_feedback": "Clear communication throughout. Focusing on timed DSA drills and SQL joins will strengthen future attempts.",
            "suggested_topics": ["Core DSA", "SQL joins", "Trees & graphs"],
            "interviews": [],
        },
    ],
    "Senior Software Engineer": [
        {
            "name": "Elena Rostova",
            "email": "elena.rostova@example.com",
            "coding_score": 93,
            "mcq_score": 90,
            "problem_solving_score": 95,
            "communication_score": 91,
            "overall_score": 93,
            "duration_minutes": 44,
            "technical_rating": 9.5,
            "problem_solving_rating": 9.4,
            "communication_rating": 9.0,
            "strengths": "Deep PostgreSQL indexing expertise, clean concurrency handling, strong architectural communication.",
            "weaknesses": "Minor gap on multi-region active-active failover specifics.",
            "recommendation": "Strong Hire",
            "confidence_score": 96.0,
            "match_percentage": 94.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Python", "System Design", "PostgreSQL", "Distributed Systems"],
            "missing_skills": [],
            "reasoning": "Exceeds senior bar on architecture, database performance, and leadership communication.",
            "personalized_feedback": "Standout systems thinking and crisp database trade-off explanations.",
            "suggested_topics": ["Multi-region failover"],
            "interviews": [
                {
                    "interview_type": "System Design",
                    "interview_date": date(2026, 12, 11),
                    "status": "analyzed",
                    "transcript": (
                        "Interviewer: Design a multi-tenant evaluation job queue without losing jobs on worker crash.\n"
                        "Candidate: I'd combine transactional outbox rows in PostgreSQL with SELECT FOR UPDATE SKIP LOCKED, "
                        "lease timeouts, idempotency keys, and dead-letter alerting."
                    ),
                    "interview_analysis": {
                        "technical_rating": 10,
                        "problem_solving_rating": 9,
                        "communication_rating": 9,
                        "role_fit_rating": 9,
                        "overall_interview_score": 94,
                        "strengths": ["Production-proven queue reliability pattern", "Clear failure-mode analysis"],
                        "areas_to_improve": ["Cover tenant fairness scheduling"],
                        "skills_demonstrated": ["PostgreSQL", "System Design", "Distributed Systems"],
                        "skills_not_demonstrated": [],
                        "evidence": [{"competency": "Reliability", "observation": "Designed transactional outbox with SKIP LOCKED.", "assessment": "demonstrated"}],
                        "concerns": [],
                        "follow_up_questions": ["How would you prevent a noisy tenant from starving others?"],
                        "summary": "Exemplary senior system design performance.",
                    },
                }
            ],
        },
        {
            "name": "David Kim",
            "email": "david.kim@example.com",
            "coding_score": 84,
            "mcq_score": 81,
            "problem_solving_score": 83,
            "communication_score": 86,
            "overall_score": 84,
            "duration_minutes": 48,
            "technical_rating": 8.4,
            "problem_solving_rating": 8.3,
            "communication_rating": 8.6,
            "strengths": "Strong API design, observability habits, and pragmatic code reviews.",
            "weaknesses": "Less depth on PostgreSQL vacuum/bloat tuning at high write throughput.",
            "recommendation": "Proceed",
            "confidence_score": 88.0,
            "match_percentage": 85.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Python", "System Design", "PostgreSQL"],
            "missing_skills": ["Distributed Systems"],
            "reasoning": "Meets all senior rubric minimums with strong engineering judgment.",
            "personalized_feedback": "Clear architecture and strong testing mindset. Diving deeper into Postgres MVCC internals will be valuable.",
            "suggested_topics": ["PostgreSQL MVCC", "Observability"],
            "interviews": [],
        },
        {
            "name": "Rohan Mehta",
            "email": "rohan.mehta@example.com",
            "coding_score": 74,
            "mcq_score": 76,
            "problem_solving_score": 75,
            "communication_score": 80,
            "overall_score": 76,
            "duration_minutes": 56,
            "technical_rating": 7.3,
            "problem_solving_rating": 7.5,
            "communication_rating": 8.0,
            "strengths": "Good product instincts and solid REST API fundamentals.",
            "weaknesses": "Just under senior coding (75) and overall (78) thresholds.",
            "recommendation": "Hold",
            "confidence_score": 82.0,
            "match_percentage": 73.0,
            "mandatory_requirements_met": False,
            "matched_skills": ["Python", "PostgreSQL"],
            "missing_skills": ["System Design"],
            "reasoning": "Better aligned with mid-level scope than senior distributed systems bar.",
            "personalized_feedback": "Solid communication and API skills. Focus on scaling bottlenecks and distributed reliability.",
            "suggested_topics": ["Sharding & replication", "Concurrency patterns"],
            "interviews": [],
        },
    ],
    "SWE Internship 2027": [
        {
            "name": "Maya Patel",
            "email": "maya.patel@example.com",
            "coding_score": 88,
            "mcq_score": 84,
            "problem_solving_score": 89,
            "communication_score": 90,
            "overall_score": 88,
            "duration_minutes": 40,
            "technical_rating": 8.8,
            "problem_solving_rating": 8.9,
            "communication_rating": 9.0,
            "strengths": "Strong full-stack curiosity, clean TypeScript/Python basics, great collaboration.",
            "weaknesses": "Limited SQL indexing experience.",
            "recommendation": "Strong Hire",
            "confidence_score": 92.0,
            "match_percentage": 90.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Data Structures", "Python or TypeScript", "Problem Solving", "React"],
            "missing_skills": [],
            "reasoning": "Well above intern bar across technical and communication criteria.",
            "personalized_feedback": "Impressive end-to-end thinking for an early-career candidate.",
            "suggested_topics": ["SQL indexing"],
            "interviews": [],
        },
        {
            "name": "Lucas Brooks",
            "email": "lucas.brooks@example.com",
            "coding_score": 76,
            "mcq_score": 72,
            "problem_solving_score": 78,
            "communication_score": 77,
            "overall_score": 76,
            "duration_minutes": 49,
            "technical_rating": 7.6,
            "problem_solving_rating": 7.8,
            "communication_rating": 7.7,
            "strengths": "Good debugging persistence and clean modular functions.",
            "weaknesses": "Could strengthen runtime complexity intuition.",
            "recommendation": "Proceed",
            "confidence_score": 85.0,
            "match_percentage": 78.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Data Structures", "Problem Solving"],
            "missing_skills": ["React"],
            "reasoning": "Passes all draft intern thresholds with solid growth potential.",
            "personalized_feedback": "Nice modular code structure. Reviewing Big-O trade-offs will help in technical rounds.",
            "suggested_topics": ["Big-O analysis", "React hooks"],
            "interviews": [],
        },
        {
            "name": "Chloe Nguyen",
            "email": "chloe.nguyen@example.com",
            "coding_score": 61,
            "mcq_score": 66,
            "problem_solving_score": 64,
            "communication_score": 82,
            "overall_score": 68,
            "duration_minutes": 55,
            "technical_rating": 6.1,
            "problem_solving_rating": 6.4,
            "communication_rating": 8.2,
            "strengths": "Thoughtful questions and clear presentation style.",
            "weaknesses": "Below coding threshold (65) and overall threshold (70).",
            "recommendation": "Hold",
            "confidence_score": 80.0,
            "match_percentage": 64.0,
            "mandatory_requirements_met": False,
            "matched_skills": ["Python or TypeScript"],
            "missing_skills": ["Data Structures"],
            "reasoning": "Shows communication promise; needs more DSA practice before advancing.",
            "personalized_feedback": "Strong presentation clarity. Practice core array, map, and tree exercises.",
            "suggested_topics": ["Arrays & hash maps", "Tree traversals"],
            "interviews": [],
        },
    ],
    "Software Engineer Intern": [
        {
            "name": "Arjun Rao",
            "email": "arjun.rao@example.com",
            "coding_score": 91,
            "mcq_score": 87,
            "problem_solving_score": 90,
            "communication_score": 84,
            "overall_score": 88,
            "duration_minutes": 41,
            "technical_rating": 9.1,
            "problem_solving_rating": 9.0,
            "communication_rating": 8.4,
            "strengths": "Strong DSA fluency and active open-source contributions.",
            "weaknesses": "Could tighten verbal summaries during code walkthroughs.",
            "recommendation": "Strong Hire",
            "confidence_score": 94.0,
            "match_percentage": 91.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Data Structures & Algorithms", "OOP", "SQL", "Open Source"],
            "missing_skills": [],
            "reasoning": "Meets strict coding minimum (80) and demonstrates strong engineering rigor.",
            "personalized_feedback": "Excellent problem-solving accuracy and code quality.",
            "suggested_topics": ["Concise technical storytelling"],
            "interviews": [],
        },
        {
            "name": "Nina Alvarez",
            "email": "nina.alvarez@example.com",
            "coding_score": 81,
            "mcq_score": 79,
            "problem_solving_score": 83,
            "communication_score": 89,
            "overall_score": 83,
            "duration_minutes": 46,
            "technical_rating": 8.1,
            "problem_solving_rating": 8.3,
            "communication_rating": 8.9,
            "strengths": "Balanced coding ability and standout hackathon teamwork.",
            "weaknesses": "Edge-case testing on SQL window functions.",
            "recommendation": "Proceed",
            "confidence_score": 88.0,
            "match_percentage": 84.0,
            "mandatory_requirements_met": True,
            "matched_skills": ["Data Structures & Algorithms", "SQL", "Hackathon Participation"],
            "missing_skills": [],
            "reasoning": "Clears coding (80) and overall (75) minimums cleanly.",
            "personalized_feedback": "Strong collaborative problem solving. Reviewing SQL window functions will help.",
            "suggested_topics": ["SQL window functions"],
            "interviews": [],
        },
        {
            "name": "Ethan Cole",
            "email": "ethan.cole@example.com",
            "coding_score": 68,
            "mcq_score": 72,
            "problem_solving_score": 70,
            "communication_score": 76,
            "overall_score": 71,
            "duration_minutes": 54,
            "technical_rating": 6.8,
            "problem_solving_rating": 7.0,
            "communication_rating": 7.6,
            "strengths": "Methodical debugging and steady communication.",
            "weaknesses": "Below strict coding minimum (80).",
            "recommendation": "Hold",
            "confidence_score": 83.0,
            "match_percentage": 67.0,
            "mandatory_requirements_met": False,
            "matched_skills": ["OOP"],
            "missing_skills": ["Data Structures & Algorithms", "SQL"],
            "reasoning": "Did not reach the high coding bar (80) for this campaign.",
            "personalized_feedback": "Good debugging habits. Focus on timed graph/DP coding practice and SQL queries.",
            "suggested_topics": ["DSA fundamentals", "SQL queries"],
            "interviews": [],
        },
    ],
}


def _resolve_demo_workspace(db):
    recruiter = db.query(Recruiter).filter(Recruiter.email == settings.DEMO_RECRUITER_EMAIL).first()
    if not recruiter:
        raise RuntimeError(
            f"Demo recruiter {settings.DEMO_RECRUITER_EMAIL!r} not found. "
            "Click 'Explore Demo Account' once first to initialize the workspace."
        )
    company = db.query(Company).filter(Company.id == recruiter.company_id).first()
    if not company:
        raise RuntimeError("Demo recruiter has no associated company.")
    allowed_names = {settings.DEMO_COMPANY_NAME, "OpenAI"}
    if company.name not in allowed_names:
        raise RuntimeError(f"Refusing to seed non-demo company {company.name!r} (id={company.id}).")
    return recruiter, company


def _ensure_evaluation_for_completed_assessment(db, candidate, seed_eval=None):
    assessment = (
        db.query(Assessment)
        .filter(Assessment.candidate_id == candidate.id)
        .order_by(Assessment.id.desc())
        .first()
    )
    if not assessment:
        return False
    existing_eval = db.query(Evaluation).filter(Evaluation.assessment_id == assessment.id).first()
    if existing_eval:
        return False
    data = seed_eval or {
        "technical_rating": 8.0,
        "problem_solving_rating": 8.8,
        "communication_rating": 7.6,
        "strengths": "Solid DSA fundamentals, clean modular code, and good edge-case handling.",
        "weaknesses": "Minor optimization opportunities in recursive depth handling.",
        "recommendation": "Proceed",
        "confidence_score": 90.0,
        "match_percentage": 85.0,
        "matched_skills": ["Python", "Algorithms"],
        "missing_skills": [],
        "mandatory_requirements_met": True,
        "reasoning": "Candidate meets all mandatory coding and overall rubric thresholds.",
        "personalized_feedback": "Great work on the core coding tasks. Focus on iterative optimizations for deep recursion.",
        "suggested_topics": ["Recursion optimization", "FastAPI basics"],
    }
    db.add(
        Evaluation(
            candidate_id=candidate.id,
            assessment_id=assessment.id,
            rubric_version=1,
            technical_rating=data["technical_rating"],
            problem_solving_rating=data["problem_solving_rating"],
            communication_rating=data["communication_rating"],
            strengths=data["strengths"],
            weaknesses=data["weaknesses"],
            recommendation=data["recommendation"],
            reasoning=data["reasoning"],
            confidence_score=data["confidence_score"],
            match_percentage=data["match_percentage"],
            matched_skills=data.get("matched_skills", []),
            missing_skills=data.get("missing_skills", []),
            mandatory_requirements_met=data.get("mandatory_requirements_met", True),
            personalized_feedback=data.get("personalized_feedback"),
            suggested_topics=data.get("suggested_topics", []),
        )
    )
    return True


def _seed_email_history_for_campaign(db, company_id, recruiter_id, campaign):
    candidates = (
        db.query(Candidate)
        .filter(Candidate.campaign_id == campaign.id)
        .order_by(Candidate.id.asc())
        .all()
    )
    if not candidates:
        return 0

    statuses = ["delivered", "sent", "delivered", "failed", "bounced"]
    now = datetime.now(timezone.utc)
    created = 0
    for idx, cand in enumerate(candidates[:5]):
        idem_key = f"demo-seed:c{campaign.id}:cand{cand.id}:invite"
        if db.query(EmailLog.id).filter(EmailLog.idempotency_key == idem_key).first():
            continue
        status_val = statuses[idx % len(statuses)]
        ts = now - timedelta(hours=(idx + 1) * 6)
        db.add(
            EmailLog(
                company_id=company_id,
                recruiter_id=recruiter_id,
                candidate_id=cand.id,
                campaign_id=campaign.id,
                recipient_email=cand.email,
                subject=f"Assessment Invitation: {campaign.title}",
                body_text=(
                    f"Hi {cand.name},\n\n"
                    f"You are invited to complete the technical assessment for {campaign.title}.\n"
                    "Assessment link: [Candidate Portal Link]\n\n"
                    "Best regards,\nAlice Bob"
                ),
                template_type="assessment_invitation",
                provider="smtp",
                provider_message_id=f"<demo-seed-{campaign.id}-{cand.id}@clearhire.local>",
                status=status_val,
                error_message="Recipient mailbox temporarily unreachable (simulated demo failure)." if status_val == "failed" else None,
                attempt_count=1 if status_val != "failed" else 2,
                idempotency_key=idem_key,
                sent_at=ts if status_val in {"sent", "delivered", "bounced"} else None,
                delivered_at=ts + timedelta(minutes=1) if status_val == "delivered" else None,
            )
        )
        created += 1
    return created


def seed_demo_workspace():
    db = SessionLocal()
    try:
        recruiter, company = _resolve_demo_workspace(db)
        campaigns = db.query(Campaign).filter(Campaign.company_id == company.id).order_by(Campaign.id.asc()).all()

        stats = {
            "campaigns_enriched": 0,
            "candidates_added": 0,
            "evaluations_backfilled": 0,
            "interviews_added": 0,
            "email_logs_added": 0,
        }

        for camp in campaigns:
            enrichment = CAMPAIGN_ENRICHMENTS.get(camp.title)
            if enrichment:
                changed = False
                if not (camp.job_description and camp.job_description.strip()):
                    camp.job_description = enrichment["job_description"]
                    changed = True
                if not (camp.hiring_notes and camp.hiring_notes.strip()):
                    camp.hiring_notes = enrichment["hiring_notes"]
                    changed = True
                if not camp.evaluation_parameters:
                    camp.evaluation_parameters = enrichment["evaluation_parameters"]
                    changed = True
                if not camp.evaluation_rubric:
                    camp.evaluation_rubric = enrichment["evaluation_rubric"]
                    camp.rubric_status = enrichment["rubric_status"]
                    camp.rubric_version = enrichment["rubric_version"]
                    now = datetime.now(timezone.utc)
                    camp.rubric_generated_at = now
                    if enrichment["rubric_status"] == "approved":
                        camp.rubric_approved_at = now
                    changed = True
                if changed:
                    stats["campaigns_enriched"] += 1

            # Backfill missing evaluations for existing candidates
            existing_cands = db.query(Candidate).filter(Candidate.campaign_id == camp.id).all()
            existing_names = {c.name.strip().lower() for c in existing_cands}
            existing_emails = {c.email.strip().lower() for c in existing_cands}
            for ec in existing_cands:
                if _ensure_evaluation_for_completed_assessment(db, ec):
                    stats["evaluations_backfilled"] += 1

            # Add missing dummy candidates (skip duplicates by name or email)
            pool = CANDIDATE_POOLS.get(camp.title, [])
            for seed in pool:
                if seed["name"].strip().lower() in existing_names or seed["email"].strip().lower() in existing_emails:
                    continue
                cand = Candidate(
                    campaign_id=camp.id,
                    name=seed["name"],
                    email=seed["email"],
                    status="Completed",
                )
                db.add(cand)
                db.flush()

                assessment = Assessment(
                    candidate_id=cand.id,
                    assessment_round="Online Assessment",
                    assessment_source=camp.assessment_source or "ClearHire Coding Assessment",
                    status="Completed",
                    coding_score=seed["coding_score"],
                    mcq_score=seed["mcq_score"],
                    problem_solving_score=seed["problem_solving_score"],
                    communication_score=seed["communication_score"],
                    overall_score=seed["overall_score"],
                    duration_minutes=seed["duration_minutes"],
                    submitted_at=datetime.now(timezone.utc) - timedelta(days=2),
                )
                db.add(assessment)
                db.flush()

                _ensure_evaluation_for_completed_assessment(db, cand, seed)
                stats["candidates_added"] += 1
                existing_names.add(seed["name"].strip().lower())
                existing_emails.add(seed["email"].strip().lower())

                for iv in seed.get("interviews", []):
                    db.add(
                        Interview(
                            candidate_id=cand.id,
                            campaign_id=camp.id,
                            interview_type=iv["interview_type"],
                            interview_date=iv["interview_date"],
                            transcript=iv["transcript"],
                            status=iv["status"],
                            interview_analysis=iv["interview_analysis"],
                        )
                    )
                    stats["interviews_added"] += 1

            # Seed sample email history on campaigns with candidates (skip duplicate idempotency keys)
            if camp.title in {"SDE Internship", "Senior Software Engineer"}:
                stats["email_logs_added"] += _seed_email_history_for_campaign(db, company.id, recruiter.id, camp)

        db.commit()
        print(f"Seeded demo workspace '{company.name}' (id={company.id}, recruiter={recruiter.email}):")
        for key, value in stats.items():
            print(f"  - {key}: {value}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_workspace()
