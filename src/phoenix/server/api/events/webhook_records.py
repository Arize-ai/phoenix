"""The records webhooks keep, in the shape of the tables they will become."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal, Optional

from phoenix.server.api.events.event_types import EventType

WebhookDeliveryStatus = Literal["PENDING", "RUNNING", "DONE", "ERROR", "FAILED"]


@dataclass
class Webhook:
    id: int
    name: str
    description: Optional[str]
    url: str
    event_types: list[EventType]
    secret: str
    enabled: bool
    created_by: Optional[int]
    created_at: datetime
    updated_at: datetime
    previous_secret: Optional[str] = None
    previous_secret_expires_at: Optional[datetime] = None
    headers: Optional[bytes] = None
    disabled_reason: Optional[str] = None
    disabled_at: Optional[datetime] = None


@dataclass(frozen=True)
class WebhookEvent:
    id: int
    event_id: str
    type: EventType
    payload: str
    created_at: datetime


@dataclass
class WebhookDelivery:
    id: int
    event_id: int
    webhook_id: int
    status: WebhookDeliveryStatus
    created_at: datetime
    updated_at: datetime
    attempts: int = 0
    claimed_at: Optional[datetime] = None
    claimed_by: Optional[str] = None
    cooldown_until: Optional[datetime] = None
    last_status_code: Optional[int] = None
    error: Optional[str] = None


@dataclass(frozen=True)
class WebhookDeliveryAttempt:
    id: int
    delivery_id: int
    attempt_number: int
    started_at: datetime
    duration: timedelta
    status_code: Optional[int]
    request_headers: dict[str, str]
    request_body: str
    response_body: Optional[str]
    error: Optional[str]


@dataclass(frozen=True)
class ClaimedDelivery:
    """A delivery the sender holds, with what it needs to send it."""

    delivery_id: int
    claimed_by: str
    attempts: int
    webhook_id: int
    url: str
    secret: str
    event_id: str
    event_type: EventType
    payload: str
