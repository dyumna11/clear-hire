from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

EmailTemplateType = Literal[
    "assessment_invitation",
    "interview_invitation",
    "candidate_feedback",
    "custom",
]

EmailStatus = Literal[
    "queued",
    "sent",
    "delivered",
    "bounced",
    "failed",
]


class EmailPreviewRequest(BaseModel):
    candidate_id: int
    template_type: EmailTemplateType = "assessment_invitation"
    subject: Optional[str] = Field(None, max_length=500)
    body: Optional[str] = Field(None, max_length=20000)


class EmailSendRequest(BaseModel):
    candidate_id: int
    template_type: EmailTemplateType = "assessment_invitation"
    subject: str = Field(..., min_length=1, max_length=500)
    body: str = Field(..., min_length=1, max_length=20000)
    recruiter_approved: bool = Field(
        ...,
        description="Must be explicitly True to confirm recruiter reviewed and approved sending.",
    )


class BulkEmailRequest(BaseModel):
    candidate_ids: list[int] = Field(..., min_length=1, max_length=500)
    template_type: EmailTemplateType = "assessment_invitation"
    subject: str = Field(..., min_length=1, max_length=500)
    body: str = Field(..., min_length=1, max_length=20000)
    recruiter_approved: bool = Field(
        ...,
        description="Must be explicitly True to confirm recruiter reviewed and approved bulk sending.",
    )
    skip_already_invited: bool = True


class EmailLogResponse(BaseModel):
    id: int
    company_id: int
    recruiter_id: Optional[int] = None
    candidate_id: int
    campaign_id: int
    bulk_batch_id: Optional[str] = None
    recipient_email: str
    subject: str
    template_type: str
    provider: str
    provider_message_id: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    attempt_count: int
    created_at: datetime
    updated_at: datetime
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
