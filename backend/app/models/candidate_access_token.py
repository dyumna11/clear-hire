from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, String, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.core.database import Base


class CandidateAccessToken(Base):
    __tablename__ = "candidate_access_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)

    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False
    )

    assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=True
    )

    interview_id: Mapped[int | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"),
        nullable=True
    )

    token_hash: Mapped[str] = mapped_column(
        String(255),
        index=True,
        nullable=False
    )

    # Fernet-encrypted copy used solely to reuse the active link when copying
    # or emailing without breaking previously sent links. Validation always
    # uses SHA-256 `token_hash`.
    encrypted_token: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    candidate = relationship("Candidate")
    assessment = relationship("Assessment")
    interview = relationship("Interview")
