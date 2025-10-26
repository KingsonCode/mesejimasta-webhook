# app/schemas/campaign.py
from __future__ import annotations

from pydantic import BaseModel, Field


class SendPayload(BaseModel):
    audience: list[str] = Field(default_factory=list)
    message: str = Field(..., min_length=1)
    branding_opt_in: bool = False


class SendResponse(BaseModel):
    accepted: int
    failed: int
    plan: str
    brandingApplied: bool
