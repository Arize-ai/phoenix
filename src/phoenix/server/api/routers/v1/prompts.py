"""Manage prompts, prompt versions, and version tags over REST."""

import logging
from typing import Any, Optional, Sequence, Union

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import Field, ValidationError, model_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from sqlalchemy.sql import Select
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from starlette.requests import Request
from starlette.responses import Response
from strawberry.relay import GlobalID
from typing_extensions import Self, TypeAlias, assert_never

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.insertion.helpers import OnConflict, insert_on_conflict
from phoenix.db.types.db_helper_types import UNDEFINED
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.prompts import (
    PromptTemplateType,
    normalize_invocation_parameters_for_write,
)
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.exceptions import BadRequest, NotFound
from phoenix.server.api.helpers.prompt_version_tags import (
    record_deleted_prompt_version_tags,
    upsert_prompt_version_tag,
)
from phoenix.server.api.helpers.prompts.delete_helpers import (
    format_prompt_in_use_by_llm_evaluators_message,
    get_prompt_referencing_llm_evaluator_names,
)
from phoenix.server.api.helpers.prompts.validation import validate_custom_provider
from phoenix.server.api.routers.v1.models import V1RoutesBaseModel
from phoenix.server.api.routers.v1.problem_details import (
    ProblemDetailsRoute,
    invalid_field,
    problem_responses,
)
from phoenix.server.api.routers.v1.prompt_models import (
    Prompt,
    PromptData,
    PromptVersion,
    PromptVersionData,
    PromptVersionTag,
    PromptVersionTagData,
)
from phoenix.server.api.routers.v1.utils import (
    PaginatedResponseBody,
    ResponseBody,
    Responses,
    location_of,
    version_numbers,
)
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.authorization import is_not_locked
from phoenix.server.bearer_auth import PhoenixUser

logger = logging.getLogger(__name__)


class GetPromptResponseBody(ResponseBody[PromptVersion]):
    pass


class GetPromptsResponseBody(PaginatedResponseBody[Prompt]):
    pass


class GetPromptVersionsResponseBody(PaginatedResponseBody[PromptVersion]):
    pass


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


router = APIRouter(tags=["prompts"], route_class=ProblemDetailsRoute)


def _errors(status_codes: list[int]) -> Responses:
    """Every error body on this router is problem details, 403 included (see
    ``evaluator_error_responses``)."""
    return problem_responses([*status_codes, 403])


@router.get(
    "/prompts",
    operation_id="getPrompts",
    summary="List all prompts",
    description="Retrieve a paginated list of all prompts in the system. A prompt can have "
    "multiple versions.",
    response_description="A list of prompts with pagination information",
    responses=_errors([422]),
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
            next_cursor = str(GlobalID("Prompt", str(last_prompt.id)))
            orm_prompts = orm_prompts[:-1]

        prompts = [Prompt.from_orm_prompt(orm_prompt) for orm_prompt in orm_prompts]
    return GetPromptsResponseBody(next_cursor=next_cursor, data=prompts)


@router.get(
    "/prompts/{prompt_identifier}/versions",
    operation_id="listPromptVersions",
    summary="List prompt versions",
    description="Retrieve all versions of a specific prompt with pagination support. Each prompt "
    "can have multiple versions with different configurations.",
    response_description="A list of prompt versions with pagination information",
    responses=_errors([422, 404]),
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
            next_cursor = str(GlobalID("PromptVersion", str(last_version.id)))
            orm_versions = orm_versions[:-1]

        versions = await _rest_prompt_versions(session, orm_versions)
        return GetPromptVersionsResponseBody(next_cursor=next_cursor, data=versions)


@router.get(
    "/prompt_versions/{prompt_version_id}",
    operation_id="getPromptVersionByPromptVersionId",
    summary="Get prompt version by ID",
    description="Retrieve a specific prompt version using its unique identifier. A prompt version "
    "contains the actual template and configuration.",
    response_description="The requested prompt version",
    responses=_errors([404, 422]),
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
            "PromptVersion",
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
            raise HTTPException(404, f"Prompt version not found: {prompt_version_id}")
        data = await _rest_prompt_version(session, prompt_version)
    return GetPromptResponseBody(data=data)


@router.get(
    "/prompts/{prompt_identifier}/tags/{tag_name}",
    operation_id="getPromptVersionByTagName",
    summary="Get prompt version by tag",
    description="Retrieve a specific prompt version using its tag name. Tags are used to identify "
    "specific versions of a prompt.",
    response_description="The prompt version with the specified tag",
    responses=_errors([404, 422]),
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
            raise HTTPException(404, "Prompt version not found")
        data = await _rest_prompt_version(session, prompt_version)
    return GetPromptResponseBody(data=data)


@router.get(
    "/prompts/{prompt_identifier}/latest",
    operation_id="getPromptVersionLatest",
    summary="Get latest prompt version",
    description="Retrieve the most recent version of a specific prompt.",
    response_description="The latest version of the specified prompt",
    responses=_errors([404, 422]),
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
            raise HTTPException(404, "Prompt version not found")
        data = await _rest_prompt_version(session, prompt_version)
    return GetPromptResponseBody(data=data)


@router.post(
    "/prompts",
    dependencies=[Depends(is_not_locked)],
    operation_id="postPromptVersion",
    summary="Create a prompt or add a version",
    description="Create a prompt with its initial version. If a prompt with `prompt.name` "
    "already exists, add the version to it instead. Either way a version is created: the "
    "response is 201 with its URL in `Location`, and a `version_number` of 1 means the "
    "prompt was created too.",
    response_description="The newly created prompt version",
    status_code=201,
    responses=_errors([404, 422]),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def create_prompt(
    request: Request,
    response: Response,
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
    version_orm = _version_to_orm(version, user_id=user_id)
    async with request.app.state.db() as session:
        await _validate_custom_provider(session, version_orm)
        if not (prompt_orm := await session.scalar(select(models.Prompt).filter_by(name=name))):
            prompt_orm = models.Prompt(
                name=name,
                description=prompt.description,
                metadata_=prompt.metadata or {},
            )
        version_orm.prompt = prompt_orm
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
                event_recorder=request.state.event_recorder,
                principal=request.scope.get("user"),
            )
        await session.refresh(version_orm)
        data = await _rest_prompt_version(session, version_orm)
    response.headers["Location"] = location_of(request, f"/v1/prompt_versions/{data.id}")
    return CreatePromptResponseBody(data=data)


class GetPromptVersionTagsResponseBody(PaginatedResponseBody[PromptVersionTag]):
    pass


class CreatePromptVersionTagResponseBody(ResponseBody[PromptVersionTag]):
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
    responses=_errors([404, 422]),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def create_prompt_version(
    request: Request,
    response: Response,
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

    version_orm = _version_to_orm(version, user_id=user_id)

    async with request.app.state.db() as session:
        prompt_id = await session.scalar(select(models.Prompt.id).where(where_clause))
        if prompt_id is None:
            raise HTTPException(status_code=404, detail="Prompt not found")

        await _validate_custom_provider(session, version_orm)
        version_orm.prompt_id = prompt_id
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
                event_recorder=request.state.event_recorder,
                principal=request.scope.get("user"),
            )
        await session.flush()
        await session.refresh(version_orm)
        data = await _rest_prompt_version(session, version_orm)
    response.headers["Location"] = location_of(request, f"/v1/prompt_versions/{data.id}")
    return CreatePromptVersionResponseBody(data=data)


@router.get(
    "/prompt_versions/{prompt_version_id}/tags",
    operation_id="getPromptVersionTags",
    summary="List prompt version tags",
    description="Retrieve all tags associated with a specific prompt version. Tags are used to "
    "identify and categorize different versions of a prompt.",
    response_description="A list of tags associated with the prompt version",
    responses=_errors([404, 422]),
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
            "PromptVersion",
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
    has_tags = any(tag_id is not None for _, tag_id, _, _ in result)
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
            next_cursor = str(GlobalID("PromptVersionTag", str(last_tag_id)))

    # Convert to response format
    data = [
        PromptVersionTag(
            id=str(GlobalID("PromptVersionTag", str(tag_id))),
            name=name,
            description=description,
            prompt_version_id=prompt_version_id,
        )
        for _, tag_id, name, description in result
        if tag_id is not None
    ]

    return GetPromptVersionTagsResponseBody(next_cursor=next_cursor, data=data)


@router.post(
    "/prompt_versions/{prompt_version_id}/tags",
    dependencies=[Depends(is_not_locked)],
    operation_id="createPromptVersionTag",
    summary="Add tag to prompt version",
    description="Point a tag at a prompt version. Tag names are unique within a prompt: if "
    "the version's prompt already has a tag of this name, it moves to this version. Returns "
    "201 with the tag when it was created, or 200 when an existing tag moved.",
    response_description="The tag was created",
    status_code=201,
    responses={
        200: {
            "description": "An existing tag moved to this version",
            "model": CreatePromptVersionTagResponseBody,
        },
        **_errors([404, 422]),
    },
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
)
async def create_prompt_version_tag(
    request: Request,
    response: Response,
    request_body: PromptVersionTagData,
    prompt_version_id: str = Path(description="The ID of the prompt version."),
) -> CreatePromptVersionTagResponseBody:
    """
    Add a tag to a specific prompt version, or move the prompt's tag of that name to it.

    Returns:
        CreatePromptVersionTagResponseBody: The tag; 201 when created, 200 when moved.

    Raises:
        HTTPException: If the prompt version ID is invalid, the prompt version is not found,
            or any other validation error occurs.
    """
    try:
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(prompt_version_id),
            "PromptVersion",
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
            raise HTTPException(404, f"Prompt version not found: {prompt_version_id}")
        previous_tag = (
            await session.execute(
                select(
                    models.PromptVersionTag.prompt_version_id,
                    models.PromptVersionTag.description,
                ).where(
                    models.PromptVersionTag.prompt_id == prompt_id,
                    models.PromptVersionTag.name == request_body.name,
                )
            )
        ).one_or_none()
        created = previous_tag is None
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
        tag = await session.scalar(
            select(models.PromptVersionTag).where(
                models.PromptVersionTag.prompt_id == prompt_id,
                models.PromptVersionTag.name == request_body.name,
            )
        )
        assert tag is not None
        if previous_tag != (tag.prompt_version_id, tag.description):
            await request.state.event_recorder.record_event(
                session,
                event_type=(
                    EventType.PROMPT_VERSION_TAG_CREATED
                    if created
                    else EventType.PROMPT_VERSION_TAG_UPDATED
                ),
                row=tag,
                principal=request.scope.get("user"),
            )
        data = PromptVersionTag.from_orm_prompt_version_tag(tag)
    if created:
        response.headers["Location"] = location_of(
            request,
            f"/v1/prompts/{GlobalID('Prompt', str(prompt_id))}/tags/{request_body.name.root}",
        )
    else:
        response.status_code = 200
    return CreatePromptVersionTagResponseBody(data=data)


@router.delete(
    "/prompt_versions/{prompt_version_id}/tags/{tag_name}",
    operation_id="deletePromptVersionTag",
    summary="Delete a tag from a prompt version",
    description="Delete a tag from a specific prompt version by tag name. The tag is resolved "
    "within the scope of the prompt linked to the version.",
    response_description="No content returned on successful tag deletion",
    status_code=204,
    responses=_errors([404, 422]),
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
            "PromptVersion",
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
        await request.state.event_recorder.record_event(
            session,
            event_type=EventType.PROMPT_VERSION_TAG_DELETED,
            row=tag,
            principal=request.scope.get("user"),
        )
        await session.delete(tag)
    return None


@router.post(
    "/prompts/{prompt_identifier}/clone",
    dependencies=[Depends(is_not_locked)],
    operation_id="clonePrompt",
    summary="Clone a prompt",
    description=(
        "Clone a prompt and all of its versions. Tags are not copied. "
        "Returns 409 if a prompt with the given name already exists."
    ),
    response_description="The cloned prompt",
    status_code=201,
    responses=_errors([404, 409, 422]),
    response_model_by_alias=True,
    response_model_exclude_defaults=True,
    response_model_exclude_unset=True,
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

        data = Prompt.from_orm_prompt(cloned_prompt)
    return ClonePromptResponseBody(data=data)


@router.patch(
    "/prompts/{prompt_identifier}",
    dependencies=[Depends(is_not_locked)],
    operation_id="patchPrompt",
    summary="Update prompt metadata",
    description="Update a prompt's description and metadata by identifier.",
    response_description="The updated prompt",
    responses=_errors([404, 422]),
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
        data = Prompt.from_orm_prompt(prompt)

    return PatchPromptResponseBody(data=data)


@router.delete(
    "/prompts/{prompt_identifier}",
    operation_id="deletePrompt",
    summary="Delete a prompt",
    description=(
        "Delete a prompt and all its versions, tags, and labels by identifier. "
        "Returns 409 if one or more LLM evaluators use the prompt."
    ),
    status_code=204,
    responses=_errors([404, 409, 422]),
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
        await record_deleted_prompt_version_tags(
            session,
            prompt_ids=[prompt_id],
            event_recorder=request.state.event_recorder,
            principal=request.scope.get("user"),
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
            "Prompt",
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
        raise invalid_field(
            "Only CHAT template type is supported for prompts",
            ("body", "version", "template_type"),
            "invalid_choice",
        )


def _version_to_orm(version: PromptVersionData, *, user_id: Optional[int]) -> models.PromptVersion:
    """Map write-time rule failures to a 422 naming the field; the only rule ``to_orm``
    checks is that the invocation parameters match the model provider."""
    try:
        return version.to_orm(user_id=user_id)
    except BadRequest as error:
        raise invalid_field(str(error), ("body", "version", "invocation_parameters")) from error


async def _validate_custom_provider(session: AsyncSession, version: models.PromptVersion) -> None:
    """Map the shared provider check to REST codes: 404 missing, 422 incompatible."""
    try:
        await validate_custom_provider(session, version)
    except NotFound as error:
        raise HTTPException(404, str(error)) from error
    except BadRequest as error:
        raise invalid_field(str(error), ("body", "version", "custom_provider_id")) from error


async def _rest_prompt_version(
    session: AsyncSession, version: models.PromptVersion
) -> PromptVersion:
    return (await _rest_prompt_versions(session, [version]))[0]


async def _rest_prompt_versions(
    session: AsyncSession, versions: Sequence[models.PromptVersion]
) -> list[PromptVersion]:
    """REST versions with what a caller needs to name them: the prompt's ID and name, the
    version's 1-based number within its prompt, and the tags pointing at it."""
    if not versions:
        return []
    ids = [version.id for version in versions]
    prompt_ids = {version.prompt_id for version in versions}
    numbers = await version_numbers(
        session, models.PromptVersion.id, models.PromptVersion.prompt_id, ids, prompt_ids
    )
    names: dict[int, Identifier] = {
        prompt_id: name
        for prompt_id, name in await session.execute(
            select(models.Prompt.id, models.Prompt.name).where(models.Prompt.id.in_(prompt_ids))
        )
    }
    tag_names: dict[int, list[str]] = {version_id: [] for version_id in ids}
    for version_id, tag_name in await session.execute(
        select(models.PromptVersionTag.prompt_version_id, models.PromptVersionTag.name)
        .where(models.PromptVersionTag.prompt_version_id.in_(ids))
        .order_by(models.PromptVersionTag.name)
    ):
        tag_names[version_id].append(tag_name.root)
    return [
        PromptVersion.from_orm_prompt_version(
            version,
            prompt_name=names[version.prompt_id],
            version_number=numbers[version.id],
            tag_names=tag_names[version.id],
        )
        for version in versions
    ]
