"""Operations for binding evaluator definitions to projects."""

from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence, TypedDict, Union

from pydantic import ValidationError
from sqlalchemy import exists, func, select, text, update
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from strawberry import UNSET
from strawberry.relay import GlobalID

from phoenix.config import get_env_enable_prometheus
from phoenix.db import models
from phoenix.db.eval_work import queued_index_predicate
from phoenix.db.helpers import (
    code_evaluator_with_latest_version,
    is_foreign_key_violation,
)
from phoenix.db.types.annotation_configs import OutputConfigType
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.identifier import Identifier
from phoenix.server.api.exceptions import AlreadyExists, BadRequest, Conflict, NotFound
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.cleanup.lifecycle import tombstone_project_evaluators
from phoenix.server.dml_event import ProjectDeleteEvent, SpanDeleteEvent
from phoenix.server.evaluators.services.definitions import (
    EvaluatorServiceContext,
    ValidatedCode,
    check_output_configs,
    create_code_definition,
    create_llm_definition,
    preflight_code,
    update_code_definition,
    update_llm_definition,
)
from phoenix.server.evaluators.services.management import (
    EVALUATOR_MODEL_BY_KIND,
    generate_unique_evaluator_name,
    get_live_project_evaluator,
    get_trace_project_for_project_evaluator,
    is_sole_evaluator_binding,
    lock_evaluators,
    materialize_project_evaluator_evaluation_delay,
    parse_evaluator_id,
    validate_project_evaluator_filter,
    validate_project_evaluator_project,
    validate_project_evaluator_sampling_rate,
    validate_project_evaluator_target_update,
)
from phoenix.server.evaluators.services.prompt_source import (
    CreatePromptSource,
    UpdatePromptSource,
    resolve_evaluator_prompt_version,
)
from phoenix.server.evaluators.validation import (
    PROJECT_EVALUATOR_CONTEXT_KEYS,
    validate_decision_input_mapping,
)
from phoenix.server.online_eval.project_evaluator_state import (
    start_at_database_time,
    start_at_newest_span,
)
from phoenix.server.online_eval.work_tables import WORK_TABLES
from phoenix.server.prometheus import ONLINE_EVAL_COMPLETED_WORK_UNITS
from phoenix.server.types import DbSessionFactory


class ProjectEvaluatorWriteValues(TypedDict, total=False):
    name: Identifier
    filter_condition: str
    sampling_rate: float
    evaluation_target: models.EvaluationTarget
    input_mapping: Optional[InputMapping]
    evaluation_delay_seconds: Optional[int]
    enabled: bool
    tracing_enabled: bool


@dataclass(kw_only=True)
class ProjectBindingSettings:
    project_id: GlobalID
    name: Identifier
    sampling_rate: float
    evaluation_target: models.EvaluationTarget
    input_mapping: Optional[InputMapping] = None
    filter_condition: str = ""
    enabled: bool = True
    tracing_enabled: bool = True
    evaluation_delay_seconds: Optional[int] = None


@dataclass(kw_only=True)
class ProjectEvaluatorPatch:
    name: Optional[Identifier] = UNSET
    sampling_rate: Optional[float] = UNSET
    filter_condition: Optional[str] = UNSET
    enabled: Optional[bool] = UNSET
    tracing_enabled: Optional[bool] = UNSET
    input_mapping: Optional[InputMapping] = UNSET
    evaluation_delay_seconds: Optional[int] = UNSET


@dataclass(kw_only=True)
class CreateProjectLLMEvaluatorInput(ProjectBindingSettings):
    prompt_source: CreatePromptSource
    output_configs: list[OutputConfigType]
    description: Optional[str] = None
    input_schema: Any = None  # a JSON schema object, parsed by the service


@dataclass(kw_only=True)
class UpdateProjectLLMEvaluatorInput(ProjectEvaluatorPatch):
    project_evaluator_id: GlobalID
    evaluation_target: models.EvaluationTarget
    prompt_source: UpdatePromptSource
    output_configs: list[OutputConfigType]
    description: Optional[str] = UNSET
    input_schema: Any = UNSET  # a JSON schema object, parsed by the service


@dataclass(kw_only=True)
class AddProjectCodeEvaluatorInput(ProjectBindingSettings):
    evaluator_id: GlobalID


@dataclass(kw_only=True)
class CreateProjectCodeEvaluatorInput(ProjectBindingSettings):
    source_code: str
    language: models.LanguageName
    sandbox_config_id: GlobalID
    evaluator_input_mapping: InputMapping
    description: Optional[str] = None
    output_configs: Optional[list[OutputConfigType]] = None
    input_schema: Any = None  # a JSON schema object, parsed by the service


@dataclass(kw_only=True)
class UpdateProjectCodeEvaluatorInput(ProjectEvaluatorPatch):
    project_evaluator_id: GlobalID
    evaluation_target: models.EvaluationTarget
    evaluator_input_mapping: Optional[InputMapping] = UNSET
    description: Optional[str] = UNSET
    source_code: Optional[str] = UNSET
    sandbox_config_id: Optional[GlobalID] = UNSET
    output_configs: Optional[list[OutputConfigType]] = UNSET
    input_schema: Any = UNSET  # a JSON schema object, parsed by the service


@dataclass(kw_only=True)
class SetProjectEvaluatorEnabledInput:
    project_evaluator_id: GlobalID
    enabled: bool


@dataclass(kw_only=True)
class DeleteProjectEvaluatorsInput:
    project_evaluator_ids: list[GlobalID]
    delete_associated_prompt_or_decision: bool = False


async def create_project_llm_evaluator(
    context: EvaluatorServiceContext, input: CreateProjectLLMEvaluatorInput
) -> models.ProjectEvaluator:
    """Create an LLM definition, pinned prompt version, and project binding atomically."""
    project_id, values = check_project_binding(input)
    output_configs = check_output_configs("LLM", input.output_configs)
    try:
        async with context.db() as session:
            project = await validate_project_evaluator_project(
                session, project_id, input.project_id, lock=True
            )
            evaluator = await create_llm_definition(
                session,
                name=await generate_unique_evaluator_name(session, values["name"]),
                prompt_source=input.prompt_source,
                output_configs=output_configs,
                user_id=context.user_id,
                description=input.description,
                input_schema=input.input_schema,
                binding_name=values["name"],
                event_bus=context.event_bus,
                principal=context.principal,
            )
            project_evaluator = await bind_project_evaluator(session, project, evaluator, values)
    except (PostgreSQLIntegrityError, SQLiteIntegrityError) as error:
        if is_foreign_key_violation(error):
            raise NotFound("Referenced evaluator dependency not found") from error
        raise await project_binding_name_taken(context, project_id, values["name"]) from error
    return project_evaluator


async def update_project_llm_evaluator(
    context: EvaluatorServiceContext, input: UpdateProjectLLMEvaluatorInput
) -> models.ProjectEvaluator:
    """Update an LLM binding and shared definition in one transaction."""
    try:
        project_evaluator_id = from_global_id_with_expected_type(
            input.project_evaluator_id, "ProjectEvaluator"
        )
    except ValueError:
        raise BadRequest(f"Invalid project evaluator id: {input.project_evaluator_id}")
    try:
        name = Identifier.model_validate(input.name)
    except ValidationError as error:
        raise BadRequest(str(error))
    output_configs = check_output_configs("LLM", input.output_configs)

    await clear_queue_before_enabling(context.db, project_evaluator_id, input.enabled)
    project_id: Optional[int] = None
    try:
        async with context.db() as session:
            # Edits and deletes take the evaluator row first, so they queue instead of deadlocking.
            evaluator_id = await session.scalar(
                select(models.ProjectEvaluator.evaluator_id).where(
                    models.ProjectEvaluator.id == project_evaluator_id,
                    models.ProjectEvaluator.deleted_at.is_(None),
                )
            )
            if evaluator_id is not None:
                await lock_evaluators(session, [evaluator_id])
            pair = (
                await session.execute(
                    select(models.ProjectEvaluator, models.LLMEvaluator)
                    .join(
                        models.LLMEvaluator,
                        models.ProjectEvaluator.evaluator_id == models.LLMEvaluator.id,
                    )
                    .where(
                        models.ProjectEvaluator.id == project_evaluator_id,
                        models.ProjectEvaluator.deleted_at.is_(None),
                    )
                )
            ).one_or_none()
            if pair is None:
                raise NotFound(f"LLM project evaluator not found: {input.project_evaluator_id}")
            project_evaluator, evaluator = pair
            project_id = project_evaluator.project_id
            validate_project_evaluator_target_update(project_evaluator, input.evaluation_target)
            shared_evaluator_changed = False
            if project_evaluator.name != name and await is_sole_evaluator_binding(
                session, evaluator.id
            ):
                evaluator.name = await generate_unique_evaluator_name(session, name)
                shared_evaluator_changed = True
            await update_llm_definition(
                session,
                evaluator,
                prompt_source=input.prompt_source,
                output_configs=output_configs,
                description=input.description,
                name=name,
                user_id=context.user_id,
                shared_evaluator_changed=shared_evaluator_changed,
                input_schema=input.input_schema,
                event_bus=context.event_bus,
                principal=context.principal,
            )
            project_evaluator = await apply_project_evaluator_patch(
                session, project_evaluator, input
            )
    except (PostgreSQLIntegrityError, SQLiteIntegrityError) as error:
        if is_foreign_key_violation(error):
            raise NotFound("Referenced evaluator dependency not found") from error
        assert project_id is not None
        raise await project_binding_name_taken(
            context, project_id, name, binding_id=project_evaluator_id
        ) from error
    await clear_queue_after_disabling(context.db, project_evaluator_id, input.enabled)
    return project_evaluator


async def add_project_code_evaluator(
    context: EvaluatorServiceContext, input: AddProjectCodeEvaluatorInput
) -> models.ProjectEvaluator:
    """Bind an existing code evaluator to a project without copying its definition."""
    try:
        _, evaluator_kind = parse_evaluator_id(input.evaluator_id)
    except ValueError as error:
        raise BadRequest(f"Invalid evaluator id: {input.evaluator_id}. {error}")
    if evaluator_kind != "CODE":
        raise BadRequest("Evaluator must be a CODE evaluator")
    return await add_project_evaluator(context, input.evaluator_id, input)


async def add_project_evaluator(
    context: EvaluatorServiceContext, evaluator_id: GlobalID, settings: ProjectBindingSettings
) -> models.ProjectEvaluator:
    """Bind an existing LLM, code, or decision evaluator to a project.

    The evaluator row is locked so a concurrent definition delete sees the binding. A name the
    project already uses is refused with AlreadyExists naming the binding that holds it.
    """
    try:
        evaluator_rowid, evaluator_kind = parse_evaluator_id(evaluator_id)
    except ValueError as error:
        raise BadRequest(f"Invalid evaluator id: {evaluator_id}. {error}")
    if evaluator_kind not in ("LLM", "CODE", "DECISION"):
        raise BadRequest("Projects run LLM, code, and decision evaluators")
    project_id, values = check_project_binding(settings)
    evaluator_model = EVALUATOR_MODEL_BY_KIND[evaluator_kind]
    try:
        async with context.db() as session:
            project = await validate_project_evaluator_project(
                session, project_id, settings.project_id, lock=True
            )
            await lock_evaluators(session, [evaluator_rowid])
            evaluator = await session.get(evaluator_model, evaluator_rowid, populate_existing=True)
            if evaluator is None:
                if evaluator_kind == "CODE":
                    raise NotFound(f"Code evaluator with id {evaluator_id} not found")
                raise NotFound(f"Evaluator not found: {evaluator_id}")
            if isinstance(evaluator, models.LLMEvaluator) and (
                await resolve_evaluator_prompt_version(session, evaluator) is None
            ):
                raise NotFound(f"Prompt version not found for evaluator {evaluator_id}")
            project_evaluator = await bind_project_evaluator(session, project, evaluator, values)
    except (PostgreSQLIntegrityError, SQLiteIntegrityError) as error:
        raise await project_binding_name_taken(context, project_id, values["name"]) from error
    return project_evaluator


def check_project_binding(
    settings: ProjectBindingSettings,
) -> tuple[int, ProjectEvaluatorWriteValues]:
    """Refuse settings that are invalid whatever the database holds; returns the project's id
    and the values a new binding is written with."""
    project_id = _decode_project_id(settings.project_id)
    values = project_binding_values(settings, settings.evaluation_target)
    values["evaluation_target"] = settings.evaluation_target
    return project_id, values


def project_binding_values(
    settings: Union[ProjectBindingSettings, ProjectEvaluatorPatch],
    evaluation_target: models.EvaluationTarget,
) -> ProjectEvaluatorWriteValues:
    """Check binding settings for a binding of this target and return the values to write.
    A setting left UNSET is left out, and None resets the evaluation delay to its default."""
    for field in ("name", "sampling_rate", "filter_condition", "enabled", "tracing_enabled"):
        if getattr(settings, field) is None:
            raise BadRequest(f"{field} cannot be set to null")
    values = ProjectEvaluatorWriteValues()
    if settings.name is not UNSET:
        try:
            values["name"] = Identifier.model_validate(settings.name)
        except ValidationError as error:
            raise BadRequest(str(error))
    if settings.filter_condition is not UNSET:
        assert settings.filter_condition is not None
        validate_project_evaluator_filter(settings.filter_condition, evaluation_target)
        values["filter_condition"] = settings.filter_condition
    if settings.sampling_rate is not UNSET:
        assert settings.sampling_rate is not None
        validate_project_evaluator_sampling_rate(settings.sampling_rate)
        values["sampling_rate"] = settings.sampling_rate
    if settings.evaluation_delay_seconds is not UNSET:
        values["evaluation_delay_seconds"] = materialize_project_evaluator_evaluation_delay(
            settings.evaluation_delay_seconds, evaluation_target
        )
    if settings.enabled is not UNSET:
        assert settings.enabled is not None
        values["enabled"] = settings.enabled
    if settings.tracing_enabled is not UNSET:
        assert settings.tracing_enabled is not None
        values["tracing_enabled"] = settings.tracing_enabled
    if settings.input_mapping is not UNSET:
        values["input_mapping"] = settings.input_mapping
    return values


async def bind_project_evaluator(
    session: AsyncSession,
    project: models.Project,
    evaluator: models.Evaluator,
    values: ProjectEvaluatorWriteValues,
) -> models.ProjectEvaluator:
    """Bind an evaluator to a project with its own trace project, writing the values
    check_project_binding returned."""
    if isinstance(evaluator, models.DecisionEvaluator):
        validate_decision_project_mapping(evaluator.selected_version, values.get("input_mapping"))
    project_evaluator = models.ProjectEvaluator(
        project_id=project.id,
        evaluator_id=evaluator.id,
        trace_project=get_trace_project_for_project_evaluator(
            project_name=project.name,
            project_evaluator_name=values["name"].root,
        ),
        **values,
    )
    session.add(project_evaluator)
    await session.flush()
    await _start_new_evaluator(session, project_evaluator)
    return project_evaluator


def validate_decision_project_mapping(
    version: models.DecisionVersion, input_mapping: Optional[InputMapping]
) -> None:
    """A judge's inputs must all be fillable from the span, trace, or session it judges."""
    validate_decision_input_mapping(
        version,
        input_mapping,
        context_keys=PROJECT_EVALUATOR_CONTEXT_KEYS,
        context="evaluated span, trace, or session",
    )


def _decode_project_id(project_id: GlobalID) -> int:
    try:
        return from_global_id_with_expected_type(project_id, "Project")
    except ValueError:
        raise BadRequest(f"Invalid project id: {project_id}")


async def project_binding_name_taken(
    context: EvaluatorServiceContext,
    project_id: int,
    name: Optional[Identifier],
    *,
    binding_id: Optional[int] = None,
) -> Conflict:
    """The error for a project binding write the database refused: AlreadyExists when
    another binding of the project holds the name, otherwise a conflicting resource. An edit
    passes its binding's id, so the binding is never reported as holding its own name."""
    existing_id: Optional[int] = None
    if name is not UNSET and name is not None:
        name = Identifier.model_validate(name)
        query = select(models.ProjectEvaluator.id).where(
            models.ProjectEvaluator.project_id == project_id,
            models.ProjectEvaluator.name == name,
            models.ProjectEvaluator.deleted_at.is_(None),
        )
        if binding_id is not None:
            query = query.where(models.ProjectEvaluator.id != binding_id)
        async with context.db() as session:
            existing_id = await session.scalar(query)
    if existing_id is not None:
        assert name is not None
        return AlreadyExists(
            f"A project evaluator named '{name.root}' already exists for this project",
            existing_id=str(GlobalID("ProjectEvaluator", str(existing_id))),
        )
    if binding_id is not None:
        return Conflict("Could not update the project evaluator because of a conflicting resource")
    return Conflict(f"Could not bind evaluator '{name}' because of a conflicting resource")


async def detach_project_evaluators(
    context: EvaluatorServiceContext,
    project_evaluator_ids: list[GlobalID],
    *,
    project_id: Optional[GlobalID] = None,
) -> None:
    """Tombstone bindings and enqueue background trace-project reclamation while preserving
    shared definitions and prompts.

    Missing or already-deleted bindings are ignored. With a project, a live binding of another
    project is refused before any change.
    """
    rowids: list[int] = []
    for global_id in project_evaluator_ids:
        try:
            rowids.append(from_global_id_with_expected_type(global_id, "ProjectEvaluator"))
        except ValueError:
            raise BadRequest(f"Invalid project evaluator id: {global_id}")
    if not rowids:
        return
    async with context.db() as session:
        if project_id is not None:
            elsewhere = (
                await session.scalars(
                    select(models.ProjectEvaluator.id).where(
                        models.ProjectEvaluator.id.in_(rowids),
                        models.ProjectEvaluator.deleted_at.is_(None),
                        models.ProjectEvaluator.project_id != _decode_project_id(project_id),
                    )
                )
            ).all()
            if elsewhere:
                listed = ", ".join(str(GlobalID("ProjectEvaluator", str(i))) for i in elsewhere)
                raise BadRequest(f"These bindings belong to another project: {listed}")

        delete_result = await tombstone_project_evaluators(
            session,
            binding_ids=rowids,
            collect_unused_evaluator=False,
            delete_associated_prompt_or_decision=False,
        )
    if delete_result.tombstoned_project_ids and context.event_queue is not None:
        tombstoned_ids = tuple(delete_result.tombstoned_project_ids)
        context.event_queue.put(SpanDeleteEvent(tombstoned_ids))
        context.event_queue.put(ProjectDeleteEvent(tombstoned_ids))


async def create_project_code_evaluator(
    context: EvaluatorServiceContext, input: CreateProjectCodeEvaluatorInput
) -> models.ProjectEvaluator:
    """Validate code and create its definition, initial version, and project binding."""
    project_id, values = check_project_binding(input)
    output_configs = check_output_configs("CODE", input.output_configs)
    code = await preflight_code(
        context,
        source_code=input.source_code,
        language=input.language,
        sandbox_config_id=input.sandbox_config_id,
        action="creating this evaluator",
    )
    try:
        async with context.db() as session:
            project = await validate_project_evaluator_project(
                session, project_id, input.project_id, lock=True
            )
            evaluator = await create_code_definition(
                session,
                name=await generate_unique_evaluator_name(session, values["name"]),
                code=code,
                input_mapping=input.evaluator_input_mapping,
                output_configs=output_configs,
                user_id=context.user_id,
                description=input.description,
                input_schema=input.input_schema,
            )
            project_evaluator = await bind_project_evaluator(session, project, evaluator, values)
    except (PostgreSQLIntegrityError, SQLiteIntegrityError) as error:
        if is_foreign_key_violation(error):
            raise NotFound("Referenced evaluator dependency not found") from error
        raise await project_binding_name_taken(context, project_id, values["name"]) from error
    return project_evaluator


async def update_project_code_evaluator(
    context: EvaluatorServiceContext, input: UpdateProjectCodeEvaluatorInput
) -> models.ProjectEvaluator:
    """Update a code binding and its shared definition using the GraphQL edit contract.

    New source, or a new sandbox, is run through the sandbox before the write. A deploy that
    lands in between is overwritten, as any later edit would overwrite it."""
    try:
        project_evaluator_id = from_global_id_with_expected_type(
            input.project_evaluator_id, "ProjectEvaluator"
        )
        name = Identifier.model_validate(input.name)
    except ValueError as error:
        raise BadRequest(str(error))
    evaluator_input_mapping = input.evaluator_input_mapping
    if evaluator_input_mapping is None:
        raise BadRequest("evaluator_input_mapping cannot be set to null")
    if input.source_code is None:
        raise BadRequest("source_code cannot be set to null")
    if input.output_configs is None:
        raise BadRequest("output_configs cannot be set to null")
    output_configs = (
        check_output_configs("CODE", input.output_configs)
        if input.output_configs is not UNSET
        else UNSET
    )

    new_source = input.source_code is not UNSET
    validated: Optional[ValidatedCode] = None
    if new_source or (input.sandbox_config_id is not UNSET and input.sandbox_config_id is not None):
        async with context.db() as session:
            current = await session.scalar(
                select(models.CodeEvaluator)
                .join(
                    models.ProjectEvaluator,
                    models.ProjectEvaluator.evaluator_id == models.CodeEvaluator.id,
                )
                .where(
                    models.ProjectEvaluator.id == project_evaluator_id,
                    models.ProjectEvaluator.deleted_at.is_(None),
                )
            )
            if current is None:
                raise NotFound(f"CODE project evaluator not found: {input.project_evaluator_id}")
            current_with_version = await code_evaluator_with_latest_version(session, current.id)
            stored_source_code = (
                current_with_version[1].source_code
                if current_with_version is not None and current_with_version[1] is not None
                else ""
            )
        sandbox_config_id = input.sandbox_config_id
        if sandbox_config_id is UNSET:
            sandbox_config_id = (
                GlobalID("SandboxConfig", str(current.sandbox_config_id))
                if current.sandbox_config_id is not None
                else None
            )
        validated = await preflight_code(
            context,
            source_code=input.source_code if new_source else stored_source_code,
            language=current.language,
            sandbox_config_id=sandbox_config_id,
            action="updating this evaluator",
            new_source=new_source,
        )

    await clear_queue_before_enabling(context.db, project_evaluator_id, input.enabled)
    project_id: Optional[int] = None
    try:
        async with context.db() as session:
            # Edits and deletes take the evaluator row first, so they queue instead of deadlocking.
            evaluator_id = await session.scalar(
                select(models.ProjectEvaluator.evaluator_id).where(
                    models.ProjectEvaluator.id == project_evaluator_id,
                    models.ProjectEvaluator.deleted_at.is_(None),
                )
            )
            if evaluator_id is not None:
                await lock_evaluators(session, [evaluator_id])
            pair = (
                await session.execute(
                    select(models.ProjectEvaluator, models.CodeEvaluator)
                    .join(
                        models.CodeEvaluator,
                        models.ProjectEvaluator.evaluator_id == models.CodeEvaluator.id,
                    )
                    .where(
                        models.ProjectEvaluator.id == project_evaluator_id,
                        models.ProjectEvaluator.deleted_at.is_(None),
                    )
                )
            ).one_or_none()
            if pair is None:
                raise NotFound(f"CODE project evaluator not found: {input.project_evaluator_id}")
            project_evaluator, evaluator = pair
            project_id = project_evaluator.project_id
            validate_project_evaluator_target_update(project_evaluator, input.evaluation_target)
            shared_evaluator_changed = False
            if project_evaluator.name != name and await is_sole_evaluator_binding(
                session, evaluator.id
            ):
                evaluator.name = await generate_unique_evaluator_name(session, name)
                shared_evaluator_changed = True
            sandbox_config_rowid: Optional[int] = UNSET
            if input.sandbox_config_id is None:
                sandbox_config_rowid = None
            elif input.sandbox_config_id is not UNSET:
                assert validated is not None
                sandbox_config_rowid = validated.sandbox_config_id
            update = await update_code_definition(
                session,
                evaluator,
                user_id=context.user_id,
                source_code=input.source_code,
                description=input.description,
                sandbox_config_id=sandbox_config_rowid,
                input_mapping=evaluator_input_mapping,
                output_configs=output_configs,
                input_schema=input.input_schema,
            )
            if shared_evaluator_changed or update.changed:
                evaluator.user_id = context.user_id
            project_evaluator = await apply_project_evaluator_patch(
                session, project_evaluator, input
            )
    except (PostgreSQLIntegrityError, SQLiteIntegrityError) as error:
        if is_foreign_key_violation(error):
            raise NotFound("Referenced evaluator dependency not found") from error
        assert project_id is not None
        raise await project_binding_name_taken(
            context, project_id, name, binding_id=project_evaluator_id
        ) from error
    await clear_queue_after_disabling(context.db, project_evaluator_id, input.enabled)
    return project_evaluator


async def _start_new_evaluator(
    session: AsyncSession, project_evaluator: models.ProjectEvaluator
) -> None:
    """Start a new span evaluator at the newest span, so it evaluates only spans that arrive
    after it is created. Trace and session evaluators start at their creation time instead,
    which needs no row."""
    if project_evaluator.evaluation_target == "SPAN":
        await start_at_newest_span(session, project_evaluator.id)


async def write_project_evaluator(
    session: AsyncSession, project_evaluator_id: int, values: ProjectEvaluatorWriteValues
) -> models.ProjectEvaluator:
    """Update binding columns and return the row as the database stored it.

    An evaluator evaluates only what arrives after it is turned on. Enabling one starts it at
    now, and a span evaluator also starts at now when its filter or sampling rate changes.
    A caller that may enable an evaluator first clears its queue with
    ``clear_queue_before_enabling``, and one that may disable it clears its queue with
    ``clear_queue_after_disabling`` once this transaction commits.

    The row is handed to resolvers after the session closes, so server-generated values
    such as updated_at must come back with the write instead of being loaded lazily.
    """
    project_evaluator = models.ProjectEvaluator
    current_state = (
        await session.execute(
            select(
                project_evaluator.enabled,
                project_evaluator.filter_condition,
                project_evaluator.sampling_rate,
                project_evaluator.evaluation_target,
            ).where(
                project_evaluator.id == project_evaluator_id,
                project_evaluator.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if current_state is None:
        binding_gid = GlobalID("ProjectEvaluator", str(project_evaluator_id))
        raise NotFound(f"Project evaluator not found: {binding_gid}")
    enabled, filter_condition, sampling_rate, evaluation_target = current_state
    enabling = not enabled and values.get("enabled", enabled)
    selection_changed = (
        values.get("filter_condition", filter_condition) != filter_condition
        or values.get("sampling_rate", sampling_rate) != sampling_rate
    )
    row: models.ProjectEvaluator | None = await session.scalar(
        update(project_evaluator)
        .where(
            project_evaluator.id == project_evaluator_id,
            project_evaluator.deleted_at.is_(None),
        )
        .values(**values)
        .returning(project_evaluator)
    )
    if row is None:
        binding_gid = GlobalID("ProjectEvaluator", str(project_evaluator_id))
        raise NotFound(f"Project evaluator not found: {binding_gid}")
    if evaluation_target == "SPAN":
        if enabling or selection_changed:
            await start_at_newest_span(session, project_evaluator_id)
    elif enabling:
        await start_at_database_time(session, project_evaluator_id)
    return row


CLEAR_CHUNK_ROWS = 10_000


async def clear_queue_before_enabling(
    db: DbSessionFactory, project_evaluator_id: int, enabled: Optional[bool]
) -> None:
    """Before a write that enables a disabled evaluator, clear its queued work while it is
    still disabled, so nothing queued before the disable runs once it is on.

    Producers queue nothing for a disabled evaluator and the consumer drops its work, so its
    queue only shrinks until the enable commits.
    """
    if enabled is True:
        await clear_queued_work(db, [project_evaluator_id], while_disabled=True)


async def clear_queue_after_disabling(
    db: DbSessionFactory, project_evaluator_id: int, enabled: Optional[bool]
) -> None:
    """After a write that disables an evaluator commits, clear its queued work. The clear
    stops if the evaluator is enabled again meanwhile, so work queued after that enable runs.
    """
    if enabled is False:
        await clear_queued_work(db, [project_evaluator_id], while_disabled=True)


async def set_project_evaluators_enabled(
    context: EvaluatorServiceContext, inputs: Sequence[SetProjectEvaluatorEnabledInput]
) -> list[models.ProjectEvaluator]:
    """Enable or disable bindings without changing their other settings, in one transaction,
    and return them in input order. If any is not found, nothing is written.

    Disabling clears the evaluator's queued evaluations once the write commits. Enabling clears
    any still queued first, and the evaluator evaluates only what arrives after it is enabled.
    """
    enabled_by_id: dict[int, bool] = {}
    for entry in inputs:
        try:
            project_evaluator_id = from_global_id_with_expected_type(
                entry.project_evaluator_id, "ProjectEvaluator"
            )
        except ValueError as error:
            raise BadRequest(str(error))
        if project_evaluator_id in enabled_by_id:
            raise BadRequest(
                f"Project evaluator listed more than once: {entry.project_evaluator_id}"
            )
        enabled_by_id[project_evaluator_id] = entry.enabled
    async with context.db() as session:
        live_project_evaluator_ids = set(
            await session.scalars(
                select(models.ProjectEvaluator.id).where(
                    models.ProjectEvaluator.id.in_(list(enabled_by_id)),
                    models.ProjectEvaluator.deleted_at.is_(None),
                )
            )
        )
    for project_evaluator_id in enabled_by_id:
        if project_evaluator_id not in live_project_evaluator_ids:
            binding_gid = GlobalID("ProjectEvaluator", str(project_evaluator_id))
            raise NotFound(f"Project evaluator not found: {binding_gid}")
    await clear_queued_work(
        context.db,
        [
            project_evaluator_id
            for project_evaluator_id, enabled in enabled_by_id.items()
            if enabled
        ],
        while_disabled=True,
    )
    async with context.db() as session:
        # Every call locks rows in id order, so two concurrent calls cannot deadlock.
        project_evaluator_by_id = {
            project_evaluator_id: await write_project_evaluator(
                session,
                project_evaluator_id,
                ProjectEvaluatorWriteValues(enabled=enabled_by_id[project_evaluator_id]),
            )
            for project_evaluator_id in sorted(enabled_by_id)
        }
    await clear_queued_work(
        context.db,
        [
            project_evaluator_id
            for project_evaluator_id, enabled in enabled_by_id.items()
            if not enabled
        ],
        while_disabled=True,
    )
    return [project_evaluator_by_id[project_evaluator_id] for project_evaluator_id in enabled_by_id]


async def clear_project_evaluator_queued_evaluations(
    context: EvaluatorServiceContext, project_evaluator_id: GlobalID
) -> tuple[int, models.ProjectEvaluator]:
    """Clear one evaluator's queued evaluations, whether it is enabled or not.

    Evaluations already running are left alone. Returns how many were cleared and the
    evaluator.
    """
    try:
        project_evaluator_rowid = from_global_id_with_expected_type(
            project_evaluator_id, "ProjectEvaluator"
        )
    except ValueError as error:
        raise BadRequest(str(error))
    async with context.db() as session:
        project_evaluator = await get_live_project_evaluator(session, project_evaluator_rowid)
        if project_evaluator is None:
            raise NotFound(f"Project evaluator not found: {project_evaluator_id}")
    return await clear_queued_work(context.db, [project_evaluator.id]), project_evaluator


async def clear_project_queued_evaluations(
    context: EvaluatorServiceContext, project_id: GlobalID
) -> tuple[int, models.Project]:
    """Clear queued evaluations for every evaluator in one project.

    Evaluations already running are left alone. Returns how many were cleared and the project.
    """
    try:
        project_rowid = from_global_id_with_expected_type(project_id, "Project")
    except ValueError:
        raise BadRequest(f"Invalid project id: {project_id}")
    async with context.db() as session:
        project = await session.get(models.Project, project_rowid)
        if project is None or project.deleted_at is not None:
            raise NotFound(f"Project not found: {project_id}")
        project_evaluator_ids = list(
            await session.scalars(
                select(models.ProjectEvaluator.id).where(
                    models.ProjectEvaluator.project_id == project_rowid,
                    models.ProjectEvaluator.deleted_at.is_(None),
                )
            )
        )
    return await clear_queued_work(context.db, project_evaluator_ids), project


async def clear_all_queued_evaluations(context: EvaluatorServiceContext) -> int:
    """Clear queued evaluations for every evaluator in every project.

    Evaluations already running are left alone.
    """
    return await clear_queued_work(context.db, None)


async def clear_queued_work(
    db: DbSessionFactory,
    project_evaluator_ids: Optional[Sequence[int]],
    *,
    while_disabled: bool = False,
) -> int:
    """Clear the work that has not started of these project evaluators, or of every one when
    ``project_evaluator_ids`` is None, and return how many units were cleared.

    Queued work that has not started is PENDING, or ERROR awaiting a retry. RUNNING work is
    left alone: an enabled evaluator's evaluation should finish, and publication refuses a
    disabled one's. The status guard also skips a unit a consumer claims concurrently.

    Each chunk of ``CLEAR_CHUNK_ROWS`` is its own transaction, so a long queue never holds the
    write lock for long. Only work queued when the clear starts is cleared, so the clear ends
    even while new work keeps arriving. With ``while_disabled``, a chunk clears only
    evaluators that are disabled when it runs.
    """
    if project_evaluator_ids is not None and not project_evaluator_ids:
        return 0
    num_cleared = 0
    for evaluation_target, work_table in WORK_TABLES.items():
        async with db() as session:
            max_work_unit_id = await session.scalar(select(func.max(work_table.work_unit_model.id)))
        if max_work_unit_id is None:
            continue
        while True:
            async with db() as session:
                num_chunk_cleared = await _clear_queued_work(
                    session,
                    project_evaluator_ids,
                    evaluation_target=evaluation_target,
                    max_work_unit_id=max_work_unit_id,
                    while_disabled=while_disabled,
                )
            count_cleared_work({evaluation_target: num_chunk_cleared})
            num_cleared += num_chunk_cleared
            # A consumer can claim rows between a chunk's select and its update, so a short
            # chunk does not mean the queue is empty.
            if num_chunk_cleared == 0:
                break
    return num_cleared


async def _clear_queued_work(
    session: AsyncSession,
    project_evaluator_ids: Optional[Sequence[int]],
    *,
    evaluation_target: models.EvaluationTarget,
    max_work_unit_id: int,
    while_disabled: bool,
) -> int:
    """Clear at most ``CLEAR_CHUNK_ROWS`` units of one target's queued work, none above
    ``max_work_unit_id``."""
    work_unit_model = WORK_TABLES[evaluation_target].work_unit_model
    project_evaluator = models.ProjectEvaluator
    live_evaluator: list[Any] = [
        project_evaluator.id == work_unit_model.project_evaluator_id,
        project_evaluator.deleted_at.is_(None),
    ]
    if while_disabled:
        # Checked by the UPDATE itself, so an enable that commits mid-clear stops the clear
        # and the work queued after it survives.
        live_evaluator.append(project_evaluator.enabled.is_(False))
    clearable: list[Any] = [
        # SQLite reads a partial index only when the query repeats its predicate.
        text(queued_index_predicate()),
        work_unit_model.status.in_(("PENDING", "ERROR")),
        work_unit_model.id <= max_work_unit_id,
        exists(select(project_evaluator.id).where(*live_evaluator)),
    ]
    if project_evaluator_ids is not None:
        clearable.append(work_unit_model.project_evaluator_id.in_(project_evaluator_ids))
    result = await session.execute(
        update(work_unit_model)
        .where(
            *clearable,
            work_unit_model.id.in_(
                select(work_unit_model.id)
                .where(*clearable)
                .limit(CLEAR_CHUNK_ROWS)
                .scalar_subquery()
            ),
        )
        .values(status="DROPPED")
    )
    return result.rowcount  # type: ignore[attr-defined,no-any-return]


def count_cleared_work(cleared: Mapping[models.EvaluationTarget, int]) -> None:
    """Count work a user cleared, once the transaction that cleared it has committed."""
    if not get_env_enable_prometheus():
        return
    for evaluation_target, count in cleared.items():
        if count:
            ONLINE_EVAL_COMPLETED_WORK_UNITS.labels(
                evaluation_target=evaluation_target, outcome="cleared"
            ).inc(count)


async def delete_project_evaluators(
    context: EvaluatorServiceContext, input: DeleteProjectEvaluatorsInput
) -> list[GlobalID]:
    """Tombstone bindings, enqueue asynchronous reclamation, and optionally collect unreferenced
    evaluator definitions and their associated prompts or decisions."""
    project_evaluator_ids: list[int] = []
    for global_id in input.project_evaluator_ids:
        try:
            project_evaluator_ids.append(
                from_global_id_with_expected_type(global_id, "ProjectEvaluator")
            )
        except ValueError:
            raise BadRequest(f"Invalid project evaluator id: {global_id}")
    if not project_evaluator_ids:
        return []

    async with context.db() as session:
        delete_result = await tombstone_project_evaluators(
            session,
            binding_ids=project_evaluator_ids,
            collect_unused_evaluator=True,
            delete_associated_prompt_or_decision=input.delete_associated_prompt_or_decision,
            event_bus=context.event_bus,
            principal=context.principal,
        )
    if delete_result.tombstoned_project_ids and context.event_queue is not None:
        tombstoned_ids = tuple(delete_result.tombstoned_project_ids)
        context.event_queue.put(SpanDeleteEvent(tombstoned_ids))
        context.event_queue.put(ProjectDeleteEvent(tombstoned_ids))
    return [GlobalID("ProjectEvaluator", str(row_id)) for row_id in delete_result.binding_ids]


async def patch_project_evaluator(
    context: EvaluatorServiceContext,
    project_evaluator_id: GlobalID,
    patch: ProjectEvaluatorPatch,
) -> models.ProjectEvaluator:
    """Update binding settings without modifying the shared evaluator definition."""
    try:
        row_id = from_global_id_with_expected_type(project_evaluator_id, "ProjectEvaluator")
    except ValueError as error:
        raise BadRequest(f"Invalid project evaluator id: {project_evaluator_id}") from error
    await clear_queue_before_enabling(context.db, row_id, patch.enabled)
    try:
        async with context.db() as session:
            row = await get_live_project_evaluator(session, row_id)
            if row is None:
                raise NotFound(f"Project evaluator not found: {project_evaluator_id}")
            project_rowid = row.project_id
            row = await apply_project_evaluator_patch(session, row, patch)
    except (PostgreSQLIntegrityError, SQLiteIntegrityError) as error:
        raise await project_binding_name_taken(
            context, project_rowid, patch.name, binding_id=row_id
        ) from error
    await clear_queue_after_disabling(context.db, row_id, patch.enabled)
    return row


async def apply_project_evaluator_patch(
    session: AsyncSession, row: models.ProjectEvaluator, patch: ProjectEvaluatorPatch
) -> models.ProjectEvaluator:
    """Write binding settings to a binding loaded in this session."""
    values = project_binding_values(patch, row.evaluation_target)
    if patch.input_mapping is not UNSET:
        if (decision := await session.get(models.DecisionEvaluator, row.evaluator_id)) is not None:
            validate_decision_project_mapping(decision.selected_version, patch.input_mapping)
    if values:
        row = await write_project_evaluator(session, row.id, values)
    return row
