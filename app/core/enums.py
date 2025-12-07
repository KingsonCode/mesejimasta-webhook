# mesejimasta_site/webhook/app/core/enums.py
from __future__ import annotations

import enum


class SenderType(str, enum.Enum):
    SHARED = "shared"
    CLIENT_OWNED = "client_owned"


class CampaignStatus(str, enum.Enum):
    DRAFT = "draft"
    READY_TO_VALIDATE = "ready_to_validate"
    VALIDATING = "validating"
    READY_TO_SEND = "ready_to_send"
    SCHEDULED = "scheduled"
    SENDING = "sending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ValidationStatus(str, enum.Enum):
    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"


class MessageStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
