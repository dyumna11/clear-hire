import hmac
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.rate_limit import rate_limit_by_user
from app.models.email_log import EmailLog
from app.models.recruiter import Recruiter
from app.schemas.email import (
    BulkEmailRequest,
    EmailLogResponse,
    EmailPreviewRequest,
    EmailSendRequest,
)
from app.services.auth_service import get_current_recruiter
from app.services.candidate_token_service import resolve_safe_frontend_base_url
from app.services.email_service import (
    get_batch_status_service,
    get_campaign_email_recipients_service,
    get_templates_catalog,
    handle_brevo_webhook_service,
    preview_candidate_email_service,
    process_bulk_email_jobs,
    queue_bulk_emails_service,
    retry_failed_batch_service,
    retry_single_email_service,
    send_individual_email_service,
)

router = APIRouter(tags=["Email Communications"])


@router.get("/emails/templates")
def list_email_templates(
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return get_templates_catalog()


@router.post("/emails/preview")
def preview_email(
    payload: EmailPreviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return preview_candidate_email_service(
        db=db,
        candidate_id=payload.candidate_id,
        template_type=payload.template_type,
        recruiter=recruiter,
        custom_subject=payload.subject,
        custom_body=payload.body,
        base_url=resolve_safe_frontend_base_url(request.headers.get("origin")),
    )


@router.post(
    "/emails/send",
    response_model=EmailLogResponse,
    dependencies=[Depends(rate_limit_by_user("email_send", settings.EMAIL_RATE_LIMIT_PER_MINUTE))],
)
def send_email(
    payload: EmailSendRequest,
    request: Request,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return send_individual_email_service(
        db=db,
        candidate_id=payload.candidate_id,
        template_type=payload.template_type,
        subject_template=payload.subject,
        body_template=payload.body,
        recruiter_approved=payload.recruiter_approved,
        recruiter=recruiter,
        base_url=resolve_safe_frontend_base_url(request.headers.get("origin")),
    )


@router.get("/campaigns/{campaign_id}/email-recipients")
def get_campaign_email_recipients(
    campaign_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return get_campaign_email_recipients_service(db, campaign_id, recruiter)


@router.post(
    "/campaigns/{campaign_id}/emails/bulk",
    dependencies=[Depends(rate_limit_by_user("email_bulk", 10))],
)
def send_bulk_emails(
    campaign_id: int,
    payload: BulkEmailRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    summary, jobs = queue_bulk_emails_service(
        db=db,
        campaign_id=campaign_id,
        candidate_ids=payload.candidate_ids,
        template_type=payload.template_type,
        subject_template=payload.subject,
        body_template=payload.body,
        recruiter_approved=payload.recruiter_approved,
        skip_already_invited=payload.skip_already_invited,
        recruiter=recruiter,
        base_url=resolve_safe_frontend_base_url(request.headers.get("origin")),
    )
    if jobs:
        # Use a fresh session factory from the active get_db binding (supports test overrides cleanly)
        background_tasks.add_task(process_bulk_email_jobs, jobs, SessionLocal)
    return summary


@router.get("/emails/batches/{batch_id}")
def get_email_batch_status(
    batch_id: str,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return get_batch_status_service(db, batch_id, recruiter)


@router.post("/emails/batches/{batch_id}/retry-failed")
def retry_failed_batch(
    batch_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    summary, jobs = retry_failed_batch_service(
        db,
        batch_id,
        recruiter,
        base_url=resolve_safe_frontend_base_url(request.headers.get("origin")),
    )
    if jobs:
        background_tasks.add_task(process_bulk_email_jobs, jobs, SessionLocal)
    return summary


@router.post("/emails/{email_id}/retry", response_model=EmailLogResponse)
def retry_single_email(
    email_id: int,
    request: Request,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return retry_single_email_service(
        db,
        email_id,
        recruiter,
        base_url=resolve_safe_frontend_base_url(request.headers.get("origin")),
    )


@router.get("/campaigns/{campaign_id}/emails", response_model=list[EmailLogResponse])
def get_campaign_email_history(
    campaign_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return (
        db.query(EmailLog)
        .filter(
            EmailLog.campaign_id == campaign_id,
            EmailLog.company_id == recruiter.company_id,
        )
        .order_by(EmailLog.id.desc())
        .all()
    )


@router.get("/candidates/{candidate_id}/emails", response_model=list[EmailLogResponse])
def get_candidate_email_history(
    candidate_id: int,
    db: Session = Depends(get_db),
    recruiter: Recruiter = Depends(get_current_recruiter),
):
    return (
        db.query(EmailLog)
        .filter(
            EmailLog.candidate_id == candidate_id,
            EmailLog.company_id == recruiter.company_id,
        )
        .order_by(EmailLog.id.desc())
        .all()
    )


@router.post("/emails/webhooks/brevo")
async def brevo_delivery_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_webhook_secret: str | None = Header(default=None),
):
    if settings.BREVO_WEBHOOK_SECRET:
        if not x_webhook_secret or not hmac.compare_digest(x_webhook_secret, settings.BREVO_WEBHOOK_SECRET):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid webhook secret",
            )
    payload: Any = await request.json()
    return handle_brevo_webhook_service(db, payload)
