from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]

from phoenix.db import models
from phoenix.db.types.identifier import Identifier


async def upsert_prompt_version_tag(
    session: AsyncSession,
    prompt_id: int,
    prompt_version_id: int,
    name: Identifier,
    description: Optional[str] = None,
    user_id: Optional[int] = None,
) -> models.PromptVersionTag:
    """Create or retarget a tag within the caller's transaction."""
    tag_stmt = select(models.PromptVersionTag).where(
        models.PromptVersionTag.prompt_id == prompt_id,
        models.PromptVersionTag.name == name,
    )
    if not (tag := await session.scalar(tag_stmt)):
        new_tag = models.PromptVersionTag(
            name=name,
            description=description,
            prompt_id=prompt_id,
            prompt_version_id=prompt_version_id,
            user_id=user_id,
        )
        try:
            async with session.begin_nested():
                session.add(new_tag)
            return new_tag
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            # A concurrent request created the tag first: move that one instead.
            if not (tag := await session.scalar(tag_stmt)):
                raise
    tag.prompt_version_id = prompt_version_id
    if description is not None:
        tag.description = description
    return tag
