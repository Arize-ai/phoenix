from collections.abc import Sequence
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import Field
from pydantic.json_schema import SkipJsonSchema
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from starlette.requests import Request
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.constants import DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID
from phoenix.db.helpers import (
    exclude_dataset_evaluator_projects,
    exclude_experiment_projects,
    exclude_project_evaluator_trace_projects,
)
from phoenix.db.project_aggregates import select_project_cost_summary
from phoenix.server.api.exceptions import BadRequest, Conflict, NotFound
from phoenix.server.api.routers.v1.models import V1RoutesBaseModel
from phoenix.server.api.routers.v1.utils import (
    PaginatedResponseBody,
    ResponseBody,
    add_errors_to_responses,
    get_project_by_identifier,
)
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Project import Project as ProjectNodeType
from phoenix.server.api.types.ProjectTraceRetentionPolicy import (
    ProjectTraceRetentionPolicy as ProjectTraceRetentionPolicyNodeType,
)
from phoenix.server.authorization import is_not_locked, require_admin
from phoenix.server.cleanup.lifecycle import tombstone_project
from phoenix.server.dml_event import ProjectDeleteEvent, SpanDeleteEvent
from phoenix.server.types import DbSessionFactory

router = APIRouter(tags=["projects"])

_PROJECT_COST_BATCH_SIZE = 500


class ProjectData(V1RoutesBaseModel):
    name: str = Field(..., min_length=1)
    description: Optional[str] = None


class Project(ProjectData):
    id: str


class ProjectCost(V1RoutesBaseModel):
    currency: Literal["USD"]
    total: float
    prompt: float
    completion: float


class ProjectWithCost(Project):
    cost: ProjectCost | SkipJsonSchema[None] = None


class GetProjectsResponseBody(PaginatedResponseBody[ProjectWithCost]):
    pass


class GetProjectResponseBody(ResponseBody[ProjectWithCost]):
    pass


class CreateProjectRequestBody(ProjectData):
    pass


class CreateProjectResponseBody(ResponseBody[Project]):
    pass


class UpdateProjectRequestBody(V1RoutesBaseModel):
    description: Optional[str] = None


class UpdateProjectResponseBody(ResponseBody[Project]):
    pass


@router.get(
    "/projects",
    operation_id="getProjects",
    response_model_exclude_unset=True,
    summary="List all projects",  # noqa: E501
    description="Retrieve a paginated list of all projects in the system.",  # noqa: E501
    response_description="A list of projects with pagination information",  # noqa: E501
    responses=add_errors_to_responses(
        [
            422,
        ]
    ),
)
async def get_projects(
    request: Request,
    cursor: Optional[str] = Query(
        default=None,
        description="Cursor for pagination (project ID)",
    ),
    limit: int = Query(
        default=100, description="The max number of projects to return at a time.", gt=0
    ),
    include_experiment_projects: bool = Query(
        default=False,
        description="Include experiment projects in the response. Experiment projects are created from running experiments.",  # noqa: E501
    ),
    include_dataset_evaluator_projects: bool = Query(
        default=False,
        description="Include dataset evaluator projects in the response. Dataset evaluator projects are created when running experiments with persisted evaluators.",  # noqa: E501
    ),
    include_project_evaluator_trace_projects: bool = Query(
        default=False,
        description="Include project evaluator trace projects in the response. These projects hold the execution traces of online evaluators and are created with each evaluator.",  # noqa: E501
    ),
    name_contains: Optional[str] = Query(
        default=None,
        description="Return only projects whose name contains this substring (case-insensitive).",  # noqa: E501
    ),
    include_cost: bool = Query(
        default=False,
        description="Include prompt, completion, and total costs in USD across retained traces.",
    ),
) -> GetProjectsResponseBody:
    """
    Retrieve a paginated list of all projects in the system.

    Args:
        request (Request): The FastAPI request object.
        cursor (Optional[str]): Pagination cursor (project ID).
        limit (int): Maximum number of projects to return per request.
        include_experiment_projects (bool): Flag to include experiment projects in the response.
            Experiment projects are created from running experiments.
        include_dataset_evaluator_projects (bool): Flag to include dataset evaluator projects in the response.
            Dataset evaluator projects are created from running dataset evaluators.
        include_project_evaluator_trace_projects (bool): Flag to include project evaluator trace
            projects in the response. These hold the execution traces of online evaluators.
        name_contains (Optional[str]): Case-insensitive substring to filter project names by.
        include_cost (bool): Include model costs in the response.

    Returns:
        GetProjectsResponseBody: Response containing a list of projects and pagination information.

    Raises:
        HTTPException: If the cursor format is invalid.
    """  # noqa: E501
    stmt = (
        select(models.Project)
        .where(models.Project.deleted_at.is_(None))
        .order_by(models.Project.id.desc())
    )
    if not include_experiment_projects:
        stmt = exclude_experiment_projects(stmt)
    if not include_dataset_evaluator_projects:
        stmt = exclude_dataset_evaluator_projects(stmt)
    if not include_project_evaluator_trace_projects:
        stmt = exclude_project_evaluator_trace_projects(stmt)
    if name_contains:
        stmt = stmt.where(models.CaseInsensitiveContains(models.Project.name, name_contains))
    async with request.app.state.db() as session:
        if cursor:
            try:
                cursor_id = GlobalID.from_id(cursor).node_id
                stmt = stmt.filter(models.Project.id <= int(cursor_id))
            except ValueError:
                raise HTTPException(
                    detail=f"Invalid cursor format: {cursor}",
                    status_code=422,
                )

        stmt = stmt.limit(limit + 1)
        projects = (await session.scalars(stmt)).all()

        if not projects:
            return GetProjectsResponseBody(next_cursor=None, data=[])

        next_cursor = None
        if len(projects) == limit + 1:
            last_project = projects[-1]
            next_cursor = str(GlobalID(ProjectNodeType.__name__, str(last_project.id)))
            projects = projects[:-1]

    project_responses = await _build_project_read_responses(
        projects=projects, db=request.app.state.db, include_cost=include_cost
    )
    return GetProjectsResponseBody(next_cursor=next_cursor, data=project_responses)


@router.get(
    "/projects/{project_identifier}",
    operation_id="getProject",
    response_model_exclude_unset=True,
    summary="Get project by ID or name",  # noqa: E501
    description="Retrieve a specific project using its unique identifier: either project ID or project name. Note: When using a project name as the identifier, it cannot contain slash (/), question mark (?), or pound sign (#) characters.",  # noqa: E501
    response_description="The requested project",  # noqa: E501
    responses=add_errors_to_responses(
        [
            404,
            422,
        ]
    ),
)
async def get_project(
    request: Request,
    project_identifier: str = Path(
        description="The project identifier: either project ID or project name. If using a project name, it cannot contain slash (/), question mark (?), or pound sign (#) characters.",  # noqa: E501
    ),
    include_cost: bool = Query(
        default=False,
        description="Include prompt, completion, and total costs in USD across retained traces.",
    ),
) -> GetProjectResponseBody:
    """
    Retrieve a specific project by its ID or name.

    Args:
        request (Request): The FastAPI request object.
        project_identifier (str): The project identifier: either project ID or project name.
            If using a project name, it cannot contain slash (/), question mark (?), or pound sign (#) characters.
        include_cost (bool): Include model costs in the response.

    Returns:
        GetProjectResponseBody: Response containing the requested project.

    Raises:
        HTTPException: If the project identifier format is invalid or the project is not found.
    """  # noqa: E501
    async with request.app.state.db() as session:
        project = await get_project_by_identifier(session, project_identifier)
    (data,) = await _build_project_read_responses(
        projects=[project], db=request.app.state.db, include_cost=include_cost
    )
    return GetProjectResponseBody(data=data)


@router.post(
    "/projects",
    dependencies=[Depends(is_not_locked)],
    operation_id="createProject",
    summary="Create a new project",  # noqa: E501
    description="Create a new project with the specified configuration.",  # noqa: E501
    response_description="The newly created project",  # noqa: E501
    responses=add_errors_to_responses(
        [
            409,
            422,
        ]
    ),
)
async def create_project(
    request: Request,
    request_body: CreateProjectRequestBody,
) -> CreateProjectResponseBody:
    """
    Create a new project.

    Args:
        request (Request): The FastAPI request object.
        request_body (CreateProjectRequestBody): The request body containing project data.

    Returns:
        CreateProjectResponseBody: Response containing the created project.

    Raises:
        HTTPException: If any validation error occurs, or with status 409 if a project
            with the same name already exists.
    """
    async with request.app.state.db() as session:
        project = models.Project(
            name=request_body.name,
            description=request_body.description,
        )
        session.add(project)
        try:
            await session.flush()
        except (PostgreSQLIntegrityError, SQLiteIntegrityError):
            raise HTTPException(
                status_code=409,
                detail=f"Project with name '{request_body.name}' already exists",
            )
    data = _to_project_response(project)
    return CreateProjectResponseBody(data=data)


@router.put(
    "/projects/{project_identifier}",
    dependencies=[Depends(require_admin), Depends(is_not_locked)],
    operation_id="updateProject",
    summary="Update a project by ID or name",  # noqa: E501
    description="Update an existing project with new configuration. Project names cannot be changed. The project identifier is either project ID or project name. Note: When using a project name as the identifier, it cannot contain slash (/), question mark (?), or pound sign (#) characters.",  # noqa: E501
    response_description="The updated project",  # noqa: E501
    responses=add_errors_to_responses(
        [
            403,
            404,
            422,
        ]
    ),
)
async def update_project(
    request: Request,
    request_body: UpdateProjectRequestBody,
    project_identifier: str = Path(
        description="The project identifier: either project ID or project name. If using a project name, it cannot contain slash (/), question mark (?), or pound sign (#) characters.",  # noqa: E501
    ),
) -> UpdateProjectResponseBody:
    """
    Update an existing project.

    Args:
        request (Request): The FastAPI request object.
        request_body (UpdateProjectRequestBody): The request body containing the new description.
        project_identifier (str): The project identifier: either project ID or project name.
            If using a project name, it cannot contain slash (/), question mark (?), or pound sign (#) characters.

    Returns:
        UpdateProjectResponseBody: Response containing the updated project.

    Raises:
        HTTPException: If the project identifier format is invalid or the project is not found.
    """  # noqa: E501
    async with request.app.state.db() as session:
        project = await get_project_by_identifier(session, project_identifier)

        # Update the description if provided
        if request_body.description is not None:
            project.description = request_body.description

    data = _to_project_response(project)
    return UpdateProjectResponseBody(data=data)


@router.delete(
    "/projects/{project_identifier}",
    dependencies=[Depends(require_admin)],
    operation_id="deleteProject",
    summary="Delete a project by ID or name",  # noqa: E501
    description="Delete an existing project and all its associated data. The project identifier is either project ID or project name. The default project cannot be deleted. Note: When using a project name as the identifier, it cannot contain slash (/), question mark (?), or pound sign (#) characters.",  # noqa: E501
    response_description="No content returned on successful deletion",  # noqa: E501
    status_code=204,
    responses=add_errors_to_responses(
        [
            403,
            404,
            {
                "status_code": 409,
                "description": "The project is in use by another operation (retry the delete), or it holds an evaluator's traces (delete the evaluator instead)",  # noqa: E501
            },
            422,
        ]
    ),
)
async def delete_project(
    request: Request,
    project_identifier: str = Path(
        description="The project identifier: either project ID or project name. If using a project name, it cannot contain slash (/), question mark (?), or pound sign (#) characters.",  # noqa: E501
    ),
) -> None:
    """
    Delete an existing project.

    Args:
        request (Request): The FastAPI request object.
        project_identifier (str): The project identifier: either project ID or project name.
            If using a project name, it cannot contain slash (/), question mark (?), or pound sign (#) characters.

    Returns:
        None: Returns a 204 No Content response on success.

    Raises:
        HTTPException: If the project identifier format is invalid, the project is not found, or it's the default project.
    """  # noqa: E501
    try:
        async with request.app.state.db() as session:
            project = await get_project_by_identifier(session, project_identifier)
            project_id = project.id
            tombstoned_project = await tombstone_project(session, project_id=project_id)
    except NotFound as error:
        raise HTTPException(
            status_code=404, detail=f"Project {project_identifier} not found"
        ) from error
    except BadRequest as error:
        raise HTTPException(
            status_code=403, detail="The default project cannot be deleted"
        ) from error
    except Conflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    tombstoned_ids = tuple(tombstoned_project.tombstoned_project_ids)
    request.state.event_queue.put(SpanDeleteEvent(tombstoned_ids))
    request.state.event_queue.put(ProjectDeleteEvent(tombstoned_ids))
    return None


class ProjectRetentionPolicyData(V1RoutesBaseModel):
    project_id: str
    policy_id: Optional[str] = Field(
        description=(
            "The retention policy the project now uses, or null when the project falls back "
            "to the default policy."
        ),
    )


class SetProjectRetentionPolicyRequestBody(V1RoutesBaseModel):
    # Required but nullable: an explicit null resets the project to the default policy,
    # so omitting the field cannot be mistaken for a reset.
    policy_id: Optional[str] = Field(
        description=(
            "The ID (GlobalID) of an existing trace retention policy to assign, or null to "
            "reset the project to the default policy."
        ),
    )


class SetProjectRetentionPolicyResponseBody(ResponseBody[ProjectRetentionPolicyData]):
    pass


@router.patch(
    "/projects/{project_identifier}/retention",
    dependencies=[Depends(require_admin), Depends(is_not_locked)],
    operation_id="setProjectRetentionPolicy",
    summary="Set a project's trace retention policy",
    description=(
        "Assign an existing trace retention policy to a project, or reset the project to the "
        "default policy with a null `policy_id`. Retention policies are standalone, reusable "
        "entities: this endpoint only changes which policy the project points at, and never "
        "creates, edits, or deletes a policy."
    ),
    response_description="The project's retention policy assignment",
    responses=add_errors_to_responses([403, 404, 422]),
)
async def set_project_retention_policy(
    request: Request,
    request_body: SetProjectRetentionPolicyRequestBody,
    project_identifier: str = Path(
        description="The project identifier: either project ID or project name.",
    ),
) -> SetProjectRetentionPolicyResponseBody:
    policy_rowid: Optional[int] = None
    if request_body.policy_id is not None:
        try:
            policy_rowid = from_global_id_with_expected_type(
                GlobalID.from_id(request_body.policy_id),
                ProjectTraceRetentionPolicyNodeType.__name__,
            )
            if policy_rowid == DEFAULT_PROJECT_TRACE_RETENTION_POLICY_ID:
                policy_rowid = None
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid retention policy ID: {request_body.policy_id}",
            )
    async with request.app.state.db() as session:
        project = await get_project_by_identifier(session, project_identifier)
        if policy_rowid is not None:
            policy = await session.get(models.ProjectTraceRetentionPolicy, policy_rowid)
            if policy is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Retention policy with ID {request_body.policy_id} not found",
                )
        project.trace_retention_policy_id = policy_rowid
        data = ProjectRetentionPolicyData(
            project_id=str(GlobalID(ProjectNodeType.__name__, str(project.id))),
            policy_id=(
                str(GlobalID(ProjectTraceRetentionPolicyNodeType.__name__, str(policy_rowid)))
                if policy_rowid is not None
                else None
            ),
        )
    return SetProjectRetentionPolicyResponseBody(data=data)


def _to_project_response(project: models.Project) -> Project:
    return Project(
        id=str(GlobalID(ProjectNodeType.__name__, str(project.id))),
        name=project.name,
        description=project.description,
    )


async def _build_project_read_responses(
    *, projects: Sequence[models.Project], db: DbSessionFactory, include_cost: bool
) -> list[ProjectWithCost]:
    responses = [
        ProjectWithCost(**_to_project_response(project).model_dump()) for project in projects
    ]
    if not include_cost:
        return responses

    empty_cost = ProjectCost(currency="USD", total=0, prompt=0, completion=0)
    async with db.read() as session:
        for start in range(0, len(projects), _PROJECT_COST_BATCH_SIZE):
            end = start + _PROJECT_COST_BATCH_SIZE
            project_batch = projects[start:end]
            rows = await session.execute(
                select_project_cost_summary([project.id for project in project_batch])
            )
            costs = {
                project_rowid: ProjectCost(
                    currency="USD", prompt=prompt, completion=completion, total=total
                )
                for project_rowid, prompt, completion, total, *_ in rows
            }
            for project, response in zip(project_batch, responses[start:end], strict=True):
                response.cost = costs.get(project.id, empty_cost)
    return responses
