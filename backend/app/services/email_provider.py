import html
import logging
import smtplib
import socket
import ssl
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from email.message import EmailMessage as StdEmailMessage
from email.utils import formataddr

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class EmailMessage:
    to_email: str
    subject: str
    body_text: str
    from_email: str | None = None
    from_name: str | None = None
    reply_to: str | None = None


@dataclass
class EmailSendResult:
    success: bool
    provider: str
    provider_message_id: str | None = None
    error_message: str | None = None
    retryable: bool = False
    ambiguous: bool = False


class EmailProvider(ABC):
    provider_name: str

    @abstractmethod
    def send(self, message: EmailMessage) -> EmailSendResult:
        raise NotImplementedError


def _text_to_safe_html(body_text: str) -> str:
    escaped = html.escape(body_text)
    paragraphs = [p.replace("\n", "<br />") for p in escaped.split("\n\n")]
    joined = "".join(f"<p style=\"margin:0 0 14px;line-height:1.6;\">{p}</p>" for p in paragraphs)
    return (
        "<div style=\"font-family:Inter,system-ui,-apple-system,sans-serif;"
        "font-size:14px;color:#18181b;max-width:600px;margin:0 auto;padding:24px;\">"
        f"{joined}"
        "<hr style=\"border:none;border-top:1px solid #e4e4e7;margin:24px 0;\" />"
        "<p style=\"font-size:11px;color:#71717a;margin:0;\">"
        "Sent securely via ClearHire. Do not forward this private link."
        "</p></div>"
    )


def _classify_smtp_error(exc: Exception, sent_stage: bool) -> EmailSendResult:
    raw = str(exc or "").lower()

    # Check unauthorized IP error specifically (common with Brevo IP allowlisting)
    if (
        "ip address" in raw
        or "unauthorised ip" in raw
        or "unauthorized ip" in raw
        or "not allowed" in raw
        or "whitelist" in raw
        or ("ip" in raw and ("authorized" in raw or "authorised" in raw or "550" in raw))
    ):
        return EmailSendResult(
            success=False,
            provider="smtp",
            error_message=(
                "SMTP rejected the server IP address. Authorize this server's outbound IP "
                "in Brevo (Security -> Authorised IPs) and retry."
            ),
            retryable=False,
            ambiguous=False,
        )

    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return EmailSendResult(
            success=False,
            provider="smtp",
            error_message="SMTP authentication failed. Verify Brevo SMTP credentials in server configuration.",
            retryable=False,
            ambiguous=False,
        )

    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return EmailSendResult(
            success=False,
            provider="smtp",
            error_message="Recipient email address was refused by the mail server.",
            retryable=False,
            ambiguous=False,
        )

    if isinstance(exc, smtplib.SMTPServerDisconnected) and sent_stage:
        # Connection dropped during/after DATA — ambiguous outcome; NEVER auto-retry via another provider.
        return EmailSendResult(
            success=False,
            provider="smtp",
            error_message="Connection dropped while handing off the email. Delivery status is uncertain — verify in Brevo logs before resending.",
            retryable=False,
            ambiguous=True,
        )

    if isinstance(exc, (smtplib.SMTPConnectError, smtplib.SMTPHeloError, socket.timeout, TimeoutError, OSError)):
        return EmailSendResult(
            success=False,
            provider="smtp",
            error_message="Could not connect to the SMTP server. Please try again shortly.",
            retryable=not sent_stage,
            ambiguous=sent_stage,
        )

    if sent_stage:
        return EmailSendResult(
            success=False,
            provider="smtp",
            error_message="Email transmission failed after handoff. Check Brevo logs before retrying.",
            retryable=False,
            ambiguous=True,
        )

    return EmailSendResult(
        success=False,
        provider="smtp",
        error_message="Email could not be sent due to an SMTP error.",
        retryable=False,
        ambiguous=False,
    )


class BrevoSMTPProvider(EmailProvider):
    provider_name = "smtp"

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
        default_from_email: str | None = None,
        default_from_name: str | None = None,
        timeout: int = 15,
    ) -> None:
        self.host = host or settings.SMTP_HOST
        self.port = port or settings.SMTP_PORT
        self.username = username if username is not None else settings.SMTP_USERNAME
        self.password = password if password is not None else settings.SMTP_PASSWORD
        self.default_from_email = default_from_email or settings.EMAIL_FROM
        self.default_from_name = default_from_name or settings.EMAIL_FROM_NAME
        self.timeout = timeout

    def _is_configured(self) -> bool:
        return bool(self.host and self.port and self.username and self.password and self.default_from_email)

    def send(self, message: EmailMessage) -> EmailSendResult:
        if not self._is_configured():
            return EmailSendResult(
                success=False,
                provider=self.provider_name,
                error_message="Email service is not configured on the server. Set SMTP credentials in backend environment variables.",
                retryable=False,
                ambiguous=False,
            )

        from_email = message.from_email or self.default_from_email or ""
        from_name = message.from_name or self.default_from_name or "ClearHire"
        domain = from_email.split("@")[-1] if "@" in from_email else "clearhire.local"
        message_id = f"<clearhire-{uuid.uuid4().hex}@{domain}>"

        mime = StdEmailMessage()
        mime["Subject"] = message.subject
        mime["From"] = formataddr((from_name, from_email))
        mime["To"] = message.to_email
        mime["Message-ID"] = message_id
        if message.reply_to:
            mime["Reply-To"] = message.reply_to

        mime.set_content(message.body_text)
        mime.add_alternative(_text_to_safe_html(message.body_text), subtype="html")

        sent_stage = False
        try:
            with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as server:
                server.ehlo()
                ssl_ctx = ssl.create_default_context()
                server.starttls(context=ssl_ctx)
                server.ehlo()
                server.login(self.username, self.password)
                sent_stage = True
                refused = server.send_message(mime)
                if refused:
                    return EmailSendResult(
                        success=False,
                        provider=self.provider_name,
                        provider_message_id=message_id,
                        error_message="Recipient email address was refused by the mail server.",
                        retryable=False,
                        ambiguous=False,
                    )
            return EmailSendResult(
                success=True,
                provider=self.provider_name,
                provider_message_id=message_id,
            )
        except Exception as exc:
            # Never log credentials, raw tokens, or message body.
            logger.warning("Email send failed via SMTP (type=%s, sent_stage=%s)", type(exc).__name__, sent_stage)
            return _classify_smtp_error(exc, sent_stage=sent_stage)


def get_email_provider() -> EmailProvider:
    provider = (settings.EMAIL_PROVIDER or "smtp").strip().lower()
    if provider == "smtp":
        return BrevoSMTPProvider()
    raise ValueError(f"Unsupported EMAIL_PROVIDER: {provider}")
