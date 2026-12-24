import socket
from collections.abc import Sequence
from typing import Optional

import strawberry
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from strawberry import UNSET, Info
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.types.destinations import DestinationConfig, WebhookDestinationConfig
from phoenix.server.api.auth import (
    IsAdminIfAuthEnabled,
    IsNotReadOnly,
    IsNotViewer,
    IsWebhooksEnabled,
)
from phoenix.server.api.context import Context
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.events.recorder import ROUTABLE_EVENT_TYPES
from phoenix.server.api.exceptions import AlreadyExists, BadRequest, NotFound
from phoenix.server.api.queries import Query
from phoenix.server.api.types.Delivery import Delivery, to_gql_delivery
from phoenix.server.api.types.Destination import (
    Destination,
    decrypt_destination_config,
    to_gql_destination,
)
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.deliveries.signing import generate_signing_secret
from phoenix.server.deliveries.url_guard import AllowedHost, BlockedUrlError, check_url

_MAX_NAME_LENGTH = 255
_MAX_URL_LENGTH = 2048


@strawberry.input
class CreateWebhookDestinationInput:
    name: str
    url: str
    event_types: list[str]


@strawberry.type
class CreateWebhookDestinationMutationPayload:
    destination: Destination
    signing_secret: str = strawberry.field(
        description="The secret that signs the webhook's requests. No other response has it."
    )
    query: Query


@strawberry.input
class PatchWebhookDestinationInput:
    destination_id: GlobalID
    name: Optional[str] = UNSET
    url: Optional[str] = UNSET
    event_types: Optional[list[str]] = strawberry.field(
        default=UNSET, description="Replaces the event types the destination receives."
    )
    enabled: Optional[bool] = strawberry.field(
        default=UNSET,
        description=(
            "Turning a destination off drops its pending deliveries, and it receives no events "
            "while it is off. A test event is still sent to it, once, with no retry."
        ),
    )


@strawberry.type
class DestinationMutationPayload:
    destination: Destination
    query: Query


@strawberry.input
class DeleteDestinationInput:
    destination_id: GlobalID


@strawberry.type
class DeleteDestinationMutationPayload:
    destination_id: GlobalID
    query: Query


@strawberry.input
class SendDestinationTestEventInput:
    destination_id: GlobalID


@strawberry.type
class SendDestinationTestEventMutationPayload:
    delivery: Delivery
    query: Query


@strawberry.type
class DestinationMutationMixin:
    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled]
    )  # type: ignore
    async def create_webhook_destination(
        self, info: Info[Context, None], input: CreateWebhookDestinationInput
    ) -> CreateWebhookDestinationMutationPayload:
        _check_name(input.name)
        event_types = _parse_event_types(input.event_types)
        await _check_webhook_url(url=input.url, allowed_hosts=info.context.webhooks_allowed_hosts)
        signing_secret = generate_signing_secret()
        config = DestinationConfig(
            root=WebhookDestinationConfig(
                type="webhook", url=input.url, signing_secret=signing_secret
            )
        )
        destination = models.Destination(
            name=input.name,
            type="webhook",
            config=info.context.encrypt(config.model_dump_json().encode()),
            user_id=info.context.user_id,
        )
        try:
            async with info.context.db() as session:
                session.add(destination)
                await session.flush()
                await _set_event_routes(
                    session, destination_id=destination.id, event_types=event_types
                )
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            raise AlreadyExists(f"A destination named '{input.name}' already exists.")
        return CreateWebhookDestinationMutationPayload(
            destination=to_gql_destination(destination),
            signing_secret=signing_secret,
            query=Query(),
        )

    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled]
    )  # type: ignore
    async def patch_webhook_destination(
        self, info: Info[Context, None], input: PatchWebhookDestinationInput
    ) -> DestinationMutationPayload:
        destination_id = _get_destination_id(input.destination_id)
        name = input.name if input.name is not UNSET and input.name is not None else None
        if name is not None:
            _check_name(name)
        event_types = (
            _parse_event_types(input.event_types)
            if input.event_types is not UNSET and input.event_types is not None
            else None
        )
        url = input.url if input.url is not UNSET and input.url is not None else None
        if url is not None:
            await _check_webhook_url(url=url, allowed_hosts=info.context.webhooks_allowed_hosts)
        try:
            async with info.context.db() as session:
                destination = await session.get(models.Destination, destination_id)
                if destination is None:
                    raise NotFound(f"Destination not found: {input.destination_id}")
                if name is not None:
                    destination.name = name
                if url is not None:
                    config = decrypt_destination_config(
                        config=destination.config, decrypt=info.context.decrypt
                    )
                    destination.config = info.context.encrypt(
                        DestinationConfig(
                            root=WebhookDestinationConfig(
                                type="webhook", url=url, signing_secret=config.signing_secret
                            )
                        )
                        .model_dump_json()
                        .encode()
                    )
                if input.enabled is not UNSET and input.enabled is not None:
                    destination.enabled = input.enabled
                    if not input.enabled:
                        await session.execute(
                            delete(models.Delivery).where(
                                models.Delivery.destination_id == destination_id,
                                models.Delivery.status == "pending",
                            )
                        )
                if event_types is not None:
                    await _set_event_routes(
                        session, destination_id=destination_id, event_types=event_types
                    )
                destination.updated_at = func.now()
                await session.flush()
                await session.refresh(destination)
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            raise AlreadyExists(f"A destination named '{name}' already exists.")
        return DestinationMutationPayload(
            destination=to_gql_destination(destination), query=Query()
        )

    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled]
    )  # type: ignore
    async def delete_destination(
        self, info: Info[Context, None], input: DeleteDestinationInput
    ) -> DeleteDestinationMutationPayload:
        destination_id = _get_destination_id(input.destination_id)
        async with info.context.db() as session:
            deleted_id = await session.scalar(
                delete(models.Destination)
                .where(models.Destination.id == destination_id)
                .returning(models.Destination.id)
            )
        if deleted_id is None:
            raise NotFound(f"Destination not found: {input.destination_id}")
        return DeleteDestinationMutationPayload(destination_id=input.destination_id, query=Query())

    @strawberry.mutation(
        description=(
            "Sends a destination.test event to the destination, even while it is off. It is "
            "tried once, with no retry."
        ),
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled],
    )  # type: ignore
    async def send_destination_test_event(
        self, info: Info[Context, None], input: SendDestinationTestEventInput
    ) -> SendDestinationTestEventMutationPayload:
        destination_id = _get_destination_id(input.destination_id)
        async with info.context.db() as session:
            if (
                await session.scalar(
                    select(models.Destination.id).where(models.Destination.id == destination_id)
                )
                is None
            ):
                raise NotFound(f"Destination not found: {input.destination_id}")
            delivery = await info.context.event_recorder.record_test_event(
                session, destination_id=destination_id, principal=info.context.principal
            )
        return SendDestinationTestEventMutationPayload(
            delivery=to_gql_delivery(delivery), query=Query()
        )


def _get_destination_id(global_id: GlobalID) -> int:
    try:
        return from_global_id_with_expected_type(global_id, Destination.__name__)
    except ValueError:
        raise BadRequest(f"Invalid destination ID: {global_id}")


def _check_name(name: str) -> None:
    if not name.strip():
        raise BadRequest("The name must not be empty.")
    if len(name) > _MAX_NAME_LENGTH:
        raise BadRequest(f"The name must be at most {_MAX_NAME_LENGTH} characters.")


def _parse_event_types(event_types: list[str]) -> list[EventType]:
    if not event_types:
        raise BadRequest("Choose at least one event type.")
    if refused_event_types := [
        event_type for event_type in event_types if event_type not in ROUTABLE_EVENT_TYPES
    ]:
        raise BadRequest(
            f"Webhooks cannot receive {', '.join(refused_event_types)}. "
            f"Choose from {', '.join(sorted(ROUTABLE_EVENT_TYPES))}."
        )
    return [EventType(event_type) for event_type in dict.fromkeys(event_types)]


async def _check_webhook_url(*, url: str, allowed_hosts: Sequence[AllowedHost]) -> None:
    if len(url) > _MAX_URL_LENGTH:
        raise BadRequest(f"The URL must be at most {_MAX_URL_LENGTH} characters.")
    try:
        checked_url = await check_url(url=url, allowed_hosts=allowed_hosts)
    except BlockedUrlError as error:
        raise BadRequest(str(error)) from error
    except socket.gaierror:
        raise BadRequest("The URL's host cannot be found.") from None
    if checked_url.url.userinfo:
        raise BadRequest("The URL must not include a username or password.")


async def _set_event_routes(
    session: AsyncSession, *, destination_id: int, event_types: list[EventType]
) -> None:
    await session.execute(
        delete(models.EventRoute).where(models.EventRoute.destination_id == destination_id)
    )
    if event_types:
        await session.execute(
            insert(models.EventRoute),
            [
                dict(destination_id=destination_id, event_type=event_type)
                for event_type in event_types
            ],
        )
