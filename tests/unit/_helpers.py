import json
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from functools import singledispatch
from secrets import token_hex
from typing import Any, Dict, Optional, Sequence, Type, TypeVar, Union, cast
from uuid import UUID, uuid5

import httpx2
from sqlalchemy import Result, Row, Select, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from strawberry.relay import GlobalID
from typing_extensions import TypeAlias

from phoenix import config
from phoenix.auth import DEFAULT_SYSTEM_USERNAME
from phoenix.db import models
from phoenix.db.types.destinations import WebhookDestinationConfig
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptChatTemplate,
    PromptMessage,
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
    PromptTemplateFormat,
    PromptTemplateType,
)
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.types.node import from_global_id
from phoenix.server.api.types.ProjectSession import ProjectSession
from phoenix.server.api.types.Span import Span
from phoenix.server.dml_event import DmlEvent
from phoenix.server.encryption import EncryptionService
from phoenix.server.types import DbSessionFactory

_MESSAGE_ID_NAMESPACE = UUID("6f1a7f5e-3f4d-4a5b-8c9d-0e1f2a3b4c5d")


def _selects_from(statement: Any, table: Type[models.Base]) -> bool:
    """Whether a statement is a SELECT whose first column belongs to the table."""
    if not isinstance(statement, Select):
        return False
    descriptions = statement.column_descriptions
    return bool(descriptions) and descriptions[0].get("entity") is table


def _peek_first_row(result: Result[Any]) -> tuple[Result[Any], Optional[Row[Any]]]:
    """Read a result's first row and return a fresh result that still yields every row."""
    frozen = result.freeze()
    rows = frozen.data
    return frozen(), (rows[0] if rows else None)


def _message_uuid(label: str) -> str:
    """A stable UUID standing in for a readable transcript-message label.

    ``agent_session_messages.message_id`` is CHECK-constrained to UUID form at
    the database level, so a bare label like ``"user-1"`` cannot be used as a
    message id. This keeps the label readable at the call site and returns the
    same id every time, so a test can still refer to a message by its label.
    """
    return str(uuid5(_MESSAGE_ID_NAMESPACE, label))


PROMPT_VERSION_TAG_EVENT_TYPES = [
    EventType.PROMPT_VERSION_TAG_CREATED,
    EventType.PROMPT_VERSION_TAG_UPDATED,
    EventType.PROMPT_VERSION_TAG_DELETED,
]


async def _add_destination(
    db: DbSessionFactory,
    *,
    event_types: Sequence[EventType] = PROMPT_VERSION_TAG_EVENT_TYPES,
    enabled: bool = True,
) -> int:
    """Add a webhook destination with an event route for each event type, and return its ID."""
    destination_config = WebhookDestinationConfig(
        type="webhook",
        url="https://receiver.example.com/webhooks",
        signing_secret=f"whsec_{token_hex(16)}",
    )
    async with db() as session:
        destination = models.Destination(
            name=f"receiver-{token_hex(4)}",
            type="webhook",
            enabled=enabled,
            config=EncryptionService().encrypt(destination_config.model_dump_json().encode()),
        )
        session.add(destination)
        await session.flush()
        session.add_all(
            models.EventRoute(destination_id=destination.id, event_type=event_type)
            for event_type in event_types
        )
    return destination.id


async def _add_prompt(db: DbSessionFactory) -> models.Prompt:
    """A prompt with two versions."""
    prompt = models.Prompt(
        name=Identifier.model_validate(f"prompt-{token_hex(4)}"),
        metadata_={},
        prompt_versions=[
            models.PromptVersion(
                template_type=PromptTemplateType.CHAT,
                template_format=PromptTemplateFormat.MUSTACHE,
                template=PromptChatTemplate(
                    type="chat", messages=[PromptMessage(role="user", content="{{question}}")]
                ),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4o-mini",
                metadata_={},
            )
            for _ in range(2)
        ],
    )
    async with db() as session:
        session.add(prompt)
    return prompt


async def _add_tag(db: DbSessionFactory) -> models.PromptVersionTag:
    """A tag on the first of a prompt's two versions."""
    prompt = await _add_prompt(db)
    async with db() as session:
        tag = models.PromptVersionTag(
            name=Identifier.model_validate("production"),
            prompt=prompt,
            prompt_version=prompt.prompt_versions[0],
        )
        session.add(tag)
    return tag


async def _get_delivered_payloads(
    db: DbSessionFactory, *, destination_id: int
) -> list[dict[str, Any]]:
    """The payloads of a destination's deliveries, without the `id` and `timestamp` each
    event gets, sorted so that tests do not depend on an order Phoenix does not promise."""
    async with db() as session:
        payloads: list[dict[str, Any]] = [
            json.loads(payload)
            for payload in await session.scalars(
                select(models.EventLog.payload)
                .join(models.Delivery, models.Delivery.event_log_id == models.EventLog.id)
                .where(models.Delivery.destination_id == destination_id)
            )
        ]
    for payload in payloads:
        del payload["id"], payload["timestamp"]
    return _unordered(payloads)


def _unordered(payloads: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(payloads, key=lambda payload: json.dumps(payload, sort_keys=True))


async def _get_user(db: DbSessionFactory, *, role: models.UserRoleName) -> models.User:
    async with db() as session:
        role_id = await session.scalar(select(models.UserRole.id).filter_by(name=role))
        if role != "SYSTEM":
            session.add(
                models.LocalUser(
                    email=f"{token_hex(4)}@example.com",
                    username=f"user-{token_hex(4)}",
                    password_hash=b"hash",
                    password_salt=b"salt",
                    reset_password=False,
                    user_role_id=role_id,
                )
            )
        user = await session.scalar(
            select(models.User)
            .where(models.User.user_role_id == role_id)
            .options(joinedload(models.User.role))
            .order_by(models.User.id.desc())
            .limit(1)
        )
    assert user is not None
    return user


def _admin_secret_actor() -> dict[str, Any]:
    """The actor of a change made with the admin secret: the system user."""
    return {
        "type": "user",
        "id": str(GlobalID("User", str(config.SYSTEM_USER_ID))),
        "username": DEFAULT_SYSTEM_USERNAME,
    }


def _agent_session_model_kwargs() -> dict[str, Any]:
    return {
        "model_provider": ModelProvider.OPENAI,
        "model_name": "gpt-test",
    }


@singledispatch
def _gid(_: models.Base) -> str:
    raise NotImplementedError


@_gid.register
def _(obj: models.ProjectSession) -> str:
    return str(GlobalID(ProjectSession.__name__, str(obj.id)))


@_gid.register
def _(obj: models.Span) -> str:
    return str(GlobalID(Span.__name__, str(obj.id)))


async def _node(
    field: str,
    type_name: str,
    id_: int,
    httpx_client: httpx2.AsyncClient,
) -> dict[str, Any]:
    query = "query($id:ID!){node(id:$id){... on " + type_name + "{" + field + "}}}"
    gid = str(GlobalID(type_name, str(id_)))
    response = await httpx_client.post(
        "/graphql",
        json={"query": query, "variables": {"id": gid}},
    )
    assert response.status_code == 200
    response_json = response.json()
    assert response_json.get("errors") is None
    key = field.split("{")[0].split("(")[0]
    return cast(dict[str, Any], response_json["data"]["node"][key])


_RecordT = TypeVar("_RecordT", bound=models.Base)


async def _get_record_by_id(
    session: AsyncSession,
    table: Type[_RecordT],
    id_: int,
) -> Optional[_RecordT]:
    return cast(Optional[_RecordT], await session.scalar(select(table).filter_by(id=id_)))


async def _add_project(
    session: AsyncSession,
    name: Optional[str] = None,
) -> models.Project:
    project = models.Project(name=name or token_hex(4))
    session.add(project)
    await session.flush()
    assert isinstance(await _get_record_by_id(session, models.Project, project.id), models.Project)
    return project


async def _bind_evaluator_trace_project(
    session: AsyncSession,
    trace_project: models.Project,
    *,
    host_project: Optional[models.Project] = None,
    evaluation_target: models.EvaluationTarget = "SPAN",
) -> models.ProjectEvaluator:
    """Make ``trace_project`` an evaluator trace project by binding a project evaluator to it."""
    if host_project is None:
        host_project = models.Project(name=f"eval-host-{token_hex(4)}")
        session.add(host_project)
    evaluator = models.BuiltinEvaluator(
        name=Identifier(root=f"builtin-{token_hex(4)}"),
        kind="BUILTIN",
        key=token_hex(8),
        input_schema={},
        output_configs=[],
    )
    session.add(evaluator)
    await session.flush()
    binding = models.ProjectEvaluator(
        project_id=host_project.id,
        evaluator_id=evaluator.id,
        trace_project_id=trace_project.id,
        name=Identifier(root=f"binding-{token_hex(4)}"),
        sampling_rate=1.0,
        evaluation_target=evaluation_target,
    )
    session.add(binding)
    await session.flush()
    return binding


async def _add_trace(
    session: AsyncSession,
    project: models.Project,
    project_session: Optional[models.ProjectSession] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
) -> models.Trace:
    start_time = start_time or datetime.now(timezone.utc)
    end_time = end_time or (start_time + timedelta(seconds=10))
    trace = models.Trace(
        trace_id=token_hex(16),
        start_time=start_time,
        end_time=end_time,
        project_rowid=project.id,
        project_session_rowid=None if project_session is None else project_session.id,
    )
    session.add(trace)
    await session.flush()
    assert isinstance(await _get_record_by_id(session, models.Trace, trace.id), models.Trace)
    return trace


async def _add_span(
    session: AsyncSession,
    trace: Optional[models.Trace] = None,
    parent_span: Optional[models.Span] = None,
    attributes: Optional[Dict[str, Any]] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    span_kind: str = "LLM",
    cumulative_error_count: int = 0,
    cumulative_llm_token_count_prompt: int = 0,
    cumulative_llm_token_count_completion: int = 0,
    llm_token_count_prompt: Optional[int] = None,
    llm_token_count_completion: Optional[int] = None,
) -> models.Span:
    start_time = start_time or datetime.now(timezone.utc)
    end_time = end_time or (start_time + timedelta(seconds=10))
    if trace is None and parent_span is None:
        project = await _add_project(session)
        trace = await _add_trace(session, project)
    if parent_span is not None:
        trace_rowid = parent_span.trace_rowid
    elif trace is not None:
        trace_rowid = trace.id
    else:
        raise ValueError("Either `trace` or `parent_span` must be provided")
    span = models.Span(
        name=token_hex(4),
        span_id=token_hex(8),
        parent_id=None if parent_span is None else parent_span.span_id,
        span_kind=span_kind,
        start_time=start_time,
        end_time=end_time,
        status_code="OK",
        status_message="test_status_message",
        cumulative_error_count=cumulative_error_count,
        cumulative_llm_token_count_prompt=cumulative_llm_token_count_prompt,
        cumulative_llm_token_count_completion=cumulative_llm_token_count_completion,
        llm_token_count_prompt=llm_token_count_prompt,
        llm_token_count_completion=llm_token_count_completion,
        attributes=attributes or {},
        trace_rowid=trace_rowid,
    )
    session.add(span)
    await session.flush()
    assert isinstance(await _get_record_by_id(session, models.Span, span.id), models.Span)
    return span


async def _add_project_session(
    session: AsyncSession,
    project: models.Project,
    session_id: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
) -> models.ProjectSession:
    start_time = start_time or datetime.now(timezone.utc)
    end_time = end_time or start_time
    assert start_time <= end_time, "a session's end_time cannot precede its start_time"
    project_session = models.ProjectSession(
        session_id=session_id or token_hex(4),
        project_id=project.id,
        start_time=start_time,
        end_time=end_time,
    )
    session.add(project_session)
    await session.flush()
    assert isinstance(
        await _get_record_by_id(session, models.ProjectSession, project_session.id),
        models.ProjectSession,
    )
    return project_session


async def _add_live_session_work_unit(
    session: AsyncSession,
    project_session: models.ProjectSession,
) -> models.EvalSessionWorkUnit:
    """Seed a claimed session evaluation."""
    from phoenix.db.types.identifier import Identifier

    now = datetime.now(timezone.utc)
    evaluator = models.BuiltinEvaluator(
        name=Identifier(root=f"eval-{token_hex(4)}"),
        kind="BUILTIN",
        key=token_hex(8),
        input_schema={},
        output_configs=[],
    )
    session.add(evaluator)
    await session.flush()
    project_evaluator = models.ProjectEvaluator(
        trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
        project_id=project_session.project_id,
        evaluator_id=evaluator.id,
        name=Identifier(root=f"project-evaluator-name-{token_hex(4)}"),
        filter_condition="",
        sampling_rate=1.0,
        evaluation_target="SESSION",
    )
    session.add(project_evaluator)
    await session.flush()
    work_unit = models.EvalSessionWorkUnit(
        project_session_rowid=project_session.id,
        project_evaluator_id=project_evaluator.id,
        decided_through=now,
        status="RUNNING",
        claimed_at=now,
        claimed_by="consumer",
    )
    session.add(work_unit)
    await session.flush()
    return work_unit


_ExperimentGlobalId: TypeAlias = str
_DatasetExampleGlobalId: TypeAlias = str
_DatasetExampleRevisionGlobalId: TypeAlias = str

_ExperimentId: TypeAlias = int
_DatasetExampleId: TypeAlias = int
_DatasetExampleRevisionId: TypeAlias = int


async def verify_experiment_examples_junction_table(
    session: AsyncSession,
    experiment_id: Union[_ExperimentGlobalId, _ExperimentId],
    expected_examples: Optional[
        Union[
            Sequence[tuple[_DatasetExampleId, _DatasetExampleRevisionId]],
            Sequence[tuple[_DatasetExampleGlobalId, _DatasetExampleRevisionGlobalId]],
        ]
    ] = None,
) -> None:
    """
    Verify that the experiments_dataset_examples junction table contains the expected entries.

    This function uses **independent verification logic** that does NOT call the same
    implementation functions being tested. This ensures robust testing by avoiding the
    anti-pattern of testing implementation against itself.

    ## Verification Approach

    When expected_examples=None, this function:
    1. **Gets all revisions** up to and including the experiment's dataset version
    2. **Finds latest revision** for each example using simple Python logic
    3. **Filters out DELETE** revisions
    4. **Checks experiment splits** independently
    5. **Applies split filtering** if splits are assigned, otherwise includes all examples

    This independent approach catches bugs that would be missed if we used the same
    implementation code (like get_dataset_example_revisions) for both creating AND verifying.

    ## Split Behavior

    - **Experiment has assigned splits**: Only examples from those splits are expected
    - **Experiment has no splits**: ALL non-deleted examples from the dataset version are expected
    - **Empty subquery behavior**: Consistent with implementation - empty results = no filtering

    Args:
        session: Database session
        experiment_id: Experiment ID (can be global ID string or row ID integer)
        expected_examples: Optional sequence of tuples (dataset_example_id, dataset_example_revision_id).
            Tuples can contain either global ID strings or row ID integers.
            If None, derives expected examples from the experiment's dataset version,
            automatically filtering by assigned splits using independent logic.

    Raises:
        AssertionError: If the junction table doesn't match expectations
    """
    if isinstance(experiment_id, str):
        _, experiment_rowid = from_global_id(GlobalID.from_id(experiment_id))
    else:
        experiment_rowid = experiment_id

    if expected_examples is None:
        experiment = await session.get(models.Experiment, experiment_rowid)
        assert experiment is not None, f"Experiment with ID {experiment_rowid} not found"
        dataset_version_id = experiment.dataset_version_id

        # Independent verification logic
        # Step 1: Get ALL revisions up to and including this dataset version
        all_revisions = (
            await session.scalars(
                select(models.DatasetExampleRevision)
                .where(models.DatasetExampleRevision.dataset_version_id <= dataset_version_id)
                .order_by(
                    models.DatasetExampleRevision.dataset_example_id,
                    models.DatasetExampleRevision.created_at.desc(),
                    models.DatasetExampleRevision.id.desc(),
                )
            )
        ).all()

        # Step 2: Find the latest revision for each example (simple Python logic)
        latest_revisions_by_example = {}
        for revision in all_revisions:
            example_id = revision.dataset_example_id
            if example_id not in latest_revisions_by_example:
                # First revision we see for this example (latest due to ordering)
                latest_revisions_by_example[example_id] = revision

        # Step 3: Filter out DELETE revisions
        non_deleted_revisions = [
            revision
            for revision in latest_revisions_by_example.values()
            if revision.revision_kind != "DELETE"
        ]

        # Step 4: Check if experiment has assigned splits
        assigned_splits = (
            await session.scalars(
                select(models.ExperimentDatasetSplit.dataset_split_id).where(
                    models.ExperimentDatasetSplit.experiment_id == experiment_rowid
                )
            )
        ).all()

        # Step 5: Filter by splits if any are assigned
        if assigned_splits:
            # Get examples that belong to the assigned splits
            split_examples = (
                await session.scalars(
                    select(models.DatasetSplitDatasetExample.dataset_example_id).where(
                        models.DatasetSplitDatasetExample.dataset_split_id.in_(assigned_splits)
                    )
                )
            ).all()
            split_example_set = set(split_examples)

            # Only include revisions for examples in the assigned splits
            expected_revisions = [
                revision
                for revision in non_deleted_revisions
                if revision.dataset_example_id in split_example_set
            ]
        else:
            # No splits assigned = include all non-deleted examples
            expected_revisions = non_deleted_revisions

        expected_examples_set = {
            (revision.dataset_example_id, revision.id) for revision in expected_revisions
        }
    else:
        expected_examples_set = set()
        for ex_id, rev_id in expected_examples:
            if isinstance(ex_id, str):
                # Both are global IDs
                assert isinstance(rev_id, str), (
                    "If example_id is global ID, revision_id must be too"
                )
                _, example_rowid = from_global_id(GlobalID.from_id(ex_id))
                _, revision_rowid = from_global_id(GlobalID.from_id(rev_id))
                expected_examples_set.add((example_rowid, revision_rowid))
            else:
                # Both are row IDs
                assert isinstance(rev_id, int), "If example_id is row ID, revision_id must be too"
                expected_examples_set.add((ex_id, rev_id))

    expected_count = len(expected_examples_set)

    junction_records = (
        await session.scalars(
            select(models.ExperimentDatasetExample).where(
                models.ExperimentDatasetExample.experiment_id == experiment_rowid
            )
        )
    ).all()

    assert len(junction_records) == expected_count, (
        f"Expected {expected_count} junction table entries, got {len(junction_records)}"
    )

    actual_examples_set = {
        (record.dataset_example_id, record.dataset_example_revision_id)
        for record in junction_records
    }
    assert actual_examples_set == expected_examples_set, (
        f"Junction table entries {actual_examples_set} don't match expected {expected_examples_set}"
    )


async def _user_role_id(session: AsyncSession, name: str) -> int:
    """The id of a user role the app seeds at startup, which every test
    database already carries."""
    role_id = await session.scalar(select(models.UserRole.id).where(models.UserRole.name == name))
    assert role_id is not None, f"user role {name!r} is not seeded"
    return int(role_id)


class _RecordingQueue:
    """An event queue that keeps every ``DmlEvent`` put on it."""

    def __init__(self) -> None:
        self.events: list[DmlEvent] = []

    def put(self, item: DmlEvent) -> None:
        self.events.append(item)
