"""Records the events webhooks send, and keeps the webhooks, events, deliveries and attempts.

The records are held in memory, so they are lost on restart and each server process has its
own. Their fields are the columns of the tables that will replace them.
"""

from base64 import b64encode
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from itertools import count
from secrets import token_bytes
from typing import Literal, Optional
from uuid import uuid4

from sqlalchemy.event import listen
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect, current_database_time
from phoenix.server.api.events.actor import get_actor
from phoenix.server.api.events.event_payloads import (
    Event,
    NamedParentReference,
    ParentReference,
    PromptVersionTagEvent,
    PromptVersionTagEventData,
)
from phoenix.server.api.events.event_types import EventResource, EventType
from phoenix.server.api.events.webhook_records import (
    ClaimedDelivery,
    Webhook,
    WebhookDelivery,
    WebhookDeliveryAttempt,
    WebhookEvent,
)
from phoenix.server.api.routers.v1.prompt_models import PromptVersionTag
from phoenix.server.bearer_auth import PhoenixUser

WEBHOOK_SECRET_PREFIX = "whsec_"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class EventBus:
    """Records each committed change that an enabled webhook subscribes to, as an event with
    one delivery per subscribing webhook. Nothing is recorded while `enabled` is False."""

    def __init__(self, *, enabled: bool, now: Callable[[], datetime] = _now) -> None:
        self.enabled = enabled
        self._now = now
        self._webhooks: dict[int, Webhook] = {}
        self._events: dict[int, WebhookEvent] = {}
        self._deliveries: dict[int, WebhookDelivery] = {}
        self._attempts: dict[int, WebhookDeliveryAttempt] = {}
        self._webhook_ids = count(1)
        self._event_ids = count(1)
        self._delivery_ids = count(1)
        self._attempt_ids = count(1)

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
        """Build the event for a change made in this session's transaction, and record it for
        the webhooks that subscribe to it if the transaction commits. Do not call it inside a
        savepoint: a savepoint that rolls back on its own does not discard the event.

        Args:
            session: The session that makes the change. Its pending changes are flushed.
            event_type: What happened to the row.
            row: The row after a create or an update, or as it was before a delete.
            principal: The request's principal, or None when authentication is disabled.
        """
        if not self.enabled:
            return
        webhook_ids = [
            webhook.id
            for webhook in self._webhooks.values()
            if webhook.enabled and event_type in webhook.event_types
        ]
        if not webhook_ids:
            return
        await session.flush()
        dialect = SupportedSQLDialect(session.get_bind().dialect.name)
        event = PromptVersionTagEvent(
            id=str(uuid4()),
            type=event_type,
            resource_type=EventResource.PROMPT_VERSION_TAG,
            action=event_type.action,
            timestamp=await current_database_time(session, dialect),
            actor=await get_actor(session, principal=principal),
            data=await _get_prompt_version_tag_event_data(session, tag=row),
        )
        is_added = False

        def add_event_on_commit(committed_session: Session) -> None:
            nonlocal is_added
            # SQLAlchemy also calls after_commit when a savepoint is released, and the change
            # can still roll back then. The listener stays on the session after it runs.
            if is_added or committed_session.in_nested_transaction():
                return
            is_added = True
            self.add_event(event=event, webhook_ids=webhook_ids)

        listen(session.sync_session, "after_commit", add_event_on_commit)

    def add_event(self, *, event: Event, webhook_ids: Iterable[int]) -> list[WebhookDelivery]:
        """Add the event with one pending delivery for each of these webhooks that exists."""
        now = self._now()
        webhook_event = WebhookEvent(
            id=next(self._event_ids),
            event_id=event.id,
            type=event.type,
            payload=event.model_dump_json(),
            created_at=now,
        )
        deliveries = [
            WebhookDelivery(
                id=next(self._delivery_ids),
                event_id=webhook_event.id,
                webhook_id=webhook_id,
                status="PENDING",
                created_at=now,
                updated_at=now,
            )
            for webhook_id in webhook_ids
            if webhook_id in self._webhooks
        ]
        if deliveries:
            self._events[webhook_event.id] = webhook_event
            self._deliveries.update((delivery.id, delivery) for delivery in deliveries)
        return deliveries

    def create_webhook(
        self,
        *,
        name: str,
        description: Optional[str],
        url: str,
        event_types: list[EventType],
        created_by: Optional[int],
    ) -> Webhook:
        now = self._now()
        webhook = Webhook(
            id=next(self._webhook_ids),
            name=name,
            description=description,
            url=url,
            event_types=event_types,
            secret=WEBHOOK_SECRET_PREFIX + b64encode(token_bytes(32)).decode("ascii"),
            enabled=True,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        self._webhooks[webhook.id] = webhook
        return webhook

    def list_webhooks(self) -> list[Webhook]:
        return list(self._webhooks.values())

    def get_webhook(self, *, webhook_id: int) -> Optional[Webhook]:
        return self._webhooks.get(webhook_id)

    def update_webhook(
        self,
        *,
        webhook_id: int,
        name: str,
        description: Optional[str],
        url: str,
        event_types: list[EventType],
        enabled: bool,
    ) -> Optional[Webhook]:
        """Replace the fields an admin can change. Turning a webhook on clears why it was off."""
        if (webhook := self._webhooks.get(webhook_id)) is None:
            return None
        now = self._now()
        if enabled and not webhook.enabled:
            webhook.disabled_reason = None
            webhook.disabled_at = None
        elif webhook.enabled and not enabled:
            webhook.disabled_at = now
        webhook.name = name
        webhook.description = description
        webhook.url = url
        webhook.event_types = event_types
        webhook.enabled = enabled
        webhook.updated_at = now
        return webhook

    def delete_webhook(self, *, webhook_id: int) -> Optional[Webhook]:
        """Delete the webhook with its deliveries and their attempts."""
        if (webhook := self._webhooks.pop(webhook_id, None)) is None:
            return None
        delivery_ids = {
            delivery.id
            for delivery in self._deliveries.values()
            if delivery.webhook_id == webhook_id
        }
        for delivery_id in delivery_ids:
            del self._deliveries[delivery_id]
        for attempt in list(self._attempts.values()):
            if attempt.delivery_id in delivery_ids:
                del self._attempts[attempt.id]
        return webhook

    def disable_webhook(self, *, webhook_id: int, reason: str) -> None:
        """Turn the webhook off because Phoenix could not deliver to it."""
        if (webhook := self._webhooks.get(webhook_id)) is None:
            return
        now = self._now()
        webhook.enabled = False
        webhook.disabled_reason = reason
        webhook.disabled_at = now
        webhook.updated_at = now

    def list_deliveries(self, *, webhook_id: int) -> list[WebhookDelivery]:
        return [
            delivery for delivery in self._deliveries.values() if delivery.webhook_id == webhook_id
        ]

    def get_event(self, *, event_id: int) -> WebhookEvent:
        return self._events[event_id]

    def list_attempts(self, *, delivery_id: int) -> list[WebhookDeliveryAttempt]:
        return [
            attempt for attempt in self._attempts.values() if attempt.delivery_id == delivery_id
        ]

    def claim(self, *, claimed_by: str, limit: int) -> list[ClaimedDelivery]:
        """Claim up to `limit` due deliveries for `claimed_by`. A delivery is due when it is
        PENDING, or ERROR past its cooldown, and its webhook is on; a test event is due even
        when its webhook is off.

        Every later write for a delivery is fenced on the `claimed_by` it was claimed with,
        so each call should pass a value no earlier claim used."""
        now = self._now()
        claimed: list[ClaimedDelivery] = []
        for delivery in self._deliveries.values():
            if len(claimed) == limit:
                break
            webhook = self._webhooks[delivery.webhook_id]
            event = self._events[delivery.event_id]
            if not (webhook.enabled or event.type == EventType.WEBHOOK_TEST):
                continue
            if not (
                delivery.status == "PENDING"
                or (
                    delivery.status == "ERROR"
                    and (delivery.cooldown_until is None or delivery.cooldown_until <= now)
                )
            ):
                continue
            delivery.status = "RUNNING"
            delivery.claimed_at = now
            delivery.claimed_by = claimed_by
            delivery.updated_at = now
            claimed.append(
                ClaimedDelivery(
                    delivery_id=delivery.id,
                    claimed_by=claimed_by,
                    attempts=delivery.attempts,
                    webhook_id=webhook.id,
                    url=webhook.url,
                    secret=webhook.secret,
                    event_id=event.event_id,
                    event_type=event.type,
                    payload=event.payload,
                )
            )
        return claimed

    def add_attempt(
        self,
        *,
        delivery_id: int,
        claimed_by: str,
        started_at: datetime,
        status_code: Optional[int],
        request_headers: dict[str, str],
        request_body: str,
        response_body: Optional[str],
        error: Optional[str],
    ) -> bool:
        """Record an attempt at a claimed delivery."""
        if (delivery := self._claimed_delivery(delivery_id, claimed_by=claimed_by)) is None:
            return False
        attempt = WebhookDeliveryAttempt(
            id=next(self._attempt_ids),
            delivery_id=delivery_id,
            attempt_number=delivery.attempts + 1,
            started_at=started_at,
            duration=self._now() - started_at,
            status_code=status_code,
            request_headers=request_headers,
            request_body=request_body,
            response_body=response_body,
            error=error,
        )
        self._attempts[attempt.id] = attempt
        return True

    def succeed(self, *, delivery_id: int, claimed_by: str, status_code: int) -> bool:
        """Transition a claimed delivery RUNNING -> DONE."""
        if (delivery := self._claimed_delivery(delivery_id, claimed_by=claimed_by)) is None:
            return False
        delivery.status = "DONE"
        delivery.attempts += 1
        delivery.last_status_code = status_code
        delivery.error = None
        delivery.cooldown_until = None
        delivery.updated_at = self._now()
        return True

    def fail(
        self,
        *,
        delivery_id: int,
        claimed_by: str,
        status_code: Optional[int],
        error: str,
        cooldown_until: Optional[datetime],
    ) -> bool:
        """Transition a claimed delivery RUNNING -> ERROR, to be retried after
        `cooldown_until`, or -> FAILED when `cooldown_until` is None."""
        if (delivery := self._claimed_delivery(delivery_id, claimed_by=claimed_by)) is None:
            return False
        delivery.status = "FAILED" if cooldown_until is None else "ERROR"
        delivery.attempts += 1
        delivery.last_status_code = status_code
        delivery.error = error
        delivery.cooldown_until = cooldown_until
        delivery.updated_at = self._now()
        return True

    def _claimed_delivery(self, delivery_id: int, *, claimed_by: str) -> Optional[WebhookDelivery]:
        delivery = self._deliveries.get(delivery_id)
        if delivery is None or delivery.status != "RUNNING" or delivery.claimed_by != claimed_by:
            return None
        return delivery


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
