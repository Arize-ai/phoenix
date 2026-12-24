from datetime import datetime
from enum import Enum
from typing import Annotated, Callable, Optional, Union

import strawberry
from strawberry import UNSET, Info
from strawberry.relay import Connection, Node, NodeID

from phoenix.db import models
from phoenix.db.types import destinations as destination_types
from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.extensions import RequireForwardPaginationExtension
from phoenix.server.api.types.Delivery import Delivery, to_gql_delivery
from phoenix.server.api.types.GenerativeModelCustomProvider import UnparsableConfig
from phoenix.server.api.types.pagination import (
    Cursor,
    CursorString,
    connection_from_cursors_and_nodes,
)


@strawberry.enum
class DestinationType(Enum):
    WEBHOOK = "webhook"


@strawberry.type
class WebhookDestinationConfig:
    url: str


DestinationConfig = Annotated[
    Union[WebhookDestinationConfig, UnparsableConfig],
    strawberry.union("DestinationConfig"),
]

_UNREADABLE_CONFIG_MESSAGE = (
    "The destination's settings cannot be read because the server's secret changed. Delete "
    "the destination and create it again."
)


def decrypt_destination_config(
    *, config: bytes, decrypt: Callable[[bytes], bytes]
) -> destination_types.DestinationConfigType:
    try:
        return destination_types.DestinationConfig.model_validate_json(decrypt(config)).root
    except ValueError:
        # A validation error can quote the signing secret, so it is not chained.
        raise BadRequest(_UNREADABLE_CONFIG_MESSAGE) from None


@strawberry.type
class Destination(Node):
    id: NodeID[int]
    name: str
    type: DestinationType
    enabled: bool
    created_at: datetime
    updated_at: datetime
    encrypted_config: strawberry.Private[bytes]

    @strawberry.field(description="Where the destination sends events. It has no secrets.")  # type: ignore
    def config(self, info: Info[Context, None]) -> DestinationConfig:
        try:
            config = decrypt_destination_config(
                config=self.encrypted_config, decrypt=info.context.decrypt
            )
        except BadRequest:
            return UnparsableConfig(parse_error=_UNREADABLE_CONFIG_MESSAGE)
        return WebhookDestinationConfig(url=config.url)

    @strawberry.field(description="The event types the destination receives.")  # type: ignore
    async def event_types(self, info: Info[Context, None]) -> list[str]:
        return await info.context.data_loaders.event_types_by_destination.load(self.id)

    @strawberry.field(
        description="The deliveries to the destination, newest first.",
        extensions=[RequireForwardPaginationExtension()],
    )  # type: ignore
    async def deliveries(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[Delivery]:
        after_delivery_id = Cursor.from_string(after).rowid if isinstance(after, str) else None
        deliveries = await info.context.data_loaders.deliveries_by_destination.load(
            (self.id, first + 1, after_delivery_id)
        )
        return connection_from_cursors_and_nodes(
            cursors_and_nodes=[
                (Cursor(rowid=delivery.id), to_gql_delivery(delivery))
                for delivery in deliveries[:first]
            ],
            has_previous_page=False,
            has_next_page=len(deliveries) > first,
        )


def to_gql_destination(destination: models.Destination) -> Destination:
    return Destination(
        id=destination.id,
        name=destination.name,
        type=DestinationType(destination.type),
        enabled=destination.enabled,
        created_at=destination.created_at,
        updated_at=destination.updated_at,
        encrypted_config=destination.config,
    )
