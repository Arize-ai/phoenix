from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Annotated, Optional

import strawberry
from strawberry.types import Info

from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers.selections import is_field_selected
from phoenix.server.api.input_types.TimeBinConfig import TimeBinConfig, TimeBucketSpec
from phoenix.server.api.input_types.TimeRange import TimeRange
from phoenix.server.online_eval import evaluation_activity

if TYPE_CHECKING:
    from .Evaluator import ProjectEvaluator
    from .Project import Project

EVALUATION_ACTIVITY_RETENTION_NOTE = (
    "Finished span evaluations are deleted once older than the online evaluation retention "
    "period, so a range reaching past it counts less than it covers."
)


@strawberry.enum(description="What server-wide evaluation activity is grouped by.")
class EvaluationActivityGrouping(Enum):
    PROJECT = "project"
    PROJECT_EVALUATOR = "project_evaluator"


@strawberry.type(description="Seconds from an evaluation being queued to its result.")
class EvaluationLag:
    p50_seconds: float = strawberry.field(description="Median lag, in seconds.")
    p95_seconds: float = strawberry.field(description="95th percentile lag, in seconds.")
    p99_seconds: float = strawberry.field(description="99th percentile lag, in seconds.")


def to_gql_evaluation_lag(
    lag: Optional[evaluation_activity.EvaluationLag],
) -> Optional[EvaluationLag]:
    if lag is None:
        return None
    return EvaluationLag(
        p50_seconds=lag.p50_seconds,
        p95_seconds=lag.p95_seconds,
        p99_seconds=lag.p99_seconds,
    )


def _project(project_id: int) -> "Project":
    from .Project import Project

    return Project(id=project_id)


def _project_evaluator(project_evaluator_id: Optional[int]) -> Optional["ProjectEvaluator"]:
    from .Evaluator import ProjectEvaluator

    return None if project_evaluator_id is None else ProjectEvaluator(id=project_evaluator_id)


@strawberry.type(
    description="One project evaluator's evaluation activity, or one project's, over the range."
)
class EvaluationActivityGroup:
    group: strawberry.Private[evaluation_activity.ActivityGroup]
    activity_key: strawberry.Private[str]

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Identifies the group within this activity's scope and time range, so two requests "
            "for the same activity identify the same groups, whatever their order."
        )
    )
    def id(self) -> strawberry.ID:
        group_key = (
            f"project:{self.group.project_id}"
            if self.group.project_evaluator_id is None
            else f"project_evaluator:{self.group.project_evaluator_id}"
        )
        return strawberry.ID(f"EvaluationActivityGroup:{self.activity_key}:{group_key}")

    @strawberry.field
    def project(self) -> Annotated["Project", strawberry.lazy(".Project")]:
        return _project(self.group.project_id)

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="The project evaluator, when activity is grouped by project evaluator."
    )
    def project_evaluator(
        self,
    ) -> Optional[Annotated["ProjectEvaluator", strawberry.lazy(".Evaluator")]]:
        return _project_evaluator(self.group.project_evaluator_id)

    @strawberry.field(description="Evaluations that produced an annotation.")  # type: ignore
    def evaluated_count(self) -> int:
        return self.group.evaluated_count

    @strawberry.field(description="Evaluations given up on.")  # type: ignore
    def failed_count(self) -> int:
        return self.group.failed_count

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Cost in USD of the evaluations' traces started in the range; null if none. "
            "Evaluators with tracing off write no traces, so their evaluations add no cost."
        )
    )
    def cost(self) -> Optional[float]:
        return self.group.cost

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Seconds the evaluations' traces started in the range took, summed; null if none. "
            "Evaluators with tracing off write no traces, so their evaluations add no time."
        )
    )
    def evaluation_seconds(self) -> Optional[float]:
        return self.group.evaluation_seconds


@strawberry.type(description="One group's evaluation activity in one time bin.")
class EvaluationActivityBinGroup:
    group: strawberry.Private[evaluation_activity.ActivityBinGroup]

    @strawberry.field
    def project(self) -> Annotated["Project", strawberry.lazy(".Project")]:
        return _project(self.group.project_id)

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="The project evaluator, when activity is grouped by project evaluator."
    )
    def project_evaluator(
        self,
    ) -> Optional[Annotated["ProjectEvaluator", strawberry.lazy(".Evaluator")]]:
        return _project_evaluator(self.group.project_evaluator_id)

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="Evaluations that produced an annotation in the bin."
    )
    def evaluated_count(self) -> int:
        return self.group.evaluated_count

    @strawberry.field(description="Evaluations given up on in the bin.")  # type: ignore
    def failed_count(self) -> int:
        return self.group.failed_count

    @strawberry.field(description="Evaluations added to the queue in the bin.")  # type: ignore
    def added_count(self) -> int:
        return self.group.added_count

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Evaluations removed from the queue in the bin without running: cleared, or their "
            "trace or session was gone."
        )
    )
    def removed_count(self) -> int:
        return self.group.removed_count

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "95th percentile lag in seconds of evaluations completed in the bin; null if none."
        )
    )
    def lag_p95_seconds(self) -> Optional[float]:
        return self.group.lag_p95_seconds

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Cost in USD of the evaluations' traces started in the bin; null if none. "
            "Evaluators with tracing off write no traces, so their evaluations add no cost."
        )
    )
    def cost(self) -> Optional[float]:
        return self.group.cost


@strawberry.type(description="Evaluation activity in one time bin.")
class EvaluationActivityBin:
    bin: strawberry.Private[evaluation_activity.ActivityBin]

    @strawberry.field(description="The start of the bin.")  # type: ignore
    def timestamp(self) -> datetime:
        return self.bin.timestamp

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="Groups with any activity in the bin, most evaluations over the range first."
    )
    def groups(self) -> list[EvaluationActivityBinGroup]:
        return [EvaluationActivityBinGroup(group=group) for group in self.bin.groups]

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Evaluations in queue at the end of the bin, across every group. Read only when "
            "selected, from every evaluation in queue."
        )
    )
    def queue_size(self) -> int:
        return self.bin.queue_size


@strawberry.type(
    description=(
        "Online evaluation activity over a time range. Evaluations count when they complete, "
        "and lag runs from when an evaluation was queued to its result."
    )
)
class EvaluationActivity:
    activity: strawberry.Private[evaluation_activity.EvaluationActivity]
    key: strawberry.Private[str]
    """The scope and range the activity was read for."""

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="Evaluations that produced an annotation in the range."
    )
    def evaluated_count(self) -> int:
        return self.activity.evaluated_count

    @strawberry.field(description="Evaluations given up on in the range.")  # type: ignore
    def failed_count(self) -> int:
        return self.activity.failed_count

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Cost in USD of the evaluations' traces started in the range; null if none. "
            "Evaluators with tracing off write no traces, so their evaluations add no cost."
        )
    )
    def cost(self) -> Optional[float]:
        return self.activity.cost

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Whether an enabled project evaluator in scope has tracing off. Its evaluations "
            "count and lag like any other, but add no cost."
        )
    )
    def excludes_untraced_evaluators(self) -> bool:
        return self.activity.excludes_untraced_evaluators

    @strawberry.field(  # type: ignore[untyped-decorator]
        description=(
            "Activity per group: most evaluations first when a count is selected, and "
            "otherwise in a fixed order."
        )
    )
    def groups(self) -> list[EvaluationActivityGroup]:
        return [
            EvaluationActivityGroup(group=group, activity_key=self.key)
            for group in self.activity.groups
        ]

    @strawberry.field(  # type: ignore[untyped-decorator]
        description="Activity per time bin, oldest first, with every bin in the range."
    )
    def series(self) -> list[EvaluationActivityBin]:
        return [EvaluationActivityBin(bin=activity_bin) for activity_bin in self.activity.series]


@strawberry.type(description="A project evaluator's completed evaluations in one time bin.")
class EvaluationCountTimeSeriesDataPoint:
    timestamp: datetime = strawberry.field(description="The start of the bin.")
    evaluated_count: int = strawberry.field(
        description="Evaluations that produced an annotation in the bin."
    )
    failed_count: int = strawberry.field(description="Evaluations given up on in the bin.")


@strawberry.type(description="A project evaluator's completed evaluations over time.")
class EvaluationCountTimeSeries:
    data: list[EvaluationCountTimeSeriesDataPoint] = strawberry.field(
        description="One point per time bin, oldest first, with every bin in the range."
    )


def closed_time_range(time_range: TimeRange) -> tuple[datetime, datetime]:
    """The range's start and end, with an open end closed at the current time.

    Raises:
        BadRequest: If the range has no start, or ends before it starts.
    """
    if time_range.start is None:
        raise BadRequest("Start time is required")
    end = time_range.end or datetime.now(timezone.utc)
    # An equal start and end is an empty range, whose activity is empty.
    if end < time_range.start:
        raise BadRequest("End time must not be before start time")
    return time_range.start, end


async def resolve_evaluation_activity(
    info: Info[Context, None],
    *,
    project_id: Optional[int],
    time_range: TimeRange,
    time_bin_config: Optional[TimeBinConfig],
    by_evaluator: bool = False,
) -> EvaluationActivity:
    start, end = closed_time_range(time_range)
    activity = await evaluation_activity.load_evaluation_activity(
        info.context.db,
        project_id=project_id,
        start=start,
        end=end,
        time_bins=TimeBucketSpec.from_config(time_bin_config),
        by_evaluator=by_evaluator,
        **_reads_for_selection(info),
    )
    scope = "server" if project_id is None else f"project:{project_id}"
    return EvaluationActivity(
        activity=activity,
        key=f"{scope}:{start.isoformat()}:{end.isoformat()}",
    )


def _reads_for_selection(info: Info[Context, None]) -> dict[str, bool]:
    """The activity reads the selection needs, so each request pays only for what it shows.

    A bin's groups are the groups with counts, additions, or cost in the bin, so selecting
    them reads all three: reading fewer would list fewer groups, and two requests that
    select different fields would disagree on the list. The top-level groups are ordered
    by their counts when a count is selected, and otherwise keep a fixed order, so a request
    for their time or cost alone does not pay for the counts.
    """

    def selects(*path: str) -> bool:
        return is_field_selected(info, *path)

    reads_bin_groups = selects("series", "groups")
    return {
        "read_counts": reads_bin_groups
        or selects("evaluatedCount")
        or selects("failedCount")
        or selects("groups", "evaluatedCount")
        or selects("groups", "failedCount"),
        "read_added": reads_bin_groups,
        "read_cost": reads_bin_groups or selects("cost") or selects("groups", "cost"),
        "read_evaluation_seconds": selects("groups", "evaluationSeconds"),
        "read_queue_size": selects("series", "queueSize"),
        "read_series": selects("series"),
    }
