import socket
from collections.abc import Sequence
from typing import Optional

import strawberry
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from strawberry import UNSET, Info
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.types.destinations import WebhookDestinationConfig
from phoenix.server.api.auth import (
    IsAdminIfAuthEnabled,
    IsLocked,
    IsNotReadOnly,
    IsNotViewer,
    IsWebhooksEnabled,
)
from phoenix.server.api.context import Context
from phoenix.server.api.events.event_bus import WEBHOOK_EVENT_TYPES, publish_test_event
from phoenix.server.api.exceptions import AlreadyExists, BadRequest, NotFound
from phoenix.server.api.queries import Query
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Webhook import Webhook, to_gql_webhook
from phoenix.server.api.types.WebhookDelivery import WebhookDelivery, to_gql_webhook_delivery
from phoenix.server.deliveries.signing import generate_signing_secret
from phoenix.server.deliveries.url_guard import AllowedHost, BlockedUrlError, check_url


@strawberry.input
class CreateWebhookInput:
    name: str
    url: str
    event_types: list[str]


@strawberry.type
class CreateWebhookMutationPayload:
    webhook: Webhook
    signing_secret: str = strawberry.field(
        description="The secret that signs the webhook's requests. It is not shown again."
    )
    query: Query


@strawberry.input
class PatchWebhookInput:
    id: GlobalID
    name: Optional[str] = UNSET
    url: Optional[str] = UNSET
    event_types: Optional[list[str]] = strawberry.field(
        default=UNSET, description="Replaces the event types the webhook receives."
    )
    enabled: Optional[bool] = strawberry.field(
        default=UNSET,
        description="Turning a webhook off or on deletes its pending deliveries.",
    )


@strawberry.type
class PatchWebhookMutationPayload:
    webhook: Webhook
    query: Query


@strawberry.input
class DeleteWebhookInput:
    id: GlobalID


@strawberry.type
class DeleteWebhookMutationPayload:
    id: GlobalID
    query: Query


@strawberry.input
class SendWebhookTestEventInput:
    id: GlobalID


@strawberry.type
class SendWebhookTestEventMutationPayload:
    delivery: WebhookDelivery
    query: Query


@strawberry.type
class WebhookMutationMixin:
    @strawberry.mutation(
        permission_classes=[
            IsNotReadOnly,
            IsNotViewer,
            IsAdminIfAuthEnabled,
            IsLocked,
            IsWebhooksEnabled,
        ]
    )  # type: ignore
    async def create_webhook(
        self, info: Info[Context, None], input: CreateWebhookInput
    ) -> CreateWebhookMutationPayload:
        name = _validated_name(input.name)
        event_types = _validated_event_types(input.event_types)
        await _check_webhook_url(url=input.url, allowed_hosts=info.context.webhooks_allowed_hosts)
        signing_secret = generate_signing_secret()
        destination = models.EventDestination(
            name=name,
            type="webhook",
            enabled=True,
            config=WebhookDestinationConfig(type="webhook", url=input.url),
            secret=info.context.encrypt(signing_secret.encode()),
            user_id=info.context.user_id,
        )
        try:
            async with info.context.db() as session:
                session.add(destination)
                await session.flush()
                session.add_all(
                    models.DestinationEventType(
                        destination_id=destination.id, event_type=event_type
                    )
                    for event_type in event_types
                )
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            raise AlreadyExists(f"A webhook named '{name}' already exists.")
        return CreateWebhookMutationPayload(
            webhook=to_gql_webhook(destination), signing_secret=signing_secret, query=Query()
        )

    @strawberry.mutation(
        permission_classes=[
            IsNotReadOnly,
            IsNotViewer,
            IsAdminIfAuthEnabled,
            IsLocked,
            IsWebhooksEnabled,
        ]
    )  # type: ignore
    async def patch_webhook(
        self, info: Info[Context, None], input: PatchWebhookInput
    ) -> PatchWebhookMutationPayload:
        destination_id = _get_destination_id(input.id)
        name = _validated_name(input.name) if isinstance(input.name, str) else None
        event_types = (
            _validated_event_types(input.event_types)
            if isinstance(input.event_types, list)
            else None
        )
        url = input.url if isinstance(input.url, str) else None
        if url is not None:
            async with info.context.db() as session:
                config = await session.scalar(
                    select(models.EventDestination.config).where(
                        models.EventDestination.id == destination_id
                    )
                )
            if config is None:
                raise NotFound(f"Unknown webhook: {input.id}")
            if url != config.url:
                await _check_webhook_url(url=url, allowed_hosts=info.context.webhooks_allowed_hosts)
        try:
            async with info.context.db() as session:
                destination = await session.get(
                    models.EventDestination, destination_id, with_for_update=True
                )
                if destination is None:
                    raise NotFound(f"Unknown webhook: {input.id}")
                if name is not None:
                    destination.name = name
                if url is not None:
                    destination.config = WebhookDestinationConfig(type="webhook", url=url)
                if isinstance(input.enabled, bool) and input.enabled != destination.enabled:
                    destination.enabled = input.enabled
                    await session.execute(
                        delete(models.Delivery).where(
                            models.Delivery.destination_id == destination_id,
                            models.Delivery.status == "pending",
                        )
                    )
                if event_types is not None:
                    await session.execute(
                        delete(models.DestinationEventType).where(
                            models.DestinationEventType.destination_id == destination_id
                        )
                    )
                    session.add_all(
                        models.DestinationEventType(
                            destination_id=destination_id, event_type=event_type
                        )
                        for event_type in event_types
                    )
                destination.updated_at = func.now()
                await session.flush()
                await session.refresh(destination)
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            raise AlreadyExists(f"A webhook named '{name}' already exists.")
        return PatchWebhookMutationPayload(webhook=to_gql_webhook(destination), query=Query())

    @strawberry.mutation(
        permission_classes=[
            IsNotReadOnly,
            IsNotViewer,
            IsAdminIfAuthEnabled,
            IsLocked,
            IsWebhooksEnabled,
        ]
    )  # type: ignore
    async def delete_webhook(
        self, info: Info[Context, None], input: DeleteWebhookInput
    ) -> DeleteWebhookMutationPayload:
        async with info.context.db() as session:
            deleted_id = await session.scalar(
                delete(models.EventDestination)
                .where(models.EventDestination.id == _get_destination_id(input.id))
                .returning(models.EventDestination.id)
            )
        if deleted_id is None:
            raise NotFound(f"Unknown webhook: {input.id}")
        return DeleteWebhookMutationPayload(id=input.id, query=Query())

    @strawberry.mutation(
        description="Sends a test event to the webhook. A failed test event is not retried.",
        permission_classes=[
            IsNotReadOnly,
            IsNotViewer,
            IsAdminIfAuthEnabled,
            IsLocked,
            IsWebhooksEnabled,
        ],
    )  # type: ignore
    async def send_webhook_test_event(
        self, info: Info[Context, None], input: SendWebhookTestEventInput
    ) -> SendWebhookTestEventMutationPayload:
        destination_id = _get_destination_id(input.id)
        async with info.context.db() as session:
            enabled = await session.scalar(
                select(models.EventDestination.enabled)
                .where(models.EventDestination.id == destination_id)
                .with_for_update(read=True, key_share=True)
            )
            if enabled is None:
                raise NotFound(f"Unknown webhook: {input.id}")
            if not enabled:
                raise BadRequest("The webhook is turned off. Turn it on to send a test event.")
            delivery = await publish_test_event(
                session, destination_id=destination_id, principal=info.context.principal
            )
        return SendWebhookTestEventMutationPayload(
            delivery=to_gql_webhook_delivery(delivery), query=Query()
        )


def _get_destination_id(webhook_id: GlobalID) -> int:
    try:
        return from_global_id_with_expected_type(webhook_id, Webhook.__name__)
    except ValueError:
        raise BadRequest(f"Invalid webhook ID: {webhook_id}")


def _validated_name(name: str) -> str:
    if not (name := name.strip()):
        raise BadRequest("The name must not be empty.")
    return name


def _validated_event_types(event_types: Sequence[str]) -> list[str]:
    if not event_types:
        raise BadRequest("Choose at least one event type.")
    if refused_event_types := [
        event_type for event_type in event_types if event_type not in WEBHOOK_EVENT_TYPES
    ]:
        raise BadRequest(
            f"Webhooks cannot receive {', '.join(refused_event_types)}. "
            f"Choose from {', '.join(WEBHOOK_EVENT_TYPES)}."
        )
    return list(dict.fromkeys(event_types))


async def _check_webhook_url(*, url: str, allowed_hosts: Sequence[AllowedHost]) -> None:
    try:
        checked_url = await check_url(url=url, allowed_hosts=allowed_hosts)
    except BlockedUrlError as error:
        raise BadRequest(str(error)) from error
    except socket.gaierror as error:
        raise BadRequest("The URL's host cannot be found.") from error
    if checked_url.url.userinfo:
        raise BadRequest("The URL must not include a username or password.")
