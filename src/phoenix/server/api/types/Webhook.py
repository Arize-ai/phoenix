from datetime import datetime
from typing import Optional

import strawberry
from strawberry import UNSET, Info
from strawberry.relay import Connection, Node, NodeID

from phoenix.db import models
from phoenix.server.api.context import Context
from phoenix.server.api.extensions import RequireForwardPaginationExtension
from phoenix.server.api.types.pagination import (
    Cursor,
    CursorString,
    connection_from_cursors_and_nodes,
)
from phoenix.server.api.types.WebhookDelivery import WebhookDelivery, to_gql_webhook_delivery


@strawberry.type(description="Receives events as signed HTTP POST requests at a URL.")
class Webhook(Node):
    id: NodeID[int]
    name: str
    url: str
    enabled: bool
    created_at: datetime
    updated_at: datetime

    @strawberry.field(description="The event types the webhook receives.")  # type: ignore
    async def event_types(self, info: Info[Context, None]) -> list[str]:
        return await info.context.data_loaders.event_types_by_destination.load(self.id)

    @strawberry.field(
        description="The deliveries to the webhook, newest first.",
        extensions=[RequireForwardPaginationExtension()],
    )  # type: ignore
    async def deliveries(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[WebhookDelivery]:
        after_delivery_id = Cursor.from_string(after).rowid if after else None
        deliveries = await info.context.data_loaders.deliveries_by_destination.load(
            (self.id, first + 1, after_delivery_id)
        )
        return connection_from_cursors_and_nodes(
            cursors_and_nodes=[
                (Cursor(rowid=delivery.id), to_gql_webhook_delivery(delivery))
                for delivery in deliveries[:first]
            ],
            has_previous_page=False,
            has_next_page=len(deliveries) > first,
        )


def to_gql_webhook(destination: models.EventDestination) -> Webhook:
    return Webhook(
        id=destination.id,
        name=destination.name,
        url=destination.config.url,
        enabled=destination.enabled,
        created_at=destination.created_at,
        updated_at=destination.updated_at,
    )
