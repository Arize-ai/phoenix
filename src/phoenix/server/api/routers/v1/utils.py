from typing import Annotated, Any, Collection, Generic, Optional, TypedDict, TypeVar, Union

from fastapi import HTTPException, Request
from pydantic import Field
from sqlalchemy import ColumnElement, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from strawberry.relay import GlobalID
from typing_extensions import TypeAlias, assert_never

from phoenix.db import models
from phoenix.server.api.types.Dataset import Dataset as DatasetNodeType
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Project import Project as ProjectNodeType
from phoenix.server.prometheus import SPAN_QUEUE_REJECTIONS

from .models import V1RoutesBaseModel

StatusCode: TypeAlias = int
DataType = TypeVar("DataType")
Responses: TypeAlias = dict[
    Union[int, str], dict[str, Any]
]  # input type for the `responses` parameter of a fastapi route

HexColor: TypeAlias = Annotated[
    str,
    Field(
        pattern=models.HEX_COLOR_REGEX,
        description="A lowercase six-digit hex color code (e.g. '#00cc88')",
    ),
]
"""
A request-body field type for hex colors. Validates against the same pattern
enforced at the database layer (`_HexColor` in `phoenix.db.models`) so that
invalid colors are rejected at request-validation time (422) rather than
surfacing as an opaque database error.
"""


def is_not_at_capacity(request: Request) -> None:
    """Reject ingestion when the span queue has reached its capacity limit."""
    if request.app.state.span_queue_is_full():
        SPAN_QUEUE_REJECTIONS.inc()
        raise HTTPException(
            detail="Server is at capacity and cannot process more requests",
            status_code=503,
        )


class StatusCodeWithDescription(TypedDict):
    """
    A duck type for a status code with a description detailing under what
    conditions the status code is raised.
    """

    status_code: StatusCode
    description: str


class RequestBody(V1RoutesBaseModel, Generic[DataType]):
    # A generic request type accepted by V1 routes.
    #
    # Don't use """ for this docstring or it will be included as a description
    # in the generated OpenAPI schema.
    data: DataType


class ResponseBody(V1RoutesBaseModel, Generic[DataType]):
    # A generic response type returned by V1 routes.
    #
    # Don't use """ for this docstring or it will be included as a description
    # in the generated OpenAPI schema.

    data: DataType


class PaginatedResponseBody(V1RoutesBaseModel, Generic[DataType]):
    # A generic paginated response type returned by V1 routes.
    #
    # Don't use """ for this docstring or it will be included as a description
    # in the generated OpenAPI schema.

    data: list[DataType]
    next_cursor: Optional[str]


# Rowid columns are 32-bit integers on Postgres; a wider value fails at bind time.
MAX_CURSOR_ROWID = 2**31 - 1


def parse_cursor_rowid(cursor: str, node_name: str) -> int:
    """Parse a pagination cursor into a rowid for the given node type.

    Raises 422 for malformed cursors and for ids outside the bindable range.
    """
    try:
        rowid: Optional[int] = from_global_id_with_expected_type(
            GlobalID.from_id(cursor), node_name
        )
    except ValueError:
        rowid = None
    if rowid is None or not 0 <= rowid <= MAX_CURSOR_ROWID:
        raise HTTPException(
            detail=f"Invalid cursor format: {cursor}",
            status_code=422,
        )
    return rowid


def add_errors_to_responses(
    errors: list[Union[StatusCode, StatusCodeWithDescription]],
    /,
    *,
    responses: Optional[Responses] = None,
) -> Responses:
    """
    Creates or updates a patch for an OpenAPI schema's `responses` section to
    include status codes in the generated OpenAPI schema.
    """
    output_responses: Responses = responses or {}
    for error in errors:
        status_code: int
        description: Optional[str] = None
        if isinstance(error, StatusCode):
            status_code = error
        elif isinstance(error, dict):
            status_code = error["status_code"]
            description = error["description"]
        else:
            assert_never(error)
        if status_code not in output_responses:
            output_responses[status_code] = {
                "content": {"text/plain": {"schema": {"type": "string"}}}
            }
        if description:
            output_responses[status_code]["description"] = description
    return output_responses


def add_text_csv_content_to_responses(
    status_code: StatusCode, /, *, responses: Optional[Responses] = None
) -> Responses:
    """
    Creates or updates a patch for an OpenAPI schema's `responses` section to
    ensure that the response for the given status code is marked as text/csv in
    the generated OpenAPI schema.
    """
    output_responses: Responses = responses or {}
    if status_code not in output_responses:
        output_responses[status_code] = {}
    output_responses[status_code]["content"] = {
        "text/csv": {"schema": {"type": "string", "contentMediaType": "text/csv"}}
    }
    return output_responses


async def get_project_by_identifier(
    session: AsyncSession,
    project_identifier: str,
    *,
    access_filter: ColumnElement[bool] = true(),
) -> models.Project:
    """
    Get a project by its ID or name.

    Args:
        session: The database session.
        project_identifier: The project ID or name.
        access_filter: Restrict the lookup to visible projects.

    Returns:
        The project object.

    Raises:
        HTTPException: If the identifier format is invalid or the project is not found.
    """
    # Try to parse as a GlobalID first
    try:
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(project_identifier),
            ProjectNodeType.__name__,
        )
    except Exception:
        try:
            name = project_identifier
        except HTTPException:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid project identifier format: {project_identifier}",
            )
        stmt = select(models.Project).where(
            models.Project.name == name,
            models.Project.deleted_at.is_(None),
            access_filter,
        )
        project = await session.scalar(stmt)
        if project is None:
            raise HTTPException(
                status_code=404,
                detail=f"Project with name {name} not found",
            )
    else:
        project = await session.scalar(
            select(models.Project).where(
                models.Project.id == id_,
                models.Project.deleted_at.is_(None),
                access_filter,
            )
        )
        if project is None:
            raise HTTPException(
                status_code=404,
                detail=f"Project with ID {project_identifier} not found",
            )
    return project


async def get_dataset_by_identifier(
    session: AsyncSession,
    dataset_identifier: str,
) -> models.Dataset:
    """
    Get a dataset by its ID or name.

    Args:
        session: The database session.
        dataset_identifier: The dataset ID (GlobalID) or name.

    Returns:
        The dataset object.

    Raises:
        HTTPException: If the identifier format is invalid or the dataset is not found.
    """
    # Try to parse as a GlobalID first; otherwise, treat the identifier as a name.
    try:
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(dataset_identifier),
            DatasetNodeType.__name__,
        )
    except Exception:
        stmt = select(models.Dataset).filter_by(name=dataset_identifier)
        dataset = await session.scalar(stmt)
        if dataset is None:
            raise HTTPException(
                status_code=404,
                detail=f"Dataset with name {dataset_identifier} not found",
            )
    else:
        dataset = await session.get(models.Dataset, id_)
        if dataset is None:
            raise HTTPException(
                status_code=404,
                detail=f"Dataset with ID {dataset_identifier} not found",
            )
    return dataset


def location_of(request: Request, path: str) -> str:
    """The URL of a created resource, for a 201's Location header."""
    return f"{request.scope.get('root_path', '')}{path}"


async def version_numbers(
    session: AsyncSession,
    id_column: InstrumentedAttribute[int],
    parent_column: InstrumentedAttribute[int],
    ids: Collection[int],
    parent_ids: Collection[int],
) -> dict[int, int]:
    """Each version's 1-based position in its parent's history, by version id.

    ``parent_ids`` are the parents of ``ids``; their versions are numbered in one pass.
    """
    numbered = (
        select(
            id_column.label("id"),
            func.row_number().over(partition_by=parent_column, order_by=id_column).label("number"),
        )
        .where(parent_column.in_(parent_ids))
        .subquery()
    )
    return {
        version_id: number
        for version_id, number in await session.execute(
            select(numbered.c.id, numbered.c.number).where(numbered.c.id.in_(ids))
        )
    }
