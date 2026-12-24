from datetime import datetime
from enum import Enum
from typing import Optional

import strawberry
from strawberry import Info
from strawberry.relay import Node, NodeID

from phoenix.db import models
from phoenix.server.api.context import Context
from phoenix.server.api.types.DeliveryAttempt import DeliveryAttempt, to_gql_delivery_attempt


@strawberry.enum
class DeliveryStatus(Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"


@strawberry.type
class Delivery(Node):
    id: NodeID[int]
    event_log_id: strawberry.Private[int]
    status: DeliveryStatus
    num_attempts: int
    next_attempt_at: Optional[datetime] = strawberry.field(
        description="When the next attempt is due, while the delivery is pending."
    )
    created_at: datetime

    @strawberry.field(
        description="The ID of the event, sent as the webhook-id header of every attempt."
    )  # type: ignore
    async def event_id(self, info: Info[Context, None]) -> str:
        event_id: str = await info.context.data_loaders.event_log_fields.load(
            (self.event_log_id, models.EventLog.event_id)
        )
        return event_id

    @strawberry.field
    async def event_type(self, info: Info[Context, None]) -> str:
        event_type: str = await info.context.data_loaders.event_log_fields.load(
            (self.event_log_id, models.EventLog.type)
        )
        return event_type

    @strawberry.field(description="The event as JSON, exactly the request body of every attempt.")  # type: ignore
    async def payload(self, info: Info[Context, None]) -> str:
        payload: str = await info.context.data_loaders.event_log_fields.load(
            (self.event_log_id, models.EventLog.payload)
        )
        return payload

    @strawberry.field(description="The attempts to send the delivery, oldest first.")  # type: ignore
    async def attempts(self, info: Info[Context, None]) -> list[DeliveryAttempt]:
        return [
            to_gql_delivery_attempt(attempt)
            for attempt in await info.context.data_loaders.delivery_attempts_by_delivery.load(
                self.id
            )
        ]


def to_gql_delivery(delivery: models.Delivery) -> Delivery:
    return Delivery(
        id=delivery.id,
        event_log_id=delivery.event_log_id,
        status=DeliveryStatus(delivery.status),
        num_attempts=delivery.num_attempts,
        next_attempt_at=delivery.next_attempt_at if delivery.status == "pending" else None,
        created_at=delivery.created_at,
    )
