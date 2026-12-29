from typing import Optional

import strawberry
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from strawberry.relay import GlobalID
from strawberry.types import Info

from phoenix.db import models
from phoenix.db.types.identifier import Identifier
from phoenix.server.api.auth import IsLocked, IsNotReadOnly, IsNotViewer
from phoenix.server.api.context import Context
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.exceptions import BadRequest, Conflict, NotFound
from phoenix.server.api.helpers.prompt_version_tags import upsert_prompt_version_tag
from phoenix.server.api.queries import Query
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Prompt import Prompt
from phoenix.server.api.types.PromptVersion import PromptVersion
from phoenix.server.api.types.PromptVersionTag import PromptVersionTag


@strawberry.input
class DeletePromptVersionTagInput:
    prompt_version_tag_id: GlobalID


@strawberry.input
class CreatePromptVersionTagInput:
    name: Identifier
    description: Optional[str] = None


@strawberry.input
class SetPromptVersionTagInput:
    prompt_version_id: GlobalID
    name: Identifier
    description: Optional[str] = None


@strawberry.type
class PromptVersionTagMutationPayload:
    prompt_version_tag: Optional[PromptVersionTag]
    prompt: Prompt
    query: Query


@strawberry.type
class PromptVersionTagMutationMixin:
    @strawberry.mutation(permission_classes=[IsNotReadOnly, IsNotViewer])  # type: ignore
    async def delete_prompt_version_tag(
        self, info: Info[Context, None], input: DeletePromptVersionTagInput
    ) -> PromptVersionTagMutationPayload:
        async with info.context.db() as session:
            prompt_version_tag_id = from_global_id_with_expected_type(
                input.prompt_version_tag_id, PromptVersionTag.__name__
            )
            # Joined through the version, a tag that moved while this waited for its lock would
            # not match, and the delete would not find it.
            stmt = (
                select(models.PromptVersionTag, models.Prompt)
                .join(models.Prompt, models.Prompt.id == models.PromptVersionTag.prompt_id)
                .where(models.PromptVersionTag.id == prompt_version_tag_id)
                .with_for_update(of=models.PromptVersionTag)
            )
            row = (await session.execute(stmt)).one_or_none()
            if row is None:
                raise NotFound(f"PromptVersionTag with ID {input.prompt_version_tag_id} not found")
            prompt_version_tag, prompt = row

            await info.context.event_recorder.record_event(
                session,
                event_type=EventType.PROMPT_VERSION_TAG_DELETED,
                row=prompt_version_tag,
                principal=info.context.principal,
            )
            await session.delete(prompt_version_tag)
            await session.commit()
            return PromptVersionTagMutationPayload(
                prompt_version_tag=None,
                query=Query(),
                prompt=Prompt(id=prompt.id, db_record=prompt),
            )

    @strawberry.mutation(permission_classes=[IsNotReadOnly, IsNotViewer, IsLocked])  # type: ignore
    async def set_prompt_version_tag(
        self, info: Info[Context, None], input: SetPromptVersionTagInput
    ) -> PromptVersionTagMutationPayload:
        async with info.context.db() as session:
            prompt_version_id = from_global_id_with_expected_type(
                input.prompt_version_id, PromptVersion.__name__
            )
            prompt_version = await session.scalar(
                select(models.PromptVersion).where(models.PromptVersion.id == prompt_version_id)
            )
            if not prompt_version:
                raise BadRequest(f"PromptVersion with ID {input.prompt_version_id} not found.")

            prompt_id = prompt_version.prompt_id
            prompt = await session.scalar(
                select(models.Prompt).where(models.Prompt.id == prompt_id)
            )
            if not prompt:
                raise BadRequest("All prompt version tags must belong to a prompt")

            try:
                updated_tag = await upsert_prompt_version_tag(
                    session,
                    prompt_id,
                    prompt_version_id,
                    input.name,
                    input.description,
                    event_recorder=info.context.event_recorder,
                    principal=info.context.principal,
                )
                await session.commit()
            except (PostgreSQLIntegrityError, SQLiteIntegrityError):
                raise Conflict("Failed to update PromptVersionTag.")

            return PromptVersionTagMutationPayload(
                prompt_version_tag=PromptVersionTag(id=updated_tag.id, db_record=updated_tag),
                prompt=Prompt(id=prompt.id, db_record=prompt),
                query=Query(),
            )
