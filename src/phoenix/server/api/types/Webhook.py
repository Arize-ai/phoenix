from datetime import datetime
from typing import Optional

import strawberry
from strawberry import Info
from strawberry.relay import Node, NodeID

from phoenix.server.api.context import Context
from phoenix.server.api.events import webhook_records
from phoenix.server.api.types.WebhookDelivery import WebhookDelivery, to_gql_webhook_delivery


@strawberry.type
class Webhook(Node):
    id: NodeID[int]
    name: str
    description: Optional[str]
    url: str
    event_types: list[str]
    enabled: bool
    disabled_reason: Optional[str] = strawberry.field(
        description="Why Phoenix turned the webhook off."
    )
    disabled_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    @strawberry.field
    async def deliveries(self, info: Info[Context, None]) -> list[WebhookDelivery]:
        event_bus = info.context.event_bus
        return [
            to_gql_webhook_delivery(delivery, event=event_bus.get_event(event_id=delivery.event_id))
            for delivery in event_bus.list_deliveries(webhook_id=self.id)
        ]


def to_gql_webhook(webhook: webhook_records.Webhook) -> Webhook:
    return Webhook(
        id=webhook.id,
        name=webhook.name,
        description=webhook.description,
        url=webhook.url,
        event_types=[event_type.value for event_type in webhook.event_types],
        enabled=webhook.enabled,
        disabled_reason=webhook.disabled_reason,
        disabled_at=webhook.disabled_at,
        created_at=webhook.created_at,
        updated_at=webhook.updated_at,
    )
