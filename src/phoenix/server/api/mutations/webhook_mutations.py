from typing import Optional
from uuid import uuid4

import httpx2
import strawberry
from strawberry import UNSET, Info
from strawberry.relay import GlobalID

from phoenix.db.helpers import current_database_time
from phoenix.server.api.auth import (
    IsAdminIfAuthEnabled,
    IsNotReadOnly,
    IsNotViewer,
    IsWebhooksEnabled,
)
from phoenix.server.api.context import Context
from phoenix.server.api.events.actor import get_actor
from phoenix.server.api.events.event_payloads import WebhookTestEvent, WebhookTestEventData
from phoenix.server.api.events.event_types import EventAction, EventResource, EventType
from phoenix.server.api.exceptions import BadRequest, NotFound
from phoenix.server.api.queries import Query
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Webhook import Webhook, to_gql_webhook
from phoenix.server.api.types.WebhookDelivery import WebhookDelivery, to_gql_webhook_delivery


@strawberry.input
class CreateWebhookInput:
    name: str
    description: Optional[str] = None
    url: str
    event_types: list[str]


@strawberry.type
class CreateWebhookMutationPayload:
    webhook: Webhook
    secret: str = strawberry.field(
        description="The signing secret. It is returned only when the webhook is created."
    )
    query: Query


@strawberry.input
class PatchWebhookInput:
    webhook_id: GlobalID
    name: Optional[str] = UNSET
    description: Optional[str] = UNSET
    url: Optional[str] = UNSET
    event_types: Optional[list[str]] = UNSET
    enabled: Optional[bool] = UNSET


@strawberry.type
class WebhookMutationPayload:
    webhook: Webhook
    query: Query


@strawberry.input
class DeleteWebhookInput:
    webhook_id: GlobalID


@strawberry.type
class DeleteWebhookMutationPayload:
    webhook_id: GlobalID
    query: Query


@strawberry.input
class SendWebhookTestEventInput:
    webhook_id: GlobalID


@strawberry.type
class SendWebhookTestEventMutationPayload:
    delivery: WebhookDelivery
    query: Query


@strawberry.type
class WebhookMutationMixin:
    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled]
    )  # type: ignore
    async def create_webhook(
        self, info: Info[Context, None], input: CreateWebhookInput
    ) -> CreateWebhookMutationPayload:
        webhook = info.context.event_bus.create_webhook(
            name=input.name,
            description=input.description,
            url=_validate_url(input.url),
            event_types=_parse_event_types(input.event_types),
            created_by=info.context.user_id,
        )
        return CreateWebhookMutationPayload(
            webhook=to_gql_webhook(webhook), secret=webhook.secret, query=Query()
        )

    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled]
    )  # type: ignore
    async def patch_webhook(
        self, info: Info[Context, None], input: PatchWebhookInput
    ) -> WebhookMutationPayload:
        event_bus = info.context.event_bus
        webhook_id = _get_webhook_id(input.webhook_id)
        if (webhook := event_bus.get_webhook(webhook_id=webhook_id)) is None:
            raise NotFound(f"Webhook not found: {input.webhook_id}")
        updated_webhook = event_bus.update_webhook(
            webhook_id=webhook_id,
            name=webhook.name if input.name is UNSET or input.name is None else input.name,
            description=webhook.description if input.description is UNSET else input.description,
            url=webhook.url
            if input.url is UNSET or input.url is None
            else _validate_url(input.url),
            event_types=(
                webhook.event_types
                if input.event_types is UNSET or input.event_types is None
                else _parse_event_types(input.event_types)
            ),
            enabled=(
                webhook.enabled
                if input.enabled is UNSET or input.enabled is None
                else input.enabled
            ),
        )
        assert updated_webhook is not None
        return WebhookMutationPayload(webhook=to_gql_webhook(updated_webhook), query=Query())

    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled]
    )  # type: ignore
    async def delete_webhook(
        self, info: Info[Context, None], input: DeleteWebhookInput
    ) -> DeleteWebhookMutationPayload:
        webhook_id = _get_webhook_id(input.webhook_id)
        if info.context.event_bus.delete_webhook(webhook_id=webhook_id) is None:
            raise NotFound(f"Webhook not found: {input.webhook_id}")
        return DeleteWebhookMutationPayload(webhook_id=input.webhook_id, query=Query())

    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled]
    )  # type: ignore
    async def send_webhook_test_event(
        self, info: Info[Context, None], input: SendWebhookTestEventInput
    ) -> SendWebhookTestEventMutationPayload:
        event_bus = info.context.event_bus
        webhook_id = _get_webhook_id(input.webhook_id)
        async with info.context.db.read() as session:
            event = WebhookTestEvent(
                id=str(uuid4()),
                type=EventType.WEBHOOK_TEST,
                resource_type=EventResource.WEBHOOK,
                action=EventAction.TEST,
                timestamp=await current_database_time(session, info.context.db.dialect),
                actor=await get_actor(session, principal=info.context.principal),
                data=WebhookTestEventData(),
            )
        if event_bus.get_webhook(webhook_id=webhook_id) is None:
            raise NotFound(f"Webhook not found: {input.webhook_id}")
        (delivery,) = event_bus.add_event(event=event, webhook_ids=[webhook_id])
        return SendWebhookTestEventMutationPayload(
            delivery=to_gql_webhook_delivery(
                delivery, event=event_bus.get_event(event_id=delivery.event_id)
            ),
            query=Query(),
        )


def _get_webhook_id(global_id: GlobalID) -> int:
    try:
        return from_global_id_with_expected_type(global_id, expected_type_name=Webhook.__name__)
    except ValueError:
        raise BadRequest(f"Invalid webhook ID: {global_id}")


def _validate_url(url: str) -> str:
    stripped_url = url.strip()
    try:
        endpoint = httpx2.URL(stripped_url)
    except httpx2.InvalidURL:
        endpoint = None
    if endpoint is None or endpoint.scheme != "https" or not endpoint.host or endpoint.userinfo:
        raise BadRequest(
            "Enter an HTTPS URL without a username or password, such as "
            "https://example.com/webhooks"
        )
    return stripped_url


def _parse_event_types(event_types: list[str]) -> list[EventType]:
    known_event_types = {event_type.value for event_type in EventType}
    if unknown_event_types := [
        event_type for event_type in event_types if event_type not in known_event_types
    ]:
        raise BadRequest(f"Unknown event types: {', '.join(unknown_event_types)}")
    return [EventType(event_type) for event_type in event_types]
