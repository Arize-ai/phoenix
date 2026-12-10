import asyncio
import logging
from collections import deque
from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import (
    Any,
    AsyncGenerator,
    Callable,
    Coroutine,
    Optional,
    TypeVar,
    cast,
)

import anyio
import strawberry
from anyio.streams.memory import MemoryObjectReceiveStream, MemoryObjectSendStream
from openinference.semconv.trace import SpanAttributes
from opentelemetry.context import Context as OtelContext
from pydantic import ValidationError
from sqlalchemy import and_, insert, select
from sqlalchemy import func as sa_func
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID
from strawberry.types import Info
from typing_extensions import TypeAlias

from phoenix.config import (
    DEFAULT_PLAYGROUND_TIMEOUT_SECONDS,
    get_env_playground_timeout_seconds,
)
from phoenix.db import models
from phoenix.db.helpers import (
    get_dataset_example_revisions,
    insert_experiment_with_examples_snapshot,
)
from phoenix.db.types.decisions import DecisionTaskConfig
from phoenix.db.types.evaluator_definition import (
    BuiltInEvaluatorDefinition,
    EvaluatorDefinition,
    evaluator_kind_of,
)
from phoenix.db.types.experiment_config import PlaygroundConfig
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.server.api.auth import IsLocked, IsNotReadOnly, IsNotViewer
from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import BadRequest, NotFound
from phoenix.server.api.helpers.builtin_providers import MissingProviderKeyError
from phoenix.server.api.helpers.chat_clients import (
    ChatClient,
    get_chat_client,
    initialize_chat_clients,
)
from phoenix.server.api.helpers.decision_experiments import build_example_request
from phoenix.server.api.helpers.evaluator_preview import stream_evaluator_preview
from phoenix.server.api.helpers.message_helpers import (
    formatted_messages,
    prompt_chat_template_to_playground_messages,
)
from phoenix.server.api.helpers.playground_project import get_or_create_playground_project_id
from phoenix.server.api.input_types.ChatCompletionInput import ChatCompletionInput
from phoenix.server.api.input_types.ConnectionConfigInput import to_connection_config
from phoenix.server.api.input_types.DecisionTaskInput import DecisionTaskInput
from phoenix.server.api.input_types.EvaluatorDefinitionInput import EvaluatorPreviewInput
from phoenix.server.api.input_types.ExperimentsOverDatasetInput import (
    EvaluatorTaskInput,
    EvaluatorTaskSourceInput,
    ExperimentsOverDatasetInput,
    ExperimentTaskInput,
    PromptTaskInput,
)
from phoenix.server.api.input_types.GenerativeCredentialInput import GenerativeCredentialInput
from phoenix.server.api.input_types.PlaygroundEvaluatorInput import PlaygroundEvaluatorInput
from phoenix.server.api.types.ChatCompletionSubscriptionPayload import (
    ChatCompletionSubscriptionError,
    ChatCompletionSubscriptionExperiment,
    ChatCompletionSubscriptionPayload,
    ChatCompletionSubscriptionResult,
)
from phoenix.server.api.types.Dataset import Dataset
from phoenix.server.api.types.DatasetExample import DatasetExample
from phoenix.server.api.types.DatasetVersion import DatasetVersion
from phoenix.server.api.types.EvaluatorPreviewSubjectResult import EvaluatorPreviewSubjectResult
from phoenix.server.api.types.Experiment import Experiment, to_gql_experiment
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Span import Span
from phoenix.server.cost_tracking.span_cost_calculator import SpanCostCalculator
from phoenix.server.dml_event import SpanInsertEvent
from phoenix.server.evaluators.resolution import build_evaluator_from_definition, get_evaluators
from phoenix.server.evaluators.runtime.base import BaseEvaluator
from phoenix.server.evaluators.snapshots import pin_evaluator_definition
from phoenix.server.experiments.utils import generate_experiment_project_name
from phoenix.server.types import DbSessionFactory
from phoenix.tracers import Tracer

GenericType = TypeVar("GenericType")

logger = logging.getLogger(__name__)

initialize_chat_clients()

RepetitionNumber: TypeAlias = int
ChatStream: TypeAlias = AsyncGenerator[ChatCompletionSubscriptionPayload, None]
PayloadStream: TypeAlias = MemoryObjectReceiveStream[ChatCompletionSubscriptionPayload]

# Each experiment's subscriber stream buffers this many payloads in the runner
_EXPERIMENT_STREAM_BUFFER_SIZE = 1000


async def _stream_single_chat_completion(
    *,
    input: ChatCompletionInput,
    llm_client: "ChatClient[Any]",
    repetition_number: RepetitionNumber,
    db: DbSessionFactory,
    on_span_insertion: Callable[[int], None],
    span_cost_calculator: SpanCostCalculator,
    otel_context: OtelContext,
) -> ChatStream:
    tracer = Tracer(span_cost_calculator=span_cost_calculator)
    try:
        messages = prompt_chat_template_to_playground_messages(
            input.prompt_version.template.to_orm()
        )
        if template_options := input.template:
            messages = formatted_messages(
                messages=messages,
                template_format=template_options.format,
                template_variables=cast(Mapping[str, Any], template_options.variables),
            )
        invocation_parameters = input.prompt_version.invocation_parameters.to_orm()
        tools = input.prompt_version.tools.to_orm() if input.prompt_version.tools else None
        response_format = (
            input.prompt_version.response_format.to_orm()
            if input.prompt_version.response_format
            else None
        )

        async for chunk in llm_client.chat_completion_create(
            messages=messages,
            tools=tools,
            response_format=response_format,
            invocation_parameters=invocation_parameters,
            tracer=tracer,
            otel_context=otel_context,
            stream_model_output=input.stream_model_output,
        ):
            chunk.repetition_number = repetition_number
            yield chunk
    except Exception as error:
        yield ChatCompletionSubscriptionError(
            message=str(error),
            repetition_number=repetition_number,
        )

    async with db() as session:
        resolved_project_id = await get_or_create_playground_project_id(session)
        db_traces = tracer.get_db_traces(project_id=resolved_project_id)
        session.add_all(db_traces)
        await session.flush()
    if db_traces and db_traces[0].spans:
        db_span = db_traces[0].spans[0]
        yield ChatCompletionSubscriptionResult(
            span=Span(id=db_span.id, db_record=db_span),
            repetition_number=repetition_number,
        )
        on_span_insertion(resolved_project_id)


async def _cleanup_chat_completion_resources(
    in_progress: list[
        tuple[
            RepetitionNumber,
            ChatStream,
            asyncio.Task[ChatCompletionSubscriptionPayload],
        ]
    ],
    not_started: deque[tuple[RepetitionNumber, ChatStream]],
) -> None:
    """
    Cleanup all resources on cancellation or error. MUST be called in a finally block.

    The cleanup sequence (cancel → await tasks → aclose generators) is critical and must
    not be reordered. task.cancel() only *schedules* a CancelledError—it doesn't wait for
    the task to process it. If we call stream.aclose() immediately, the task still "owns"
    the generator and we get "async generator is already running". By awaiting all tasks
    first, we let them process cancellation and release their generators.

    We cancel all tasks uniformly (including done ones—it's a no-op) because a task being
    "done" doesn't mean its generator is closed; it just completed one iteration. We use
    explicit aclose() rather than relying on GC to ensure generators run their finally
    blocks immediately, preventing data loss and resource leaks.
    """
    import inspect

    logger.info(f"Cleaning up: {len(in_progress)} in progress, {len(not_started)} not started")

    # 1. Cancel all tasks (no-op for done tasks)
    for _, _, task in in_progress:
        task.cancel()

    # 2. Wait for tasks to process cancellation and release generators
    if in_progress:
        await asyncio.gather(
            *[task for _, _, task in in_progress],
            return_exceptions=True,
        )

    # 3. Now it's safe to close generators
    if in_progress:
        await asyncio.gather(
            *[stream.aclose() for _, stream, _ in in_progress if inspect.isasyncgen(stream)],
            return_exceptions=True,
        )

    # 4. Close not-started generators (no tasks to cancel, just close directly)
    if not_started:
        await asyncio.gather(
            *[stream.aclose() for _, stream in not_started if inspect.isasyncgen(stream)],
            return_exceptions=True,
        )

    logger.info("Resource cleanup complete")


@strawberry.type
class Subscription:
    @strawberry.subscription(permission_classes=[IsNotReadOnly, IsNotViewer, IsLocked])  # type: ignore
    async def chat_completion(
        self, info: Info[Context, None], input: ChatCompletionInput
    ) -> AsyncIterator[ChatCompletionSubscriptionPayload]:
        timeout_in_seconds = get_env_playground_timeout_seconds()
        model_provider = input.prompt_version.model_provider.to_model_provider()
        custom_provider_id = input.prompt_version.resolved_custom_provider_id
        connection = (
            custom_provider_id
            if custom_provider_id is not None
            else to_connection_config(
                model_provider=model_provider,
                connection_config_input=input.connection_config,
            )
        )
        headers = cast(dict[str, str], input.headers) if input.headers else None
        async with info.context.db() as session:
            try:
                llm_client = await get_chat_client(
                    model_provider=model_provider,
                    model_name=input.prompt_version.model_name,
                    session=session,
                    decrypt=info.context.decrypt,
                    credentials=input.credentials,
                    connection=connection,
                    headers=headers,
                )
            except MissingProviderKeyError as error:
                raise error.to_playground_error() from error
            await get_or_create_playground_project_id(session)

        not_started: deque[tuple[RepetitionNumber, ChatStream]] = deque(
            (
                repetition_number,
                _stream_single_chat_completion(
                    input=input,
                    llm_client=llm_client,
                    repetition_number=repetition_number,
                    db=info.context.db,
                    on_span_insertion=lambda resolved_project_id: info.context.event_queue.put(
                        SpanInsertEvent(ids=(resolved_project_id,))
                    ),
                    span_cost_calculator=info.context.span_cost_calculator,
                    otel_context=OtelContext(),
                ),
            )
            for repetition_number in range(1, input.repetitions + 1)
        )
        in_progress: list[
            tuple[
                RepetitionNumber,
                ChatStream,
                asyncio.Task[ChatCompletionSubscriptionPayload],
            ]
        ] = []
        max_in_progress = 3

        try:
            while not_started or in_progress:
                while not_started and len(in_progress) < max_in_progress:
                    rep_num, stream = not_started.popleft()
                    task = _create_task_with_timeout(stream, timeout_in_seconds=timeout_in_seconds)
                    in_progress.append((rep_num, stream, task))
                async_tasks_to_run = [task for _, _, task in in_progress]
                completed_tasks, _ = await asyncio.wait(
                    async_tasks_to_run, return_when=asyncio.FIRST_COMPLETED
                )
                for completed_task in completed_tasks:
                    idx = [task for _, _, task in in_progress].index(completed_task)
                    repetition_number, stream, _ = in_progress[idx]
                    try:
                        yield completed_task.result()
                    except StopAsyncIteration:
                        del in_progress[idx]  # removes exhausted stream
                    except asyncio.TimeoutError:
                        del in_progress[idx]  # removes timed-out stream
                        yield ChatCompletionSubscriptionError(
                            message="Playground task timed out",
                            repetition_number=repetition_number,
                        )
                    except Exception as error:
                        del in_progress[idx]  # removes failed stream
                        yield ChatCompletionSubscriptionError(
                            message="An unexpected error occurred",
                            repetition_number=repetition_number,
                        )
                        logger.exception(error)
                    else:
                        task = _create_task_with_timeout(
                            stream, timeout_in_seconds=timeout_in_seconds
                        )
                        in_progress[idx] = (repetition_number, stream, task)
        finally:
            await _cleanup_chat_completion_resources(
                in_progress=in_progress,
                not_started=not_started,
            )

    @strawberry.subscription(permission_classes=[IsNotReadOnly, IsNotViewer, IsLocked])  # type: ignore
    async def experiments_over_dataset(
        self, info: Info[Context, None], input: ExperimentsOverDatasetInput
    ) -> AsyncIterator[ChatCompletionSubscriptionPayload]:
        """
        Run every task over the dataset as its own experiment, in the background via
        ExperimentRunner, and stream all their payloads to the client.

        One ``ChatCompletionSubscriptionExperiment`` per task arrives first, in ``tasks``
        order; every payload carries the ``experimentId`` it belongs to.
        """
        async for payload in _stream_experiments_over_dataset(info, input):
            yield payload

    @strawberry.subscription(permission_classes=[IsNotReadOnly, IsNotViewer, IsLocked])  # type: ignore
    async def evaluator_preview(
        self, info: Info[Context, None], input: EvaluatorPreviewInput
    ) -> AsyncIterator[EvaluatorPreviewSubjectResult]:
        """
        Run one evaluator definition against each subject and stream a result per
        subject as it finishes. The stream ends once every subject has reported.
        Nothing is persisted.
        """
        async for result in stream_evaluator_preview(info.context, input):
            yield result


@dataclass(frozen=True)
class _DatasetRunTarget:
    """The dataset rows a run covers, resolved from the input's global ids."""

    dataset_id: int
    dataset_version_id: int
    split_ids: Optional[list[int]]
    example_ids: Optional[list[int]]


@dataclass(frozen=True)
class _ResolvedDecisionTask:
    """A decision task whose connection resolved and whose examples all make requests."""

    model_provider: ModelProvider
    model_name: str
    custom_provider_id: Optional[int]
    base_url: Optional[str]
    config: DecisionTaskConfig
    decision_version_id: Optional[int]

    def columns(self) -> dict[str, Any]:
        return {
            "model_provider": self.model_provider,
            "model_name": self.model_name,
            "custom_provider_id": self.custom_provider_id,
            "base_url": self.base_url,
            "config": self.config,
            "decision_version_id": self.decision_version_id,
        }


_MAX_REPORTED_EXAMPLE_ERRORS = 3


async def _resolve_decision_task(
    task: DecisionTaskInput,
    *,
    info: Info[Context, None],
    session: AsyncSession,
    revisions: Sequence[models.DatasetExampleRevision],
    credentials: Sequence[GenerativeCredentialInput],
) -> _ResolvedDecisionTask:
    """Check a decision task before any experiment exists.

    Resolving the client rejects a provider that is not permitted, has no key, or has an
    unusable endpoint. Building every example's request rejects a mapping that misses,
    questions that can't be read, or a state that breaks a rule, naming the examples.

    Raises:
        BadRequest: The task can't run as given.
        NotFound: The saved version it names doesn't exist.
    """
    config = task.to_config()
    decision_version_id = None
    if task.decision_version_id is not None:
        decision_version_id = from_global_id_with_expected_type(
            task.decision_version_id, "DecisionVersion"
        )
        if await session.get(models.DecisionVersion, decision_version_id) is None:
            raise NotFound(f"Decision version not found: {task.decision_version_id}")
    try:
        client = await task.connection.resolve_client(
            model_name=task.model_name,
            session=session,
            decrypt=info.context.decrypt,
            allowed_provider_names=info.context.allowed_provider_names,
            credentials=credentials,
        )
    except MissingProviderKeyError as error:
        raise error.to_playground_error() from error
    failures: list[str] = []
    for revision in revisions:
        try:
            build_example_request(
                config, input=revision.input, output=revision.output, metadata=revision.metadata_
            )
        except ValueError as error:
            failures.append(
                f"{GlobalID(DatasetExample.__name__, str(revision.dataset_example_id))}: {error}"
            )
    if failures:
        shown = "; ".join(failures[:_MAX_REPORTED_EXAMPLE_ERRORS])
        raise BadRequest(
            f"{len(failures)} of {len(revisions)} examples can't make a decision request. {shown}"
        )
    custom_provider_id = task.connection.custom_provider_id()
    if custom_provider_id is not None:
        provider = await session.get(models.GenerativeModelCustomProvider, custom_provider_id)
        if provider is not None:
            config = config.model_copy(update={"custom_provider_name": provider.name})
    return _ResolvedDecisionTask(
        model_provider=client.provider_key.to_model_provider(),
        model_name=task.model_name,
        custom_provider_id=custom_provider_id,
        base_url=None
        if custom_provider_id is not None
        else task.connection.built_in_provider().base_url,
        config=config,
        decision_version_id=decision_version_id,
    )


@dataclass(frozen=True)
class _ResolvedEvaluatorTask:
    """An evaluator task whose evaluator was built once to validate it and read its name."""

    definition: EvaluatorDefinition
    evaluator: BaseEvaluator
    name: Identifier


async def _stream_experiments_over_dataset(
    info: Info[Context, None],
    input: ExperimentsOverDatasetInput,
) -> AsyncIterator[ChatCompletionSubscriptionPayload]:
    """Create one experiment per task, start them all, and merge their payload streams."""
    credentials = input.credentials or ()

    async with info.context.db() as session:
        target = await _resolve_dataset_run_target(session, input)
        # Building the evaluators up front rejects a definition that cannot be built (missing
        # sandbox, a judge with no tools or no outputs) before any experiment row exists. The
        # runner rebuilds them from the frozen definition when it starts each experiment.
        resolved_evaluator_tasks = [
            await _resolve_evaluator_task(
                task.evaluator, info=info, session=session, credentials=credentials
            )
            if task.evaluator
            else None
            for task in input.tasks
        ]
        # A decision task is checked against every example before anything is stored:
        # the client must resolve, and each example must make a request.
        revisions: Sequence[models.DatasetExampleRevision] = (
            (
                await session.scalars(
                    get_dataset_example_revisions(
                        target.dataset_version_id,
                        dataset_id=target.dataset_id,
                        example_ids=target.example_ids,
                        split_ids=target.split_ids,
                    )
                )
            ).all()
            if any(task.decision for task in input.tasks)
            else ()
        )
        resolved_decision_tasks = [
            await _resolve_decision_task(
                task.decision,
                info=info,
                session=session,
                revisions=revisions,
                credentials=credentials,
            )
            if task.decision
            else None
            for task in input.tasks
        ]
        for task in input.tasks:
            if task.prompt:
                await _check_dataset_evaluators(
                    task.prompt.evaluators, info=info, session=session, credentials=credentials
                )
            elif task.decision:
                await _check_dataset_evaluators(
                    task.decision.evaluators, info=info, session=session, credentials=credentials
                )

    async with info.context.db() as session:
        experiments: list[models.Experiment] = []
        for task, resolved_evaluator_task, resolved_decision_task in zip(
            input.tasks, resolved_evaluator_tasks, resolved_decision_tasks
        ):
            project_name = generate_experiment_project_name()
            await _ensure_project(session, project_name)
            experiment = models.Experiment(
                dataset_id=target.dataset_id,
                dataset_version_id=target.dataset_version_id,
                name=input.experiment_name
                or _default_experiment_name(task, resolved_evaluator_task),
                description=input.experiment_description,
                repetitions=input.repetitions,
                metadata_=input.experiment_metadata or dict(),
                is_ephemeral=bool(input.create_ephemeral_experiment),
                project_name=project_name,
                user_id=info.context.user_id,
            )
            if target.split_ids:
                experiment.experiment_dataset_splits = [
                    models.ExperimentDatasetSplit(dataset_split_id=split_id)
                    for split_id in target.split_ids
                ]
            await insert_experiment_with_examples_snapshot(
                session, experiment, example_ids=target.example_ids
            )
            # The job rows inherit from ExperimentJob (polymorphic joined table
            # inheritance), so adding one inserts into both tables. claimed_at=NULL means
            # not running; start_experiment(experiment.id) claims it.
            if task.prompt:
                await _add_prompt_task(
                    session, experiment, task.prompt, max_concurrency=input.max_concurrency
                )
            elif task.decision:
                assert resolved_decision_task is not None
                session.add(
                    models.ExperimentDecisionTask(
                        id=experiment.id,
                        max_concurrency=input.max_concurrency,
                        **resolved_decision_task.columns(),
                    )
                )
                await _attach_dataset_evaluators(session, experiment, task.decision.evaluators)
            else:
                assert task.evaluator and resolved_evaluator_task is not None
                session.add(
                    models.ExperimentEvaluatorTask(
                        id=experiment.id,
                        max_concurrency=input.max_concurrency,
                        name=resolved_evaluator_task.name,
                        evaluator_kind=evaluator_kind_of(resolved_evaluator_task.definition),
                        definition=resolved_evaluator_task.definition,
                        input_mapping=task.evaluator.input_mapping.to_orm(),
                        output_configs=list(resolved_evaluator_task.evaluator.output_configs),
                    )
                )
            experiments.append(experiment)

    experiment_ids = [
        GlobalID(Experiment.__name__, str(experiment.id)) for experiment in experiments
    ]
    # === Yield the experiments immediately, in task order ===
    for experiment, experiment_id in zip(experiments, experiment_ids):
        yield ChatCompletionSubscriptionExperiment(
            experiment=to_gql_experiment(experiment),
            experiment_id=experiment_id,
        )

    # === Register with the daemon and stream results ===
    # Credentials are passed as ephemeral data (not stored in DB)
    runner = info.context.experiment_runner
    streams: list[tuple[GlobalID, PayloadStream]] = []
    send_stream, receive_stream = anyio.create_memory_object_stream[
        ChatCompletionSubscriptionPayload
    ](max_buffer_size=_EXPERIMENT_STREAM_BUFFER_SIZE * len(experiments))
    merge_task: Optional[asyncio.Task[None]] = None
    try:
        try:
            for experiment, experiment_id in zip(experiments, experiment_ids):
                _, experiment_stream = await runner.start_experiment(
                    experiment.id,
                    credentials=credentials,
                    subscribe=True,
                )
                streams.append((experiment_id, experiment_stream))
        except BaseException as error:
            # The run is all-or-nothing from the user's side: if a later task fails to
            # start, stop the ones already running rather than leave a partial run
            # going in the background that nothing is streaming.
            for experiment in experiments:
                await runner.stop_experiment(experiment.id)
            # Dataset evaluators were built before the experiments were created, so a
            # missing key here is the task's own model.
            if isinstance(error, MissingProviderKeyError):
                raise error.to_playground_error() from error
            raise
        merge_task = asyncio.create_task(_merge_experiment_streams(streams, send_stream))
        # Stream results until every experiment closes its stream (completion or stop)
        async for payload in receive_stream:
            yield payload
    finally:
        # Close the streams; the experiments continue in the background unless they are
        # ephemeral, in which case the user's disconnect ends them.
        if merge_task is not None:
            merge_task.cancel()
            await asyncio.gather(merge_task, return_exceptions=True)
        await receive_stream.aclose()
        for _, experiment_stream in streams:
            await experiment_stream.aclose()
        if input.create_ephemeral_experiment:
            for experiment in experiments:
                await runner.stop_experiment(experiment.id)


async def _merge_experiment_streams(
    streams: Sequence[tuple[GlobalID, PayloadStream]],
    send_stream: MemoryObjectSendStream[ChatCompletionSubscriptionPayload],
) -> None:
    """Forward every experiment's payloads into one stream, stamped with their experiment id.

    Runs as its own task because a task group cannot stay open across a generator's yields.
    The merged stream closes once every experiment's stream has closed.
    """
    async with send_stream:
        async with anyio.create_task_group() as task_group:
            for experiment_id, experiment_stream in streams:
                task_group.start_soon(
                    _forward_experiment_payloads,
                    experiment_id,
                    experiment_stream,
                    send_stream.clone(),
                )


async def _forward_experiment_payloads(
    experiment_id: GlobalID,
    experiment_stream: PayloadStream,
    send_stream: MemoryObjectSendStream[ChatCompletionSubscriptionPayload],
) -> None:
    async with send_stream:
        async for payload in experiment_stream:
            # The runner broadcasts one payload object to every subscriber, so stamp a
            # copy rather than writing to the shared instance.
            await send_stream.send(replace(payload, experiment_id=experiment_id))


async def _resolve_dataset_run_target(
    session: AsyncSession,
    input: ExperimentsOverDatasetInput,
) -> _DatasetRunTarget:
    dataset_id = from_global_id_with_expected_type(input.dataset_id, Dataset.__name__)
    version_id = (
        from_global_id_with_expected_type(
            global_id=input.dataset_version_id, expected_type_name=DatasetVersion.__name__
        )
        if input.dataset_version_id
        else None
    )

    # Validate dataset exists
    if (
        await session.scalar(select(models.Dataset).where(models.Dataset.id == dataset_id))
    ) is None:
        raise NotFound(f"Could not find dataset with ID {dataset_id}")

    # Resolve version ID
    if version_id is None:
        if (
            resolved_version_id := await session.scalar(
                select(models.DatasetVersion.id)
                .where(models.DatasetVersion.dataset_id == dataset_id)
                .order_by(models.DatasetVersion.id.desc())
                .limit(1)
            )
        ) is None:
            raise NotFound(f"No versions found for dataset with ID {dataset_id}")
    else:
        if (
            resolved_version_id := await session.scalar(
                select(models.DatasetVersion.id).where(
                    and_(
                        models.DatasetVersion.dataset_id == dataset_id,
                        models.DatasetVersion.id == version_id,
                    )
                )
            )
        ) is None:
            raise NotFound(f"Could not find dataset version with ID {version_id}")

    # Parse split IDs if provided
    resolved_split_ids: Optional[list[int]] = None
    if input.split_ids is not None and len(input.split_ids) > 0:
        resolved_split_ids = [
            from_global_id_with_expected_type(split_id, models.DatasetSplit.__name__)
            for split_id in input.split_ids
        ]

    # Parse example IDs if provided: a row's play button runs one example
    resolved_example_ids: Optional[list[int]] = None
    if input.example_ids is not None and len(input.example_ids) > 0:
        resolved_example_ids = [
            from_global_id_with_expected_type(example_id, DatasetExample.__name__)
            for example_id in input.example_ids
        ]

    # Validate at least one example exists (don't load all - daemon will paginate)
    example_count = await session.scalar(
        select(sa_func.count()).select_from(
            get_dataset_example_revisions(
                resolved_version_id,
                split_ids=resolved_split_ids,
                example_ids=resolved_example_ids,
            ).subquery()
        )
    )
    if not example_count:
        raise NotFound("No examples found for the given dataset and version")

    return _DatasetRunTarget(
        dataset_id=dataset_id,
        dataset_version_id=resolved_version_id,
        split_ids=resolved_split_ids,
        example_ids=resolved_example_ids,
    )


async def _resolve_evaluator_task(
    task: EvaluatorTaskInput,
    *,
    info: Info[Context, None],
    session: AsyncSession,
    credentials: Sequence[GenerativeCredentialInput],
) -> _ResolvedEvaluatorTask:
    # Pin what the experiment freezes: a stored evaluator's current version, not a
    # pointer its owner can edit while the experiment is paused.
    definition = await pin_evaluator_definition(task.evaluator.to_definition(), session=session)
    if task.source is not None:
        definition = await _with_task_source(definition, task.source, session=session)
    evaluator = await build_evaluator_from_definition(
        definition=definition,
        session=session,
        decrypt=info.context.decrypt,
        credentials=credentials,
        sandbox_runtime=info.context.sandbox_runtime,
    )
    try:
        name = Identifier.model_validate(evaluator.name)
    except ValidationError:
        raise BadRequest(
            f"Evaluator name '{evaluator.name}' must use lowercase letters, digits, hyphens "
            "and underscores, and start and end with a letter or digit"
        )
    return _ResolvedEvaluatorTask(definition=definition, evaluator=evaluator, name=name)


_SOURCE_EVALUATOR_TYPE_NAMES = {
    "LLM": "LLMEvaluator",
    "CODE": "CodeEvaluator",
    "DECISION": "DecisionEvaluator",
}


async def _with_task_source(
    definition: EvaluatorDefinition,
    task_source: EvaluatorTaskSourceInput,
    *,
    session: AsyncSession,
) -> EvaluatorDefinition:
    source = task_source.to_source()
    if source is None:
        return definition
    if isinstance(definition, BuiltInEvaluatorDefinition):
        raise BadRequest("A built-in evaluator task does not take a source")
    kind = evaluator_kind_of(definition)
    expected_type_name = _SOURCE_EVALUATOR_TYPE_NAMES[kind]
    if (
        task_source.evaluator_id is not None
        and task_source.evaluator_id.type_name != expected_type_name
    ):
        raise BadRequest(
            f"Expected a {expected_type_name} id for the source evaluator, "
            f"got {task_source.evaluator_id.type_name}: {task_source.evaluator_id}"
        )
    if source.prompt_version_id is not None and kind != "LLM":
        raise BadRequest("Only an LLM evaluator task's source takes a prompt version")
    if source.decision_version_id is not None and kind != "DECISION":
        raise BadRequest("Only a decision evaluator task's source takes a decision version")
    if source.dataset_evaluator_id is not None and source.project_evaluator_id is not None:
        raise BadRequest("A source takes a dataset evaluator or a project evaluator, not both")
    pinned = definition.source
    if pinned is not None:
        if source.evaluator_id not in (None, pinned.evaluator_id):
            raise BadRequest("The source evaluator is not the evaluator this task runs")
        if source.decision_version_id not in (None, pinned.decision_version_id):
            raise BadRequest("The source decision version is not the version this task runs")
        binding_evaluator_id = None
        if source.dataset_evaluator_id is not None:
            binding_evaluator_id = await session.scalar(
                select(models.DatasetEvaluators.evaluator_id).where(
                    models.DatasetEvaluators.id == source.dataset_evaluator_id
                )
            )
        elif source.project_evaluator_id is not None:
            binding_evaluator_id = await session.scalar(
                select(models.ProjectEvaluator.evaluator_id).where(
                    models.ProjectEvaluator.id == source.project_evaluator_id
                )
            )
        if binding_evaluator_id not in (None, pinned.evaluator_id):
            raise BadRequest("The source binding is for a different evaluator than this task runs")
        source = pinned.model_copy(
            update={
                "dataset_evaluator_id": source.dataset_evaluator_id,
                "project_evaluator_id": source.project_evaluator_id,
            }
        )
    return definition.model_copy(update={"source": source})


async def _ensure_project(session: AsyncSession, project_name: str) -> None:
    project_id = await session.scalar(
        select(models.Project.id).where(
            models.Project.name == project_name,
            models.Project.deleted_at.is_(None),
        )
    )
    if project_id is None:
        await session.execute(
            insert(models.Project).values(
                name=project_name,
                description="Traces from experiment runs",
            )
        )


async def _add_prompt_task(
    session: AsyncSession,
    experiment: models.Experiment,
    task: PromptTaskInput,
    *,
    max_concurrency: int,
) -> None:
    """Freeze the prompt in an ExperimentPromptTask row and attach its dataset evaluators."""
    try:
        prompt_version: models.PromptVersion = task.prompt_version.to_orm_prompt_version()
    except ValidationError as error:
        raise BadRequest(str(error))
    # Connection JSON is mutually exclusive with custom_provider_id (DB constraint).
    # If custom provider is set, connection overrides are ignored.
    task_connection = (
        None
        if prompt_version.custom_provider_id is not None
        else to_connection_config(
            model_provider=prompt_version.model_provider,
            connection_config_input=task.connection_config,
        )
    )
    prompt_version_id = (
        from_global_id_with_expected_type(task.prompt_version_id, "PromptVersion")
        if task.prompt_version_id
        else None
    )
    session.add(
        models.ExperimentPromptTask(
            id=experiment.id,
            max_concurrency=max_concurrency,
            prompt_version_id=prompt_version_id,
            model_provider=prompt_version.model_provider,
            model_name=prompt_version.model_name,
            custom_provider_id=prompt_version.custom_provider_id,
            template_type=prompt_version.template_type,
            template_format=prompt_version.template_format,
            template=prompt_version.template,
            tools=prompt_version.tools,
            response_format=prompt_version.response_format,
            invocation_parameters=prompt_version.invocation_parameters,
            connection=task_connection,
            playground_config=PlaygroundConfig(
                template_variables_path=task.template_variables_path,
                appended_messages_path=task.appended_messages_path,
            ),
            stream_model_output=task.stream_model_output,
        )
    )
    await _attach_dataset_evaluators(session, experiment, task.evaluators)


async def _check_dataset_evaluators(
    evaluators: Sequence[PlaygroundEvaluatorInput],
    *,
    info: Info[Context, None],
    session: AsyncSession,
    credentials: Sequence[GenerativeCredentialInput],
) -> None:
    """Build each dataset evaluator a task attaches, so one that can't run is refused, by
    name, before any experiment row exists. The runner builds them again when it starts.

    Raises:
        BadRequest: An evaluator can't be built; the message starts with its name.
        NotFound: An evaluator doesn't exist.
    """
    for evaluator_input in evaluators:
        dataset_evaluator_id = from_global_id_with_expected_type(
            evaluator_input.id, "DatasetEvaluator"
        )
        try:
            await get_evaluators(
                dataset_evaluator_ids=[dataset_evaluator_id],
                session=session,
                decrypt=info.context.decrypt,
                credentials=credentials,
                sandbox_runtime=info.context.sandbox_runtime,
            )
        except BadRequest as error:
            binding = await session.get(models.DatasetEvaluators, dataset_evaluator_id)
            assert binding is not None
            raise BadRequest(f'Evaluator "{binding.name.root}": {error}') from error


async def _attach_dataset_evaluators(
    session: AsyncSession,
    experiment: models.Experiment,
    evaluators: Sequence[PlaygroundEvaluatorInput],
) -> None:
    """Attach the dataset evaluators that judge a prompt or decision task's runs."""
    if not evaluators:
        return
    requested_ids = [
        (
            evaluator_input.id,
            from_global_id_with_expected_type(evaluator_input.id, "DatasetEvaluator"),
        )
        for evaluator_input in evaluators
    ]
    live_ids = set(
        await session.scalars(
            select(models.DatasetEvaluators.id).where(
                models.DatasetEvaluators.id.in_([row_id for _, row_id in requested_ids]),
                models.DatasetEvaluators.dataset_id == experiment.dataset_id,
                models.DatasetEvaluators.deleted_at.is_(None),
            )
        )
    )
    for global_id, row_id in requested_ids:
        if row_id not in live_ids:
            raise NotFound(f"DatasetEvaluator with ID '{global_id}' not found")
        session.add(
            models.ExperimentDatasetEvaluator(
                experiment_id=experiment.id,
                dataset_evaluator_id=row_id,
            )
        )


def _default_experiment_name(
    task: ExperimentTaskInput,
    resolved_evaluator_task: Optional[_ResolvedEvaluatorTask],
) -> str:
    if task.prompt:
        return _default_playground_experiment_name(task.prompt.prompt_name)
    if task.decision:
        return f"playground-experiment decision:{task.decision.model_name}"
    assert resolved_evaluator_task is not None
    return f"playground-experiment evaluator:{resolved_evaluator_task.name}"


def _create_task_with_timeout(
    iterable: AsyncIterator[GenericType],
    timeout_in_seconds: int = DEFAULT_PLAYGROUND_TIMEOUT_SECONDS,
) -> asyncio.Task[GenericType]:
    return asyncio.create_task(
        _wait_for(
            _as_coroutine(iterable),
            timeout=timeout_in_seconds,
            timeout_message="Playground task timed out",
        )
    )


async def _wait_for(
    coro: Coroutine[None, None, GenericType],
    timeout: float,
    timeout_message: Optional[str] = None,
) -> GenericType:
    """
    A function that imitates asyncio.wait_for, but allows the task to be
    cancelled with a custom message.
    """
    task = asyncio.create_task(coro)
    try:
        done, pending = await asyncio.wait([task], timeout=timeout)
    except asyncio.CancelledError:
        # asyncio.wait does not cancel the awaited task when this coroutine
        # is cancelled, so cancel it here. Otherwise the task keeps running
        # and holds the async generator it is iterating, and a later
        # aclose() on that generator fails with "asynchronous generator is
        # already running".
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        raise
    assert len(done) + len(pending) == 1
    if done:
        task = done.pop()
        return task.result()
    task = pending.pop()
    task.cancel(msg=timeout_message)
    try:
        return await task
    except asyncio.CancelledError:
        raise asyncio.TimeoutError()


async def _as_coroutine(iterable: AsyncIterator[GenericType]) -> GenericType:
    return await iterable.__anext__()


def _default_playground_experiment_name(prompt_name: Optional[Identifier] = None) -> str:
    name = "playground-experiment"
    if prompt_name:
        name = f"{name} prompt:{prompt_name}"
    return name


LLM_INPUT_MESSAGES = SpanAttributes.LLM_INPUT_MESSAGES
LLM_OUTPUT_MESSAGES = SpanAttributes.LLM_OUTPUT_MESSAGES
