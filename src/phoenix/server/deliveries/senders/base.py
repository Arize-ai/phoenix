"""The steps the delivery worker takes to send a delivery to a destination."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional, Protocol, TypeVar

from phoenix.db.models import DeliveryAttemptErrorType, DeliveryStatus
from phoenix.db.types.destinations import DestinationConfigType

RequestT = TypeVar("RequestT")
ResponseT = TypeVar("ResponseT")


@dataclass(frozen=True)
class ClaimedDelivery:
    delivery_id: int
    destination_id: int
    num_attempts: int
    """The delivery's attempt count after this claim. The attempt's result is written to the
    delivery only while the delivery still has it, so a later claim's result wins."""
    claimed_at: datetime
    destination_name: str
    event_type: str
    payload: dict[str, Any]
    destination_config: DestinationConfigType
    destination_secret: str = field(repr=False)


@dataclass(frozen=True)
class DeliveryAttemptResult:
    status: DeliveryStatus
    """The delivery's status after the attempt. A pending delivery is tried again."""
    status_code: Optional[int]
    error_type: Optional[DeliveryAttemptErrorType]


class DestinationSender(Protocol[RequestT, ResponseT]):
    def build_request(self, *, delivery: ClaimedDelivery) -> RequestT: ...

    async def send_request(self, *, request: RequestT) -> ResponseT: ...

    def classify_result(self, *, response: ResponseT) -> DeliveryAttemptResult: ...
