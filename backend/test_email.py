"""Mocked SMTP tests for ClearHire Candidate Email Communications.

Uses an isolated in-memory SQLite database and mocked BrevoSMTPProvider so zero
real emails are ever sent during automated testing.

Run with:
    cd backend && venv/bin/python -m unittest test_email -v
"""
import smtplib
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.rate_limit import rate_limiter
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.assessment import Assessment
from app.models.campaign import Campaign
from app.models.candidate import Candidate
from app.models.company import Company
from app.models.email_log import EmailLog
from app.models.recruiter import Recruiter
from app.services.email_provider import BrevoSMTPProvider, EmailMessage, EmailSendResult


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


class ClearHireEmailTestCase(unittest.TestCase):
    def setUp(self) -> None:
        Base.metadata.drop_all(bind=TEST_ENGINE)
        Base.metadata.create_all(bind=TEST_ENGINE)
        rate_limiter.reset()
        app.dependency_overrides[get_db] = _override_get_db
        self.client = TestClient(app)

        db = TestingSessionLocal()
        try:
            comp_a = Company(name="Acme Hire", industry="Software")
            comp_b = Company(name="Beta Corp", industry="Finance")
            db.add_all([comp_a, comp_b])
            db.flush()

            rec_a = Recruiter(
                company_id=comp_a.id,
                name="Alice Recruiter",
                email="alice.rec@example.com",
                password_hash=hash_password("PassA!12345"),
                role="recruiter",
            )
            rec_b = Recruiter(
                company_id=comp_b.id,
                name="Bob Recruiter",
                email="bob.rec@example.com",
                password_hash=hash_password("PassB!12345"),
                role="recruiter",
            )
            db.add_all([rec_a, rec_b])
            db.flush()

            camp_a = Campaign(
                company_id=comp_a.id,
                title="Backend Engineer",
                department="Engineering",
                assessment_source="ClearHire",
                status="Active",
            )
            camp_b = Campaign(
                company_id=comp_b.id,
                title="Risk Analyst",
                department="Risk",
                assessment_source="ClearHire",
                status="Active",
            )
            db.add_all([camp_a, camp_b])
            db.flush()

            cand_1 = Candidate(campaign_id=camp_a.id, name="Priya Nair", email="priya@example.com", status="Completed")
            cand_2 = Candidate(campaign_id=camp_a.id, name="Marcus Chen", email="marcus@example.com", status="Completed")
            cand_3_bad = Candidate(campaign_id=camp_a.id, name="No Email", email="invalid-email", status="Pending")
            cand_b = Candidate(campaign_id=camp_b.id, name="Other Tenant", email="other@example.com", status="Completed")
            db.add_all([cand_1, cand_2, cand_3_bad, cand_b])
            db.flush()

            assess_1 = Assessment(candidate_id=cand_1.id, assessment_round="OA", assessment_source="ClearHire", status="Completed", overall_score=88)
            assess_2 = Assessment(candidate_id=cand_2.id, assessment_round="OA", assessment_source="ClearHire", status="Completed", overall_score=91)
            assess_b = Assessment(candidate_id=cand_b.id, assessment_round="OA", assessment_source="ClearHire", status="Completed", overall_score=80)
            db.add_all([assess_1, assess_2, assess_b])
            db.commit()

            token_a = create_access_token({"sub": rec_a.email, "id": rec_a.id})
            token_b = create_access_token({"sub": rec_b.email, "id": rec_b.id})

            self.t = {
                "camp_a_id": camp_a.id,
                "camp_b_id": camp_b.id,
                "cand_1_id": cand_1.id,
                "cand_2_id": cand_2.id,
                "cand_3_bad_id": cand_3_bad.id,
                "cand_b_id": cand_b.id,
                "headers_a": {"Authorization": f"Bearer {token_a}"},
                "headers_b": {"Authorization": f"Bearer {token_b}"},
            }
        finally:
            db.close()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        rate_limiter.reset()

    def test_individual_send_reuses_link_and_hides_raw_token_and_prevents_duplicates(self) -> None:
        sent_messages: list[EmailMessage] = []

        class FakeProvider:
            def send(self, msg: EmailMessage) -> EmailSendResult:
                sent_messages.append(msg)
                return EmailSendResult(success=True, provider="smtp", provider_message_id="<msg-1@example.com>")

        # Copy link first to mint active token
        link_res = self.client.post(f"/candidates/{self.t['cand_1_id']}/assessment-link", headers=self.t["headers_a"])
        self.assertEqual(link_res.status_code, 200)
        original_url = link_res.json()["assessment_url"]

        # Second copy reuses exact same link (never breaks emailed link)
        link_res_2 = self.client.post(f"/candidates/{self.t['cand_1_id']}/assessment-link", headers=self.t["headers_a"])
        self.assertEqual(link_res_2.json()["assessment_url"], original_url)
        self.assertTrue(link_res_2.json()["reused"])

        # Explicit recruiter approval required
        unapproved = self.client.post(
            "/emails/send",
            json={
                "candidate_id": self.t["cand_1_id"],
                "template_type": "assessment_invitation",
                "subject": "Invite {{job_title}}",
                "body": "Hi {{candidate_name}}, link: {{assessment_link}}",
                "recruiter_approved": False,
            },
            headers=self.t["headers_a"],
        )
        self.assertEqual(unapproved.status_code, 400)

        # Approved send delivers candidate-specific URL and marks status='sent' (NOT 'delivered')
        with patch("app.services.email_service.get_email_provider", return_value=FakeProvider()):
            res = self.client.post(
                "/emails/send",
                json={
                    "candidate_id": self.t["cand_1_id"],
                    "template_type": "assessment_invitation",
                    "subject": "{{company_name}} — {{job_title}}",
                    "body": "Hi {{candidate_name}}, link: {{assessment_link}}",
                    "recruiter_approved": True,
                },
                headers=self.t["headers_a"],
            )
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["status"], "sent")
            self.assertEqual(data["provider_message_id"], "<msg-1@example.com>")
            self.assertEqual(len(sent_messages), 1)
            self.assertIn(original_url, sent_messages[0].body_text)
            self.assertEqual(sent_messages[0].to_email, "priya@example.com")

            # Duplicate send within 60s blocked
            dup = self.client.post(
                "/emails/send",
                json={
                    "candidate_id": self.t["cand_1_id"],
                    "template_type": "assessment_invitation",
                    "subject": "{{company_name}} — {{job_title}}",
                    "body": "Hi {{candidate_name}}, link: {{assessment_link}}",
                    "recruiter_approved": True,
                },
                headers=self.t["headers_a"],
            )
            self.assertEqual(dup.status_code, 409)

        # Raw token must NOT be persisted in email_logs.body_text
        db = TestingSessionLocal()
        try:
            log = db.query(EmailLog).first()
            self.assertIsNotNone(log)
            self.assertNotIn("?token=", log.body_text)
            self.assertIn("[Candidate Portal Link]", log.body_text)
        finally:
            db.close()

    def test_bulk_recipients_bulk_send_partial_failure_and_retry_failed_only(self) -> None:
        # Recipient review identifies invalid email and hides raw tokens
        rec_res = self.client.get(
            f"/campaigns/{self.t['camp_a_id']}/email-recipients",
            headers=self.t["headers_a"],
        )
        self.assertEqual(rec_res.status_code, 200)
        body = rec_res.json()
        self.assertEqual(body["total_candidates"], 3)
        self.assertEqual(body["eligible_count"], 2)
        self.assertEqual(body["invalid_email_count"], 1)
        self.assertNotIn("?token=", rec_res.text)

        sent_to: list[tuple[str, str]] = []

        class PartialFailProvider:
            def __init__(self, fail_marcus: bool = True):
                self.fail_marcus = fail_marcus

            def send(self, msg: EmailMessage) -> EmailSendResult:
                if self.fail_marcus and msg.to_email == "marcus@example.com":
                    return EmailSendResult(
                        success=False,
                        provider="smtp",
                        error_message="Simulated transient failure",
                        retryable=False,
                    )
                sent_to.append((msg.to_email, msg.body_text))
                return EmailSendResult(
                    success=True,
                    provider="smtp",
                    provider_message_id=f"<bulk-{msg.to_email}>",
                )

        # Patch SessionLocal used by BackgroundTasks so it writes to our in-memory SQLite DB
        with (
            patch("app.api.v1.endpoints.email.SessionLocal", TestingSessionLocal),
            patch("app.services.email_service.get_email_provider", return_value=PartialFailProvider(fail_marcus=True)),
            patch.object(settings, "BULK_EMAIL_DELAY_SECONDS", 0.0),
        ):
            bulk_res = self.client.post(
                f"/campaigns/{self.t['camp_a_id']}/emails/bulk",
                json={
                    "candidate_ids": [self.t["cand_1_id"], self.t["cand_2_id"], self.t["cand_3_bad_id"]],
                    "template_type": "assessment_invitation",
                    "subject": "Invite for {{job_title}}",
                    "body": "Hi {{candidate_name}}, access: {{assessment_link}}",
                    "recruiter_approved": True,
                },
                headers=self.t["headers_a"],
            )
            self.assertEqual(bulk_res.status_code, 200)
            bdata = bulk_res.json()
            self.assertEqual(bdata["queued_count"], 2)
            self.assertEqual(bdata["skipped_count"], 1)  # invalid email excluded
            batch_id = bdata["batch_id"]

        # Verify batch status reflects 1 sent + 1 failed
        status_res = self.client.get(f"/emails/batches/{batch_id}", headers=self.t["headers_a"])
        self.assertEqual(status_res.status_code, 200)
        sdata = status_res.json()
        self.assertTrue(sdata["done"])
        self.assertEqual(sdata["counts"]["sent"], 1)
        self.assertEqual(sdata["counts"]["failed"], 1)

        # Retry failed only sends Marcus (NOT Priya again!)
        sent_to.clear()
        with (
            patch("app.api.v1.endpoints.email.SessionLocal", TestingSessionLocal),
            patch("app.services.email_service.get_email_provider", return_value=PartialFailProvider(fail_marcus=False)),
            patch.object(settings, "BULK_EMAIL_DELAY_SECONDS", 0.0),
        ):
            retry_res = self.client.post(f"/emails/batches/{batch_id}/retry-failed", headers=self.t["headers_a"])
            self.assertEqual(retry_res.status_code, 200)
            self.assertEqual(retry_res.json()["retried_count"], 1)

        self.assertEqual([t[0] for t in sent_to], ["marcus@example.com"])

        # Each candidate received their own unique link (never shared!)
        final_status = self.client.get(f"/emails/batches/{batch_id}", headers=self.t["headers_a"]).json()
        self.assertEqual(final_status["counts"]["sent"], 2)
        self.assertEqual(final_status["counts"]["failed"], 0)

    def test_brevo_smtp_auth_and_unauthorized_ip_errors(self) -> None:
        provider = BrevoSMTPProvider(
            host="smtp-relay.brevo.com",
            port=587,
            username="smtp-user",
            password="super-secret-password",
            default_from_email="noreply@example.com",
        )
        msg = EmailMessage(to_email="cand@example.com", subject="Test", body_text="Hello")

        mock_smtp = MagicMock()
        mock_smtp.__enter__.return_value = mock_smtp
        mock_smtp.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Invalid login")
        with patch("app.services.email_provider.smtplib.SMTP", return_value=mock_smtp):
            res_auth = provider.send(msg)
        self.assertFalse(res_auth.success)
        self.assertIn("authentication failed", res_auth.error_message.lower())
        self.assertNotIn("super-secret-password", res_auth.error_message)

        mock_smtp2 = MagicMock()
        mock_smtp2.__enter__.return_value = mock_smtp2
        mock_smtp2.login.side_effect = smtplib.SMTPResponseException(
            550, b"Unauthorised IP address. Please add your IP to whitelist."
        )
        with patch("app.services.email_provider.smtplib.SMTP", return_value=mock_smtp2):
            res_ip = provider.send(msg)
        self.assertFalse(res_ip.success)
        self.assertIn("authorised ips", res_ip.error_message.lower())

    def test_webhook_delivery_tracking_and_secret_enforcement(self) -> None:
        class FakeProvider:
            def send(self, msg: EmailMessage) -> EmailSendResult:
                return EmailSendResult(success=True, provider="smtp", provider_message_id="<track-1@example.com>")

        with patch("app.services.email_service.get_email_provider", return_value=FakeProvider()):
            self.client.post(
                "/emails/send",
                json={
                    "candidate_id": self.t["cand_1_id"],
                    "template_type": "assessment_invitation",
                    "subject": "Hi",
                    "body": "Link: {{assessment_link}}",
                    "recruiter_approved": True,
                },
                headers=self.t["headers_a"],
            )

        with patch.object(settings, "BREVO_WEBHOOK_SECRET", "topsecret"):
            # Missing/wrong secret blocked
            self.assertEqual(
                self.client.post("/emails/webhooks/brevo", json={"event": "delivered", "message-id": "<track-1@example.com>"}).status_code,
                401,
            )
            # Valid secret marks status='delivered'
            ok = self.client.post(
                "/emails/webhooks/brevo",
                json={"event": "delivered", "message-id": "<track-1@example.com>"},
                headers={"X-Webhook-Secret": "topsecret"},
            )
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok.json()["updated"], 1)

        hist = self.client.get(f"/candidates/{self.t['cand_1_id']}/emails", headers=self.t["headers_a"]).json()
        self.assertEqual(hist[0]["status"], "delivered")
        self.assertIsNotNone(hist[0]["delivered_at"])

    def test_company_isolation_on_all_email_endpoints(self) -> None:
        # Recruiter A cannot preview, copy link, send, or fetch recipients for Company B
        self.assertEqual(
            self.client.post(f"/candidates/{self.t['cand_b_id']}/assessment-link", headers=self.t["headers_a"]).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                "/emails/preview",
                json={"candidate_id": self.t["cand_b_id"], "template_type": "assessment_invitation"},
                headers=self.t["headers_a"],
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                "/emails/send",
                json={
                    "candidate_id": self.t["cand_b_id"],
                    "template_type": "assessment_invitation",
                    "subject": "Hijack",
                    "body": "Body",
                    "recruiter_approved": True,
                },
                headers=self.t["headers_a"],
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"/campaigns/{self.t['camp_b_id']}/email-recipients", headers=self.t["headers_a"]).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                f"/campaigns/{self.t['camp_b_id']}/emails/bulk",
                json={
                    "candidate_ids": [self.t["cand_b_id"]],
                    "template_type": "assessment_invitation",
                    "subject": "Hijack",
                    "body": "Body",
                    "recruiter_approved": True,
                },
                headers=self.t["headers_a"],
            ).status_code,
            404,
        )
        # History strictly scoped to own company (returns empty list for other company's IDs)
        self.assertEqual(
            self.client.get(f"/candidates/{self.t['cand_b_id']}/emails", headers=self.t["headers_a"]).json(),
            [],
        )
        self.assertEqual(
            self.client.get(f"/campaigns/{self.t['camp_b_id']}/emails", headers=self.t["headers_a"]).json(),
            [],
        )

    def test_preview_auto_populates_details_and_link_without_rotating_token(self) -> None:
        from app.models.candidate_access_token import CandidateAccessToken

        headers = {**self.t["headers_a"], "Origin": "https://clear-hire-pied.vercel.app"}

        # First preview auto-creates the candidate's portal URL and populates details into subject/body
        p1 = self.client.post(
            "/emails/preview",
            json={
                "candidate_id": self.t["cand_1_id"],
                "template_type": "assessment_invitation",
            },
            headers=headers,
        )
        self.assertEqual(p1.status_code, 200)
        d1 = p1.json()
        self.assertTrue(d1["has_active_link"])
        self.assertFalse(d1["link_reused"])
        self.assertTrue(d1["assessment_url"].startswith(f"{settings.FRONTEND_BASE_URL.rstrip('/')}/candidate/assessments/"))
        self.assertNotIn("localhost", d1["assessment_url"])
        self.assertIn("Priya Nair", d1["preview_body"])
        self.assertIn("Backend Engineer", d1["preview_body"])
        self.assertIn("Acme Hire", d1["preview_body"])
        self.assertIn("Alice Recruiter", d1["preview_body"])
        self.assertIn(d1["assessment_url"], d1["preview_body"])
        self.assertNotIn("{{assessment_link}}", d1["preview_body"])

        # Second preview reuses the exact same token without rotating it
        p2 = self.client.post(
            "/emails/preview",
            json={
                "candidate_id": self.t["cand_1_id"],
                "template_type": "candidate_feedback",
            },
            headers=headers,
        )
        self.assertEqual(p2.status_code, 200)
        d2 = p2.json()
        self.assertTrue(d2["link_reused"])
        self.assertEqual(d2["assessment_url"], d1["assessment_url"])

        # Sending the already-populated email body preserves the link on SMTP while redacting it in email_logs
        sent_messages: list[EmailMessage] = []

        class CaptureProvider:
            def send(self, msg: EmailMessage) -> EmailSendResult:
                sent_messages.append(msg)
                return EmailSendResult(success=True, provider="smtp", provider_message_id="<auto-1@example.com>")

        with patch("app.services.email_service.get_email_provider", return_value=CaptureProvider()):
            send_res = self.client.post(
                "/emails/send",
                json={
                    "candidate_id": self.t["cand_1_id"],
                    "template_type": "assessment_invitation",
                    "subject": d1["preview_subject"],
                    "body": d1["preview_body"],
                    "recruiter_approved": True,
                },
                headers=headers,
            )
            self.assertEqual(send_res.status_code, 200)
            self.assertEqual(send_res.json()["status"], "sent")
            self.assertEqual(len(sent_messages), 1)
            self.assertIn(d1["assessment_url"], sent_messages[0].body_text)

        db = TestingSessionLocal()
        try:
            tokens = db.query(CandidateAccessToken).filter(CandidateAccessToken.candidate_id == self.t["cand_1_id"]).all()
            self.assertEqual(len(tokens), 1)
            log = db.query(EmailLog).filter(EmailLog.candidate_id == self.t["cand_1_id"]).first()
            self.assertIsNotNone(log)
            self.assertNotIn("?token=", log.body_text)
            self.assertIn("[Candidate Portal Link]", log.body_text)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
