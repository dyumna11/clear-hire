import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.assessment import Assessment
from app.models.campaign import Campaign
from app.models.candidate import Candidate
from app.models.company import Company
from app.models.email_log import EmailLog
from app.models.recruiter import Recruiter
from app.services.candidate_token_service import (
    _find_active_token_for_candidate,
    get_or_create_candidate_link_service,
)
from app.services.email_provider import EmailMessage, get_email_provider

EMAIL_TEMPLATES: dict[str, dict[str, str]] = {
    "assessment_invitation": {
        "key": "assessment_invitation",
        "label": "Assessment Invitation",
        "description": "Invite candidates to complete or access their assessment portal.",
        "subject": "{{company_name}} — Assessment Invitation for {{job_title}}",
        "body": (
            "Hi {{candidate_name}},\n\n"
            "Thank you for applying for the {{job_title}} role at {{company_name}}. "
            "Please use your personal link below to access your assessment details:\n\n"
            "{{assessment_link}}\n\n"
            "This link is unique to you and will remain active for 7 days. "
            "Please do not share it with others.\n\n"
            "Best regards,\n"
            "{{recruiter_name}}\n"
            "{{company_name}}"
        ),
    },
    "interview_invitation": {
        "key": "interview_invitation",
        "label": "Interview Invitation",
        "description": "Follow up with candidates moving forward to an interview round.",
        "subject": "{{company_name}} — Interview Invitation for {{job_title}}",
        "body": (
            "Hi {{candidate_name}},\n\n"
            "We enjoyed reviewing your profile for the {{job_title}} position at {{company_name}} "
            "and would love to invite you to the next interview round.\n\n"
            "You can review your personal portal details here:\n"
            "{{assessment_link}}\n\n"
            "Please reply to this email with your preferred availability this week.\n\n"
            "Best regards,\n"
            "{{recruiter_name}}\n"
            "{{company_name}}"
        ),
    },
    "candidate_feedback": {
        "key": "candidate_feedback",
        "label": "Candidate Feedback",
        "description": "Share a candidate-safe transparency report with strengths and study topics.",
        "subject": "Your Feedback Report for {{job_title}} at {{company_name}}",
        "body": (
            "Hi {{candidate_name}},\n\n"
            "Thank you for taking the time to participate in the {{job_title}} process at {{company_name}}.\n\n"
            "We prepared a personalized feedback report highlighting your strengths, "
            "areas to improve, and suggested topics to explore next:\n\n"
            "{{assessment_link}}\n\n"
            "This private link expires in 7 days.\n\n"
            "Best regards,\n"
            "{{recruiter_name}}\n"
            "{{company_name}}"
        ),
    },
    "custom": {
        "key": "custom",
        "label": "Custom Email",
        "description": "Write a custom message using ClearHire personalization placeholders.",
        "subject": "Update regarding {{job_title}} at {{company_name}}",
        "body": (
            "Hi {{candidate_name}},\n\n"
            "I wanted to share a quick update regarding the {{job_title}} role at {{company_name}}.\n\n"
            "Your personal link: {{assessment_link}}\n\n"
            "Best regards,\n"
            "{{recruiter_name}}"
        ),
    },
}

TEMPLATE_PLACEHOLDERS = [
    "{{candidate_name}}",
    "{{company_name}}",
    "{{job_title}}",
    "{{assessment_link}}",
    "{{recruiter_name}}",
]

_PLACEHOLDER_RE = re.compile(r"\{\{\s*(candidate_name|company_name|job_title|assessment_link|recruiter_name)\s*\}\}")


def render_template_text(template_str: str, context: dict[str, str]) -> str:
    """Safe single-pass placeholder substitution (no code execution / SSTI)."""
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        return str(context.get(key, ""))

    return _PLACEHOLDER_RE.sub(_replace, template_str)


def is_valid_email_address(email: str | None) -> bool:
    if not email or not str(email).strip():
        return False
    try:
        validate_email(str(email).strip(), check_deliverability=False)
        return True
    except EmailNotValidError:
        return False


def get_templates_catalog() -> dict[str, Any]:
    return {
        "templates": list(EMAIL_TEMPLATES.values()),
        "placeholders": TEMPLATE_PLACEHOLDERS,
    }


def _get_owned_candidate_bundle(
    db: Session,
    candidate_id: int,
    company_id: int,
) -> tuple[Candidate, Campaign, Company]:
    row = (
        db.query(Candidate, Campaign, Company)
        .join(Campaign, Candidate.campaign_id == Campaign.id)
        .join(Company, Campaign.company_id == Company.id)
        .filter(Candidate.id == candidate_id, Campaign.company_id == company_id)
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )
    return row[0], row[1], row[2]


def _get_owned_campaign_bundle(
    db: Session,
    campaign_id: int,
    company_id: int,
) -> tuple[Campaign, Company]:
    row = (
        db.query(Campaign, Company)
        .join(Company, Campaign.company_id == Company.id)
        .filter(Campaign.id == campaign_id, Campaign.company_id == company_id)
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found",
        )
    return row[0], row[1]


def _latest_email_status_map(db: Session, candidate_ids: list[int]) -> dict[int, EmailLog]:
    if not candidate_ids:
        return {}
    logs = (
        db.query(EmailLog)
        .filter(EmailLog.candidate_id.in_(candidate_ids))
        .order_by(EmailLog.id.desc())
        .all()
    )
    latest: dict[int, EmailLog] = {}
    for log in logs:
        latest.setdefault(log.candidate_id, log)
    return latest


def _build_context(
    candidate: Candidate,
    campaign: Campaign,
    company: Company,
    recruiter: Recruiter,
    assessment_url: str,
) -> dict[str, str]:
    return {
        "candidate_name": candidate.name,
        "company_name": company.name,
        "job_title": campaign.title,
        "assessment_link": assessment_url,
        "recruiter_name": recruiter.name,
    }


def _send_email_log_record(db: Session, email_log: EmailLog, reply_to: str | None = None) -> EmailLog:
    """Send a single EmailLog record using the configured provider with safe retries."""
    provider = get_email_provider()
    max_attempts = 1 + max(0, settings.BULK_EMAIL_MAX_RETRIES)

    result = None
    for attempt in range(1, max_attempts + 1):
        email_log.attempt_count = (email_log.attempt_count or 0) + 1
        result = provider.send(
            EmailMessage(
                to_email=email_log.recipient_email,
                subject=email_log.subject,
                body_text=email_log.body_text,
                reply_to=reply_to,
            )
        )
        if result.success:
            email_log.status = "sent"  # Never mark delivered on SMTP acceptance alone.
            email_log.provider_message_id = result.provider_message_id
            email_log.error_message = None
            email_log.sent_at = datetime.now(timezone.utc)
            break

        # Never auto-retry ambiguous failures (post-DATA disconnect) to avoid duplicates.
        if result.ambiguous or not result.retryable or attempt >= max_attempts:
            email_log.status = "failed"
            email_log.provider_message_id = result.provider_message_id or email_log.provider_message_id
            email_log.error_message = result.error_message or "Email send failed."
            break

        time.sleep(min(2.0, 0.4 * attempt))

    db.commit()
    db.refresh(email_log)
    return email_log


def preview_candidate_email_service(
    db: Session,
    candidate_id: int,
    template_type: str,
    recruiter: Recruiter,
    custom_subject: str | None = None,
    custom_body: str | None = None,
    base_url: str | None = None,
) -> dict[str, Any]:
    candidate, campaign, company = _get_owned_candidate_bundle(db, candidate_id, recruiter.company_id)
    template = EMAIL_TEMPLATES.get(template_type) or EMAIL_TEMPLATES["assessment_invitation"]

    # Retrieve the candidate's existing active portal link (or create one if missing/expired)
    # without rotating valid tokens so recruiters never copy/paste links manually.
    link_info = get_or_create_candidate_link_service(
        db,
        candidate.id,
        recruiter,
        force_regenerate=False,
        base_url=base_url,
    )
    subject_tpl = custom_subject if custom_subject is not None else template["subject"]
    body_tpl = custom_body if custom_body is not None else template["body"]

    preview_context = _build_context(
        candidate=candidate,
        campaign=campaign,
        company=company,
        recruiter=recruiter,
        assessment_url=link_info["assessment_url"],
    )

    return {
        "candidate_id": candidate.id,
        "candidate_name": candidate.name,
        "to": candidate.email,
        "email_valid": is_valid_email_address(candidate.email),
        "company_name": company.name,
        "job_title": campaign.title,
        "template_type": template["key"],
        "subject_template": subject_tpl,
        "body_template": body_tpl,
        "preview_subject": render_template_text(subject_tpl, preview_context),
        "preview_body": render_template_text(body_tpl, preview_context),
        "assessment_url": link_info["assessment_url"],
        "has_active_link": True,
        "link_reused": bool(link_info.get("reused")),
        "link_expires_at": link_info.get("expires_at"),
        "placeholders": TEMPLATE_PLACEHOLDERS,
    }


def send_individual_email_service(
    db: Session,
    candidate_id: int,
    template_type: str,
    subject_template: str,
    body_template: str,
    recruiter_approved: bool,
    recruiter: Recruiter,
    base_url: str | None = None,
) -> EmailLog:
    if not recruiter_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit recruiter approval is required before sending an email.",
        )

    candidate, campaign, company = _get_owned_candidate_bundle(db, candidate_id, recruiter.company_id)

    if not is_valid_email_address(candidate.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Candidate does not have a valid email address.",
        )

    # Duplicate-send guard (prevents accidental double clicks within 60 seconds)
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=60)
    recent_dup = (
        db.query(EmailLog)
        .filter(
            EmailLog.candidate_id == candidate.id,
            EmailLog.campaign_id == campaign.id,
            EmailLog.template_type == template_type,
            EmailLog.status.in_(["queued", "sent", "delivered"]),
            EmailLog.created_at >= cutoff,
        )
        .first()
    )
    if recent_dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A matching email was just sent or queued for this candidate. Wait a moment before resending.",
        )

    link_info = get_or_create_candidate_link_service(db, candidate.id, recruiter, force_regenerate=False, base_url=base_url)
    context = _build_context(
        candidate=candidate,
        campaign=campaign,
        company=company,
        recruiter=recruiter,
        assessment_url=link_info["assessment_url"],
    )
    rendered_subject = render_template_text(subject_template, context)[:500]
    rendered_body = render_template_text(body_template, context)

    # Store redacted placeholder in body_text so raw tokens never sit inside email_logs
    stored_body = rendered_body.replace(link_info["assessment_url"], "[Candidate Portal Link]")

    email_log = EmailLog(
        company_id=recruiter.company_id,
        recruiter_id=recruiter.id,
        candidate_id=candidate.id,
        campaign_id=campaign.id,
        recipient_email=candidate.email.strip(),
        subject=rendered_subject,
        body_text=stored_body,
        template_type=template_type,
        provider=settings.EMAIL_PROVIDER,
        status="queued",
    )
    db.add(email_log)
    db.commit()
    db.refresh(email_log)

    # Send with real personalized link in memory (never persisting the raw token in email_logs)
    provider = get_email_provider()
    email_log.attempt_count = 1
    result = provider.send(
        EmailMessage(
            to_email=email_log.recipient_email,
            subject=rendered_subject,
            body_text=rendered_body,
            reply_to=recruiter.email,
        )
    )
    if result.success:
        email_log.status = "sent"
        email_log.provider_message_id = result.provider_message_id
        email_log.error_message = None
        email_log.sent_at = datetime.now(timezone.utc)
    else:
        email_log.status = "failed"
        email_log.error_message = result.error_message or "Email send failed."

    db.commit()
    db.refresh(email_log)
    return email_log


def get_campaign_email_recipients_service(
    db: Session,
    campaign_id: int,
    recruiter: Recruiter,
) -> dict[str, Any]:
    campaign, company = _get_owned_campaign_bundle(db, campaign_id, recruiter.company_id)

    candidates = (
        db.query(Candidate)
        .filter(Candidate.campaign_id == campaign.id)
        .order_by(Candidate.name.asc())
        .all()
    )
    cand_ids = [c.id for c in candidates]
    latest_email_map = _latest_email_status_map(db, cand_ids)

    assessed_ids: set[int] = set()
    if cand_ids:
        assessed_rows = (
            db.query(Assessment.candidate_id)
            .filter(Assessment.candidate_id.in_(cand_ids))
            .distinct()
            .all()
        )
        assessed_ids = {r[0] for r in assessed_rows}

    items: list[dict[str, Any]] = []
    eligible_count = 0
    already_invited_count = 0
    invalid_email_count = 0

    for c in candidates:
        email_ok = is_valid_email_address(c.email)
        latest = latest_email_map.get(c.id)
        inv_status = latest.status if latest else "not_sent"
        active_tok = _find_active_token_for_candidate(db, c.id)

        if not email_ok:
            invalid_email_count += 1
            eligible = False
            reason = "Missing or invalid email address"
        else:
            eligible = True
            eligible_count += 1
            reason = None

        already_invited = inv_status in {"sent", "delivered", "queued"}
        if already_invited:
            already_invited_count += 1

        items.append(
            {
                "candidate_id": c.id,
                "name": c.name,
                "email": c.email or "",
                "email_valid": email_ok,
                "has_assessment": c.id in assessed_ids,
                "has_active_link": active_tok is not None,
                "invitation_status": inv_status,
                "last_sent_at": latest.sent_at.isoformat() if latest and latest.sent_at else None,
                "eligible": eligible,
                "ineligible_reason": reason,
                "already_invited": already_invited,
                "default_selected": eligible and not already_invited,
            }
        )

    return {
        "campaign_id": campaign.id,
        "campaign_title": campaign.title,
        "company_name": company.name,
        "total_candidates": len(items),
        "eligible_count": eligible_count,
        "already_invited_count": already_invited_count,
        "invalid_email_count": invalid_email_count,
        "recipients": items,
    }


def queue_bulk_emails_service(
    db: Session,
    campaign_id: int,
    candidate_ids: list[int],
    template_type: str,
    subject_template: str,
    body_template: str,
    recruiter_approved: bool,
    skip_already_invited: bool,
    recruiter: Recruiter,
    base_url: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Create individual queued EmailLog records and return per-recipient send jobs."""
    if not recruiter_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit recruiter approval is required before bulk sending emails.",
        )

    campaign, company = _get_owned_campaign_bundle(db, campaign_id, recruiter.company_id)
    unique_ids = list(dict.fromkeys(candidate_ids))

    candidates = (
        db.query(Candidate)
        .filter(Candidate.campaign_id == campaign.id, Candidate.id.in_(unique_ids))
        .all()
    )
    cand_by_id = {c.id: c for c in candidates}
    latest_map = _latest_email_status_map(db, list(cand_by_id.keys()))

    batch_id = f"batch_{uuid.uuid4().hex[:16]}"
    jobs: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for cid in unique_ids:
        cand = cand_by_id.get(cid)
        if not cand:
            skipped.append({"candidate_id": cid, "reason": "Candidate not found in this campaign"})
            continue
        if not is_valid_email_address(cand.email):
            skipped.append({"candidate_id": cid, "name": cand.name, "reason": "Missing or invalid email"})
            continue
        latest = latest_map.get(cid)
        if skip_already_invited and latest and latest.status in {"queued", "sent", "delivered"}:
            skipped.append({"candidate_id": cid, "name": cand.name, "reason": f"Already {latest.status}"})
            continue

        link_info = get_or_create_candidate_link_service(db, cand.id, recruiter, force_regenerate=False, base_url=base_url)
        context = _build_context(
            candidate=cand,
            campaign=campaign,
            company=company,
            recruiter=recruiter,
            assessment_url=link_info["assessment_url"],
        )
        rendered_subject = render_template_text(subject_template, context)[:500]
        rendered_body = render_template_text(body_template, context)
        stored_body = rendered_body.replace(link_info["assessment_url"], "[Candidate Portal Link]")

        log = EmailLog(
            company_id=recruiter.company_id,
            recruiter_id=recruiter.id,
            candidate_id=cand.id,
            campaign_id=campaign.id,
            bulk_batch_id=batch_id,
            recipient_email=cand.email.strip(),
            subject=rendered_subject,
            body_text=stored_body,
            template_type=template_type,
            provider=settings.EMAIL_PROVIDER,
            status="queued",
            idempotency_key=f"{batch_id}:{cand.id}",
        )
        db.add(log)
        db.flush()
        jobs.append(
            {
                "email_log_id": log.id,
                "to_email": log.recipient_email,
                "subject": rendered_subject,
                "body_text": rendered_body,
                "reply_to": recruiter.email,
            }
        )

    db.commit()

    return (
        {
            "batch_id": batch_id,
            "campaign_id": campaign.id,
            "queued_count": len(jobs),
            "skipped_count": len(skipped),
            "skipped": skipped,
        },
        jobs,
    )


def process_bulk_email_jobs(jobs: list[dict[str, Any]], session_factory) -> None:
    """Process queued bulk emails sequentially in the background with rate pacing."""
    provider = get_email_provider()
    delay = max(0.0, float(settings.BULK_EMAIL_DELAY_SECONDS or 0.0))
    max_attempts = 1 + max(0, settings.BULK_EMAIL_MAX_RETRIES)

    for idx, job in enumerate(jobs):
        if idx > 0 and delay > 0:
            time.sleep(delay)

        db = session_factory()
        try:
            log = db.query(EmailLog).filter(EmailLog.id == job["email_log_id"]).first()
            if not log or log.status in {"sent", "delivered"}:
                continue

            result = None
            for attempt in range(1, max_attempts + 1):
                log.attempt_count = (log.attempt_count or 0) + 1
                result = provider.send(
                    EmailMessage(
                        to_email=job["to_email"],
                        subject=job["subject"],
                        body_text=job["body_text"],
                        reply_to=job.get("reply_to"),
                    )
                )
                if result.success:
                    log.status = "sent"
                    log.provider_message_id = result.provider_message_id
                    log.error_message = None
                    log.sent_at = datetime.now(timezone.utc)
                    break
                if result.ambiguous or not result.retryable or attempt >= max_attempts:
                    log.status = "failed"
                    log.error_message = result.error_message or "Email send failed."
                    break
                time.sleep(min(2.0, 0.4 * attempt))

            db.commit()
        finally:
            db.close()


def get_batch_status_service(db: Session, batch_id: str, recruiter: Recruiter) -> dict[str, Any]:
    logs = (
        db.query(EmailLog)
        .filter(EmailLog.bulk_batch_id == batch_id, EmailLog.company_id == recruiter.company_id)
        .order_by(EmailLog.id.asc())
        .all()
    )
    if not logs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email batch not found")

    counts = {"queued": 0, "sent": 0, "delivered": 0, "bounced": 0, "failed": 0}
    for log in logs:
        counts[log.status] = counts.get(log.status, 0) + 1

    total = len(logs)
    completed = total - counts["queued"]
    return {
        "batch_id": batch_id,
        "total": total,
        "completed": completed,
        "done": counts["queued"] == 0,
        "counts": counts,
        "items": [
            {
                "id": l.id,
                "candidate_id": l.candidate_id,
                "recipient_email": l.recipient_email,
                "status": l.status,
                "error_message": l.error_message,
                "attempt_count": l.attempt_count,
            }
            for l in logs
        ],
    }


def retry_failed_batch_service(
    db: Session,
    batch_id: str,
    recruiter: Recruiter,
    base_url: str | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    failed_logs = (
        db.query(EmailLog)
        .filter(
            EmailLog.bulk_batch_id == batch_id,
            EmailLog.company_id == recruiter.company_id,
            EmailLog.status == "failed",
        )
        .all()
    )
    if not failed_logs:
        return ({"batch_id": batch_id, "retried_count": 0}, [])

    jobs: list[dict[str, Any]] = []
    for log in failed_logs:
        link_info = get_or_create_candidate_link_service(db, log.candidate_id, recruiter, force_regenerate=False, base_url=base_url)
        rendered_body = log.body_text.replace("[Candidate Portal Link]", link_info["assessment_url"])
        log.status = "queued"
        log.error_message = None
        jobs.append(
            {
                "email_log_id": log.id,
                "to_email": log.recipient_email,
                "subject": log.subject,
                "body_text": rendered_body,
                "reply_to": recruiter.email,
            }
        )
    db.commit()
    return ({"batch_id": batch_id, "retried_count": len(jobs)}, jobs)


def retry_single_email_service(
    db: Session,
    email_id: int,
    recruiter: Recruiter,
    base_url: str | None = None,
) -> EmailLog:
    log = (
        db.query(EmailLog)
        .filter(EmailLog.id == email_id, EmailLog.company_id == recruiter.company_id)
        .first()
    )
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email record not found")
    if log.status != "failed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only failed emails can be retried (current status: {log.status}).",
        )
    link_info = get_or_create_candidate_link_service(db, log.candidate_id, recruiter, force_regenerate=False, base_url=base_url)
    rendered_body = log.body_text.replace("[Candidate Portal Link]", link_info["assessment_url"])
    log.status = "queued"
    log.error_message = None
    db.commit()

    provider = get_email_provider()
    log.attempt_count = (log.attempt_count or 0) + 1
    result = provider.send(
        EmailMessage(
            to_email=log.recipient_email,
            subject=log.subject,
            body_text=rendered_body,
            reply_to=recruiter.email,
        )
    )
    if result.success:
        log.status = "sent"
        log.provider_message_id = result.provider_message_id
        log.sent_at = datetime.now(timezone.utc)
    else:
        log.status = "failed"
        log.error_message = result.error_message or "Email retry failed."
    db.commit()
    db.refresh(log)
    return log


def handle_brevo_webhook_service(db: Session, payload: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any]:
    """Update delivery tracking statuses from Brevo webhook events."""
    events = payload if isinstance(payload, list) else [payload]
    updated = 0

    for ev in events:
        if not isinstance(ev, dict):
            continue
        msg_id = ev.get("message-id") or ev.get("message_id") or ev.get("Message-ID")
        event_name = str(ev.get("event") or "").strip().lower()
        if not msg_id or not event_name:
            continue

        log = (
            db.query(EmailLog)
            .filter(EmailLog.provider_message_id == msg_id)
            .first()
        )
        if not log:
            continue

        if event_name == "delivered":
            log.status = "delivered"
            log.delivered_at = datetime.now(timezone.utc)
            log.error_message = None
            updated += 1
        elif event_name in {"soft_bounce", "hard_bounce", "bounce", "blocked", "invalid_email", "spam"}:
            log.status = "bounced"
            log.error_message = f"Email event: {event_name}"
            updated += 1
        elif event_name in {"error", "deferred"}:
            if log.status != "delivered":
                log.status = "failed"
                log.error_message = f"Email event: {event_name}"
                updated += 1

    db.commit()
    return {"processed": len(events), "updated": updated}
