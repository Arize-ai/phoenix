from datetime import datetime
from enum import Enum
from typing import Any, Optional

import strawberry
from strawberry import Info
from strawberry.relay import Node, NodeID
from strawberry.scalars import JSON

from phoenix.db import models
from phoenix.server.api.context import Context
from phoenix.server.api.types.WebhookDeliveryAttempt import (
    WebhookDeliveryAttempt,
    to_gql_webhook_delivery_attempt,
)


@strawberry.enum
class WebhookDeliveryStatus(Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"


@strawberry.type(description="One event sent to one webhook.")
class WebhookDelivery(Node):
    id: NodeID[int]
    event_row_id: strawberry.Private[int]
    status: WebhookDeliveryStatus
    num_attempts: int
    next_attempt_at: Optional[datetime] = strawberry.field(
        description="When the next attempt is due, or null when none is left to make."
    )
    created_at: datetime

    @strawberry.field(
        description="The payload's `id`, sent as the `webhook-id` header of every attempt."
    )  # type: ignore
    async def event_id(self, info: Info[Context, None]) -> str:
        event_id: str = (await self._load_payload(info))["id"]
        return event_id

    @strawberry.field
    async def event_type(self, info: Info[Context, None]) -> str:
        event_type: str = await info.context.data_loaders.event_fields.load(
            (self.event_row_id, models.Event.event_type)
        )
        return event_type

    @strawberry.field(description="The JSON body of every attempt's request.")  # type: ignore
    async def payload(self, info: Info[Context, None]) -> JSON:
        return JSON(await self._load_payload(info))

    @strawberry.field(description="The attempts to send the delivery, oldest first.")  # type: ignore
    async def attempts(self, info: Info[Context, None]) -> list[WebhookDeliveryAttempt]:
        attempts = await info.context.data_loaders.delivery_attempts_by_delivery.load(self.id)
        return [to_gql_webhook_delivery_attempt(attempt) for attempt in attempts]

    async def _load_payload(self, info: Info[Context, None]) -> dict[str, Any]:
        payload: dict[str, Any] = await info.context.data_loaders.event_fields.load(
            (self.event_row_id, models.Event.payload)
        )
        return payload


def to_gql_webhook_delivery(delivery: models.Delivery) -> WebhookDelivery:
    return WebhookDelivery(
        id=delivery.id,
        event_row_id=delivery.event_id,
        status=WebhookDeliveryStatus(delivery.status),
        num_attempts=delivery.num_attempts,
        next_attempt_at=delivery.next_attempt_at,
        created_at=delivery.created_at,
    )
