import asyncio
import zlib
from collections.abc import Sequence
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Annotated, Literal, Optional, Union

import sqlalchemy as sa
import strawberry
from strawberry import UNSET
from strawberry.relay import Connection, GlobalID, Node, NodeID
from strawberry.scalars import JSON
from strawberry.types import Info
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.db.models import DEFAULT_EVALUATION_DELAY_SECONDS, MINIMUM_EVALUATION_DELAY_SECONDS
from phoenix.db.types.annotation_configs import (
    CategoricalOutputConfig,
    ContinuousOutputConfig,
    FreeformOutputConfig,
    OptimizationDirection,
    OutputConfigType,
    as_output_configs,
)
from phoenix.db.types.decision_evaluators import adapt_scoring_config
from phoenix.db.types.identifier import Identifier
from phoenix.server.api.context import Context
from phoenix.server.api.dataloaders.annotation_summaries import Key as AnnotationSummaryKey
from phoenix.server.api.dataloaders.project_evaluator_latest_outcomes import (
    ProjectEvaluatorLatestOutcomes,
)
from phoenix.server.api.dataloaders.project_evaluator_run_counts import ProjectEvaluatorRunCounts
from phoenix.server.api.exceptions import BadRequest, NotFound
from phoenix.server.api.input_types.TimeBinConfig import TimeBinConfig, TimeBucketSpec
from phoenix.server.api.input_types.TimeRange import TimeRange
from phoenix.server.api.types.AnnotationConfig import (
    CategoricalAnnotationConfig,
    CategoricalAnnotationValue,
    ContinuousAnnotationConfig,
    FreeformAnnotationConfig,
)
from phoenix.server.api.types.AnnotationSummary import AnnotationSummary
from phoenix.server.api.types.CostBreakdown import CostBreakdown
from phoenix.server.api.types.DecisionScoringConfig import DecisionScoringConfig
from phoenix.server.api.types.EvaluationActivity import (
    EVALUATION_ACTIVITY_RETENTION_NOTE,
    EvaluationLag,
    to_gql_evaluation_lag,
)
from phoenix.server.api.types.EvaluatorDistribution import (
    EvaluatorDistribution,
    resolve_evaluator_distribution,
)
from phoenix.server.api.types.LabelFraction import LabelFraction
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.pagination import (
    ConnectionArgs,
    CursorString,
    connection_from_list,
)
from phoenix.server.api.types.SandboxConfig import Language
from phoenix.server.api.types.SpanCostSummary import SpanCostSummary
from phoenix.server.evaluators.input_descriptions import (
    described_code_input_schema,
    described_llm_input_schema,
)
from phoenix.server.evaluators.results.annotations import result_annotation
from phoenix.server.evaluators.runtime.base import (
    dataset_binding_annotation_names,
    result_annotation_names,
)
from phoenix.server.evaluators.runtime.builtin import (
    BuiltInEvaluator as BuiltInEvaluatorClass,
)
from phoenix.server.evaluators.runtime.builtin import get_builtin_evaluator_by_key
from phoenix.server.evaluators.schemas import (
    infer_input_schema_from_decision,
)
from phoenix.server.online_eval.current_queue import (
    DEGRADED_QUEUE_WAIT,
    MAX_QUEUE_COUNT,
    ProjectEvaluatorQueue,
)
from phoenix.server.online_eval.evaluator_load import EVALUATION_LOAD_WINDOW
from phoenix.server.online_eval.evaluator_status import project_evaluator_run_status

if TYPE_CHECKING:
    from .Dataset import Dataset
    from .Decision import DecisionVersion, DecisionVersionTag
    from .Project import Project
    from .Prompt import Prompt
    from .PromptVersion import PromptVersion
    from .PromptVersionTag import PromptVersionTag
    from .SandboxConfig import SandboxConfig
    from .User import User

PROJECT_EVALUATOR_SCHEDULING_DESCRIPTION = (
    "SPAN evaluators run on matching sampled spans. TRACE and SESSION evaluators decide "
    "once per trace or session, at the first quiet period after the evaluation delay: the "
    "filter applies first, then deterministic sampling, and admitted work is queued. A "
    "filter non-match or sampling miss is permanently declined for that evaluator "
    "configuration; later activity does not reopen the decision. A filter is written in the "
    "filter language of the target it selects. The evaluation delay applies to TRACE and "
    "SESSION evaluators and is rejected for SPAN. The target is fixed at creation."
)

PROJECT_EVALUATOR_TRACING_ENABLED_DESCRIPTION = (
    "Whether each evaluation writes a trace to the project evaluator's trace project. A trace "
    "records the evaluator's inputs, outputs, latency, and token cost. With tracing off, "
    "evaluations still write their annotations but no trace: that saves storage, but the "
    "evaluator's cost and evaluation time are no longer measured. Changing it applies to "
    "evaluations that start afterwards and does not re-evaluate anything."
)


@strawberry.enum
class EvaluatorKind(Enum):
    LLM = "LLM"
    CODE = "CODE"
    BUILTIN = "BUILTIN"
    DECISION = "DECISION"


@strawberry.enum
class EvaluationTarget(Enum):
    SPAN = "SPAN"
    TRACE = "TRACE"
    SESSION = "SESSION"


_DEGRADED_QUEUE_WAIT_MINUTES = int(DEGRADED_QUEUE_WAIT.total_seconds() // 60)
_EVALUATION_LOAD_WINDOW_MINUTES = int(EVALUATION_LOAD_WINDOW.total_seconds() // 60)


@strawberry.enum(
    description=(
        "The state of a project evaluator's scheduled work: whether its evaluation runs are "
        "completing. It reflects only this evaluator's own evaluations, not the shared "
        "queue's status, and says nothing about what those runs scored."
    )
)
class ProjectEvaluatorRunStatus(Enum):
    NEVER_RUN = strawberry.enum_value(
        "NEVER_RUN",
        description="No evaluation on record has completed or is waiting to run.",
    )
    STARTING = strawberry.enum_value(
        "STARTING",
        description="Evaluations are waiting to run and none has completed yet.",
    )
    HEALTHY = strawberry.enum_value(
        "HEALTHY",
        description="Evaluation runs are completing and writing annotations.",
    )
    ERROR = strawberry.enum_value(
        "ERROR",
        description=(
            "The most recent evaluation run failed and will not be retried, or it is a CODE "
            "evaluator whose sandbox config was removed, or whose sandbox config or provider "
            "is turned off, so no new evaluations are scheduled."
        ),
    )
    DEGRADED = strawberry.enum_value(
        "DEGRADED",
        description=(
            "This evaluator's oldest evaluation waiting to run, including ones awaiting a "
            f"retry, has waited over {_DEGRADED_QUEUE_WAIT_MINUTES} minutes."
        ),
    )
    DISABLED = strawberry.enum_value(
        "DISABLED",
        description="Turned off. No new evaluations are scheduled.",
    )


@strawberry.type(
    description=(
        "The state of a project evaluator's scheduled work, derived from the evaluation "
        "records that still exist. A record is deleted with the span, trace, or session it "
        "evaluated, and a finished span record can be deleted once it is older than the "
        "online evaluation retention period. It describes whether runs are completing, "
        "not what they scored."
    )
)
class ProjectEvaluatorRunSummary:
    status: ProjectEvaluatorRunStatus = strawberry.field(
        description=(
            "From this evaluator's own evaluations only; the shared queue's status does not "
            "affect it. DISABLED when turned off. Otherwise ERROR when the newest completed "
            "run was given up on or its sandbox is unavailable, DEGRADED when its oldest "
            "evaluation waiting to run, "
            "including ones awaiting a retry, has waited over "
            f"{_DEGRADED_QUEUE_WAIT_MINUTES} minutes, HEALTHY when the newest completed run "
            "produced an annotation, STARTING when work is waiting but none has completed, "
            "NEVER_RUN otherwise."
        )
    )
    last_run_at: Optional[datetime] = strawberry.field(
        description="When this evaluator last finished an evaluation, or null if it never has."
    )
    queued_count: int = strawberry.field(
        description=(
            "Evaluations queued or running, including ones awaiting a retry. Counts stop at "
            f"{MAX_QUEUE_COUNT:,}."
        )
    )
    running_count: int = strawberry.field(
        description=(
            "This evaluator's evaluations running now. Clearing the queue removes the queued "
            "evaluations that are not running."
        )
    )
    oldest_waiting_or_retrying_at: Optional[datetime] = strawberry.field(
        description=(
            "When this evaluator's longest-waiting evaluation, including ones awaiting a "
            "retry, was queued, or null if none is waiting. Running evaluations are not waiting."
        )
    )
    project_evaluator_id: strawberry.Private[int]

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "True when the status is NEVER_RUN and everything that arrived since its settings "
            "last changed was outside its filter or not sampled."
        )
    )
    async def all_arrivals_declined(self, info: Info[Context, None]) -> bool:
        if self.status != ProjectEvaluatorRunStatus.NEVER_RUN:
            return False
        return await info.context.data_loaders.project_evaluator_all_arrivals_declined.load(
            self.project_evaluator_id
        )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="Evaluations that produced an annotation."
    )
    async def evaluated_count(self, info: Info[Context, None]) -> int:
        return (await self._counts(info)).evaluated

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="Evaluations that were given up on."
    )
    async def failed_count(self, info: Info[Context, None]) -> int:
        return (await self._counts(info)).failed

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Evaluations removed from the queue before they ran, because a user cleared them "
            "or the evaluator was disabled when their turn came. They are not failures and do "
            "not affect the status."
        )
    )
    async def cleared_count(self, info: Info[Context, None]) -> int:
        return (await self._counts(info)).cleared

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="The most recent evaluation error, or null if none was recorded."
    )
    async def last_error(self, info: Info[Context, None]) -> Optional[str]:
        return (await self._counts(info)).last_error

    async def _counts(self, info: Info[Context, None]) -> ProjectEvaluatorRunCounts:
        return await info.context.data_loaders.project_evaluator_run_counts.load(
            (self.project_evaluator_id, None, None)
        )


def _project_evaluator_run_summary(
    *,
    project_evaluator_id: int,
    enabled: bool,
    outcomes: ProjectEvaluatorLatestOutcomes,
    queued: ProjectEvaluatorQueue,
    blocked: bool,
) -> ProjectEvaluatorRunSummary:
    last_evaluated_at, last_failed_at = outcomes.last_evaluated_at, outcomes.last_failed_at
    status = project_evaluator_run_status(
        enabled=enabled,
        blocked=blocked,
        last_evaluated_at=last_evaluated_at,
        last_failed_at=last_failed_at,
        queued=queued,
        now=datetime.now(timezone.utc),
    )
    return ProjectEvaluatorRunSummary(
        status=ProjectEvaluatorRunStatus(status),
        last_run_at=max(filter(None, (last_evaluated_at, last_failed_at)), default=None),
        queued_count=queued.queued_count,
        running_count=queued.running_count,
        oldest_waiting_or_retrying_at=queued.oldest_waiting_or_retrying_at,
        project_evaluator_id=project_evaluator_id,
    )


@strawberry.type(
    description=(
        "How much of the server's evaluation time a project evaluator used over the last "
        f"{_EVALUATION_LOAD_WINDOW_MINUTES} minutes."
    )
)
class ProjectEvaluatorEvaluationLoad:
    evaluation_count: int = strawberry.field(
        description=(
            f"Evaluations started in the last {_EVALUATION_LOAD_WINDOW_MINUTES} minutes that "
            "wrote a trace."
        )
    )
    mean_evaluation_seconds: Optional[float] = strawberry.field(
        description=(
            "Mean seconds an evaluation took, over those started in the last "
            f"{_EVALUATION_LOAD_WINDOW_MINUTES} minutes, or null if none started or this "
            "evaluator's tracing is off."
        )
    )
    share_of_evaluation_time: Optional[float] = strawberry.field(
        description=(
            "Share, from 0 to 1, of the time every project evaluator on the server spent "
            f"evaluating over the last {_EVALUATION_LOAD_WINDOW_MINUTES} minutes. They share "
            "one concurrency limit. Null if none evaluated, or if this evaluator's tracing is "
            "off: evaluation time is measured from evaluator traces."
        )
    )
    excludes_untraced_evaluators: bool = strawberry.field(
        description=(
            "Whether an enabled project evaluator on the server has tracing off. Its "
            "evaluation time is not measured, so every share is then of traced evaluation "
            "time only."
        )
    )


@strawberry.type
class ProjectEvaluatorFailureSummary:
    """How often a project evaluator's runs were given up on within a time range."""

    failed_count: int = strawberry.field(description="Evaluations given up on within the range.")
    evaluated_count: int = strawberry.field(
        description="Evaluations that produced an annotation within the range."
    )
    last_failed_at: Optional[datetime] = strawberry.field(
        description="When the newest failure in the range was given up on, or null if none was."
    )
    last_error: Optional[str] = strawberry.field(
        description="The error of the newest failure in the range, or null if none was recorded."
    )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="Share of completed evaluations that failed, or null if none completed."
    )
    def failure_rate(self) -> Optional[float]:
        completed = self.failed_count + self.evaluated_count
        return self.failed_count / completed if completed else None


@strawberry.type
class EvaluatorInputMapping:
    literal_mapping: JSON
    """Direct key-value mappings to evaluator inputs."""
    path_mapping: JSON
    """JSONPath expressions to extract values from the evaluation context."""


BuiltInEvaluatorOutputConfig: TypeAlias = Annotated[
    Union[CategoricalAnnotationConfig, ContinuousAnnotationConfig, FreeformAnnotationConfig],
    strawberry.union("BuiltInEvaluatorOutputConfig"),
]


@strawberry.type
class EvaluatorResultAnnotation:
    """An annotation an evaluator binding writes, with the output config that describes it."""

    name: str
    """The name the annotation is stored under."""
    output_config: BuiltInEvaluatorOutputConfig


@strawberry.interface
class Evaluator(Node):
    id: NodeID[int]

    @strawberry.field
    async def name(self) -> Identifier:
        raise NotImplementedError

    @strawberry.field
    async def description(self) -> Optional[str]:
        raise NotImplementedError

    @strawberry.field
    async def metadata(self) -> JSON:
        raise NotImplementedError

    @strawberry.field
    async def kind(self) -> EvaluatorKind:
        raise NotImplementedError

    @strawberry.field
    async def created_at(self) -> datetime:
        raise NotImplementedError

    @strawberry.field
    async def updated_at(self) -> datetime:
        raise NotImplementedError

    @strawberry.field
    async def is_builtin(self) -> bool:
        return self.id < 0

    @strawberry.field
    async def output_configs(
        self,
        info: Info[Context, None],
    ) -> list[BuiltInEvaluatorOutputConfig]:
        # Every concrete evaluator declares the annotations it writes. Exposing
        # that on the interface lets callers select it once instead of repeating
        # the selection for each implementing type.
        raise NotImplementedError

    @strawberry.field
    async def datasets(
        self,
        info: Info[Context, None],
        first: Optional[int] = 50,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[Annotated["Dataset", strawberry.lazy(".Dataset")]]:
        args = ConnectionArgs(first=first, after=after if isinstance(after, CursorString) else None)
        dataset_records = await info.context.data_loaders.datasets_by_evaluator.load(self.id)
        from .Dataset import Dataset

        return connection_from_list([Dataset(id=d.id, db_record=d) for d in dataset_records], args)

    @strawberry.field
    async def projects(
        self,
        info: Info[Context, None],
        first: Optional[int] = 50,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[Annotated["Project", strawberry.lazy(".Project")]]:
        args = ConnectionArgs(first=first, after=after if isinstance(after, CursorString) else None)
        project_records = await info.context.data_loaders.projects_by_evaluator.load(self.id)
        from .Project import Project

        return connection_from_list(
            [Project(id=project.id, db_record=project) for project in project_records], args
        )

    @strawberry.field
    async def dataset_evaluators(
        self,
        info: Info[Context, None],
    ) -> list["DatasetEvaluator"]:
        dataset_evaluator_records = (
            await info.context.data_loaders.dataset_evaluators_by_evaluator.load(self.id)
        )
        return [DatasetEvaluator(id=de.id, db_record=de) for de in dataset_evaluator_records]


@strawberry.type
class CodeEvaluatorVersion(Node):
    id_attr: NodeID[int]
    code_evaluator_id: strawberry.Private[int]
    user_id: strawberry.Private[Optional[int]]
    source_code: str
    created_at: datetime
    cached_sequence_number: strawberry.Private[Optional[int]] = None

    @strawberry.field
    async def input_schema(
        self,
        info: Info[Context, None],
    ) -> JSON:
        return await _infer_code_evaluator_input_schema(
            info=info,
            code_evaluator_id=self.code_evaluator_id,
            source_code=self.source_code,
        )

    @strawberry.field
    async def previous_version(self, info: Info[Context, None]) -> Optional["CodeEvaluatorVersion"]:
        async with info.context.db.read() as session:
            stmt = (
                sa.select(models.CodeEvaluatorVersion)
                .where(models.CodeEvaluatorVersion.code_evaluator_id == self.code_evaluator_id)
                .where(models.CodeEvaluatorVersion.id < self.id_attr)
                .order_by(models.CodeEvaluatorVersion.id.desc())
                .limit(1)
            )
            previous_version = await session.scalar(stmt)
            if previous_version is not None:
                return to_gql_code_evaluator_version(previous_version)
            return None

    @strawberry.field
    async def sequence_number(
        self,
        info: Info[Context, None],
    ) -> int:
        if self.cached_sequence_number is None:
            sequence_number = (
                await info.context.data_loaders.code_evaluator_version_sequence_number.load(
                    self.id_attr
                )
            )
            if sequence_number is None:
                raise ValueError(f"invalid code evaluator version: id={self.id_attr}")
            self.cached_sequence_number = sequence_number
        return self.cached_sequence_number

    @strawberry.field
    async def user(self) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        if self.user_id is None:
            return None
        from .User import User

        return User(id=self.user_id)


async def _infer_code_evaluator_input_schema(
    *,
    info: Info[Context, None],
    code_evaluator_id: int,
    source_code: str,
) -> JSON:
    language_value = await info.context.data_loaders.code_evaluator_fields.load(
        (code_evaluator_id, models.CodeEvaluator.language)
    )
    stored_input_schema = await info.context.data_loaders.code_evaluator_fields.load(
        (code_evaluator_id, models.CodeEvaluator.input_schema)
    )
    return JSON(described_code_input_schema(language_value, source_code, stored_input_schema))


def to_gql_code_evaluator_version(
    version: models.CodeEvaluatorVersion, sequence_number: Optional[int] = None
) -> CodeEvaluatorVersion:
    return CodeEvaluatorVersion(
        id_attr=version.id,
        code_evaluator_id=version.code_evaluator_id,
        user_id=version.user_id,
        source_code=version.source_code,
        created_at=version.created_at,
        cached_sequence_number=sequence_number,
    )


@strawberry.type
class CodeEvaluator(Evaluator, Node):
    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.CodeEvaluator]] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("Evaluator ID mismatch")

    @strawberry.field
    async def sandbox_config(
        self,
        info: Info[Context, None],
    ) -> Optional[Annotated["SandboxConfig", strawberry.lazy(".SandboxConfig")]]:
        if self.db_record:
            sandbox_config_id = self.db_record.sandbox_config_id
        else:
            sandbox_config_id = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.sandbox_config_id),
            )
        if sandbox_config_id is None:
            return None
        from .SandboxConfig import SandboxConfig as GQLSandboxConfig

        async with info.context.db.read() as session:
            sc = await session.get(models.SandboxConfig, sandbox_config_id)
        if sc is None:
            return None
        return GQLSandboxConfig(id=sc.id, db_record=sc)

    @strawberry.field
    async def input_mapping(
        self,
        info: Info[Context, None],
    ) -> EvaluatorInputMapping:
        if self.db_record:
            val = self.db_record.input_mapping
        else:
            val = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.input_mapping),
            )
        return EvaluatorInputMapping(
            literal_mapping=JSON(val.literal_mapping),
            path_mapping=JSON(val.path_mapping),
        )

    @strawberry.field
    async def output_configs(
        self,
        info: Info[Context, None],
    ) -> list[BuiltInEvaluatorOutputConfig]:
        if self.db_record:
            configs = self.db_record.output_configs
        else:
            configs = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.output_configs),
            )
        return [
            _to_gql_output_config(
                config=config,
                annotation_name=config.name,
                id_prefix="CodeEvaluator",
                evaluator_id=self.id,
            )
            for config in as_output_configs(configs)
        ]

    @strawberry.field
    async def current_version(
        self,
        info: Info[Context, None],
    ) -> Optional[CodeEvaluatorVersion]:
        current_version = await info.context.data_loaders.latest_code_evaluator_versions.load(
            self.id
        )
        if current_version is None:
            return None
        return to_gql_code_evaluator_version(current_version)

    @strawberry.field
    async def version(
        self,
        info: Info[Context, None],
        version_id: GlobalID,
    ) -> Optional[CodeEvaluatorVersion]:
        rowid = from_global_id_with_expected_type(version_id, CodeEvaluatorVersion.__name__)
        async with info.context.db.read() as session:
            version = await session.scalar(
                sa.select(models.CodeEvaluatorVersion).where(
                    models.CodeEvaluatorVersion.id == rowid,
                    models.CodeEvaluatorVersion.code_evaluator_id == self.id,
                )
            )
        if version is None:
            return None
        return to_gql_code_evaluator_version(version)

    @strawberry.field
    async def version_count(
        self,
        info: Info[Context, None],
    ) -> int:
        return await info.context.data_loaders.code_evaluator_version_count.load(self.id)

    @strawberry.field
    async def versions(
        self,
        info: Info[Context, None],
        first: Optional[int] = 50,
        last: Optional[int] = UNSET,
        after: Optional[CursorString] = UNSET,
        before: Optional[CursorString] = UNSET,
    ) -> Connection[CodeEvaluatorVersion]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
            last=last,
            before=before if isinstance(before, CursorString) else None,
        )
        row_number = (
            sa.func.row_number().over(order_by=models.CodeEvaluatorVersion.id).label("row_number")
        )
        stmt = (
            sa.select(models.CodeEvaluatorVersion, row_number)
            .where(models.CodeEvaluatorVersion.code_evaluator_id == self.id)
            .order_by(models.CodeEvaluatorVersion.id.desc())
        )
        async with info.context.db.read() as session:
            data = [
                to_gql_code_evaluator_version(version, sequence_number)
                async for version, sequence_number in await session.stream(stmt)
            ]
        return connection_from_list(data=data, args=args)

    @strawberry.field
    async def name(
        self,
        info: Info[Context, None],
    ) -> Identifier:
        if self.db_record:
            val = self.db_record.name
        else:
            val = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.name),
            )
        return Identifier(val.root if val else "")

    @strawberry.field
    async def description(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        if self.db_record:
            val = self.db_record.description
        else:
            val = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.description),
            )
        return val

    @strawberry.field
    async def metadata(
        self,
        info: Info[Context, None],
    ) -> JSON:
        if self.db_record:
            val = self.db_record.metadata_
        else:
            val = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.metadata_),
            )
        return JSON(val)

    @strawberry.field
    async def kind(
        self,
        info: Info[Context, None],
    ) -> EvaluatorKind:
        return EvaluatorKind.CODE

    @strawberry.field
    async def created_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        if self.db_record:
            val = self.db_record.created_at
        else:
            val = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.created_at),
            )
        return val

    @strawberry.field
    async def updated_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        if self.db_record:
            val = self.db_record.updated_at
        else:
            val = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.CodeEvaluator.updated_at),
            )
        return val

    @strawberry.field
    async def input_schema(
        self,
        info: Info[Context, None],
    ) -> Optional[JSON]:
        current_version = await info.context.data_loaders.latest_code_evaluator_versions.load(
            self.id
        )
        if current_version is None:
            return None
        return await _infer_code_evaluator_input_schema(
            info=info,
            code_evaluator_id=self.id,
            source_code=current_version.source_code,
        )

    @strawberry.field
    async def source_code(
        self,
        info: Info[Context, None],
    ) -> str:
        current_version = await info.context.data_loaders.latest_code_evaluator_versions.load(
            self.id
        )
        if current_version is None:
            return ""
        return current_version.source_code

    @strawberry.field
    async def language(
        self,
        info: Info[Context, None],
    ) -> Language:
        """The execution language for this code evaluator (e.g. 'PYTHON')."""
        if self.db_record:
            return Language(self.db_record.language)
        language = await info.context.data_loaders.code_evaluator_fields.load(
            (self.id, models.CodeEvaluator.language),
        )
        return Language(language)

    @strawberry.field
    async def user(
        self, info: Info[Context, None]
    ) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        if self.db_record:
            user_id = self.db_record.user_id
        else:
            user_id = await info.context.data_loaders.code_evaluator_fields.load(
                (self.id, models.Evaluator.user_id),
            )
        if user_id is None:
            return None
        from .User import User

        return User(id=user_id)


@strawberry.type
class DecisionEvaluator(Evaluator, Node):
    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.DecisionEvaluator]] = None

    async def _record(self, info: Info[Context, None]) -> models.DecisionEvaluator:
        if self.db_record is None:
            record = await info.context.data_loaders.evaluator_by_id.load(self.id)
            if not isinstance(record, models.DecisionEvaluator):
                raise NotFound("Decision evaluator not found")
            self.db_record = record
        return self.db_record

    @strawberry.field
    async def name(self, info: Info[Context, None]) -> Identifier:
        return Identifier((await self._record(info)).name.root)

    @strawberry.field
    async def description(self, info: Info[Context, None]) -> Optional[str]:
        return (await self._record(info)).description

    @strawberry.field
    async def metadata(self, info: Info[Context, None]) -> JSON:
        return JSON((await self._record(info)).metadata_)

    @strawberry.field
    async def kind(self) -> EvaluatorKind:
        return EvaluatorKind.DECISION

    @strawberry.field
    async def created_at(self, info: Info[Context, None]) -> datetime:
        return (await self._record(info)).created_at

    @strawberry.field
    async def updated_at(self, info: Info[Context, None]) -> datetime:
        return (await self._record(info)).updated_at

    @strawberry.field
    async def user(
        self, info: Info[Context, None]
    ) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        from .User import User

        user_id = (await self._record(info)).user_id
        return User(id=user_id) if user_id is not None else None

    @strawberry.field
    async def input_schema(self, info: Info[Context, None]) -> JSON:
        version = (await self._record(info)).selected_version
        return JSON(
            infer_input_schema_from_decision(
                template_format=version.template_format,
                state=version.state,
                questions=version.questions,
            )
        )

    @strawberry.field
    async def scoring_config(self, info: Info[Context, None]) -> DecisionScoringConfig:
        record = await self._record(info)
        questions = record.selected_version.questions
        return DecisionScoringConfig.from_orm(
            adapt_scoring_config(questions, record.scoring_config), questions
        )

    @strawberry.field
    async def decision_version(
        self, info: Info[Context, None]
    ) -> Annotated["DecisionVersion", strawberry.lazy(".Decision")]:
        from .Decision import DecisionVersion

        version = (await self._record(info)).selected_version
        return DecisionVersion(id=version.id, db_record=version)

    @strawberry.field(
        description="The tag this evaluator runs through; null when it runs the latest version."
    )  # type: ignore[untyped-decorator]
    async def decision_version_tag(
        self, info: Info[Context, None]
    ) -> Optional[Annotated["DecisionVersionTag", strawberry.lazy(".Decision")]]:
        tag_id = (await self._record(info)).decision_version_tag_id
        if tag_id is None:
            return None
        from .Decision import DecisionVersionTag

        return DecisionVersionTag(id=tag_id)

    @strawberry.field
    async def output_configs(self, info: Info[Context, None]) -> list[BuiltInEvaluatorOutputConfig]:
        return [
            _to_gql_output_config(
                config, config.name, id_prefix="DecisionEvaluator", evaluator_id=self.id
            )
            for config in (await self._record(info)).output_configs
        ]


@strawberry.type
class LLMEvaluator(Evaluator, Node):
    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.LLMEvaluator]] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("Evaluator ID mismatch")

    @strawberry.field
    async def name(
        self,
        info: Info[Context, None],
    ) -> Identifier:
        if self.db_record:
            val = self.db_record.name
        else:
            val = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.name),
            )
        return Identifier(val.root if val else "")

    @strawberry.field
    async def description(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        if self.db_record:
            val = self.db_record.description
        else:
            val = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.description),
            )
        return val

    @strawberry.field
    async def metadata(
        self,
        info: Info[Context, None],
    ) -> JSON:
        if self.db_record:
            val = self.db_record.metadata_
        else:
            val = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.metadata_),
            )
        return JSON(val)

    @strawberry.field
    async def kind(
        self,
        info: Info[Context, None],
    ) -> EvaluatorKind:
        if self.db_record:
            val = self.db_record.kind
        else:
            val = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.kind),
            )
        return EvaluatorKind(val)

    @strawberry.field
    async def output_configs(
        self,
        info: Info[Context, None],
    ) -> list[BuiltInEvaluatorOutputConfig]:
        if self.db_record:
            configs = self.db_record.output_configs
        else:
            configs = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.output_configs),
            )
        return [
            _to_gql_output_config(
                config=config,
                annotation_name=config.name,
                id_prefix="Evaluator",
                evaluator_id=self.id,
            )
            for config in configs
            if isinstance(
                config, (CategoricalOutputConfig, ContinuousOutputConfig, FreeformOutputConfig)
            )
        ]

    @strawberry.field
    async def created_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        if self.db_record:
            val = self.db_record.created_at
        else:
            val = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.created_at),
            )
        return val

    @strawberry.field
    async def updated_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        if self.db_record:
            val = self.db_record.updated_at
        else:
            val = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.updated_at),
            )
        return val

    @strawberry.field
    async def prompt(
        self, info: Info[Context, None]
    ) -> Annotated["Prompt", strawberry.lazy(".Prompt")]:
        if self.db_record:
            prompt_id = self.db_record.prompt_id
        else:
            prompt_id = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.prompt_id),
            )
        from .Prompt import Prompt

        return Prompt(id=prompt_id)

    @strawberry.field
    async def prompt_version_tag(
        self, info: Info[Context, None]
    ) -> Optional[Annotated["PromptVersionTag", strawberry.lazy(".PromptVersionTag")]]:
        if self.db_record:
            prompt_version_tag_id = self.db_record.prompt_version_tag_id
        else:
            prompt_version_tag_id = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.prompt_version_tag_id),
            )
        if prompt_version_tag_id is None:
            return None
        from .PromptVersionTag import PromptVersionTag

        return PromptVersionTag(id=prompt_version_tag_id)

    @strawberry.field
    async def input_schema(
        self,
        info: Info[Context, None],
    ) -> JSON:
        prompt_version = await self._get_prompt_version(info)
        if self.db_record:
            stored_input_schema = self.db_record.input_schema
        else:
            stored_input_schema = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.input_schema),
            )
        schema = described_llm_input_schema(prompt_version, stored_input_schema)
        if schema is None:
            raise BadRequest("The evaluator's prompt template could not be parsed")
        return JSON(schema)

    @strawberry.field
    async def user(
        self, info: Info[Context, None]
    ) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        if self.db_record:
            user_id = self.db_record.user_id
        else:
            user_id = await info.context.data_loaders.llm_evaluator_fields.load(
                (self.id, models.LLMEvaluator.user_id),
            )
        if user_id is None:
            return None
        from .User import User

        return User(id=user_id)

    @strawberry.field
    async def prompt_version(
        self,
        info: Info[Context, None],
    ) -> Annotated["PromptVersion", strawberry.lazy(".PromptVersion")]:
        prompt_version = await self._get_prompt_version(info)
        from .PromptVersion import to_gql_prompt_version

        return to_gql_prompt_version(prompt_version)

    async def _get_prompt_version(
        self,
        info: Info[Context, None],
    ) -> models.PromptVersion:
        prompt_version_id = (
            await info.context.data_loaders.llm_evaluator_selected_prompt_version_ids.load(self.id)
        )
        prompt_version = (
            await info.context.data_loaders.prompt_versions.load(prompt_version_id)
            if prompt_version_id is not None
            else None
        )
        if prompt_version is None:
            raise NotFound(f"Prompt version not found for evaluator {self.id}")
        return prompt_version


@strawberry.type
class BuiltInEvaluator(Evaluator, Node):
    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.BuiltinEvaluator]] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("Evaluator ID mismatch")

    async def _get_db_record(self, info: Info[Context, None]) -> models.BuiltinEvaluator:
        """Helper to fetch the builtin evaluator record from DB, with caching."""
        if self.db_record is not None:
            return self.db_record
        async with info.context.db.read() as session:
            builtin = await session.get(models.BuiltinEvaluator, self.id)
            if builtin is None:
                raise NotFound(f"Built-in evaluator not found: {self.id}")
            return builtin

    async def _get_evaluator_class(self, info: Info[Context, None]) -> type[BuiltInEvaluatorClass]:
        """Helper to fetch builtin evaluator class from DB key."""
        record = await self._get_db_record(info)
        evaluator_class = get_builtin_evaluator_by_key(record.key)
        if evaluator_class is None:
            raise NotFound(f"Built-in evaluator class not found for key: {record.key}")
        return evaluator_class

    @strawberry.field
    async def name(
        self,
        info: Info[Context, None],
    ) -> Identifier:
        evaluator_class = await self._get_evaluator_class(info)
        return Identifier(evaluator_class.name)

    @strawberry.field
    async def description(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        evaluator_class = await self._get_evaluator_class(info)
        return evaluator_class.description

    @strawberry.field
    async def metadata(
        self,
        info: Info[Context, None],
    ) -> JSON:
        evaluator_class = await self._get_evaluator_class(info)
        return JSON(evaluator_class.metadata)

    @strawberry.field
    async def kind(
        self,
        info: Info[Context, None],
    ) -> EvaluatorKind:
        return EvaluatorKind.BUILTIN

    @strawberry.field
    async def created_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        builtin = await self._get_db_record(info)
        return builtin.created_at

    @strawberry.field
    async def updated_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        builtin = await self._get_db_record(info)
        return builtin.synced_at

    @strawberry.field
    async def input_schema(
        self,
        info: Info[Context, None],
    ) -> Optional[JSON]:
        evaluator_class = await self._get_evaluator_class(info)
        return JSON(evaluator_class().input_schema)

    @strawberry.field
    async def user(
        self, info: Info[Context, None]
    ) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        return None

    @strawberry.field
    async def output_configs(
        self,
        info: Info[Context, None],
    ) -> list["BuiltInEvaluatorOutputConfig"]:
        evaluator_class = await self._get_evaluator_class(info)
        base_configs = evaluator_class().output_configs
        return [
            _to_gql_output_config(
                config,
                config.name,
                id_prefix="BuiltInEvaluator",
                evaluator_id=self.id,
            )
            for config in base_configs
            if isinstance(
                config, (CategoricalOutputConfig, ContinuousOutputConfig, FreeformOutputConfig)
            )
        ]


def _generate_output_config_id(id_prefix: str, evaluator_id: int, config_name: str) -> int:
    """
    Generate a stable negative ID for evaluator output configs.

    The id_prefix ensures different contexts (e.g., "Evaluator" vs "DatasetEvaluator")
    produce distinct IDs even when referencing the same underlying evaluator_id.
    The config_name ensures uniqueness across multiple output configs on the same evaluator.
    """
    return -abs(zlib.crc32(f"{id_prefix}:{evaluator_id}:{config_name}".encode("utf-8")))


def _to_gql_categorical_annotation_config(
    config: CategoricalOutputConfig,
    annotation_name: str,
    id_prefix: str,
    evaluator_id: int,
) -> CategoricalAnnotationConfig:
    values = [
        CategoricalAnnotationValue(
            label=val.label,
            score=val.score,
        )
        for val in config.values
    ]
    return CategoricalAnnotationConfig(
        id_attr=_generate_output_config_id(id_prefix, evaluator_id, annotation_name),
        name=annotation_name,
        annotation_type=config.type,
        optimization_direction=config.optimization_direction,
        description=config.description,
        values=values,
    )


def _to_gql_continuous_annotation_config(
    config: ContinuousOutputConfig,
    annotation_name: str,
    id_prefix: str,
    evaluator_id: int,
) -> ContinuousAnnotationConfig:
    return ContinuousAnnotationConfig(
        id_attr=_generate_output_config_id(id_prefix, evaluator_id, annotation_name),
        name=annotation_name,
        annotation_type=config.type,
        optimization_direction=config.optimization_direction,
        description=config.description,
        lower_bound=config.lower_bound,
        upper_bound=config.upper_bound,
    )


def _to_gql_freeform_annotation_config(
    config: FreeformOutputConfig,
    annotation_name: str,
    id_prefix: str,
    evaluator_id: int,
) -> FreeformAnnotationConfig:
    return FreeformAnnotationConfig(
        id_attr=_generate_output_config_id(id_prefix, evaluator_id, annotation_name),
        name=annotation_name,
        annotation_type=config.type,
        description=config.description,
        optimization_direction=config.optimization_direction or OptimizationDirection.NONE,
        threshold=(config.thresholds[0] if config.thresholds else None),
        lower_bound=config.lower_bound,
        upper_bound=config.upper_bound,
    )


def _to_gql_output_config(
    config: OutputConfigType,
    annotation_name: str,
    id_prefix: str,
    evaluator_id: int,
) -> BuiltInEvaluatorOutputConfig:
    if isinstance(config, CategoricalOutputConfig):
        return _to_gql_categorical_annotation_config(
            config, annotation_name, id_prefix, evaluator_id
        )
    elif isinstance(config, FreeformOutputConfig):
        return _to_gql_freeform_annotation_config(config, annotation_name, id_prefix, evaluator_id)
    else:
        return _to_gql_continuous_annotation_config(
            config, annotation_name, id_prefix, evaluator_id
        )


def to_gql_evaluator(evaluator: models.Evaluator) -> Evaluator:
    if isinstance(evaluator, models.DecisionEvaluator):
        return DecisionEvaluator(id=evaluator.id, db_record=evaluator)
    if isinstance(evaluator, models.LLMEvaluator):
        return LLMEvaluator(id=evaluator.id, db_record=evaluator)
    if isinstance(evaluator, models.CodeEvaluator):
        return CodeEvaluator(id=evaluator.id, db_record=evaluator)
    if isinstance(evaluator, models.BuiltinEvaluator):
        return BuiltInEvaluator(id=evaluator.id, db_record=evaluator)
    raise ValueError(f"Unknown evaluator type: {type(evaluator)}")


@strawberry.type
class DatasetEvaluator(Node):
    """
    Represents an evaluator assigned to a dataset.
    """

    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.DatasetEvaluators]] = None

    @strawberry.field
    async def name(
        self,
        info: Info[Context, None],
    ) -> Identifier:
        record = await self._get_record(info)
        return Identifier(record.name.root)

    @strawberry.field
    async def created_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        record = await self._get_record(info)
        return record.created_at

    @strawberry.field
    async def updated_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        record = await self._get_record(info)
        return record.updated_at

    @strawberry.field
    async def dataset(
        self,
        info: Info[Context, None],
    ) -> Annotated["Dataset", strawberry.lazy(".Dataset")]:
        if self.db_record:
            dataset_id = self.db_record.dataset_id
        else:
            dataset_id = await info.context.data_loaders.dataset_evaluator_fields.load(
                (self.id, models.DatasetEvaluators.dataset_id),
            )
        if dataset_id is None:
            raise NotFound(f"Dataset not found for DatasetEvaluator: {self.id}")
        from .Dataset import Dataset

        return Dataset(id=dataset_id)

    @strawberry.field
    async def evaluator(
        self,
        info: Info[Context, None],
    ) -> Evaluator:
        record = await self._get_record(info)
        if record.evaluator_id is None:
            raise NotFound(f"Evaluator not found: {record.evaluator_id}")
        evaluator = await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
        if evaluator is None:
            raise NotFound(f"Evaluator not found: {record.evaluator_id}")
        return to_gql_evaluator(evaluator)

    @strawberry.field
    async def description(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        """
        Returns the effective description for this dataset evaluator.
        If an override is set on the dataset evaluator, returns that.
        Otherwise, returns the base evaluator's description.
        """
        record = await self._get_record(info)
        if record.description is not None:
            return record.description
        if record.evaluator_id is None:
            return None
        evaluator = await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
        if evaluator is None:
            return None
        if isinstance(evaluator, models.BuiltinEvaluator):
            builtin = get_builtin_evaluator_by_key(evaluator.key)
            return builtin.description if builtin else None
        return evaluator.description

    @strawberry.field
    async def output_configs(
        self,
        info: Info[Context, None],
    ) -> list[BuiltInEvaluatorOutputConfig]:
        """
        Returns the effective output_configs for this dataset evaluator.
        If an override is set, returns that. Otherwise, falls back to the base evaluator's configs.
        """
        record = await self._get_record(info)
        configs_list = _binding_output_configs(
            record=record, evaluator=await self._get_evaluator(info, record)
        )
        return [
            _to_gql_output_config(
                config,
                config.name,
                id_prefix="DatasetEvaluator",
                evaluator_id=self.id,
            )
            for config in configs_list
            if isinstance(
                config, (CategoricalOutputConfig, ContinuousOutputConfig, FreeformOutputConfig)
            )
        ]

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "The annotations this evaluator writes, in output config order, each with the "
            "name it is stored under and the output config that describes it. Empty when "
            "the binding has no output configs."
        )
    )
    async def result_annotations(
        self, info: Info[Context, None]
    ) -> list[EvaluatorResultAnnotation]:
        record = await self._get_record(info)
        evaluator = await self._get_evaluator(info, record)
        output_configs = _binding_output_configs(record=record, evaluator=evaluator)
        return _to_gql_result_annotations(
            names=dataset_binding_annotation_names(
                binding_name=record.name.root,
                output_configs=output_configs,
                is_decision_evaluator=isinstance(evaluator, models.DecisionEvaluator),
            ),
            output_configs=output_configs,
            id_prefix="DatasetEvaluator",
            evaluator_id=self.id,
        )

    @strawberry.field
    async def input_mapping(
        self,
        info: Info[Context, None],
    ) -> EvaluatorInputMapping:
        record = await self._get_record(info)
        input_mapping = record.input_mapping
        return EvaluatorInputMapping(
            literal_mapping=JSON(input_mapping.literal_mapping),
            path_mapping=JSON(input_mapping.path_mapping),
        )

    @strawberry.field
    async def user(
        self, info: Info[Context, None]
    ) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        if self.db_record:
            user_id = self.db_record.user_id
        else:
            user_id = await info.context.data_loaders.dataset_evaluator_fields.load(
                (self.id, models.DatasetEvaluators.user_id),
            )
        if user_id is None:
            return None
        from .User import User

        return User(id=user_id)

    @strawberry.field
    async def project(
        self, info: Info[Context, None]
    ) -> Annotated["Project", strawberry.lazy(".Project")]:
        record = await self._get_record(info)
        from .Project import Project

        return Project(id=record.project_id)

    async def _get_record(self, info: Info[Context, None]) -> models.DatasetEvaluators:
        if self.db_record is not None:
            return self.db_record
        record = await info.context.data_loaders.dataset_evaluators_by_id.load(self.id)
        if record is None:
            raise NotFound(f"DatasetEvaluator not found: {self.id}")
        self.db_record = record
        return record

    async def _get_evaluator(
        self, info: Info[Context, None], record: models.DatasetEvaluators
    ) -> Optional[models.Evaluator]:
        if record.evaluator_id is None:
            return None
        return await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)


def _to_gql_result_annotations(
    *,
    names: Sequence[str],
    output_configs: Sequence[OutputConfigType],
    id_prefix: str,
    evaluator_id: int,
) -> list[EvaluatorResultAnnotation]:
    """Pairs each stored annotation name with its output config.

    Returns nothing when there are no output configs, even though the evaluator then
    writes one annotation under its own name.
    """
    return [
        EvaluatorResultAnnotation(
            name=name,
            output_config=_to_gql_output_config(
                config, config.name, id_prefix=id_prefix, evaluator_id=evaluator_id
            ),
        )
        for name, config in zip(names, output_configs)
    ]


def _binding_output_configs(
    *, record: models.DatasetEvaluators, evaluator: Optional[models.Evaluator]
) -> list[OutputConfigType]:
    """The binding's own output configs, or its evaluator's when it stores none."""
    if record.output_configs is not None:
        return list(record.output_configs)
    return _evaluator_output_configs(evaluator)


def _evaluator_output_configs(evaluator: Optional[models.Evaluator]) -> list[OutputConfigType]:
    """The output configs a dataset binding inherits when it stores none of its own."""
    if isinstance(evaluator, (models.DecisionEvaluator, models.LLMEvaluator)):
        return list(evaluator.output_configs)
    if isinstance(evaluator, models.CodeEvaluator):
        return list(as_output_configs(evaluator.output_configs))
    if isinstance(evaluator, models.BuiltinEvaluator):
        builtin = get_builtin_evaluator_by_key(evaluator.key)
        return list(builtin().output_configs) if builtin else []
    return []


@strawberry.type
class EvaluatorScoreSeriesBin:
    """One time bin of an evaluator annotation's mean score and label distribution."""

    timestamp: datetime
    mean_score: Optional[float]
    count: int = strawberry.field(
        description=(
            "How many scored spans, traces, or sessions the bin's mean averages over; "
            "the weight to use when merging adjacent bins. Zero for an empty bin."
        )
    )
    label_fractions: list[LabelFraction] = strawberry.field(
        description=(
            "Each label's share of the bin's resultCount spans, traces, or sessions, "
            "weighting each one equally however many annotations it holds, in label order. "
            "Shares of entities that carry only a score are left out, so the fractions can "
            "sum to less than one. Empty for an empty bin."
        )
    )
    result_count: int = strawberry.field(
        description=(
            "How many spans, traces, or sessions carry a score or a label in the bin; "
            "the denominator of labelFractions and the weight to use when merging "
            "adjacent bins' fractions. Zero for an empty bin."
        )
    )


@strawberry.type
class EvaluatorAnnotationScoreMetrics:
    """Score aggregates for one annotation a project evaluator writes."""

    annotation_name: str
    summary: Optional[AnnotationSummary] = strawberry.field(
        description="Aggregates over the requested time range, or null when the range holds none."
    )
    series: list[EvaluatorScoreSeriesBin] = strawberry.field(
        description=(
            "Mean score per time bin across the requested time range. Bins follow the "
            "project metrics convention: spans and traces bucket by their trace's start "
            "time, sessions by their own."
        )
    )
    previous_summary_key: strawberry.Private[AnnotationSummaryKey]

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Aggregates over the previous window, for change-over-time comparisons: "
            "previousTimeRange when given, otherwise the equal-length window immediately "
            "before the requested time range."
        )
    )
    async def previous_summary(self, info: Info[Context, None]) -> Optional[AnnotationSummary]:
        return await info.context.data_loaders.annotation_summaries.load(self.previous_summary_key)


# Kinds whose evaluations call a model, so their traces carry model cost. Code and
# built-in evaluators write traces too, but with no model spans.
_COSTED_EVALUATOR_KINDS: frozenset[models.EvaluatorKind] = frozenset({"LLM", "DECISION"})

_ANNOTATION_KIND_BY_TARGET: dict[str, Literal["span", "trace", "session"]] = {
    "SPAN": "span",
    "TRACE": "trace",
    "SESSION": "session",
}


@strawberry.type
class ProjectEvaluator(Node):
    """An evaluator and its project-specific online evaluation policy."""

    id: NodeID[int]
    db_record: strawberry.Private[Optional[models.ProjectEvaluator]] = None

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "The annotations this evaluator writes, in output config order, each with the "
            "name it is stored under and the output config that describes it. Empty when "
            "the evaluator has no output configs."
        )
    )
    async def result_annotations(
        self, info: Info[Context, None]
    ) -> list[EvaluatorResultAnnotation]:
        record = await self._get_record(info)
        evaluator = (
            await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
            if record.evaluator_id is not None
            else None
        )
        output_configs = as_output_configs(getattr(evaluator, "output_configs", None))
        return _to_gql_result_annotations(
            names=result_annotation_names(record.name.root, output_configs),
            output_configs=output_configs,
            id_prefix="ProjectEvaluator",
            evaluator_id=self.id,
        )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="The project whose spans this evaluator evaluates."
    )
    async def project(
        self, info: Info[Context, None]
    ) -> Annotated["Project", strawberry.lazy(".Project")]:
        record = await self._get_record(info)
        from .Project import Project

        return Project(id=record.project_id)

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "The project holding the traces this evaluator produces when it runs. Each "
            "evaluator traces into its own dedicated project, created with the evaluator. "
            "Evaluations that run while tracing is off write no trace here."
        )
    )
    async def trace_project(
        self, info: Info[Context, None]
    ) -> Annotated["Project", strawberry.lazy(".Project")]:
        record = await self._get_record(info)
        from .Project import Project

        return Project(id=record.trace_project_id)

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Model cost of this evaluator's traced evaluations in the time range, read from "
            "its trace project. Null when the cost is not measured: the evaluator makes no "
            "model calls (code and built-in evaluators), or tracing is off."
        )
    )
    async def cost_summary(
        self, info: Info[Context, None], time_range: Optional[TimeRange] = UNSET
    ) -> Optional[SpanCostSummary]:
        trace_project_id = await self._cost_trace_project_id(info)
        if trace_project_id is None:
            return None
        summary = await info.context.data_loaders.span_cost_summary_by_project.load(
            (trace_project_id, time_range or None, None, None)
        )
        return SpanCostSummary(
            prompt=CostBreakdown(tokens=summary.prompt.tokens, cost=summary.prompt.cost),
            completion=CostBreakdown(
                tokens=summary.completion.tokens, cost=summary.completion.cost
            ),
            total=CostBreakdown(tokens=summary.total.tokens, cost=summary.total.cost),
        )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Number of this evaluator's evaluations in the time range that wrote a trace, the "
            "denominator of its average cost. Null whenever costSummary is null."
        )
    )
    async def traced_evaluation_count(
        self, info: Info[Context, None], time_range: Optional[TimeRange] = UNSET
    ) -> Optional[int]:
        trace_project_id = await self._cost_trace_project_id(info)
        if trace_project_id is None:
            return None
        return await info.context.data_loaders.record_counts.load(
            ("trace", trace_project_id, time_range or None, None, None)
        )

    async def _cost_trace_project_id(self, info: Info[Context, None]) -> Optional[int]:
        """
        The trace project to measure cost from, or None when the cost is not measured,
        so callers skip the trace and span cost scans. A tracing-off evaluator may still
        have traces from before tracing was turned off; they cover only part of the
        range, so they are not reported as its cost.
        """
        record = await self._get_record(info)
        if not record.tracing_enabled or record.evaluator_id is None:
            return None
        evaluator = await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
        if evaluator is None or evaluator.kind not in _COSTED_EVALUATOR_KINDS:
            return None
        return record.trace_project_id

    @strawberry.field
    async def evaluator(self, info: Info[Context, None]) -> Evaluator:
        record = await self._get_record(info)
        if record.evaluator_id is None:
            project_evaluator_id = GlobalID(ProjectEvaluator.__name__, str(self.id))
            raise NotFound(f"Evaluator not found for project evaluator: {project_evaluator_id}")
        evaluator = await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
        if evaluator is None:
            project_evaluator_id = GlobalID(ProjectEvaluator.__name__, str(self.id))
            raise NotFound(f"Evaluator not found for project evaluator: {project_evaluator_id}")
        return to_gql_evaluator(evaluator)

    @strawberry.field
    async def name(self, info: Info[Context, None]) -> Identifier:
        record = await self._get_record(info)
        return Identifier(record.name.root)

    @strawberry.field
    async def filter_condition(self, info: Info[Context, None]) -> str:
        return (await self._get_record(info)).filter_condition

    @strawberry.field
    async def sampling_rate(self, info: Info[Context, None]) -> float:
        return (await self._get_record(info)).sampling_rate

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=PROJECT_EVALUATOR_SCHEDULING_DESCRIPTION
    )
    async def evaluation_target(self, info: Info[Context, None]) -> EvaluationTarget:
        record = await self._get_record(info)
        return EvaluationTarget(record.evaluation_target)

    @strawberry.field
    async def run_summary(self, info: Info[Context, None]) -> ProjectEvaluatorRunSummary:
        record = await self._get_record(info)
        loaders = info.context.data_loaders
        outcomes, queued, blocked = await asyncio.gather(
            loaders.project_evaluator_latest_outcomes.load(self.id),
            loaders.project_evaluator_queues.load(self.id),
            loaders.project_evaluator_blocked.load(self.id),
        )
        return _project_evaluator_run_summary(
            project_evaluator_id=self.id,
            enabled=record.enabled,
            outcomes=outcomes,
            queued=queued,
            blocked=blocked,
        )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "This evaluator's evaluation rate, mean evaluation time, and share of the server's "
            f"evaluation time over the last {_EVALUATION_LOAD_WINDOW_MINUTES} minutes. It is "
            "read from evaluator traces, so it counts only evaluations that wrote one: an "
            "evaluator with tracing off has no mean or share."
        )
    )
    async def evaluation_load(self, info: Info[Context, None]) -> ProjectEvaluatorEvaluationLoad:
        load = await info.context.data_loaders.project_evaluator_evaluation_loads.load(self.id)
        return ProjectEvaluatorEvaluationLoad(
            evaluation_count=load.evaluation_count,
            mean_evaluation_seconds=load.mean_evaluation_seconds,
            share_of_evaluation_time=load.share_of_evaluation_time,
            excludes_untraced_evaluators=load.excludes_untraced_evaluators,
        )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Failures and completions within the time range, placed in time by when each "
            "evaluation finished or was given up on. Finished span evaluations can be deleted "
            "once they are older than the online evaluation retention period, so for span "
            "evaluators a longer range may count less than it covers."
        )
    )
    async def failure_summary(
        self, info: Info[Context, None], time_range: TimeRange
    ) -> ProjectEvaluatorFailureSummary:
        counts = await info.context.data_loaders.project_evaluator_run_counts.load(
            (self.id, time_range.start, time_range.end)
        )
        return ProjectEvaluatorFailureSummary(
            failed_count=counts.failed,
            evaluated_count=counts.evaluated,
            last_failed_at=counts.last_failed_at,
            last_error=counts.last_error,
        )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Lag of this evaluator's evaluations completed in the range, or in the last hour "
            "without one; null if none completed. " + EVALUATION_ACTIVITY_RETENTION_NOTE
        )
    )
    async def lag(
        self, info: Info[Context, None], time_range: Optional[TimeRange] = UNSET
    ) -> Optional[EvaluationLag]:
        lag = await info.context.data_loaders.project_evaluator_lags.load(
            (
                self.id,
                time_range.start if time_range else None,
                time_range.end if time_range else None,
            )
        )
        return to_gql_evaluation_lag(lag)

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Distribution of one of this evaluator's outputs over all annotated targets in range: "
            "the output written under annotationName, or the primary output when it is omitted. "
            "Spans and traces filter on trace start time; sessions on session start time. "
            "Uses the latest annotation per target and name across annotation identifiers."
        )
    )
    async def distribution(
        self,
        info: Info[Context, None],
        time_range: TimeRange,
        annotation_name: Optional[str] = None,
    ) -> EvaluatorDistribution:
        if time_range.start is None:
            raise BadRequest("Start time is required")
        record = await self._get_record(info)
        evaluator = (
            await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
            if record.evaluator_id is not None
            else None
        )
        annotation_name, config = result_annotation(record, evaluator, annotation_name)
        return await resolve_evaluator_distribution(
            db=info.context.db,
            project_rowid=record.project_id,
            evaluation_target=record.evaluation_target,
            annotation_name=annotation_name,
            config=config,
            time_range=time_range,
        )

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Score aggregates for each annotation this evaluator writes on the evaluated "
            "project: totals over the requested time range, totals over the previous "
            "window, and a binned mean-score series. An open-ended time range means "
            '"up to now" and requires an explicit previousTimeRange, since an open '
            "window has no duration to mirror backward; a closed range derives the "
            "previous window as the equal-length range before it when previousTimeRange "
            "is omitted. Loading is batched across the project's evaluators, so "
            "requesting this for a page of evaluators costs a fixed number of queries."
        )
    )
    async def annotation_score_metrics(
        self,
        info: Info[Context, None],
        time_range: TimeRange,
        time_bin_config: Optional[TimeBinConfig] = UNSET,
        previous_time_range: Optional[TimeRange] = UNSET,
    ) -> list[EvaluatorAnnotationScoreMetrics]:
        if time_range.start is None:
            raise BadRequest("time_range must have a start")
        window_start, window_end = time_range.start, time_range.end
        record = await self._get_record(info)
        kind = _ANNOTATION_KIND_BY_TARGET.get(record.evaluation_target)
        if kind is None or record.evaluator_id is None:
            return []
        evaluator = await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
        output_configs = as_output_configs(getattr(evaluator, "output_configs", None))
        annotation_names = result_annotation_names(record.name.root, output_configs)
        time_bins = TimeBucketSpec.from_config(time_bin_config)
        if isinstance(previous_time_range, TimeRange):
            if previous_time_range.start is None or previous_time_range.end is None:
                raise BadRequest("previous_time_range must have both a start and an end")
            previous_window = previous_time_range
        elif window_end is not None:
            previous_window = TimeRange(
                start=window_start - (window_end - window_start),
                end=window_start,
            )
        else:
            # An open-ended window carries no duration to mirror backward, so
            # the caller must say what "the previous window" means.
            raise BadRequest("previous_time_range is required when time_range has no end")
        loaders = info.context.data_loaders
        project_rowid = record.project_id

        async def load_metrics(annotation_name: str) -> EvaluatorAnnotationScoreMetrics:
            summary, bins_by_bucket = await loaders.annotation_score_metrics.load(
                (kind, project_rowid, (window_start, window_end), time_bins, annotation_name)
            )
            series = [
                EvaluatorScoreSeriesBin(
                    timestamp=timestamp,
                    mean_score=series_bin.mean_score if series_bin is not None else None,
                    count=series_bin.scored_entity_count if series_bin is not None else 0,
                    label_fractions=[
                        LabelFraction(label=label, fraction=fraction)
                        for label, fraction in (
                            series_bin.label_fractions if series_bin is not None else ()
                        )
                    ],
                    result_count=series_bin.result_entity_count if series_bin is not None else 0,
                )
                for timestamp in time_bins.timestamps(
                    window_start,
                    # An open end means "up to now"; the loader's cached bins
                    # stay valid while the axis keeps growing between writes.
                    window_end if window_end is not None else datetime.now(timezone.utc),
                )
                for series_bin in (bins_by_bucket.get(timestamp),)
            ]
            return EvaluatorAnnotationScoreMetrics(
                annotation_name=annotation_name,
                summary=summary,
                series=series,
                previous_summary_key=(
                    kind,
                    project_rowid,
                    previous_window,
                    None,
                    None,
                    annotation_name,
                ),
            )

        return list(await asyncio.gather(*map(load_metrics, annotation_names)))

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Seconds a trace or session must stay quiet before evaluation is scheduled. Values "
            f"must be at least {MINIMUM_EVALUATION_DELAY_SECONDS} seconds. When no value is "
            "provided, TRACE and SESSION evaluators store the default of "
            f"{DEFAULT_EVALUATION_DELAY_SECONDS} seconds. A trace or session is evaluated only "
            "once, and later "
            "activity does not schedule another evaluation. The delay applies to TRACE and "
            "SESSION targets; SPAN evaluators store 0 because spans are evaluated as they "
            "arrive, and an explicit delay is rejected for them."
        )
    )
    async def evaluation_delay_seconds(self, info: Info[Context, None]) -> int:
        return (await self._get_record(info)).evaluation_delay_seconds

    @strawberry.field
    async def input_mapping(self, info: Info[Context, None]) -> EvaluatorInputMapping:
        record = await self._get_record(info)
        input_mapping = record.input_mapping
        if input_mapping is None and record.evaluator_id is not None:
            evaluator = await info.context.data_loaders.evaluator_by_id.load(record.evaluator_id)
            if isinstance(evaluator, models.CodeEvaluator):
                input_mapping = evaluator.input_mapping
        if input_mapping is None:
            return EvaluatorInputMapping(literal_mapping=JSON({}), path_mapping=JSON({}))
        return EvaluatorInputMapping(
            literal_mapping=JSON(input_mapping.literal_mapping),
            path_mapping=JSON(input_mapping.path_mapping),
        )

    @strawberry.field
    async def enabled(self, info: Info[Context, None]) -> bool:
        return (await self._get_record(info)).enabled

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=PROJECT_EVALUATOR_TRACING_ENABLED_DESCRIPTION
    )
    async def tracing_enabled(self, info: Info[Context, None]) -> bool:
        return (await self._get_record(info)).tracing_enabled

    @strawberry.field
    async def created_at(self, info: Info[Context, None]) -> datetime:
        return (await self._get_record(info)).created_at

    @strawberry.field
    async def updated_at(self, info: Info[Context, None]) -> datetime:
        return (await self._get_record(info)).updated_at

    async def _get_record(self, info: Info[Context, None]) -> models.ProjectEvaluator:
        if self.db_record is not None:
            return self.db_record
        record = await info.context.data_loaders.project_evaluator_by_id.load(self.id)
        if record is None:
            project_evaluator_id = GlobalID(ProjectEvaluator.__name__, str(self.id))
            raise NotFound(f"ProjectEvaluator not found: {project_evaluator_id}")
        self.db_record = record
        return record
