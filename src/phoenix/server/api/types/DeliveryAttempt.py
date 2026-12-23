from datetime import datetime
from enum import Enum
from typing import Optional

import strawberry
from strawberry.relay import Node, NodeID

from phoenix.db import models


@strawberry.enum
class DeliveryAttemptErrorType(Enum):
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    TLS_ERROR = "tls_error"
    BLOCKED_ADDRESS = "blocked_address"
    HTTP_ERROR = "http_error"


@strawberry.type
class DeliveryAttempt(Node):
    id: NodeID[int]
    started_at: datetime
    duration_ms: int
    status_code: Optional[int] = strawberry.field(
        description="The status code of the response, when one arrived."
    )
    error_type: Optional[DeliveryAttemptErrorType] = strawberry.field(
        description="Why the attempt failed, when it did."
    )


def to_gql_delivery_attempt(attempt: models.DeliveryAttempt) -> DeliveryAttempt:
    return DeliveryAttempt(
        id=attempt.id,
        started_at=attempt.started_at,
        duration_ms=attempt.duration_ms,
        status_code=attempt.status_code,
        error_type=(
            DeliveryAttemptErrorType(attempt.error_type) if attempt.error_type is not None else None
        ),
    )
