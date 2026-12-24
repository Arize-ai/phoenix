"""Records the events destinations receive, in the transaction of the change they report."""

from collections.abc import Awaitable, Mapping
from datetime import datetime, timedelta, timezone
from secrets import randbits
from typing import Literal, Optional, Protocol
from uuid import UUID

from sqlalchemy import exists, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect, current_database_time
from phoenix.server.api.events.actor import get_actor
from phoenix.server.api.events.event_payloads import (
    Actor,
    DestinationTestEvent,
    DestinationTestEventData,
    Event,
    NamedParentReference,
    ParentReference,
    PromptVersionTagEvent,
    PromptVersionTagEventData,
)
from phoenix.server.api.events.event_types import EventAction, EventResource, EventType
from phoenix.server.api.routers.v1.prompt_models import PromptVersionTag
from phoenix.server.bearer_auth import PhoenixUser

_UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


class EventRecorder:
    """Writes a change that an enabled destination has an event route for to the event log,
    with one pending delivery per destination. Nothing is written while `enabled` is False."""

    def __init__(self, *, enabled: bool) -> None:
        self.enabled = enabled

    async def record_event(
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
        """Record the event for a change made in this session's transaction, so it commits or
        rolls back with the change.

        Args:
            session: The session that makes the change. Its pending changes are flushed.
            event_type: What happened to the row.
            row: The row after a create or an update, or as it was before a delete.
            principal: The request's principal, or None when authentication is disabled.
        """
        if not self.enabled:
            return
        # A destination deleted after this read would fail the delivery insert, and with it
        # the change; the key share lock makes the delete wait for this transaction instead.
        destination_ids = (
            await session.scalars(
                select(models.Destination.id)
                .where(
                    models.Destination.enabled,
                    exists().where(
                        models.EventRoute.destination_id == models.Destination.id,
                        models.EventRoute.event_type == event_type,
                    ),
                )
                .order_by(models.Destination.id)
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
            event_id=str(_generate_uuid7(timestamp=timestamp)),
            event_type=event_type,
            timestamp=timestamp,
            actor=await get_actor(session, principal=principal),
            row=row,
        )
        event_log_id = await _insert_event(session, event=event)
        await session.execute(
            insert(models.Delivery),
            [
                dict(
                    event_log_id=event_log_id,
                    destination_id=destination_id,
                    status="pending",
                    num_attempts=0,
                    next_attempt_at=timestamp,
                )
                for destination_id in destination_ids
            ],
        )

    async def record_test_event(
        self,
        session: AsyncSession,
        *,
        destination_id: int,
        principal: Optional[PhoenixUser],
    ) -> models.Delivery:
        """Record a test event with one pending delivery to the destination, which is sent even
        when the destination is off or has no event route for it.

        Args:
            session: The session that records the event.
            destination_id: The destination that receives the test event.
            principal: The request's principal, or None when authentication is disabled.

        Returns:
            The delivery of the test event.
        """
        dialect = SupportedSQLDialect(session.get_bind().dialect.name)
        timestamp = await current_database_time(session, dialect)
        event = DestinationTestEvent(
            id=str(_generate_uuid7(timestamp=timestamp)),
            type=EventType.DESTINATION_TEST,
            resource_type=EventResource.DESTINATION,
            action=EventAction.TEST,
            timestamp=timestamp,
            actor=await get_actor(session, principal=principal),
            data=DestinationTestEventData(),
        )
        event_log_id = await _insert_event(session, event=event)
        delivery: Optional[models.Delivery] = await session.scalar(
            insert(models.Delivery)
            .values(
                event_log_id=event_log_id,
                destination_id=destination_id,
                status="pending",
                num_attempts=0,
                next_attempt_at=timestamp,
            )
            .returning(models.Delivery)
        )
        assert delivery is not None
        return delivery


async def _insert_event(session: AsyncSession, *, event: Event) -> Optional[int]:
    return await session.scalar(
        insert(models.EventLog)
        .values(
            event_id=event.id,
            type=event.type,
            payload=event.model_dump_json(),
            created_at=event.timestamp,
        )
        .returning(models.EventLog.id)
    )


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

ROUTABLE_EVENT_TYPES: frozenset[EventType] = frozenset(
    event_type for event_type in EventType if event_type.resource in _PAYLOAD_BUILDERS
)
"""The event types a destination may have an event route for: those of a resource the recorder
builds payloads for."""


def _generate_uuid7(*, timestamp: datetime) -> UUID:
    """A version 7 UUID (RFC 9562): 48 bits of Unix time in milliseconds, then random bits."""
    unix_ts_ms = (timestamp - _UNIX_EPOCH) // timedelta(milliseconds=1)
    value = (unix_ts_ms & 0xFFFF_FFFF_FFFF) << 80 | randbits(80)
    value = value & ~(0xF << 76) | 0x7 << 76
    value = value & ~(0x3 << 62) | 0x2 << 62
    return UUID(int=value)
