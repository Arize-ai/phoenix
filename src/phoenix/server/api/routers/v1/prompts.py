import logging
from typing import Any, Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import Field, ValidationError, field_validator, model_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlalchemy.orm import joinedload
from sqlalchemy.sql import Select
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from starlette.requests import Request
from strawberry.relay import GlobalID
from typing_extensions import Self, TypeAlias, assert_never

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.insertion.helpers import OnConflict, insert_on_conflict
from phoenix.db.types.db_helper_types import UNDEFINED
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptInvocationParameters,
    PromptResponseFormat,
    PromptTemplate,
    PromptTemplateFormat,
    PromptTemplateType,
    PromptTools,
    normalize_invocation_parameters_for_write,
)
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers.prompts.delete_helpers import (
    format_prompt_in_use_by_llm_evaluators_message,
    get_prompt_referencing_llm_evaluator_names,
)
from phoenix.server.api.input_types.PromptVersionInput import (
    validate_invocation_parameters_match_provider,
)
from phoenix.server.api.mutations.prompt_version_tag_mutations import upsert_prompt_version_tag
from phoenix.server.api.routers.v1.models import IsoDatetime, V1RoutesBaseModel
from phoenix.server.api.routers.v1.utils import (
    PaginatedResponseBody,
    ResponseBody,
    add_errors_to_responses,
)
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Prompt import Prompt as PromptNodeType
from phoenix.server.api.types.PromptVersion import PromptVersion as PromptVersionNodeType
from phoenix.server.api.types.PromptVersionTag import PromptVersionTag as PromptVersionTagNodeType
from phoenix.server.authorization import is_not_locked
from phoenix.server.bearer_auth import PhoenixUser

logger = logging.getLogger(__name__)


class PromptData(V1RoutesBaseModel):
    name: Identifier
    description: Optional[str] = None
    source_prompt_id: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class Prompt(PromptData):
    id: str


class PromptVersionData(V1RoutesBaseModel):
    description: Optional[str] = None
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary JSON metadata for the prompt version.",
    )
    model_provider: ModelProvider
    model_name: str
    template: PromptTemplate
    template_type: PromptTemplateType
    template_format: PromptTemplateFormat
    invocation_parameters: PromptInvocationParameters
    tools: Optional[PromptTools] = None
    response_format: Optional[PromptResponseFormat] = None

    @field_validator("invocation_parameters", mode="after")
    @classmethod
    def normalize_openai_family_invocation_parameters(
        cls, value: PromptInvocationParameters
    ) -> PromptInvocationParameters:
        return normalize_invocation_parameters_for_write(value)

    @model_validator(mode="after")
    def check_template_type_match(self) -> Self:
        if self.template_type is PromptTemplateType.CHAT:
            if self.template.type == "chat":
                return self
        elif self.template_type is PromptTemplateType.STRING:
            if self.template.type == "string":
                return self
        else:
            assert_never(self.template_type)
        raise ValueError("Template type does not match template")


class PromptVersion(PromptVersionData):
    id: str
    created_at: IsoDatetime = Field(description="The creation timestamp of the prompt version.")


class GetPromptResponseBody(ResponseBody[PromptVersion]):
    pass


class GetPromptsResponseBody(PaginatedResponseBody[Prompt]):
    pass


class GetPromptVersionsResponseBody(PaginatedResponseBody[PromptVersion]):
    pass


class PromptVersionTagData(V1RoutesBaseModel):
    name: Identifier
    description: Optional[str] = None


class CreatePromptRequestBody(V1RoutesBaseModel):
    prompt: PromptData
    version: PromptVersionData
    tags: Optional[list[PromptVersionTagData]] = None


class CreatePromptResponseBody(ResponseBody[PromptVersion]):
    pass


class ClonePromptRequestBody(V1RoutesBaseModel):
    name: Identifier
    description: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class ClonePromptResponseBody(ResponseBody[Prompt]):
    pass


class PatchPromptRequestBody(V1RoutesBaseModel):
    """
    Fields to update on a prompt. Omit a field to leave it unchanged.
    """

    description: Optional[str] = Field(
        default=UNDEFINED,
        description="New description for the prompt (null clears the description)",
    )
    metadata: dict[str, Any] = Field(
        default=UNDEFINED,
        description=(
            "New metadata object for the prompt (replaces the existing metadata as a whole)"
        ),
    )

    @model_validator(mode="after")
    def _validate_patch(self) -> Self:
        if self.description is UNDEFINED and self.metadata is UNDEFINED:
            raise ValueError("at least one field must be provided")
        return self


class PatchPromptResponseBody(ResponseBody[Prompt]):
    pass


router = APIRouter(tags=["prompts"])


@router.get(
    "/prompts",
    operation_id="getPrompts",
    summary="List all prompts",
    description="Retrieve a paginated list of all prompts in the system. A prompt can have "
    "multiple versions.",
    response_description="A list of prompts with pagination information",
    responses=add_errors_to_responses(
        [
            422,
        ]
    ),
)
async def get_prompts(
    request: Request,
    cursor: Optional[str] = Query(
        default=None,
        description="Cursor for pagination (base64-encoded prompt ID)",
    ),
    limit: int = Query(
        default=100, description="The max number of prompts to return at a time.", gt=0
    ),
) -> GetPromptsResponseBody:
    """
    Retrieve a paginated list of all prompts in the system.

    Args:
        request (Request): The FastAPI request object.
        cursor (Optional[str]): Pagination cursor (base64-encoded prompt ID).
        limit (int): Maximum number of prompts to return per request.

    Returns:
        GetPromptsResponseBody: Response containing a list of prompts and pagination information.

    Raises:
        HTTPException: If the cursor format is invalid.
    """
    async with request.app.state.db() as session:
        # First check if any prompts exist
        if not cursor:
            prompt_exists = await session.scalar(select(models.Prompt.id).limit(1))
            if not prompt_exists:
                return GetPromptsResponseBody(next_cursor=None, data=[])

        query = select(models.Prompt).order_by(models.Prompt.id.desc())

        if cursor:
            try:
                cursor_id = GlobalID.from_id(cursor).node_id
                query = query.filter(models.Prompt.id <= int(cursor_id))
            except ValueError:
                raise HTTPException(
                    detail=f"Invalid cursor format: {cursor}",
                    status_code=422,
                )

        query = query.limit(limit + 1)
        result = await session.execute(query)
        orm_prompts = result.scalars().all()

        if not orm_prompts:
            return GetPromptsResponseBody(next_cursor=None, data=[])

        next_cursor = None
        if len(orm_prompts) == limit + 1:
            last_prompt = orm_prompts[-1]
            next_cursor = str(GlobalID(PromptNodeType.__name__, str(last_prompt.id)))
            orm_prompts = orm_prompts[:-1]

        prompts = [_prompt_from_orm_prompt(orm_prompt) for orm_prompt in orm_prompts]
    return GetPromptsResponseBody(next_cursor=next_cursor, data=prompts)


@router.get(
    "/prompts/{prompt_identifier}/versions",
    operation_id="listPromptVersions",
    summary="List prompt versions",
    description="Retrieve all versions of a specific prompt with pagination support. Each prompt "
    "can have multiple versions with different configurations.",
    response_description="A list of prompt versions with pagination information",
    responses=add_errors_to_responses([422, 404]),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def list_prompt_versions(
    request: Request,
    prompt_identifier: str = Path(description="The identifier of the prompt, i.e. name or ID."),
    cursor: Optional[str] = Query(
        default=None,
        description="Cursor for pagination (base64-encoded promptVersion ID)",
    ),
    limit: int = Query(
        default=100, description="The max number of prompt versions to return at a time.", gt=0
    ),
) -> GetPromptVersionsResponseBody:
    """
    List all versions of a specific prompt with pagination support.

    Args:
        request (Request): The FastAPI request object.
        prompt_identifier (str): The identifier of the prompt (name or ID).
        cursor (Optional[str]): Pagination cursor (base64-encoded promptVersion ID).
        limit (int): Maximum number of prompt versions to return per request.

    Returns:
        GetPromptVersionsResponseBody: Response containing a list of prompt versions and pagination
            information.

    Raises:
        HTTPException: If the cursor format is invalid, the prompt identifier is invalid,
            or the prompt is not found.
    """
    query = select(models.PromptVersion).options(joinedload(models.PromptVersion.prompt))
    query = _filter_by_prompt_identifier(query.join(models.Prompt), prompt_identifier)
    query = query.order_by(models.PromptVersion.id.desc())

    async with request.app.state.db() as session:
        if cursor:
            try:
                cursor_id = GlobalID.from_id(cursor).node_id
                query = query.filter(models.PromptVersion.id <= int(cursor_id))
            except ValueError:
                raise HTTPException(
                    detail=f"Invalid cursor format: {cursor}",
                    status_code=422,
                )

        query = query.limit(limit + 1)
        result = await session.execute(query)
        orm_versions = result.scalars().all()

        if not orm_versions:
            return GetPromptVersionsResponseBody(next_cursor=None, data=[])

        next_cursor = None
        if len(orm_versions) == limit + 1:
            last_version = orm_versions[-1]
            next_cursor = str(GlobalID(PromptVersionNodeType.__name__, str(last_version.id)))
            orm_versions = orm_versions[:-1]

        versions = [_prompt_version_from_orm_version(orm_version) for orm_version in orm_versions]
        return GetPromptVersionsResponseBody(next_cursor=next_cursor, data=versions)


@router.get(
    "/prompt_versions/{prompt_version_id}",
    operation_id="getPromptVersionByPromptVersionId",
    summary="Get prompt version by ID",
    description="Retrieve a specific prompt version using its unique identifier. A prompt version "
    "contains the actual template and configuration.",
    response_description="The requested prompt version",
    responses=add_errors_to_responses(
        [
            404,
            422,
        ]
    ),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def get_prompt_version_by_prompt_version_id(
    request: Request,
    prompt_version_id: str = Path(description="The ID of the prompt version."),
) -> GetPromptResponseBody:
    """
    Retrieve a specific prompt version by its ID.

    Args:
        request (Request): The FastAPI request object.
        prompt_version_id (str): The ID of the prompt version to retrieve.

    Returns:
        GetPromptResponseBody: Response containing the requested prompt version.

    Raises:
        HTTPException: If the prompt version ID is invalid or the prompt version is not found.
    """
    try:
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(prompt_version_id),
            PromptVersionNodeType.__name__,
        )
    except ValueError:
        raise HTTPException(422, "Invalid prompt version ID")
    async with request.app.state.db() as session:
        stmt = (
            select(models.PromptVersion)
            .options(joinedload(models.PromptVersion.prompt))
            .where(models.PromptVersion.id == id_)
        )
        prompt_version = await session.scalar(stmt)
        if prompt_version is None:
            raise HTTPException(404)
    data = _prompt_version_from_orm_version(prompt_version)
    return GetPromptResponseBody(data=data)


@router.get(
    "/prompts/{prompt_identifier}/tags/{tag_name}",
    operation_id="getPromptVersionByTagName",
    summary="Get prompt version by tag",
    description="Retrieve a specific prompt version using its tag name. Tags are used to identify "
    "specific versions of a prompt.",
    response_description="The prompt version with the specified tag",
    responses=add_errors_to_responses(
        [
            404,
            422,
        ]
    ),
    response_model_by_alias=True,
    response_model_exclude_unset=True,
    response_model_exclude_defaults=True,
)
async def get_prompt_version_by_tag_name(
    request: Request,
    prompt_identifier: str = Path(description="The identifier of the prompt, i.e. name or ID."),
    tag_name: str = Path(description="The tag of the prompt version"),
) -> GetPromptResponseBody:
    """
    Retrieve a specific prompt version by its tag name.

    Args:
        request (Request): The FastAPI request object.
        prompt_identifier (str): The identifier of the prompt (name or ID).
        tag_name (str): The tag name associated with the prompt version.

    Returns:
        GetPromptResponseBody: Response containing the prompt version with the specified tag.

    Raises:
        HTTPException: If the tag name is invalid or the prompt version is not found.
    """
    try:
        name = Identifier.model_validate(tag_name)
    except ValidationError:
        raise HTTPException(422, "Invalid tag name")
    stmt = (
        select(models.PromptVersion)
        .options(joinedload(models.PromptVersion.prompt))
        .join_from(models.PromptVersion, models.PromptVersionTag)
        .where(models.PromptVersionTag.name == name)
    )
    stmt = _filter_by_prompt_identifier(stmt.join(models.Prompt), prompt_identifier)
    async with request.app.state.db() as session:
        prompt_version: models.PromptVersion = await session.scalar(stmt)
        if prompt_version is None:
            raise HTTPException(404)
    data = _prompt_version_from_orm_version(prompt_version)
    return GetPromptResponseBody(data=data)


@router.get(
    "/prompts/{prompt_identifier}/latest",
    operation_id="getPromptVersionLatest",
    summary="Get latest prompt version",
    description="Retrieve the most recent version of a specific prompt.",
    response_description="The latest version of the specified prompt",
    responses=add_errors_to_responses(
        [
            404,
            422,
        ]
    ),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def get_prompt_version_by_latest(
    request: Request,
    prompt_identifier: str = Path(description="The identifier of the prompt, i.e. name or ID."),
) -> GetPromptResponseBody:
    """
    Retrieve the latest version of a specific prompt.

    Args:
        request (Request): The FastAPI request object.
        prompt_identifier (str): The identifier of the prompt (name or ID).

    Returns:
        GetPromptResponseBody: Response containing the latest prompt version.

    Raises:
        HTTPException: If the prompt identifier is invalid or no prompt version is found.
    """
    stmt = (
        select(models.PromptVersion)
        .options(joinedload(models.PromptVersion.prompt))
        .order_by(models.PromptVersion.id.desc())
        .limit(1)
    )
    stmt = _filter_by_prompt_identifier(stmt.join(models.Prompt), prompt_identifier)
    async with request.app.state.db() as session:
        prompt_version: models.PromptVersion = await session.scalar(stmt)
        if prompt_version is None:
            raise HTTPException(404)
    data = _prompt_version_from_orm_version(prompt_version)
    return GetPromptResponseBody(data=data)


@router.post(
    "/prompts",
    dependencies=[Depends(is_not_locked)],
    operation_id="postPromptVersion",
    summary="Create a new prompt",
    description="Create a new prompt and its initial version. A prompt can have multiple versions.",
    response_description="The newly created prompt version",
    responses=add_errors_to_responses(
        [
            422,
        ]
    ),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def create_prompt(
    request: Request,
    request_body: CreatePromptRequestBody,
) -> CreatePromptResponseBody:
    """
    Create a new prompt and its initial version.

    Args:
        request (Request): The FastAPI request object.
        request_body (CreatePromptRequestBody): The request body containing prompt and version data.

    Returns:
        CreatePromptResponseBody: Response containing the created prompt version.

    Raises:
        HTTPException: If the template type is not supported, the name identifier is invalid,
                      or any other validation error occurs.
    """
    _require_chat_template(request_body.version)
    prompt = request_body.prompt
    try:
        name = Identifier.model_validate(prompt.name)
    except ValidationError as e:
        raise HTTPException(
            422,
            "Invalid name identifier for prompt: " + e.errors()[0]["msg"],
        )
    version = request_body.version
    user_id: Optional[int] = None
    if request.app.state.authentication_enabled:
        assert isinstance(user := request.user, PhoenixUser)
        user_id = int(user.identity)
    async with request.app.state.db() as session:
        if not (prompt_orm := await session.scalar(select(models.Prompt).filter_by(name=name))):
            prompt_orm = models.Prompt(
                name=name,
                description=prompt.description,
                metadata_=prompt.metadata or {},
            )
        version_orm = models.PromptVersion(
            user_id=user_id,
            prompt=prompt_orm,
            description=version.description,
            model_provider=version.model_provider,
            model_name=version.model_name,
            template_type=version.template_type,
            template_format=version.template_format,
            template=version.template,
            invocation_parameters=version.invocation_parameters,
            tools=version.tools,
            response_format=version.response_format,
            metadata_=version.metadata,
        )
        session.add(version_orm)
        await session.flush()
        for tag in request_body.tags or []:
            await upsert_prompt_version_tag(
                session,
                prompt_orm.id,
                version_orm.id,
                tag.name,
                tag.description,
                user_id=user_id,
            )
    data = _prompt_version_from_orm_version(version_orm)
    return CreatePromptResponseBody(data=data)


class PromptVersionTag(PromptVersionTagData):
    id: str


class GetPromptVersionTagsResponseBody(PaginatedResponseBody[PromptVersionTag]):
    pass


class CreatePromptVersionRequestBody(V1RoutesBaseModel):
    version: PromptVersionData
    tags: Optional[list[PromptVersionTagData]] = None


class CreatePromptVersionResponseBody(ResponseBody[PromptVersion]):
    pass


@router.post(
    "/prompts/{prompt_identifier}/versions",
    dependencies=[Depends(is_not_locked)],
    operation_id="createPromptVersion",
    summary="Create prompt version",
    description="Create a new version for an existing prompt by identifier.",
    response_description="The created prompt version",
    status_code=201,
    responses=add_errors_to_responses([404, 422]),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def create_prompt_version(
    request: Request,
    request_body: CreatePromptVersionRequestBody,
    prompt_identifier: str = Path(description="The identifier of the prompt, i.e. name or ID."),
) -> CreatePromptVersionResponseBody:
    """
    Create a new version for an existing prompt.

    Args:
        request (Request): The FastAPI request object.
        request_body (CreatePromptVersionRequestBody): The request body containing version data
            and optional tags.
        prompt_identifier (str): The identifier of the prompt (name or ID).

    Returns:
        CreatePromptVersionResponseBody: Response containing the created prompt version.

    Raises:
        HTTPException: If the prompt identifier is invalid, the prompt is not found, the template
            type is unsupported, or any other validation error occurs.
    """
    version = request_body.version
    _require_chat_template(version)
    try:
        validate_invocation_parameters_match_provider(
            model_provider=version.model_provider,
            invocation_parameters=version.invocation_parameters,
        )
    except BadRequest as e:
        raise HTTPException(422, str(e))

    identifier = _parse_prompt_identifier(prompt_identifier)
    if isinstance(identifier, _PromptId):
        where_clause = models.Prompt.id == int(identifier)
    elif isinstance(identifier, Identifier):
        where_clause = models.Prompt.name == identifier
    else:
        assert_never(identifier)

    user_id: Optional[int] = None
    if request.app.state.authentication_enabled:
        assert isinstance(user := request.user, PhoenixUser)
        user_id = int(user.identity)

    async with request.app.state.db() as session:
        prompt_id = await session.scalar(select(models.Prompt.id).where(where_clause))
        if prompt_id is None:
            raise HTTPException(status_code=404, detail="Prompt not found")

        version_orm = models.PromptVersion(
            user_id=user_id,
            prompt_id=prompt_id,
            description=version.description,
            model_provider=version.model_provider,
            model_name=version.model_name,
            template_type=version.template_type,
            template_format=version.template_format,
            template=version.template,
            invocation_parameters=version.invocation_parameters,
            tools=version.tools,
            response_format=version.response_format,
            metadata_=version.metadata,
        )
        session.add(version_orm)
        try:
            await session.flush()
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            raise HTTPException(status_code=404, detail="Prompt not found")

        for tag in request_body.tags or []:
            await upsert_prompt_version_tag(
                session,
                prompt_id,
                version_orm.id,
                tag.name,
                tag.description,
                user_id=user_id,
            )

    data = _prompt_version_from_orm_version(version_orm)
    return CreatePromptVersionResponseBody(data=data)


@router.get(
    "/prompt_versions/{prompt_version_id}/tags",
    operation_id="getPromptVersionTags",
    summary="List prompt version tags",
    description="Retrieve all tags associated with a specific prompt version. Tags are used to "
    "identify and categorize different versions of a prompt.",
    response_description="A list of tags associated with the prompt version",
    responses=add_errors_to_responses(
        [
            404,
            422,
        ]
    ),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def list_prompt_version_tags(
    request: Request,
    prompt_version_id: str = Path(description="The ID of the prompt version."),
    cursor: Optional[str] = Query(
        default=None,
        description="Cursor for pagination (base64-encoded promptVersionTag ID)",
    ),
    limit: int = Query(
        default=100, description="The max number of tags to return at a time.", gt=0
    ),
) -> GetPromptVersionTagsResponseBody:
    """
    Get tags for a specific prompt version.

    Args:
        request (Request): The request object.
        prompt_version_id (str): The ID of the prompt version.
        cursor (Optional[str]): Pagination cursor (base64-encoded promptVersionTag ID).
        limit (int): Maximum number of tags to return per request.

    Returns:
        GetPromptVersionTagsResponseBody: The response body containing the tags.

    Raises:
        HTTPException: If the prompt version ID is invalid, the prompt version is not found,
            or the cursor format is invalid.
    """
    try:
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(prompt_version_id),
            PromptVersionNodeType.__name__,
        )
    except ValueError:
        raise HTTPException(422, "Invalid prompt version ID")

    # Build the query for tags
    stmt = (
        select(
            models.PromptVersion.id,
            models.PromptVersionTag.id,
            models.PromptVersionTag.name,
            models.PromptVersionTag.description,
        )
        .outerjoin_from(models.PromptVersion, models.PromptVersionTag)
        .where(models.PromptVersion.id == id_)
        .order_by(models.PromptVersionTag.id.desc())
    )

    # Apply cursor-based pagination
    if cursor:
        try:
            cursor_id = GlobalID.from_id(cursor).node_id
            stmt = stmt.filter(models.PromptVersionTag.id <= int(cursor_id))
        except ValueError:
            raise HTTPException(
                detail=f"Invalid cursor format: {cursor}",
                status_code=422,
            )

    # Apply limit
    stmt = stmt.limit(limit + 1)

    async with request.app.state.db() as session:
        result = (await session.execute(stmt)).all()

    # Check if prompt version exists
    if not result:
        raise HTTPException(404, "Prompt version not found")

    # Check if there are any tags
    has_tags = any(id_ is not None for _, id_, _, _ in result)
    if not has_tags:
        return GetPromptVersionTagsResponseBody(next_cursor=None, data=[])

    # Check if there are more results
    next_cursor = None
    if len(result) == limit + 1:
        # Remove the extra item used for pagination
        result = result[:-1]
        # Get the ID of the last item for the next cursor
        last_tag_id = result[-1][1]  # The second element is the tag ID
        if last_tag_id is not None:
            next_cursor = str(GlobalID(PromptVersionTagNodeType.__name__, str(last_tag_id)))

    # Convert to response format
    data = [
        PromptVersionTag(
            id=str(GlobalID(PromptVersionTagNodeType.__name__, str(id_))),
            name=name,
            description=description,
        )
        for _, id_, name, description in result
        if id_ is not None
    ]

    return GetPromptVersionTagsResponseBody(next_cursor=next_cursor, data=data)


@router.post(
    "/prompt_versions/{prompt_version_id}/tags",
    dependencies=[Depends(is_not_locked)],
    operation_id="createPromptVersionTag",
    summary="Add tag to prompt version",
    description="Add a new tag to a specific prompt version. Tags help identify and categorize "
    "different versions of a prompt.",
    response_description="No content returned on successful tag creation",
    status_code=204,
    responses=add_errors_to_responses(
        [
            404,
            422,
        ]
    ),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def create_prompt_version_tag(
    request: Request,
    request_body: PromptVersionTagData,
    prompt_version_id: str = Path(description="The ID of the prompt version."),
) -> None:
    """
    Add a tag to a specific prompt version.

    Args:
        request (Request): The FastAPI request object.
        request_body (PromptVersionTagData): The tag data to be added.
        prompt_version_id (str): The ID of the prompt version to tag.

    Returns:
        None: Returns a 204 No Content response on success.

    Raises:
        HTTPException: If the prompt version ID is invalid, the prompt version is not found,
            or any other validation error occurs.
    """
    try:
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(prompt_version_id),
            PromptVersionNodeType.__name__,
        )
    except ValueError:
        raise HTTPException(422, "Invalid prompt version ID")
    user_id: Optional[int] = None
    if request.app.state.authentication_enabled:
        assert isinstance(user := request.user, PhoenixUser)
        user_id = int(user.identity)
    async with request.app.state.db() as session:
        prompt_id = await session.scalar(select(models.PromptVersion.prompt_id).filter_by(id=id_))
        if prompt_id is None:
            raise HTTPException(404)
        dialect = SupportedSQLDialect(session.get_bind().dialect.name)
        values = dict(
            name=request_body.name,
            description=request_body.description,
            prompt_id=prompt_id,
            prompt_version_id=id_,
            user_id=user_id,
        )
        await session.execute(
            insert_on_conflict(
                values,
                dialect=dialect,
                table=models.PromptVersionTag,
                unique_by=("name", "prompt_id"),
                on_conflict=OnConflict.DO_UPDATE,
            )
        )
    return None


@router.delete(
    "/prompt_versions/{prompt_version_id}/tags/{tag_name}",
    operation_id="deletePromptVersionTag",
    summary="Delete a tag from a prompt version",
    description="Delete a tag from a specific prompt version by tag name. The tag is resolved "
    "within the scope of the prompt linked to the version.",
    response_description="No content returned on successful tag deletion",
    status_code=204,
    responses=add_errors_to_responses(
        [
            404,
            422,
        ]
    ),
)
async def delete_prompt_version_tag(
    request: Request,
    prompt_version_id: str = Path(description="The ID of the prompt version."),
    tag_name: str = Path(description="The name of the tag to delete."),
) -> None:
    """
    Delete a tag from a specific prompt version by tag name.

    Resolves the tag within the scope of the prompt linked to the given prompt version.

    Args:
        request (Request): The FastAPI request object.
        prompt_version_id (str): The ID of the prompt version.
        tag_name (str): The name of the tag to delete.

    Returns:
        None: Returns a 204 No Content response on success.

    Raises:
        HTTPException: If the prompt version ID is invalid, the tag name is invalid,
            the prompt version is not found, or the tag is not found.
    """
    try:
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(prompt_version_id),
            PromptVersionNodeType.__name__,
        )
    except ValueError:
        raise HTTPException(422, "Invalid prompt version ID")
    try:
        name = Identifier.model_validate(tag_name)
    except ValidationError:
        raise HTTPException(422, "Invalid tag name")
    async with request.app.state.db() as session:
        prompt_id = await session.scalar(select(models.PromptVersion.prompt_id).filter_by(id=id_))
        if prompt_id is None:
            raise HTTPException(404)
        tag = await session.scalar(
            select(models.PromptVersionTag).where(
                models.PromptVersionTag.prompt_id == prompt_id,
                models.PromptVersionTag.name == name,
            )
        )
        if tag is None:
            raise HTTPException(404)
        await session.delete(tag)
    return None


@router.post(
    "/prompts/{prompt_identifier}/clone",
    dependencies=[Depends(is_not_locked)],
    operation_id="clonePrompt",
    summary="Clone a prompt",
    description="Clone a prompt and all of its versions. Tags are not copied.",
    response_description="The cloned prompt",
    status_code=201,
    responses=add_errors_to_responses(
        [
            404,
            {"status_code": 409, "description": "A prompt with the given name already exists."},
            422,
        ]
    ),
)
async def clone_prompt(
    request: Request,
    request_body: ClonePromptRequestBody,
    prompt_identifier: str = Path(
        description="The identifier of the prompt to clone, i.e. name or ID."
    ),
) -> ClonePromptResponseBody:
    identifier = _parse_prompt_identifier(prompt_identifier)
    if isinstance(identifier, _PromptId):
        where_clause = models.Prompt.id == int(identifier)
    elif isinstance(identifier, Identifier):
        where_clause = models.Prompt.name == identifier
    else:
        assert_never(identifier)

    async with request.app.state.db() as session:
        result = await session.execute(
            select(models.Prompt)
            .options(joinedload(models.Prompt.prompt_versions))
            .where(where_clause)
        )
        source_prompt = result.unique().scalar_one_or_none()
        if source_prompt is None:
            raise HTTPException(status_code=404, detail="Prompt not found")

        description = (
            request_body.description.strip() if request_body.description is not None else None
        )
        if "description" not in request_body.model_fields_set:
            description = source_prompt.description
        metadata = request_body.metadata or {}
        if "metadata" not in request_body.model_fields_set:
            metadata = source_prompt.metadata_

        cloned_prompt = models.Prompt(
            name=request_body.name,
            source_prompt_id=source_prompt.id,
            description=description,
            metadata_=metadata,
            prompt_versions=[
                models.PromptVersion(
                    # Copies keep their original authors, as the GraphQL clonePrompt mutation does.
                    user_id=version.user_id,
                    description=version.description,
                    template_type=version.template_type,
                    template_format=version.template_format,
                    template=version.template,
                    invocation_parameters=normalize_invocation_parameters_for_write(
                        version.invocation_parameters
                    ),
                    tools=version.tools,
                    response_format=version.response_format,
                    model_provider=version.model_provider,
                    model_name=version.model_name,
                    custom_provider_id=version.custom_provider_id,
                    metadata_=version.metadata_,
                )
                # Copy in id order so the clone's latest version is the source's latest.
                for version in sorted(source_prompt.prompt_versions, key=lambda version: version.id)
            ],
        )
        session.add(cloned_prompt)
        try:
            await session.flush()
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            raise HTTPException(
                status_code=409,
                detail=f"A prompt named '{request_body.name}' already exists",
            )

        data = _prompt_from_orm_prompt(cloned_prompt)
    return ClonePromptResponseBody(data=data)


@router.patch(
    "/prompts/{prompt_identifier}",
    dependencies=[Depends(is_not_locked)],
    operation_id="patchPrompt",
    summary="Update prompt metadata",
    description="Update a prompt's description and metadata by identifier.",
    response_description="The updated prompt",
    responses=add_errors_to_responses([404, 422]),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def patch_prompt(
    request: Request,
    request_body: PatchPromptRequestBody,
    prompt_identifier: str = Path(description="The identifier of the prompt, i.e. name or ID."),
) -> PatchPromptResponseBody:
    identifier = _parse_prompt_identifier(prompt_identifier)
    if isinstance(identifier, _PromptId):
        where_clause = models.Prompt.id == int(identifier)
    elif isinstance(identifier, Identifier):
        where_clause = models.Prompt.name == identifier
    else:
        assert_never(identifier)

    async with request.app.state.db() as session:
        prompt = await session.scalar(select(models.Prompt).where(where_clause))
        if prompt is None:
            raise HTTPException(status_code=404, detail="Prompt not found")
        if (description := request_body.description) is not UNDEFINED:
            prompt.description = description.strip() if description is not None else None
        if (metadata := request_body.metadata) is not UNDEFINED:
            prompt.metadata_ = metadata
        data = _prompt_from_orm_prompt(prompt)

    return PatchPromptResponseBody(data=data)


@router.delete(
    "/prompts/{prompt_identifier}",
    dependencies=[Depends(is_not_locked)],
    operation_id="deletePrompt",
    summary="Delete a prompt",
    description=(
        "Delete a prompt and all its versions, tags, and labels by identifier. "
        "Returns 409 if one or more LLM evaluators use the prompt."
    ),
    status_code=204,
    responses=add_errors_to_responses(
        [
            404,
            {"status_code": 409, "description": "Prompt is in use by one or more LLM evaluators"},
            422,
        ]
    ),
)
async def delete_prompt(
    request: Request,
    prompt_identifier: str = Path(description="The identifier of the prompt, i.e. name or ID."),
) -> None:
    identifier = _parse_prompt_identifier(prompt_identifier)
    if isinstance(identifier, _PromptId):
        where_clause = models.Prompt.id == int(identifier)
    elif isinstance(identifier, Identifier):
        where_clause = models.Prompt.name == identifier
    else:
        assert_never(identifier)
    async with request.app.state.db() as session:
        prompt_id = await session.scalar(select(models.Prompt.id).where(where_clause))
        if prompt_id is None:
            raise HTTPException(status_code=404, detail="Prompt not found")
        evaluator_names = await get_prompt_referencing_llm_evaluator_names(
            session=session, prompt_id=prompt_id
        )
        if evaluator_names:
            raise HTTPException(
                status_code=409,
                detail=format_prompt_in_use_by_llm_evaluators_message(evaluator_names),
            )
        try:
            async with session.begin_nested():
                deleted_prompt_id = await session.scalar(
                    delete(models.Prompt)
                    .where(models.Prompt.id == prompt_id)
                    .returning(models.Prompt.id)
                )
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            evaluator_names = await get_prompt_referencing_llm_evaluator_names(
                session=session, prompt_id=prompt_id
            )
            raise HTTPException(
                status_code=409,
                detail=format_prompt_in_use_by_llm_evaluators_message(evaluator_names),
            )
    if deleted_prompt_id is None:
        raise HTTPException(status_code=404, detail="Prompt not found")


class _PromptId(int): ...


_PromptIdentifier: TypeAlias = Union[_PromptId, Identifier]


def _parse_prompt_identifier(
    prompt_identifier: str,
) -> _PromptIdentifier:
    if not prompt_identifier:
        raise HTTPException(422, "Invalid prompt identifier")
    try:
        prompt_id = from_global_id_with_expected_type(
            GlobalID.from_id(prompt_identifier),
            PromptNodeType.__name__,
        )
    except ValueError:
        try:
            return Identifier.model_validate(prompt_identifier)
        except ValidationError:
            raise HTTPException(422, "Invalid prompt name")
    return _PromptId(prompt_id)


def _filter_by_prompt_identifier(
    stmt: Select[models.PromptVersion],
    prompt_identifier: str,
) -> Any:
    identifier = _parse_prompt_identifier(prompt_identifier)
    if isinstance(identifier, _PromptId):
        return stmt.where(models.Prompt.id == int(identifier))
    if isinstance(identifier, Identifier):
        return stmt.where(models.Prompt.name == identifier)
    assert_never(identifier)


def _require_chat_template(version: PromptVersionData) -> None:
    if version.template_type is not PromptTemplateType.CHAT:
        raise HTTPException(422, "Only CHAT template type is supported for prompts")


def _prompt_version_from_orm_version(
    prompt_version: models.PromptVersion,
) -> PromptVersion:
    prompt_template_type = PromptTemplateType(prompt_version.template_type)
    prompt_template_format = PromptTemplateFormat(prompt_version.template_format)
    return PromptVersion(
        id=str(GlobalID(PromptVersionNodeType.__name__, str(prompt_version.id))),
        created_at=prompt_version.created_at,
        description=prompt_version.description or "",
        model_provider=prompt_version.model_provider,
        model_name=prompt_version.model_name,
        template=prompt_version.template,
        template_type=prompt_template_type,
        template_format=prompt_template_format,
        invocation_parameters=prompt_version.invocation_parameters,
        tools=prompt_version.tools,
        response_format=prompt_version.response_format,
        metadata=prompt_version.metadata_,
    )


def _prompt_from_orm_prompt(orm_prompt: models.Prompt) -> Prompt:
    source_prompt_id = (
        str(GlobalID(PromptNodeType.__name__, str(orm_prompt.source_prompt_id)))
        if orm_prompt.source_prompt_id
        else None
    )
    return Prompt(
        id=str(GlobalID(PromptNodeType.__name__, str(orm_prompt.id))),
        source_prompt_id=source_prompt_id,
        name=orm_prompt.name,
        description=orm_prompt.description,
        metadata=orm_prompt.metadata_,
    )
