from datetime import datetime
from typing import Optional

import strawberry
from strawberry.relay import Node, NodeID
from strawberry.scalars import JSON

from phoenix.server.api.events import webhook_records


@strawberry.type
class WebhookDeliveryAttempt(Node):
    id: NodeID[int]
    attempt_number: int
    started_at: datetime
    duration_ms: float
    status_code: Optional[int]
    request_headers: JSON
    request_body: str
    response_body: Optional[str] = strawberry.field(
        description="The start of the response body, up to 4 KB."
    )
    error: Optional[str]


def to_gql_webhook_delivery_attempt(
    attempt: webhook_records.WebhookDeliveryAttempt,
) -> WebhookDeliveryAttempt:
    return WebhookDeliveryAttempt(
        id=attempt.id,
        attempt_number=attempt.attempt_number,
        started_at=attempt.started_at,
        duration_ms=attempt.duration.total_seconds() * 1000,
        status_code=attempt.status_code,
        request_headers=JSON(attempt.request_headers),
        request_body=attempt.request_body,
        response_body=attempt.response_body,
        error=attempt.error,
    )
