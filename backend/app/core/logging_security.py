import logging
import re

_TOKEN_QUERY_RE = re.compile(r'([?&](?:token|access_token)=)[^&\s"\']+', re.IGNORECASE)
_BEARER_RE = re.compile(r'(Bearer\s+)[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE)
_PASSWORD_RE = re.compile(
    r'(["\']?(?:password|smtp_password|webhook_secret)["\']?\s*[:=]\s*["\']?)[^"\'&\s,}\]]+',
    re.IGNORECASE,
)


def redact_sensitive_text(text: str) -> str:
    """Mask bearer JWTs, URL tokens, and password fields before emitting logs."""
    redacted = _TOKEN_QUERY_RE.sub(r'\1[REDACTED]', text)
    redacted = _BEARER_RE.sub(r'\1[REDACTED]', redacted)
    redacted = _PASSWORD_RE.sub(r'\1[REDACTED]', redacted)
    return redacted


class SensitiveDataLogFilter(logging.Filter):
    """Logging filter that redacts credentials and tokens from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
        except Exception:
            return True
        sanitized = redact_sensitive_text(rendered)
        if sanitized != rendered:
            record.msg = sanitized
            record.args = ()
        return True


def install_log_redaction() -> None:
    """Attach SensitiveDataLogFilter to root and uvicorn loggers (idempotent)."""
    for logger_name in ("", "uvicorn", "uvicorn.access", "uvicorn.error"):
        target = logging.getLogger(logger_name)
        if not any(isinstance(f, SensitiveDataLogFilter) for f in target.filters):
            target.addFilter(SensitiveDataLogFilter())
