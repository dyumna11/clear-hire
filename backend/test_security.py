"""Comprehensive security regression tests for ClearHire.

Uses stdlib unittest + an isolated in-memory SQLite database so no production
or local Postgres data is ever touched. AI calls are mocked to avoid external
API requests.

Run with:
    cd backend && venv/bin/python -m unittest test_security -v
"""
import hashlib
import io
import logging
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, engine as prod_engine, get_db
from app.core.logging_security import SensitiveDataLogFilter, redact_sensitive_text
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.main import app
from app.models.assessment import Assessment
from app.models.campaign import Campaign
from app.models.candidate import Candidate
from app.models.candidate_access_token import CandidateAccessToken
from app.models.company import Company
from app.models.evaluation import Evaluation
from app.models.external_assessment import ExternalAssessment
from app.models.interview import Interview
from app.models.recruiter import Recruiter


TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


class ClearHireSecurityTestCase(unittest.TestCase):
    def setUp(self) -> None:
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)
        rate_limiter.reset()
        app.dependency_overrides[get_db] = _override_get_db
        self.client = TestClient(app)

        db = TestingSessionLocal()
        try:
            comp_a = Company(name="Company A", industry="Software")
            comp_b = Company(name="Company B", industry="Fintech")
            db.add_all([comp_a, comp_b])
            db.commit()
            db.refresh(comp_a)
            db.refresh(comp_b)

            rec_a = Recruiter(
                company_id=comp_a.id,
                name="Recruiter A",
                email="reca@companya.test",
                password_hash=hash_password("StrongPassA!123"),
                role="recruiter",
            )
            rec_b = Recruiter(
                company_id=comp_b.id,
                name="Recruiter B",
                email="recb@companyb.test",
                password_hash=hash_password("StrongPassB!123"),
                role="recruiter",
            )
            db.add_all([rec_a, rec_b])
            db.commit()
            db.refresh(rec_a)
            db.refresh(rec_b)

            camp_a = Campaign(
                company_id=comp_a.id,
                title="A Backend Role",
                department="Engineering",
                assessment_source="External",
                status="Active",
                job_description="We need a Python backend engineer with FastAPI experience.",
                rubric_status="approved",
                rubric_version=1,
                evaluation_rubric={
                    "weights": {"technical": 50, "problem_solving": 30, "communication": 10, "projects": 10},
                    "minimum_scores": {"coding": 60, "overall": 60},
                    "mandatory_skills": ["Python"],
                    "preferred_skills": ["FastAPI"],
                    "evaluation_guidelines": "Focus on Python fundamentals.",
                },
            )
            camp_b = Campaign(
                company_id=comp_b.id,
                title="B Security Role",
                department="Security",
                assessment_source="External",
                status="Active",
                job_description="We need a security engineer focused on SQL injection defense.",
                rubric_status="approved",
                rubric_version=1,
                evaluation_rubric={
                    "weights": {"technical": 50, "problem_solving": 30, "communication": 10, "projects": 10},
                    "minimum_scores": {"coding": 60, "overall": 60},
                    "mandatory_skills": ["SQL"],
                    "preferred_skills": [],
                    "evaluation_guidelines": "Focus on SQL security.",
                },
            )
            db.add_all([camp_a, camp_b])
            db.commit()
            db.refresh(camp_a)
            db.refresh(camp_b)

            cand_a = Candidate(campaign_id=camp_a.id, name="Alice A", email="alice@a.test", status="Pending")
            cand_b = Candidate(campaign_id=camp_b.id, name="Bob B", email="bob@b.test", status="Pending")
            db.add_all([cand_a, cand_b])
            db.commit()
            db.refresh(cand_a)
            db.refresh(cand_b)

            assess_a = Assessment(
                candidate_id=cand_a.id,
                assessment_round="OA 1",
                assessment_source="External",
                status="Completed",
                coding_score=80,
                mcq_score=80,
                problem_solving_score=80,
                communication_score=80,
                overall_score=80,
                duration_minutes=45,
            )
            assess_b = Assessment(
                candidate_id=cand_b.id,
                assessment_round="OA B",
                assessment_source="External",
                status="Completed",
                coding_score=90,
                mcq_score=88,
                problem_solving_score=92,
                communication_score=84,
                overall_score=89,
                duration_minutes=50,
            )
            db.add_all([assess_a, assess_b])
            db.commit()
            db.refresh(assess_a)
            db.refresh(assess_b)

            ext_b = ExternalAssessment(
                assessment_id=assess_b.id,
                candidate_name="Bob B",
                assessment_name="OA B",
                overall_score=89,
                questions=[{"question": "SQLi defense", "skill": "SQL", "score": 90, "time_taken": 300, "tests_passed": 9, "tests_total": 10}],
            )
            eval_b = Evaluation(
                candidate_id=cand_b.id,
                assessment_id=assess_b.id,
                technical_rating=9.0,
                problem_solving_rating=9.0,
                communication_rating=8.0,
                strengths="Strong SQL fundamentals.",
                weaknesses="Minor indexing gaps.",
                recommendation="Strong Hire",
                reasoning="CONFIDENTIAL_RECRUITER_REASONING",
                confidence_score=95.0,
                match_percentage=91.0,
                mandatory_requirements_met=True,
                personalized_feedback="Great SQL performance.",
                suggested_topics=["Composite indexes"],
            )
            interview_a = Interview(
                candidate_id=cand_a.id,
                campaign_id=camp_a.id,
                transcript="Interviewer: Tell us about Python. Candidate: I build FastAPI services daily with comprehensive tests.",
                status="draft",
            )
            db.add_all([ext_b, eval_b, interview_a])
            db.commit()
            db.refresh(ext_b)
            db.refresh(interview_a)

            token_a = create_access_token({"sub": rec_a.email, "id": rec_a.id})
            token_b = create_access_token({"sub": rec_b.email, "id": rec_b.id})

            self.t = {
                "comp_a_id": comp_a.id,
                "comp_b_id": comp_b.id,
                "rec_a_id": rec_a.id,
                "rec_b_id": rec_b.id,
                "camp_a_id": camp_a.id,
                "camp_b_id": camp_b.id,
                "cand_a_id": cand_a.id,
                "cand_b_id": cand_b.id,
                "assess_a_id": assess_a.id,
                "assess_b_id": assess_b.id,
                "interview_a_id": interview_a.id,
                "headers_a": {"Authorization": f"Bearer {token_a}"},
                "headers_b": {"Authorization": f"Bearer {token_b}"},
            }
        finally:
            db.close()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        rate_limiter.reset()

    # 1. Cross-company isolation on integrations.py
    def test_recruiter_a_cannot_import_by_company_b_candidate_id(self) -> None:
        payload = {
            "candidate_id": self.t["cand_b_id"],
            "candidate_name": "Bob B",
            "assessment_name": "Injected OA",
            "overall_score": 10,
            "questions": [{"question": "Q1", "skill": "SQL", "score": 10, "time_taken": 60, "tests_passed": 1, "tests_total": 10}],
        }
        res = self.client.post("/integrations/assessment", json=payload, headers=self.t["headers_a"])
        self.assertEqual(res.status_code, 404)

        db = TestingSessionLocal()
        try:
            self.assertIsNone(db.query(Assessment).filter(Assessment.assessment_round == "Injected OA").first())
        finally:
            db.close()

    def test_recruiter_a_cannot_import_by_company_b_campaign_id(self) -> None:
        payload = {
            "campaign_id": self.t["camp_b_id"],
            "candidate_name": "Intruder",
            "candidate_email": "intruder@companya.test",
            "assessment_name": "Campaign Hijack",
            "overall_score": 99,
            "questions": [{"question": "Q1", "skill": "SQL", "score": 99, "time_taken": 60, "tests_passed": 10, "tests_total": 10}],
        }
        res = self.client.post("/integrations/assessment", json=payload, headers=self.t["headers_a"])
        self.assertEqual(res.status_code, 404)

        db = TestingSessionLocal()
        try:
            self.assertIsNone(db.query(Candidate).filter(Candidate.email == "intruder@companya.test").first())
        finally:
            db.close()

    def test_recruiter_a_cannot_read_company_b_external_assessment(self) -> None:
        res = self.client.get(
            f"/integrations/assessment/{self.t['assess_b_id']}",
            headers=self.t["headers_a"],
        )
        self.assertEqual(res.status_code, 404)

    def test_recruiter_a_cannot_generate_questions_for_company_b(self) -> None:
        with patch("app.api.v1.endpoints.integrations.generate_interview_questions") as mock_ai:
            res = self.client.post(
                f"/integrations/assessment/{self.t['assess_b_id']}/generate-questions",
                headers=self.t["headers_a"],
            )
            self.assertEqual(res.status_code, 404)
            mock_ai.assert_not_called()

    def test_recruiter_a_cannot_generate_report_for_company_b(self) -> None:
        with patch("app.api.v1.endpoints.integrations.generate_recruiter_report") as mock_ai:
            res = self.client.post(
                f"/integrations/assessment/{self.t['assess_b_id']}/generate-report",
                headers=self.t["headers_a"],
            )
            self.assertEqual(res.status_code, 404)
            mock_ai.assert_not_called()

    def test_recruiter_b_can_access_and_import_own_records(self) -> None:
        get_res = self.client.get(
            f"/integrations/assessment/{self.t['assess_b_id']}",
            headers=self.t["headers_b"],
        )
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["assessment_id"], self.t["assess_b_id"])

        payload = {
            "campaign_id": self.t["camp_b_id"],
            "candidate_name": "Valid B Candidate",
            "candidate_email": "valid@companyb.test",
            "assessment_name": "Valid External OA",
            "overall_score": 85,
            "questions": [{"question": "Q1", "skill": "SQL", "score": 85, "time_taken": 120, "tests_passed": 8, "tests_total": 10}],
        }
        post_res = self.client.post("/integrations/assessment", json=payload, headers=self.t["headers_b"])
        self.assertEqual(post_res.status_code, 200)
        self.assertEqual(post_res.json()["assessment_source"], "External")

    # 2. Invalid & expired JWT tokens
    def test_unauthenticated_and_invalid_and_expired_jwt(self) -> None:
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(self.client.get("/campaigns/").status_code, 401)
        self.assertEqual(self.client.get(f"/integrations/assessment/{self.t['assess_b_id']}").status_code, 401)

        self.assertEqual(
            self.client.get("/auth/me", headers={"Authorization": "Bearer not-a-real-jwt"}).status_code,
            401,
        )

        forged = jwt.encode(
            {"sub": "reca@companya.test", "id": self.t["rec_a_id"], "exp": datetime.now(timezone.utc) + timedelta(minutes=10)},
            "wrong-secret-key",
            algorithm=settings.ALGORITHM,
        )
        self.assertEqual(
            self.client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code,
            401,
        )

        expired = jwt.encode(
            {"sub": "reca@companya.test", "id": self.t["rec_a_id"], "exp": datetime.now(timezone.utc) - timedelta(minutes=5)},
            settings.SECRET_KEY,
            algorithm=settings.ALGORITHM,
        )
        self.assertEqual(
            self.client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code,
            401,
        )

    # 3. Candidate portal token security & Referrer-Policy
    def test_candidate_token_hashed_safe_and_headers_set(self) -> None:
        gen = self.client.post(
            f"/assessments/{self.t['assess_b_id']}/feedback-token",
            headers=self.t["headers_b"],
        )
        self.assertEqual(gen.status_code, 200)
        raw_token = gen.json()["token"]

        db = TestingSessionLocal()
        try:
            stored = db.query(CandidateAccessToken).filter(
                CandidateAccessToken.assessment_id == self.t["assess_b_id"]
            ).first()
            self.assertIsNotNone(stored)
            self.assertNotEqual(stored.token_hash, raw_token)
            self.assertEqual(stored.token_hash, hashlib.sha256(raw_token.encode("utf-8")).hexdigest())
        finally:
            db.close()

        res = self.client.get(
            f"/candidate/assessments/{self.t['assess_b_id']}/feedback?token={raw_token}"
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("referrer-policy"), "no-referrer")
        self.assertEqual(res.headers.get("cache-control"), "no-store")
        self.assertEqual(res.headers.get("x-content-type-options"), "nosniff")
        body = res.json()
        self.assertNotIn("reasoning", body)
        self.assertNotIn("recommendation", body)
        self.assertNotIn("confidence_score", body)
        self.assertNotIn("CONFIDENTIAL_RECRUITER_REASONING", res.text)

        # Invalid & cross-assessment token rejected
        self.assertEqual(
            self.client.get(f"/candidate/assessments/{self.t['assess_b_id']}/feedback?token=bogus").status_code,
            401,
        )
        self.assertEqual(
            self.client.get(f"/candidate/assessments/{self.t['assess_a_id']}/feedback?token={raw_token}").status_code,
            403,
        )

        # Expired token rejected
        db = TestingSessionLocal()
        try:
            stored = db.query(CandidateAccessToken).first()
            stored.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            db.commit()
        finally:
            db.close()

        self.assertEqual(
            self.client.get(f"/candidate/assessments/{self.t['assess_b_id']}/feedback?token={raw_token}").status_code,
            401,
        )

    # 4. Demo auth hardening & idempotency
    def test_demo_auth_no_hardcoded_password_and_isolated(self) -> None:
        with patch.object(settings, "DEMO_RECRUITER_PASSWORD", None):
            res = self.client.post("/auth/demo-login")
            self.assertEqual(res.status_code, 200)
            demo_token = res.json()["access_token"]

        db = TestingSessionLocal()
        try:
            demo_rec = db.query(Recruiter).filter(Recruiter.email == settings.DEMO_RECRUITER_EMAIL).first()
            self.assertIsNotNone(demo_rec)
            self.assertFalse(verify_password("password123", demo_rec.password_hash))
            self.assertNotIn(demo_rec.company_id, {self.t["comp_a_id"], self.t["comp_b_id"]})
        finally:
            db.close()

        # Demo recruiter cannot access real customer Company B records
        cross_res = self.client.get(
            f"/integrations/assessment/{self.t['assess_b_id']}",
            headers={"Authorization": f"Bearer {demo_token}"},
        )
        self.assertEqual(cross_res.status_code, 404)

        demo_campaigns = self.client.get(
            "/campaigns/",
            headers={"Authorization": f"Bearer {demo_token}"},
        )
        self.assertEqual(demo_campaigns.status_code, 200)
        titles = [c["title"] for c in demo_campaigns.json()]
        self.assertEqual(titles, ["SDE Internship"])

    def test_demo_login_repeated_reuses_existing_workspace(self) -> None:
        first = self.client.post("/auth/demo-login")
        second = self.client.post("/auth/demo-login")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)

        db = TestingSessionLocal()
        try:
            demo_companies = db.query(Company).filter(Company.name == settings.DEMO_COMPANY_NAME).all()
            demo_recruiters = db.query(Recruiter).filter(Recruiter.email == settings.DEMO_RECRUITER_EMAIL).all()
            self.assertEqual(len(demo_companies), 1)
            self.assertEqual(len(demo_recruiters), 1)
            demo_campaigns = db.query(Campaign).filter(Campaign.company_id == demo_companies[0].id).all()
            self.assertEqual(len(demo_campaigns), 1)
        finally:
            db.close()

    def test_demo_login_reuses_legacy_seeded_demo_workspace(self) -> None:
        db = TestingSessionLocal()
        try:
            legacy_company = Company(name="OpenAI", industry="Technology", website="https://openai.com")
            db.add(legacy_company)
            db.flush()
            legacy_rec = Recruiter(
                company_id=legacy_company.id,
                name="Alice Bob",
                email=settings.DEMO_RECRUITER_EMAIL,
                password_hash=hash_password("legacy-random-hash"),
                role="recruiter",
            )
            db.add(legacy_rec)
            db.flush()
            legacy_camp = Campaign(
                company_id=legacy_company.id,
                title="SDE Internship",
                department="Engineering",
                assessment_source="ClearHire Coding Assessment",
                status="Active",
                hiring_notes="Seeded demo campaign.",
                rubric_status="approved",
                rubric_version=1,
            )
            db.add(legacy_camp)
            db.flush()
            # Existing single Alice Johnson candidate under old email
            db.add(
                Candidate(
                    campaign_id=legacy_camp.id,
                    name="Alice Johnson",
                    email="alice@example.com",
                    status="Completed",
                )
            )
            db.commit()
            legacy_company_id = legacy_company.id
            legacy_camp_id = legacy_camp.id
            legacy_rec_id = legacy_rec.id
        finally:
            db.close()

        res = self.client.post("/auth/demo-login")
        self.assertEqual(res.status_code, 200)
        demo_token = res.json()["access_token"]

        me_res = self.client.get("/auth/me", headers={"Authorization": f"Bearer {demo_token}"})
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["id"], legacy_rec_id)
        self.assertEqual(me_res.json()["company_id"], legacy_company_id)

        db = TestingSessionLocal()
        try:
            # Must NOT create an orphan ClearHire Demo company or duplicate campaign
            self.assertIsNone(db.query(Company).filter(Company.name == settings.DEMO_COMPANY_NAME).first())
            self.assertEqual(db.query(Campaign).filter(Campaign.company_id == legacy_company_id).count(), 1)
            # Backfills the 4 missing demo candidates WITHOUT duplicating Alice Johnson
            cands = db.query(Candidate).filter(Candidate.campaign_id == legacy_camp_id).all()
            self.assertEqual(len(cands), 5)
            alice_count = sum(1 for c in cands if c.name == "Alice Johnson")
            self.assertEqual(alice_count, 1)
            # Seeds sample multi-round interview transcripts (2 for Alice, 2 for Marcus)
            demo_interviews = db.query(Interview).filter(Interview.campaign_id == legacy_camp_id).all()
            self.assertEqual(len(demo_interviews), 4)
        finally:
            db.close()

        # Calling demo-login again does NOT duplicate interviews
        self.assertEqual(self.client.post("/auth/demo-login").status_code, 200)
        db = TestingSessionLocal()
        try:
            self.assertEqual(db.query(Interview).filter(Interview.campaign_id == legacy_camp_id).count(), 4)
        finally:
            db.close()

    # 7. Bulk assessment import & candidate comparison (including tenant isolation)
    def test_bulk_import_and_comparison_with_tenant_isolation(self) -> None:
        csv_data = (
            "name,email,coding_score,mcq_score,problem_solving_score,communication_score,overall_score,assessment_round\n"
            "Elena Rostova,elena@example.com,92,86,90,88,89,Online Assessment\n"
            "Devon Brooks,devon@example.com,74,78,76,82,78,Online Assessment\n"
            "Bad Row,not-an-email,50,50,50,50,50,Online Assessment\n"
        )

        # Recruiter A cannot import into Company B's campaign
        cross_import = self.client.post(
            f"/campaigns/{self.t['camp_b_id']}/import-assessments",
            files={"file": ("scores.csv", csv_data.encode("utf-8"), "text/csv")},
            headers=self.t["headers_a"],
        )
        self.assertEqual(cross_import.status_code, 404)

        # Recruiter A cannot read Company B's comparison
        cross_comp = self.client.get(
            f"/campaigns/{self.t['camp_b_id']}/comparison",
            headers=self.t["headers_a"],
        )
        self.assertEqual(cross_comp.status_code, 404)

        # Recruiter A imports CSV into own campaign
        imp1 = self.client.post(
            f"/campaigns/{self.t['camp_a_id']}/import-assessments",
            files={"file": ("scores.csv", csv_data.encode("utf-8"), "text/csv")},
            headers=self.t["headers_a"],
        )
        self.assertEqual(imp1.status_code, 200)
        body1 = imp1.json()
        self.assertEqual(body1["imported_candidates"], 2)
        self.assertEqual(body1["created_assessments"], 2)
        self.assertEqual(body1["updated_assessments"], 0)
        self.assertEqual(body1["skipped_rows"], 1)

        # Re-importing the exact same CSV updates instead of duplicating
        imp2 = self.client.post(
            f"/campaigns/{self.t['camp_a_id']}/import-assessments",
            files={"file": ("scores.csv", csv_data.encode("utf-8"), "text/csv")},
            headers=self.t["headers_a"],
        )
        self.assertEqual(imp2.status_code, 200)
        body2 = imp2.json()
        self.assertEqual(body2["imported_candidates"], 0)
        self.assertEqual(body2["created_assessments"], 0)
        self.assertEqual(body2["updated_assessments"], 2)

        # Comparison ranks all 3 candidates in Company A's campaign (Elena #1, Alice A #2, Devon #3)
        comp = self.client.get(
            f"/campaigns/{self.t['camp_a_id']}/comparison",
            headers=self.t["headers_a"],
        )
        self.assertEqual(comp.status_code, 200)
        data = comp.json()
        self.assertEqual(data["summary"]["total_candidates"], 3)
        self.assertEqual(data["summary"]["top_candidate_name"], "Elena Rostova")
        self.assertEqual([c["name"] for c in data["candidates"]], ["Elena Rostova", "Alice A", "Devon Brooks"])
        self.assertEqual([c["rank"] for c in data["candidates"]], [1, 2, 3])
        self.assertEqual(data["summary"]["meets_threshold_count"], 3)

        # Reject unsupported extension
        bad_ext = self.client.post(
            f"/campaigns/{self.t['camp_a_id']}/import-assessments",
            files={"file": ("malware.exe", b"nope", "application/octet-stream")},
            headers=self.t["headers_a"],
        )
        self.assertEqual(bad_ext.status_code, 400)

    # 8. Multi-round interview transcripts, limits, editing, deletion, summary & isolation
    def test_multi_round_interviews_limits_and_summary(self) -> None:
        # Already 1 draft interview exists on cand_a from setUp
        cand_a_id = self.t["cand_a_id"]
        headers_a = self.t["headers_a"]
        headers_b = self.t["headers_b"]

        # Reject invalid interview type
        bad_type = self.client.post(
            "/interviews/",
            json={"candidate_id": cand_a_id, "interview_type": "Invalid Round", "transcript": "A" * 30},
            headers=headers_a,
        )
        self.assertIn(bad_type.status_code, {400, 422})

        # Reject > 50,000 char transcript
        too_long = self.client.post(
            "/interviews/",
            json={"candidate_id": cand_a_id, "interview_type": "HR Screening", "transcript": "A" * 50001},
            headers=headers_a,
        )
        self.assertIn(too_long.status_code, {400, 422})

        # Cross-company cannot create, list, summary, read, edit, delete, or analyze cand_a's interviews
        self.assertEqual(
            self.client.post(
                "/interviews/",
                json={"candidate_id": cand_a_id, "interview_type": "HR Screening", "transcript": "Cross company attempt"},
                headers=headers_b,
            ).status_code,
            404,
        )
        self.assertEqual(self.client.get(f"/interviews/candidate/{cand_a_id}", headers=headers_b).status_code, 404)
        self.assertEqual(self.client.get(f"/interviews/candidate/{cand_a_id}/summary", headers=headers_b).status_code, 404)
        self.assertEqual(self.client.get(f"/interviews/{self.t['interview_a_id']}", headers=headers_b).status_code, 404)
        self.assertEqual(
            self.client.put(
                f"/interviews/{self.t['interview_a_id']}",
                json={"interview_type": "Behavioural"},
                headers=headers_b,
            ).status_code,
            404,
        )
        self.assertEqual(self.client.delete(f"/interviews/{self.t['interview_a_id']}", headers=headers_b).status_code, 404)

        # Add 4 more rounds (total becomes 5: existing + HR Screening + Technical Round 1 + System Design + Behavioural)
        created_ids = [self.t["interview_a_id"]]
        rounds = [
            ("HR Screening", "2026-12-01", "Interviewer: Why this role? Candidate: Excited about ClearHire."),
            ("Technical Round 1", "2026-12-03", "Interviewer: Explain hash maps. Candidate: O(1) average lookup."),
            ("System Design", "2026-12-05", "Interviewer: Design a queue. Candidate: Kafka + partitioned consumers."),
            ("Behavioural", "2026-12-07", "Interviewer: Conflict example? Candidate: Aligned team via metrics."),
        ]
        for r_type, r_date, r_text in rounds:
            res = self.client.post(
                "/interviews/",
                json={
                    "candidate_id": cand_a_id,
                    "interview_type": r_type,
                    "interview_date": r_date,
                    "transcript": r_text,
                },
                headers=headers_a,
            )
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["interview_type"], r_type)
            self.assertEqual(res.json()["interview_date"], r_date)
            created_ids.append(res.json()["id"])

        # 6th transcript must be rejected with 400
        sixth = self.client.post(
            "/interviews/",
            json={"candidate_id": cand_a_id, "interview_type": "Other", "transcript": "Sixth round should fail."},
            headers=headers_a,
        )
        self.assertEqual(sixth.status_code, 400)

        # Independently evaluate HR Screening (55/100) and System Design (90/100)
        hr_id = created_ids[1]
        sd_id = created_ids[3]
        hr_analysis = {
            "technical_rating": 5, "problem_solving_rating": 5, "communication_rating": 7, "role_fit_rating": 6,
            "overall_interview_score": 55, "summary": "HR screening ok", "strengths": ["Polite"],
            "areas_to_improve": ["Depth"], "skills_demonstrated": [], "skills_not_demonstrated": ["Python"],
            "evidence": [], "concerns": [], "follow_up_questions": [],
        }
        sd_analysis = {
            "technical_rating": 9, "problem_solving_rating": 9, "communication_rating": 9, "role_fit_rating": 9,
            "overall_interview_score": 90, "summary": "Strong design", "strengths": ["Scalability"],
            "areas_to_improve": [], "skills_demonstrated": ["System Design"], "skills_not_demonstrated": [],
            "evidence": [], "concerns": [], "follow_up_questions": [],
        }
        with patch("app.services.interview_service.generate_interview_analysis", return_value=hr_analysis):
            self.assertEqual(self.client.post(f"/interviews/{hr_id}/analyze", headers=headers_a).status_code, 200)
        with patch("app.services.interview_service.generate_interview_analysis", return_value=sd_analysis):
            self.assertEqual(self.client.post(f"/interviews/{sd_id}/analyze", headers=headers_a).status_code, 200)

        # Verify HR evaluation was NOT overwritten when System Design was analyzed
        hr_after = self.client.get(f"/interviews/{hr_id}", headers=headers_a).json()
        self.assertEqual(hr_after["interview_analysis"]["overall_interview_score"], 55)

        # Editing metadata only preserves evaluation
        meta_edit = self.client.put(
            f"/interviews/{sd_id}",
            json={"interview_date": "2026-12-06"},
            headers=headers_a,
        )
        self.assertEqual(meta_edit.status_code, 200)
        self.assertEqual(meta_edit.json()["status"], "analyzed")
        self.assertEqual(meta_edit.json()["interview_date"], "2026-12-06")

        # Verify non-blind weighted summary & pending round flags
        summary = self.client.get(f"/interviews/candidate/{cand_a_id}/summary", headers=headers_a).json()
        self.assertEqual(summary["total_count"], 5)
        self.assertEqual(summary["remaining_slots"], 0)
        self.assertEqual(summary["evaluated_count"], 2)
        self.assertEqual(summary["pending_count"], 3)
        overall = summary["overall_assessment"]
        self.assertTrue(overall["has_pending_rounds"])
        # System Design weight (1.5) > HR weight (0.7), so weighted score > naive average (72.5)
        self.assertGreater(overall["weighted_score"], 73)
        self.assertEqual(overall["consistency"], "Divergent")
        self.assertTrue(any("divergence" in c.lower() for c in overall["concerns"]))
        self.assertTrue(any("pending" in c.lower() for c in overall["concerns"]))

        # Editing transcript content resets status to draft and clears stale analysis
        text_edit = self.client.put(
            f"/interviews/{hr_id}",
            json={"transcript": "Updated HR transcript content with new notes."},
            headers=headers_a,
        )
        self.assertEqual(text_edit.status_code, 200)
        self.assertEqual(text_edit.json()["status"], "draft")
        self.assertIsNone(text_edit.json()["interview_analysis"])

        # Deleting a round frees up a slot so a new round can be added
        self.assertEqual(self.client.delete(f"/interviews/{created_ids[4]}", headers=headers_a).status_code, 200)
        replacement = self.client.post(
            "/interviews/",
            json={"candidate_id": cand_a_id, "interview_type": "Technical Round 2", "transcript": "Replacement round notes."},
            headers=headers_a,
        )
        self.assertEqual(replacement.status_code, 200)

    def test_parse_interview_document_formats(self) -> None:
        headers_a = self.t["headers_a"]

        # Unauthenticated blocked
        self.assertEqual(
            self.client.post(
                "/interviews/parse-document",
                files={"file": ("notes.txt", b"Interviewer: Hello there", "text/plain")},
            ).status_code,
            401,
        )

        # Plain text (.txt)
        txt_res = self.client.post(
            "/interviews/parse-document",
            files={"file": ("round1.txt", b"Interviewer: Hi!\nCandidate: Ready to discuss Python.", "text/plain")},
            headers=headers_a,
        )
        self.assertEqual(txt_res.status_code, 200)
        self.assertIn("discuss Python", txt_res.json()["transcript"])

        # WebVTT caption cleanup (.vtt)
        vtt_bytes = (
            "WEBVTT\n\n"
            "1\n"
            "00:00:01.000 --> 00:00:04.000\n"
            "Interviewer: Tell us about indexing.\n\n"
            "2\n"
            "00:00:05.000 --> 00:00:09.000\n"
            "Candidate: Composite B-tree indexes reduce scans.\n"
        ).encode("utf-8")
        vtt_res = self.client.post(
            "/interviews/parse-document",
            files={"file": ("zoom.vtt", vtt_bytes, "text/vtt")},
            headers=headers_a,
        )
        self.assertEqual(vtt_res.status_code, 200)
        self.assertNotIn("WEBVTT", vtt_res.json()["transcript"])
        self.assertNotIn("-->", vtt_res.json()["transcript"])
        self.assertIn("Composite B-tree indexes", vtt_res.json()["transcript"])

        # Microsoft Word (.docx)
        docx_buf = io.BytesIO()
        doc_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body>'
            '<w:p><w:r><w:t>Interviewer: Explain caching strategies.</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Candidate: Write-through with short TTLs.</w:t></w:r></w:p>'
            '</w:body></w:document>'
        )
        with zipfile.ZipFile(docx_buf, "w") as zf:
            zf.writestr("word/document.xml", doc_xml)
        docx_res = self.client.post(
            "/interviews/parse-document",
            files={"file": ("interview.docx", docx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            headers=headers_a,
        )
        self.assertEqual(docx_res.status_code, 200)
        self.assertIn("Write-through with short TTLs.", docx_res.json()["transcript"])

        # Over-length document truncated cleanly to 50,000 chars
        long_res = self.client.post(
            "/interviews/parse-document",
            files={"file": ("huge.txt", b"X" * 52000, "text/plain")},
            headers=headers_a,
        )
        self.assertEqual(long_res.status_code, 200)
        self.assertTrue(long_res.json()["truncated"])
        self.assertEqual(long_res.json()["character_count"], 50000)

        # Unsupported file rejected
        bad_res = self.client.post(
            "/interviews/parse-document",
            files={"file": ("script.exe", b"binary", "application/octet-stream")},
            headers=headers_a,
        )
        self.assertEqual(bad_res.status_code, 400)

    def test_demo_login_rejects_conflict_with_real_account_without_modifying_it(self) -> None:
        db = TestingSessionLocal()
        try:
            real_company = Company(name="Real Customer Corp", industry="Finance")
            db.add(real_company)
            db.flush()
            real_rec = Recruiter(
                company_id=real_company.id,
                name="Real Alice",
                email=settings.DEMO_RECRUITER_EMAIL,
                password_hash=hash_password("RealCustomerPass!99"),
                role="recruiter",
            )
            db.add(real_rec)
            db.commit()
            real_company_id = real_company.id
            real_rec_id = real_rec.id
        finally:
            db.close()

        res = self.client.post("/auth/demo-login")
        self.assertEqual(res.status_code, 403)
        self.assertIn("non-demo workspace", res.json()["detail"].lower())

        db = TestingSessionLocal()
        try:
            # Must NOT create an orphan demo company or modify the real recruiter/company
            self.assertIsNone(db.query(Company).filter(Company.name == settings.DEMO_COMPANY_NAME).first())
            still_real = db.query(Recruiter).filter(Recruiter.id == real_rec_id).first()
            self.assertIsNotNone(still_real)
            self.assertEqual(still_real.company_id, real_company_id)
            self.assertEqual(still_real.name, "Real Alice")
            self.assertTrue(verify_password("RealCustomerPass!99", still_real.password_hash))
        finally:
            db.close()

    def test_demo_login_concurrent_requests_create_single_workspace(self) -> None:
        def call_demo(_: int):
            local_client = TestClient(app)
            return local_client.post("/auth/demo-login")

        with ThreadPoolExecutor(max_workers=5) as pool:
            responses = list(pool.map(call_demo, range(5)))

        self.assertTrue(all(r.status_code == 200 for r in responses))
        self.assertTrue(all("access_token" in r.json() for r in responses))

        db = TestingSessionLocal()
        try:
            self.assertEqual(db.query(Company).filter(Company.name == settings.DEMO_COMPANY_NAME).count(), 1)
            self.assertEqual(db.query(Recruiter).filter(Recruiter.email == settings.DEMO_RECRUITER_EMAIL).count(), 1)
            demo_company = db.query(Company).filter(Company.name == settings.DEMO_COMPANY_NAME).first()
            self.assertEqual(db.query(Campaign).filter(Campaign.company_id == demo_company.id).count(), 1)
        finally:
            db.close()

    def test_demo_login_disabled_returns_403(self) -> None:
        with patch.object(settings, "DEMO_LOGIN_ENABLED", False):
            self.assertEqual(self.client.post("/auth/demo-login").status_code, 403)

    # 5. CORS & logging hygiene
    def test_cors_explicit_origins_only(self) -> None:
        self.assertNotIn("*", settings.cors_origins_list)
        allowed = self.client.options(
            "/auth/login",
            headers={
                "Origin": "https://clear-hire-pied.vercel.app",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.headers.get("access-control-allow-origin"), "https://clear-hire-pied.vercel.app")

        blocked = self.client.options(
            "/auth/login",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(blocked.status_code, 400)
        self.assertIsNone(blocked.headers.get("access-control-allow-origin"))

    def test_sqlalchemy_echo_disabled_and_log_redaction(self) -> None:
        self.assertFalse(prod_engine.echo)
        sample = "GET /candidate/feedback?token=super_secret_tok Authorization: Bearer eyJabc.def.ghi password=mysecret"
        sanitized = redact_sensitive_text(sample)
        self.assertNotIn("super_secret_tok", sanitized)
        self.assertNotIn("eyJabc.def.ghi", sanitized)
        self.assertNotIn("mysecret", sanitized)
        self.assertIn("token=[REDACTED]", sanitized)
        self.assertIn("Bearer [REDACTED]", sanitized)

        filt = SensitiveDataLogFilter()
        record = logging.LogRecord("test", logging.INFO, "", 1, sample, (), None)
        self.assertTrue(filt.filter(record))
        self.assertNotIn("super_secret_tok", record.getMessage())

    # 6. Rate limiting
    def test_auth_endpoints_rate_limited(self) -> None:
        for _ in range(settings.AUTH_RATE_LIMIT_PER_MINUTE):
            self.assertEqual(
                self.client.post("/auth/login", data={"username": "noone@example.com", "password": "bad"}).status_code,
                401,
            )
        blocked = self.client.post("/auth/login", data={"username": "noone@example.com", "password": "bad"})
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("retry-after", blocked.headers)

        rate_limiter.reset()
        for i in range(settings.REGISTER_RATE_LIMIT_PER_MINUTE):
            res = self.client.post(
                "/auth/register",
                json={
                    "company_name": f"Co {i}",
                    "company_industry": "Tech",
                    "name": f"User {i}",
                    "email": f"u{i}@example.com",
                    "password": "StrongPassword!123",
                },
            )
            self.assertEqual(res.status_code, 200)
        self.assertEqual(
            self.client.post(
                "/auth/register",
                json={
                    "company_name": "Extra",
                    "company_industry": "Tech",
                    "name": "Extra",
                    "email": "extra@example.com",
                    "password": "StrongPassword!123",
                },
            ).status_code,
            429,
        )

        rate_limiter.reset()
        for _ in range(settings.DEMO_LOGIN_RATE_LIMIT_PER_MINUTE):
            self.assertEqual(self.client.post("/auth/demo-login").status_code, 200)
        self.assertEqual(self.client.post("/auth/demo-login").status_code, 429)

    def test_ai_endpoints_rate_limited(self) -> None:
        with patch("app.api.v1.endpoints.integrations.generate_interview_questions", return_value={"questions": []}):
            for _ in range(settings.AI_RATE_LIMIT_PER_MINUTE):
                self.assertEqual(
                    self.client.post(
                        f"/integrations/assessment/{self.t['assess_b_id']}/generate-questions",
                        headers=self.t["headers_b"],
                    ).status_code,
                    200,
                )
            self.assertEqual(
                self.client.post(
                    f"/integrations/assessment/{self.t['assess_b_id']}/generate-questions",
                    headers=self.t["headers_b"],
                ).status_code,
                429,
            )

        rate_limiter.reset()
        with patch("app.api.v1.endpoints.integrations.generate_recruiter_report", return_value={"overall_recommendation": "Proceed"}):
            for _ in range(settings.AI_RATE_LIMIT_PER_MINUTE):
                self.assertEqual(
                    self.client.post(
                        f"/integrations/assessment/{self.t['assess_b_id']}/generate-report",
                        headers=self.t["headers_b"],
                    ).status_code,
                    200,
                )
            self.assertEqual(
                self.client.post(
                    f"/integrations/assessment/{self.t['assess_b_id']}/generate-report",
                    headers=self.t["headers_b"],
                ).status_code,
                429,
            )

        rate_limiter.reset()
        fake_analysis = {
            "technical_rating": 8,
            "problem_solving_rating": 8,
            "communication_rating": 8,
            "role_fit_rating": 8,
            "interview_score": 80,
            "summary": "Good",
            "strengths": ["Clear"],
            "areas_to_improve": [],
            "skills_demonstrated": ["Python"],
            "skills_not_demonstrated": [],
            "evidence": [],
            "follow_up_questions": [],
        }
        with patch("app.services.interview_service.generate_interview_analysis", return_value=fake_analysis):
            for _ in range(settings.AI_RATE_LIMIT_PER_MINUTE):
                self.assertEqual(
                    self.client.post(
                        f"/interviews/{self.t['interview_a_id']}/analyze",
                        headers=self.t["headers_a"],
                    ).status_code,
                    200,
                )
            self.assertEqual(
                self.client.post(
                    f"/interviews/{self.t['interview_a_id']}/analyze",
                    headers=self.t["headers_a"],
                ).status_code,
                429,
            )

        rate_limiter.reset()
        fake_rubric = {
            "weights": {"technical": 40, "problem_solving": 30, "communication": 15, "projects": 15},
            "minimum_scores": {"coding": 70, "overall": 70},
            "mandatory_skills": ["Python"],
            "preferred_skills": ["FastAPI"],
            "evaluation_guidelines": "Focus on Python.",
        }
        with patch("app.services.campaign_service.generate_rubric_jd_only", return_value=fake_rubric):
            for _ in range(settings.AI_RATE_LIMIT_PER_MINUTE):
                self.assertEqual(
                    self.client.post(
                        f"/campaigns/{self.t['camp_a_id']}/generate-rubric",
                        headers=self.t["headers_a"],
                    ).status_code,
                    200,
                )
            self.assertEqual(
                self.client.post(
                    f"/campaigns/{self.t['camp_a_id']}/generate-rubric",
                    headers=self.t["headers_a"],
                ).status_code,
                429,
            )


if __name__ == "__main__":
    unittest.main()
