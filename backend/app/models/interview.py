from datetime import date, datetime
from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.core.database import Base


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    interview_type: Mapped[str] = mapped_column(
        String(80),
        default="Other",
        server_default="Other",
        nullable=False,
    )

    interview_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    transcript: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        default="draft",  # 'draft', 'analyzed'
    )

    interview_analysis: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    candidate = relationship(
        "Candidate",
        back_populates="interviews",
    )

    campaign = relationship(
        "Campaign",
        back_populates="interviews",
    )

    evaluations = relationship(
        "Evaluation",
        back_populates="interview",
    )
