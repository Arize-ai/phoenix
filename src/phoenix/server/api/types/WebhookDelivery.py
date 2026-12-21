from datetime import datetime
from enum import Enum
from typing import Optional

import strawberry
from strawberry import Info
from strawberry.relay import Node, NodeID

from phoenix.server.api.context import Context
from phoenix.server.api.events import webhook_records
from phoenix.server.api.types.WebhookDeliveryAttempt import (
    WebhookDeliveryAttempt,
    to_gql_webhook_delivery_attempt,
)


@strawberry.enum
class WebhookDeliveryStatus(Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    DONE = "DONE"
    ERROR = "ERROR"
    FAILED = "FAILED"


@strawberry.type
class WebhookDelivery(Node):
    id: NodeID[int]
    event_id: str = strawberry.field(
        description="The ID of the event, sent as the webhook-id header of every attempt."
    )
    event_type: str
    payload: str = strawberry.field(description="The JSON body of every attempt.")
    status: WebhookDeliveryStatus
    last_status_code: Optional[int]
    error: Optional[str]
    cooldown_until: Optional[datetime] = strawberry.field(description="When the next retry is due.")
    created_at: datetime
    updated_at: datetime

    @strawberry.field
    async def attempts(self, info: Info[Context, None]) -> list[WebhookDeliveryAttempt]:
        return [
            to_gql_webhook_delivery_attempt(attempt)
            for attempt in info.context.event_bus.list_attempts(delivery_id=self.id)
        ]


def to_gql_webhook_delivery(
    delivery: webhook_records.WebhookDelivery, *, event: webhook_records.WebhookEvent
) -> WebhookDelivery:
    return WebhookDelivery(
        id=delivery.id,
        event_id=event.event_id,
        event_type=event.type.value,
        payload=event.payload,
        status=WebhookDeliveryStatus(delivery.status),
        last_status_code=delivery.last_status_code,
        error=delivery.error,
        cooldown_until=delivery.cooldown_until,
        created_at=delivery.created_at,
        updated_at=delivery.updated_at,
    )
