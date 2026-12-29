"""Turns changes to resources into events and delivers them to subscribers."""

import logging
from asyncio import Queue
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import uuid4

from sqlalchemy.event import listen
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from strawberry.relay import GlobalID
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.api.events.actor import get_actor
from phoenix.server.api.events.event_payloads import (
    Event,
    NamedParentReference,
    ParentReference,
    PromptVersionTagEvent,
    PromptVersionTagEventData,
)
from phoenix.server.api.events.event_types import EventAction, EventResource, EventType
from phoenix.server.api.routers.v1.prompt_models import PromptVersionTag
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.types import DaemonTask

logger = logging.getLogger(__name__)

EventSubscriber: TypeAlias = Callable[[Event], Awaitable[None]]


class EventBus(DaemonTask):
    """Delivers the event of each committed change to every subscriber, in publish order.

    Events are held in memory. Subscribers run one after another, so a slow subscriber
    delays the others.
    """

    def __init__(self) -> None:
        super().__init__()
        self._subscribers: list[EventSubscriber] = []
        self._events: Queue[Event] = Queue()

    def subscribe(self, subscriber: EventSubscriber) -> None:
        """Deliver every event published from now on to `subscriber`."""
        self._subscribers.append(subscriber)

    async def record(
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
        """Build the event for a change made in this session's transaction, and publish it
        if the transaction commits. Do not call it inside a savepoint: a savepoint that rolls
        back on its own does not discard the event.

        Args:
            session: The session that makes the change. Its pending changes are flushed.
            event_type: What happened to the row.
            row: The row after a create or an update, or as it was before a delete.
            principal: The request's principal, or None when authentication is disabled.
        """
        await session.flush()
        event = PromptVersionTagEvent(
            id=str(uuid4()),
            type=event_type,
            resource_type=EventResource.PROMPT_VERSION_TAG,
            action=EventAction(event_type.rpartition(".")[2]),
            timestamp=datetime.now(timezone.utc),
            actor=await get_actor(session, principal=principal),
            data=await _get_prompt_version_tag_event_data(session, tag=row),
        )

        def publish(committed_session: Session) -> None:
            # SQLAlchemy also calls after_commit when a savepoint is released, and the
            # change can still roll back then.
            if not committed_session.in_nested_transaction():
                self._events.put_nowait(event)

        listen(session.sync_session, "after_commit", publish)

    async def _run(self) -> None:
        while self._running:
            event = await self._events.get()
            for subscriber in self._subscribers:
                try:
                    await subscriber(event)
                except Exception:
                    # A subscriber can raise anything, and none of it may stop delivery to
                    # the other subscribers or of later events.
                    logger.exception(f"Event subscriber failed on {event.type} event {event.id}")


async def _get_prompt_version_tag_event_data(
    session: AsyncSession, *, tag: models.PromptVersionTag
) -> PromptVersionTagEventData:
    prompt = await session.get_one(models.Prompt, tag.prompt_id)
    return PromptVersionTagEventData(
        prompt_version_tag=PromptVersionTag.from_orm_prompt_version_tag(tag),
        prompt_version=ParentReference(
            id=str(GlobalID("PromptVersion", str(tag.prompt_version_id)))
        ),
        prompt=NamedParentReference(
            id=str(GlobalID("Prompt", str(prompt.id))), name=prompt.name.root
        ),
    )
