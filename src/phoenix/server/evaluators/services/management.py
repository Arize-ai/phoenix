"""Shared evaluator validation, naming, and cleanup helpers."""

from secrets import token_hex
from typing import TYPE_CHECKING, Callable, Iterable, Optional

from pydantic import ValidationError
from sqlalchemy import and_, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID
from typing_extensions import assert_never

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.models import (
    DEFAULT_EVALUATION_DELAY_SECONDS,
    MINIMUM_EVALUATION_DELAY_SECONDS,
    EvaluatorKind,
)
from phoenix.db.types.identifier import Identifier
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.exceptions import BadRequest, Conflict, NotFound
from phoenix.server.api.helpers.prompt_version_tags import record_deleted_prompt_version_tags
from phoenix.server.api.types.node import from_global_id, from_global_id_with_expected_type
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.evaluators.schemas import (
    infer_python_evaluate_input_schema,
    infer_typescript_evaluate_input_schema,
)
from phoenix.server.sandbox import SANDBOX_ADAPTERS
from phoenix.server.sandbox.types import SandboxRuntimeContext, SandboxValidationUnavailable
from phoenix.server.session_filters import validate_session_filter_condition
from phoenix.server.trace_filters import validate_trace_filter_condition
from phoenix.server.types import DbSessionFactory
from phoenix.trace.dsl.filter import validate_span_filter_condition

if TYPE_CHECKING:
    from phoenix.server.api.events.event_bus import EventBus

EVALUATOR_KIND_BY_TYPENAME: dict[str, EvaluatorKind] = {
    "LLMEvaluator": "LLM",
    "CodeEvaluator": "CODE",
    "BuiltInEvaluator": "BUILTIN",
    "DecisionEvaluator": "DECISION",
}
EVALUATOR_TYPENAME_BY_KIND: dict[EvaluatorKind, str] = {
    kind: typename for typename, kind in EVALUATOR_KIND_BY_TYPENAME.items()
}
EVALUATOR_MODEL_BY_KIND: dict[EvaluatorKind, type[models.Evaluator]] = {
    "LLM": models.LLMEvaluator,
    "CODE": models.CodeEvaluator,
    "BUILTIN": models.BuiltinEvaluator,
    "DECISION": models.DecisionEvaluator,
}


async def get_live_dataset_evaluator(
    session: AsyncSession, dataset_evaluator_id: int
) -> Optional[models.DatasetEvaluators]:
    """The binding, or None when it is missing or deleted."""
    binding = await session.get(models.DatasetEvaluators, dataset_evaluator_id)
    return binding if binding is not None and binding.deleted_at is None else None


async def get_live_project_evaluator(
    session: AsyncSession, project_evaluator_id: int
) -> Optional[models.ProjectEvaluator]:
    """The binding, or None when it is missing or deleted."""
    binding = await session.get(models.ProjectEvaluator, project_evaluator_id)
    return binding if binding is not None and binding.deleted_at is None else None


async def is_sole_evaluator_binding(
    session: AsyncSession,
    evaluator_id: int,
) -> bool:
    """Whether the evaluator has exactly one binding across both binding tables."""
    # Preserve existing UI behavior: a sole-binding rename also renames its definition.
    # This check is best effort; a concurrent attachment may still see the new name.
    # CODE renames accept that race to avoid extra locks and lock-order complexity.
    dataset_binding_count = (
        select(func.count())
        .select_from(models.DatasetEvaluators)
        .where(
            models.DatasetEvaluators.evaluator_id == evaluator_id,
            models.DatasetEvaluators.deleted_at.is_(None),
        )
        .scalar_subquery()
    )
    project_binding_count = (
        select(func.count())
        .select_from(models.ProjectEvaluator)
        .where(
            models.ProjectEvaluator.evaluator_id == evaluator_id,
            models.ProjectEvaluator.deleted_at.is_(None),
        )
        .scalar_subquery()
    )
    binding_count = await session.scalar(select(dataset_binding_count + project_binding_count))
    return binding_count == 1


async def lock_evaluators(session: AsyncSession, evaluator_ids: Iterable[int]) -> None:
    """Lock mutable definitions before bindings in sorted order to match evaluator edits."""
    ids = sorted(set(evaluator_ids))
    if ids:
        await session.execute(
            select(models.Evaluator.id)
            .where(
                models.Evaluator.id.in_(ids),
                models.Evaluator.kind != "BUILTIN",
            )
            .order_by(models.Evaluator.id)
            .with_for_update()
        )


def raise_on_uninferable_evaluate_signature(
    source_code: str, language: models.LanguageName
) -> None:
    if language == "PYTHON":
        _, error_message = infer_python_evaluate_input_schema(source_code)
    elif language == "TYPESCRIPT":
        _, error_message = infer_typescript_evaluate_input_schema(source_code)
    else:
        error_message = f"Unsupported code evaluator language: {language}"
    if error_message is not None:
        raise BadRequest(error_message)


async def validate_code_evaluator_sandbox_config(
    db: DbSessionFactory,
    *,
    sandbox_config_global_id: GlobalID,
    language: str,
    action: str,
    source_code: str,
    sandbox_runtime: SandboxRuntimeContext,
) -> int:
    try:
        sandbox_config_id = from_global_id_with_expected_type(
            sandbox_config_global_id, "SandboxConfig"
        )
    except ValueError:
        raise BadRequest(f"Invalid sandbox config id: {sandbox_config_global_id}")
    async with db() as session:
        config_and_provider = (
            await session.execute(
                select(models.SandboxConfig, models.SandboxProvider)
                .outerjoin(
                    models.SandboxProvider,
                    models.SandboxProvider.backend_type == models.SandboxConfig.backend_type,
                )
                .where(models.SandboxConfig.id == sandbox_config_id)
            )
        ).one_or_none()
        if config_and_provider is None:
            raise NotFound(f"Sandbox config not found: {sandbox_config_global_id}")
        target_cfg, provider = config_and_provider
        if not target_cfg.enabled:
            raise BadRequest(
                f"Sandbox configuration '{target_cfg.name}' is disabled. Enable it before {action}."
            )

        if provider is None:
            raise BadRequest(
                f"Sandbox provider for configuration '{target_cfg.name}' was not found"
            )
        if not provider.enabled:
            raise BadRequest(
                f"Sandbox provider '{provider.backend_type}' is disabled. "
                f"Enable it before {action}."
            )

        if target_cfg.language != language:
            raise BadRequest("Evaluator language does not match sandbox config language")

        adapter = SANDBOX_ADAPTERS.get(target_cfg.backend_type)
        if adapter is None:
            return sandbox_config_id
        try:
            validated_config = adapter.config_model.model_validate(
                {
                    "backend_type": target_cfg.backend_type,
                    "language": target_cfg.language,
                    **(target_cfg.config or {}),
                }
            )
        except ValidationError as error:
            reasons = "; ".join(detail["msg"] for detail in error.errors())
            raise BadRequest(f"Invalid sandbox config '{target_cfg.name}': {reasons}")

    # Release SQLite's database lock before waiting for sandbox worker capacity.
    try:
        validation_error = await adapter.validate_code(
            validated_config,
            source_code,
            runtime=sandbox_runtime,
        )
    except SandboxValidationUnavailable as exc:
        raise BadRequest(
            f"Code could not be validated by the {adapter.display_name} runtime. Retry shortly."
        ) from exc
    if validation_error is not None:
        raise BadRequest(
            f"Code is not supported by the {adapter.display_name} runtime: {validation_error}"
        )

    return sandbox_config_id


async def generate_unique_evaluator_name(
    session: AsyncSession,
    base_name: Identifier,
    max_attempts: int = 5,
    *,
    claim_decision: bool = False,
) -> Identifier:
    """Return an unused name, trying at most max_attempts random suffixes on collision.

    With `claim_decision`, the name must also be free on `Decision`.
    """
    for attempt in range(max_attempts + 1):
        candidate = (
            base_name if attempt == 0 else Identifier.model_validate(f"{base_name}-{token_hex(4)}")
        )
        evaluator_taken = await session.scalar(
            select(models.Evaluator.id).where(models.Evaluator.name == candidate).limit(1)
        )
        decision_taken = (
            await session.scalar(
                select(models.Decision.id).where(models.Decision.name == candidate).limit(1)
            )
            is not None
            if claim_decision and evaluator_taken is None
            else False
        )
        if evaluator_taken is None and not decision_taken:
            return candidate

    raise Conflict("A Decision or evaluator with this name already exists")


def get_project_for_dataset_evaluator(
    *,
    dataset_name: str,
    dataset_evaluator_name: str,
) -> models.Project:
    name = Identifier.model_validate(f"dataset-evaluator-{token_hex(12)}")
    return models.Project(
        name=name.root,
        description=(
            f"Traces for dataset evaluator: {dataset_evaluator_name} on dataset: {dataset_name}"
        ),
    )


def get_trace_project_for_project_evaluator(
    *,
    project_name: str,
    project_evaluator_name: str,
) -> models.Project:
    name = Identifier.model_validate(f"project-evaluator-{token_hex(12)}")
    return models.Project(
        name=name.root,
        description=(
            f"Traces for project evaluator: {project_evaluator_name} on project: {project_name}"
        ),
    )


async def ensure_evaluator_prompt_label(
    session: AsyncSession,
    prompt_id: int,
) -> None:
    """
    Ensures the "evaluator" label exists and is associated with the given prompt.

    Args:
        session: The active database session (must be within a transaction)
        prompt_id: The ID of the prompt to label
    """
    label_and_association = (
        await session.execute(
            select(models.PromptLabel, models.PromptPromptLabel)
            .outerjoin(
                models.PromptPromptLabel,
                and_(
                    models.PromptPromptLabel.prompt_label_id == models.PromptLabel.id,
                    models.PromptPromptLabel.prompt_id == prompt_id,
                ),
            )
            .where(models.PromptLabel.name == "evaluator")
        )
    ).one_or_none()

    if label_and_association is None:
        label = models.PromptLabel(
            name="evaluator",
            description="Automatically assigned to prompts created for LLM evaluators",
            color="#4ecf50",
        )
        session.add(label)
        await session.flush()
        existing_association = None
    else:
        label, existing_association = label_and_association

    if existing_association is None:
        association = models.PromptPromptLabel(
            prompt_id=prompt_id,
            prompt_label_id=label.id,
        )
        session.add(association)


async def release_evaluator_prompt_label(session: AsyncSession, prompt_id: int) -> None:
    """Remove the "evaluator" label from a prompt that no LLM evaluator references anymore."""
    if await session.scalar(
        select(models.LLMEvaluator.id).where(models.LLMEvaluator.prompt_id == prompt_id).limit(1)
    ):
        return
    await session.execute(
        delete(models.PromptPromptLabel).where(
            models.PromptPromptLabel.prompt_id == prompt_id,
            models.PromptPromptLabel.prompt_label_id.in_(
                select(models.PromptLabel.id).where(models.PromptLabel.name == "evaluator")
            ),
        )
    )


async def release_llm_evaluator_prompt(
    session: AsyncSession,
    *,
    prompt_version_tag_id: Optional[int],
    prompt_id: int,
    event_bus: "EventBus",
    principal: Optional[PhoenixUser],
) -> None:
    """Delete the tag a removed LLM evaluator owned and drop its prompt's "evaluator" label.

    Call this once the evaluator row itself is gone: the tag is kept while any evaluator still
    runs through it. Both this and the label removal
    are no-ops when the prompt was deleted too (a prompt's delete cascades to its tags, and
    there is no prompt left to un-label), so the caller doesn't need to track that separately.
    """
    if prompt_version_tag_id is not None:
        deleted_tag = await session.scalar(
            delete(models.PromptVersionTag)
            .where(
                models.PromptVersionTag.id == prompt_version_tag_id,
                ~select(models.LLMEvaluator.id)
                .where(models.LLMEvaluator.prompt_version_tag_id == models.PromptVersionTag.id)
                .exists(),
            )
            .returning(models.PromptVersionTag)
        )
        if deleted_tag is not None:
            await event_bus.record(
                session,
                event_type=EventType.PROMPT_VERSION_TAG_DELETED,
                row=deleted_tag,
                principal=principal,
            )
    if await session.get(models.Prompt, prompt_id) is not None:
        await release_evaluator_prompt_label(session, prompt_id)


async def release_decision_evaluator_tag(
    session: AsyncSession, decision_version_tag_id: int
) -> None:
    """Delete the tag a removed decision evaluator ran through, unless another evaluator still
    runs through it. Call this once the evaluator row itself is gone."""
    await session.execute(
        delete(models.DecisionVersionTag).where(
            models.DecisionVersionTag.id == decision_version_tag_id,
            ~select(models.DecisionEvaluator.id)
            .where(models.DecisionEvaluator.decision_version_tag_id == models.DecisionVersionTag.id)
            .exists(),
        )
    )


async def validate_project_evaluator_project(
    session: AsyncSession,
    project_id: int,
    project_global_id: GlobalID,
    *,
    lock: bool = False,
) -> models.Project:
    """Return the live project; ``lock`` takes ``FOR NO KEY UPDATE`` on its row, which
    serializes against project deletes and other binding writers but not trace ingest."""
    project = await session.get(
        models.Project,
        project_id,
        with_for_update={"key_share": True} if lock else False,
    )
    if project is None or project.deleted_at is not None:
        raise NotFound(f"Project not found: {project_global_id}")
    holds_evaluator_traces = await session.scalar(
        select(models.ProjectEvaluator.id)
        .where(models.ProjectEvaluator.trace_project_id == project_id)
        .limit(1)
    )
    if holds_evaluator_traces is None:
        holds_evaluator_traces = await session.scalar(
            select(models.DatasetEvaluators.id)
            .where(models.DatasetEvaluators.project_id == project_id)
            .limit(1)
        )
    if holds_evaluator_traces is not None:
        raise BadRequest("This project holds evaluator traces and cannot be evaluated")
    return project


def validate_project_evaluator_filter(
    filter_condition: str,
    evaluation_target: models.EvaluationTarget,
) -> None:
    """Compile the filter with the DSL of the target it selects: span, trace, or session."""
    validate: Callable[[str], object]
    if evaluation_target == "SPAN":
        validate = validate_span_filter_condition
    elif evaluation_target == "SESSION":
        validate = validate_session_filter_condition
    elif evaluation_target == "TRACE":
        validate = validate_trace_filter_condition
    else:
        assert_never(evaluation_target)
    try:
        validate(filter_condition)
    except Exception:
        raise BadRequest("Invalid filter condition: unable to compile for supported databases")


def validate_project_evaluator_sampling_rate(sampling_rate: float) -> None:
    if not 0.0 <= sampling_rate <= 1.0:
        raise BadRequest("The sampling rate must be between 0 and 1")


def materialize_project_evaluator_evaluation_delay(
    evaluation_delay_seconds: Optional[int],
    evaluation_target: models.EvaluationTarget,
) -> int:
    """Default omitted delays and validate explicit delays; SPAN rejects explicit delays."""
    if evaluation_delay_seconds is None:
        return 0 if evaluation_target == "SPAN" else DEFAULT_EVALUATION_DELAY_SECONDS
    if evaluation_target == "SPAN":
        raise BadRequest(
            "An evaluation delay is not accepted for SPAN evaluators: span scheduling "
            "does not honor an evaluation delay"
        )
    if evaluation_delay_seconds < MINIMUM_EVALUATION_DELAY_SECONDS:
        raise BadRequest(
            f"The evaluation delay must be at least {MINIMUM_EVALUATION_DELAY_SECONDS} seconds"
        )
    return evaluation_delay_seconds


def validate_project_evaluator_target_update(
    project_evaluator: models.ProjectEvaluator,
    evaluation_target: models.EvaluationTarget,
) -> None:
    if project_evaluator.evaluation_target == evaluation_target:
        return
    raise BadRequest("The evaluation target is fixed when the project evaluator is created")


async def garbage_collect_evaluators(
    session: AsyncSession,
    *,
    evaluator_ids: set[int],
    delete_associated_prompt_or_decision: bool,
    event_bus: "EventBus",
    principal: Optional[PhoenixUser],
) -> None:
    """Delete the evaluators nothing live binds, with the version tags they run through.

    Built-in evaluators are shared definitions and are never garbage-collected. With
    ``delete_associated_prompt_or_decision``, also lock the prompts of deleted LLM evaluators
    and the decisions of deleted decision evaluators, each in ascending ID order, and in a
    subsequent statement delete each one that no remaining evaluator uses.
    """
    dialect = SupportedSQLDialect(session.get_bind().dialect.name)
    if not evaluator_ids:
        return

    # Read the LLM evaluators' tag and prompt before deleting: once a row is gone there is
    # nothing left to join it against. RETURNING then reports only the evaluators this
    # delete actually removed, so a binding added between this read and that delete (which
    # keeps the row) can't be cleaned up as if it were unbound.
    llm_evaluators: dict[int, tuple[Optional[int], int]] = {
        int(row.id): (row.prompt_version_tag_id, int(row.prompt_id))
        for row in await session.execute(
            select(
                models.LLMEvaluator.id,
                models.LLMEvaluator.prompt_version_tag_id,
                models.LLMEvaluator.prompt_id,
            ).where(models.LLMEvaluator.id.in_(evaluator_ids))
        )
    }
    decision_evaluators: dict[int, tuple[Optional[int], int]] = {
        int(row.id): (row.decision_version_tag_id, int(row.decision_id))
        for row in await session.execute(
            select(
                models.DecisionEvaluator.id,
                models.DecisionEvaluator.decision_version_tag_id,
                models.DecisionEvaluator.decision_id,
            ).where(models.DecisionEvaluator.id.in_(evaluator_ids))
        )
    }
    deleted_ids = set(
        await session.scalars(
            delete(models.Evaluator)
            .where(
                models.Evaluator.id.in_(evaluator_ids),
                models.Evaluator.kind != "BUILTIN",
                ~select(models.DatasetEvaluators.id)
                .where(
                    models.DatasetEvaluators.evaluator_id == models.Evaluator.id,
                    models.DatasetEvaluators.deleted_at.is_(None),
                )
                .exists(),
                ~select(models.ProjectEvaluator.id)
                .where(
                    models.ProjectEvaluator.evaluator_id == models.Evaluator.id,
                    models.ProjectEvaluator.deleted_at.is_(None),
                )
                .exists(),
            )
            .returning(models.Evaluator.id)
        )
    )
    await session.flush()
    if not deleted_ids:
        return

    prompt_ids = {
        llm_evaluators[evaluator_id][1]
        for evaluator_id in deleted_ids
        if evaluator_id in llm_evaluators
    }
    decision_ids = {
        decision_evaluators[evaluator_id][1]
        for evaluator_id in deleted_ids
        if evaluator_id in decision_evaluators
    }
    if delete_associated_prompt_or_decision and prompt_ids:
        sorted_prompts = sorted(prompt_ids)
        if dialect is SupportedSQLDialect.POSTGRESQL:
            await session.execute(
                select(models.Prompt.id)
                .where(models.Prompt.id.in_(sorted_prompts))
                .order_by(models.Prompt.id.asc())
                .with_for_update()
            )
        is_unused_prompt = and_(
            models.Prompt.id.in_(sorted_prompts),
            ~select(models.LLMEvaluator.id)
            .where(models.LLMEvaluator.prompt_id == models.Prompt.id)
            .exists(),
        )
        unused_prompt_ids = (
            await session.scalars(select(models.Prompt.id).where(is_unused_prompt))
        ).all()
        await record_deleted_prompt_version_tags(
            session, prompt_ids=unused_prompt_ids, event_bus=event_bus, principal=principal
        )
        await session.execute(delete(models.Prompt).where(is_unused_prompt))

    if delete_associated_prompt_or_decision and decision_ids:
        sorted_decisions = sorted(decision_ids)
        if dialect is SupportedSQLDialect.POSTGRESQL:
            await session.execute(
                select(models.Decision.id)
                .where(models.Decision.id.in_(sorted_decisions))
                .order_by(models.Decision.id.asc())
                .with_for_update()
            )
        await session.execute(
            delete(models.Decision).where(
                models.Decision.id.in_(sorted_decisions),
                ~select(models.DecisionEvaluator.id)
                .where(models.DecisionEvaluator.decision_id == models.Decision.id)
                .exists(),
            )
        )

    for evaluator_id in sorted(deleted_ids):
        if (decision_info := decision_evaluators.get(evaluator_id)) is not None:
            decision_tag_id = decision_info[0]
            if decision_tag_id is not None:
                await release_decision_evaluator_tag(session, decision_tag_id)
        if (prompt_info := llm_evaluators.get(evaluator_id)) is not None:
            tag_id, prompt_id = prompt_info
            await release_llm_evaluator_prompt(
                session,
                prompt_version_tag_id=tag_id,
                prompt_id=prompt_id,
                event_bus=event_bus,
                principal=principal,
            )


def parse_evaluator_id(global_id: GlobalID) -> tuple[int, EvaluatorKind]:
    """
    Parse evaluator ID accepting LLMEvaluator, CodeEvaluator and BuiltInEvaluator types.

    Returns:
        tuple of (evaluator_rowid, evaluator_kind)
    """
    type_name, evaluator_rowid = from_global_id(global_id)
    if type_name not in EVALUATOR_KIND_BY_TYPENAME:
        raise ValueError(
            f"Invalid evaluator type: {type_name}. "
            f"Expected one of {', '.join(EVALUATOR_KIND_BY_TYPENAME)}"
        )
    return evaluator_rowid, EVALUATOR_KIND_BY_TYPENAME[type_name]
