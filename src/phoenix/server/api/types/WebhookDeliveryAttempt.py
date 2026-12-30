from datetime import datetime
from enum import Enum
from typing import Optional

import strawberry
from strawberry.relay import Node, NodeID

from phoenix.db import models


@strawberry.enum
class WebhookDeliveryAttemptErrorType(Enum):
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    TLS_ERROR = "tls_error"
    BLOCKED_ADDRESS = "blocked_address"
    HTTP_ERROR = "http_error"


@strawberry.type(description="One try at sending a delivery.")
class WebhookDeliveryAttempt(Node):
    id: NodeID[int]
    started_at: datetime
    duration_ms: int
    status_code: Optional[int] = strawberry.field(
        description="The status code of the response, or null when none arrived."
    )
    error_type: Optional[WebhookDeliveryAttemptErrorType] = strawberry.field(
        description="Why the attempt failed, or null when it succeeded."
    )


def to_gql_webhook_delivery_attempt(attempt: models.DeliveryAttempt) -> WebhookDeliveryAttempt:
    return WebhookDeliveryAttempt(
        id=attempt.id,
        started_at=attempt.started_at,
        duration_ms=attempt.duration_ms,
        status_code=attempt.status_code,
        error_type=(
            WebhookDeliveryAttemptErrorType(attempt.error_type)
            if attempt.error_type is not None
            else None
        ),
    )
