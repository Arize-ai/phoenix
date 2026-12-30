from __future__ import annotations

from collections.abc import Collection
from typing import TYPE_CHECKING, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.insertion.helpers import OnConflict, insert_on_conflict
from phoenix.db.types.identifier import Identifier
from phoenix.server.api.events.event_types import EventType
from phoenix.server.bearer_auth import PhoenixUser

if TYPE_CHECKING:
    from phoenix.server.api.events.event_bus import EventBus


async def upsert_prompt_version_tag(
    session: AsyncSession,
    prompt_id: int,
    prompt_version_id: int,
    name: Identifier,
    description: Optional[str] = None,
    user_id: Optional[int] = None,
    *,
    event_bus: EventBus,
    principal: Optional[PhoenixUser],
) -> models.PromptVersionTag:
    """Create or retarget a tag within the caller's transaction, and publish its event."""
    tag, created = await insert_or_lock_prompt_version_tag(
        session,
        prompt_id=prompt_id,
        prompt_version_id=prompt_version_id,
        name=name,
        description=description,
        user_id=user_id,
    )
    if created:
        await event_bus.publish_event(
            session,
            event_type=EventType.PROMPT_VERSION_TAG_CREATED,
            row=tag,
            principal=principal,
        )
        return tag
    tag.prompt_version_id = prompt_version_id
    if description is not None:
        tag.description = description
    if session.is_modified(tag):
        await event_bus.publish_event(
            session,
            event_type=EventType.PROMPT_VERSION_TAG_UPDATED,
            row=tag,
            principal=principal,
        )
    return tag


async def insert_or_lock_prompt_version_tag(
    session: AsyncSession,
    *,
    prompt_id: int,
    prompt_version_id: int,
    name: Identifier,
    description: Optional[str],
    user_id: Optional[int],
) -> tuple[models.PromptVersionTag, bool]:
    """Insert the prompt's tag of this name with these values unless it exists, and lock it
    until the transaction ends. Returns the tag as it is under the lock, and whether this
    call inserted it."""
    while True:
        inserted_id = await session.scalar(
            insert_on_conflict(
                dict(
                    name=name,
                    description=description,
                    prompt_id=prompt_id,
                    prompt_version_id=prompt_version_id,
                    user_id=user_id,
                ),
                table=models.PromptVersionTag,
                dialect=SupportedSQLDialect(session.get_bind().dialect.name),
                unique_by=("name", "prompt_id"),
                on_conflict=OnConflict.DO_NOTHING,
            ).returning(models.PromptVersionTag.id)
        )
        tag = await session.scalar(
            select(models.PromptVersionTag)
            .where(
                models.PromptVersionTag.prompt_id == prompt_id,
                models.PromptVersionTag.name == name,
            )
            .with_for_update()
        )
        if tag is not None:
            return tag, inserted_id is not None


async def publish_deleted_prompt_version_tags(
    session: AsyncSession,
    *,
    prompt_ids: Collection[int],
    event_bus: EventBus,
    principal: Optional[PhoenixUser],
) -> None:
    """Lock every tag of these prompts and publish its deletion. Call before deleting the prompts:
    the database deletes their tags with them."""
    tags = await session.scalars(
        select(models.PromptVersionTag)
        .where(models.PromptVersionTag.prompt_id.in_(prompt_ids))
        .options(joinedload(models.PromptVersionTag.prompt))
        .order_by(models.PromptVersionTag.id)
        .with_for_update(of=models.PromptVersionTag)
    )
    for tag in tags:
        await event_bus.publish_event(
            session,
            event_type=EventType.PROMPT_VERSION_TAG_DELETED,
            row=tag,
            principal=principal,
        )
