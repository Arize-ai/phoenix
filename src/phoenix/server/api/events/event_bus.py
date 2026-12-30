from collections.abc import Awaitable, Mapping
from datetime import datetime
from typing import Literal, Optional, Protocol
from uuid import uuid4

from sqlalchemy import exists, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect, current_database_time
from phoenix.server.api.events.actor import get_actor
from phoenix.server.api.events.event_payloads import (
    Actor,
    Event,
    NamedParentReference,
    ParentReference,
    PromptVersionTagEvent,
    PromptVersionTagEventData,
    WebhookTestEvent,
    WebhookTestEventData,
)
from phoenix.server.api.events.event_types import EventAction, EventResource, EventType
from phoenix.server.api.routers.v1.prompt_models import PromptVersionTag
from phoenix.server.bearer_auth import PhoenixUser


class EventBus:
    """Publishes a change to the enabled destinations that receive its event type. The event is
    stored in the event log with one pending delivery per destination, in the transaction of
    the change, and the delivery worker sends it. Nothing is written while `enabled` is False."""

    def __init__(self, *, enabled: bool) -> None:
        self.enabled = enabled

    async def publish_event(
        self,
        session: AsyncSession,
        *,
        event_type: Literal[
            EventType.PROMPT_VERSION_TAG_CREATED,
            EventType.PROMPT_VERSION_TAG_UPDATED,
            EventType.PROMPT_VERSION_TAG_DELETED,
        ],
        row: models.PromptVersionTag,
        principal: Optional[PhoenixUser],
    ) -> None:
        """Publish the event for a change made in this session's transaction, so it commits or
        rolls back with the change.

        Args:
            session: The session that makes the change. Its pending changes are flushed.
            event_type: What happened to the row.
            row: The row after a create or an update, or as it was before a delete.
            principal: The request's principal, or None when authentication is disabled.
        """
        if not self.enabled:
            return
        destination_ids = (
            await session.scalars(
                select(models.EventDestination.id)
                .where(
                    models.EventDestination.enabled,
                    exists().where(
                        models.DestinationEventType.destination_id == models.EventDestination.id,
                        models.DestinationEventType.event_type == event_type,
                    ),
                )
                .order_by(models.EventDestination.id)
                .with_for_update(read=True, key_share=True)
            )
        ).all()
        if not destination_ids:
            return
        await session.flush()
        dialect = SupportedSQLDialect(session.get_bind().dialect.name)
        timestamp = await current_database_time(session, dialect)
        event = await _PAYLOAD_BUILDERS[event_type.resource](
            session,
            event_id=str(uuid4()),
            event_type=event_type,
            timestamp=timestamp,
            actor=await get_actor(session, principal=principal),
            row=row,
        )
        event_row_id = await _insert_event(session, event=event)
        await session.execute(
            insert(models.Delivery),
            [
                dict(
                    event_id=event_row_id,
                    destination_id=destination_id,
                    status="pending",
                    num_attempts=0,
                    next_attempt_at=timestamp,
                )
                for destination_id in destination_ids
            ],
        )


async def publish_test_event(
    session: AsyncSession, *, destination_id: int, principal: Optional[PhoenixUser]
) -> models.Delivery:
    """Publish a test event to one destination only, whichever event types it receives."""
    dialect = SupportedSQLDialect(session.get_bind().dialect.name)
    timestamp = await current_database_time(session, dialect)
    event = WebhookTestEvent(
        id=str(uuid4()),
        type=EventType.WEBHOOK_TEST,
        resource_type=EventResource.WEBHOOK,
        action=EventAction.TEST,
        timestamp=timestamp,
        actor=await get_actor(session, principal=principal),
        data=WebhookTestEventData(),
    )
    delivery = models.Delivery(
        event_id=await _insert_event(session, event=event),
        destination_id=destination_id,
        next_attempt_at=timestamp,
    )
    session.add(delivery)
    await session.flush()
    return delivery


async def _insert_event(session: AsyncSession, *, event: Event) -> int:
    row = models.Event(
        event_type=event.type,
        payload=event.model_dump(mode="json"),
        created_at=event.timestamp,
    )
    session.add(row)
    await session.flush()
    return row.id


class _BuildPayload(Protocol):
    def __call__(
        self,
        session: AsyncSession,
        *,
        event_id: str,
        event_type: EventType,
        timestamp: datetime,
        actor: Optional[Actor],
        row: models.PromptVersionTag,
    ) -> Awaitable[Event]: ...


async def _build_prompt_version_tag_payload(
    session: AsyncSession,
    *,
    event_id: str,
    event_type: EventType,
    timestamp: datetime,
    actor: Optional[Actor],
    row: models.PromptVersionTag,
) -> PromptVersionTagEvent:
    prompt = await session.get_one(models.Prompt, row.prompt_id)
    return PromptVersionTagEvent(
        id=event_id,
        type=event_type,
        resource_type=EventResource.PROMPT_VERSION_TAG,
        action=event_type.action,
        timestamp=timestamp,
        actor=actor,
        data=PromptVersionTagEventData(
            prompt_version_tag=PromptVersionTag.from_orm_prompt_version_tag(row),
            prompt_version=ParentReference(
                id=str(GlobalID("PromptVersion", str(row.prompt_version_id)))
            ),
            prompt=NamedParentReference(
                id=str(GlobalID("Prompt", str(prompt.id))), name=prompt.name.root
            ),
        ),
    )


_PAYLOAD_BUILDERS: Mapping[EventResource, _BuildPayload] = {
    EventResource.PROMPT_VERSION_TAG: _build_prompt_version_tag_payload,
}

WEBHOOK_EVENT_TYPES: tuple[EventType, ...] = tuple(
    event_type for event_type in EventType if event_type.resource in _PAYLOAD_BUILDERS
)
"""The event types a webhook may receive."""
