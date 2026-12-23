from __future__ import annotations

from collections.abc import Collection
from typing import TYPE_CHECKING, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from phoenix.db import models
from phoenix.db.types.identifier import Identifier
from phoenix.server.api.events.event_types import EventType
from phoenix.server.bearer_auth import PhoenixUser

if TYPE_CHECKING:
    from phoenix.server.api.events.recorder import EventRecorder


async def upsert_prompt_version_tag(
    session: AsyncSession,
    prompt_id: int,
    prompt_version_id: int,
    name: Identifier,
    description: Optional[str] = None,
    user_id: Optional[int] = None,
    *,
    event_recorder: EventRecorder,
    principal: Optional[PhoenixUser],
) -> models.PromptVersionTag:
    """Create or retarget a tag within the caller's transaction, and record its event."""
    existing_tag = await session.scalar(
        select(models.PromptVersionTag).where(
            models.PromptVersionTag.prompt_id == prompt_id,
            models.PromptVersionTag.name == name,
        )
    )

    if existing_tag:
        existing_tag.prompt_version_id = prompt_version_id
        if description is not None:
            existing_tag.description = description
        if session.is_modified(existing_tag):
            await event_recorder.record_event(
                session,
                event_type=EventType.PROMPT_VERSION_TAG_UPDATED,
                row=existing_tag,
                principal=principal,
            )
        return existing_tag
    new_tag = models.PromptVersionTag(
        name=name,
        description=description,
        prompt_id=prompt_id,
        prompt_version_id=prompt_version_id,
        user_id=user_id,
    )
    session.add(new_tag)
    await event_recorder.record_event(
        session,
        event_type=EventType.PROMPT_VERSION_TAG_CREATED,
        row=new_tag,
        principal=principal,
    )
    return new_tag


async def record_deleted_prompt_version_tags(
    session: AsyncSession,
    *,
    prompt_ids: Collection[int],
    event_recorder: EventRecorder,
    principal: Optional[PhoenixUser],
) -> None:
    """Record the deletion of every tag of these prompts. Call before deleting the prompts:
    the database deletes their tags with them."""
    tags = await session.scalars(
        select(models.PromptVersionTag)
        .where(models.PromptVersionTag.prompt_id.in_(prompt_ids))
        .options(joinedload(models.PromptVersionTag.prompt))
        .order_by(models.PromptVersionTag.id)
    )
    for tag in tags:
        await event_recorder.record_event(
            session,
            event_type=EventType.PROMPT_VERSION_TAG_DELETED,
            row=tag,
            principal=principal,
        )
