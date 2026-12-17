from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Optional

import strawberry
from sqlalchemy import select
from strawberry import Private
from strawberry.relay import Node, NodeID
from strawberry.scalars import JSON
from strawberry.types import Info

from phoenix.db import models
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptTemplateFormat,
    PromptTemplateType,
)
from phoenix.server.api.context import Context
from phoenix.server.api.types.GenerativeModelCustomProvider import (
    GenerativeModelCustomProvider,
)
from phoenix.server.api.types.PromptInvocationParameters import (
    PromptInvocationParameters,
    gql_prompt_invocation_parameters_from_orm,
)
from phoenix.server.api.types.PromptResponseFormat import PromptResponseFormatJSONSchema
from phoenix.server.api.types.PromptTools import PromptTools
from phoenix.server.api.types.PromptVersionTag import PromptVersionTag
from phoenix.server.api.types.PromptVersionTemplate import (
    PromptTemplate,
    to_gql_template_from_orm,
)

if TYPE_CHECKING:
    from .User import User


@strawberry.type
class PromptVersion(Node):
    id_attr: NodeID[int]
    prompt_id: strawberry.Private[int]
    user_id: strawberry.Private[Optional[int]]
    custom_provider_id: strawberry.Private[Optional[int]]
    description: Optional[str]
    template_type: PromptTemplateType
    template_format: PromptTemplateFormat
    template: PromptTemplate
    invocation_parameters: PromptInvocationParameters
    tools: PromptTools | None = None
    response_format: PromptResponseFormatJSONSchema | None = None
    model_name: str
    model_provider: ModelProvider
    metadata: JSON
    created_at: datetime
    cached_sequence_number: Private[Optional[int]] = None

    @strawberry.field
    async def tags(self, info: Info[Context, None]) -> list[PromptVersionTag]:
        async with info.context.db.read() as session:
            stmt = select(models.PromptVersionTag).where(
                models.PromptVersionTag.prompt_version_id == self.id_attr
            )
            return [
                PromptVersionTag(id=tag.id, db_record=tag)
                async for tag in await session.stream_scalars(stmt)
            ]

    @strawberry.field
    async def user(self) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        if self.user_id is None:
            return None
        from .User import User

        return User(id=self.user_id)

    @strawberry.field
    async def custom_provider(self) -> Optional[GenerativeModelCustomProvider]:
        if self.custom_provider_id is None:
            return None
        return GenerativeModelCustomProvider(id=self.custom_provider_id)

    @strawberry.field
    async def previous_version(self, info: Info[Context, None]) -> Optional["PromptVersion"]:
        async with info.context.db.read() as session:
            current_version = await session.get(models.PromptVersion, self.id_attr)
            if current_version is None:
                return None

            prompt_id = current_version.prompt_id

            stmt = (
                select(models.PromptVersion)
                .where(models.PromptVersion.prompt_id == prompt_id)
                .where(models.PromptVersion.id < self.id_attr)
                # created_at has second precision on SQLite, so versions written in the same second
                # tie; the id breaks the tie in insertion order.
                .order_by(models.PromptVersion.created_at.desc(), models.PromptVersion.id.desc())
                .limit(1)
            )
            previous_version = await session.scalar(stmt)

            if previous_version is not None:
                return to_gql_prompt_version(prompt_version=previous_version)
            return None

    @strawberry.field(
        description="Sequence number (1-based) of prompt versions belonging to the same prompt"
    )  # type: ignore
    async def sequence_number(
        self,
        info: Info[Context, None],
    ) -> int:
        if self.cached_sequence_number is None:
            seq_num = await info.context.data_loaders.prompt_version_sequence_number.load(
                self.id_attr
            )
            if seq_num is None:
                raise ValueError(f"invalid prompt version: id={self.id_attr}")
            self.cached_sequence_number = seq_num
        return self.cached_sequence_number

    @strawberry.field
    async def is_latest(self, info: Info[Context, None]) -> bool:
        latest_version_id = await info.context.data_loaders.latest_prompt_version_ids.load(
            self.prompt_id
        )
        if latest_version_id is None:
            return False
        return latest_version_id == self.id_attr


def to_gql_prompt_version(
    prompt_version: models.PromptVersion, sequence_number: Optional[int] = None
) -> PromptVersion:
    prompt_template_type = PromptTemplateType(prompt_version.template_type)
    prompt_template = to_gql_template_from_orm(prompt_version)
    prompt_template_format = PromptTemplateFormat(prompt_version.template_format)
    tools = PromptTools.from_orm(prompt_version.tools) if prompt_version.tools is not None else None
    response_format = (
        PromptResponseFormatJSONSchema.from_orm(prompt_version.response_format)
        if prompt_version.response_format is not None
        else None
    )
    invocation_parameters = gql_prompt_invocation_parameters_from_orm(
        prompt_version.invocation_parameters
    )
    return PromptVersion(
        id_attr=prompt_version.id,
        prompt_id=prompt_version.prompt_id,
        user_id=prompt_version.user_id,
        custom_provider_id=prompt_version.custom_provider_id,
        description=prompt_version.description,
        template_type=prompt_template_type,
        template_format=prompt_template_format,
        template=prompt_template,
        invocation_parameters=invocation_parameters,
        tools=tools,
        response_format=response_format,
        model_name=prompt_version.model_name,
        model_provider=prompt_version.model_provider,
        metadata=JSON(prompt_version.metadata_),
        created_at=prompt_version.created_at,
        cached_sequence_number=sequence_number,
    )
