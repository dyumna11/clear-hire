from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RecruiterRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    company_id: int | None = None
    company_name: str | None = None
    company_industry: str | None = None


class RecruiterLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class OnboardingUpdate(BaseModel):
    status: Literal["not_started", "in_progress", "completed", "skipped"]
    step: int = Field(default=0, ge=0, le=10)


class RecruiterResponse(BaseModel):
    id: int
    company_id: int
    name: str
    email: str
    role: str
    onboarding_status: str = "not_started"
    onboarding_step: int = 0
    onboarding_updated_at: datetime | None = None

    model_config = {
        "from_attributes": True
    }