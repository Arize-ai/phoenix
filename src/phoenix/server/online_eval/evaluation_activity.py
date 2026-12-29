"""What online evaluation did over a time range: how many evaluations it completed, how long
each waited for its result, what the evaluators' own traces cost, and how full the queue was.

Activity is read for one project, grouped by project evaluator, or for the server, grouped by
project. Every read is bounded by the time range, from the work rows and from the traces each
evaluation writes to its project evaluator's trace project. An evaluator with tracing off writes
no traces, so its evaluations count and lag like any other but add no cost.

An evaluation's lag is from when it was queued, its work row's ``created_at``, to its result,
the ``updated_at`` of the row's last transition. Its evaluation time is the duration of the
trace it writes, placed, like its cost, by when that trace started. Work rows are not written
once they reach an outcome, except that a trace or session evaluation that ended without a
result is offered again when its trace or session has newer spans: the row returns to the queue
with a new ``created_at``, and the earlier offer leaves no record. Rows are deleted with their
span, trace, session, or project evaluator, and finished span work is deleted once it is older
than the online evaluation retention period, so a range reaching past it counts less than it
covers.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional, Sequence, Union

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.functions import percentile_cont
from typing_extensions import TypeAlias, assert_never

from phoenix.datetime_utils import normalize_datetime
from phoenix.db import models
from phoenix.db.eval_work import (
    COMPLETED_STATUSES,
    FAILED_STATUSES,
    QUEUED_STATUSES,
    REMOVED_STATUSES,
)
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.models import LatencyMs
from phoenix.server.api.input_types.TimeBinConfig import TimeBucketSpec
from phoenix.server.online_eval.work_tables import WORK_TABLES, status_in
from phoenix.server.types import DbSessionFactory

_ProjectEvaluatorIds: TypeAlias = Union[Sequence[int], sa.Select[Any]]
_GroupKey: TypeAlias = int


@dataclass(frozen=True)
class EvaluationLag:
    """Percentiles of the seconds from queued to result."""

    p50_seconds: float
    p95_seconds: float
    p99_seconds: float


@dataclass(frozen=True)
class ActivityGroup:
    """One project evaluator's activity, or one project's, over the whole range."""

    project_id: int
    project_evaluator_id: Optional[int]
    evaluated_count: int = 0
    failed_count: int = 0
    cost: Optional[float] = None
    evaluation_seconds: Optional[float] = None
    """The summed duration of the evaluations' traces started in the range; None if none."""


@dataclass(frozen=True)
class ActivityBinGroup:
    """One group's activity in one time bin."""

    project_id: int
    project_evaluator_id: Optional[int]
    evaluated_count: int = 0
    failed_count: int = 0
    added_count: int = 0
    lag_p95_seconds: Optional[float] = None
    cost: Optional[float] = None
    removed_count: int = 0
    """Evaluations that left the queue in the bin without running: cleared, or their trace or
    session was gone."""


@dataclass(frozen=True)
class ActivityBin:
    timestamp: datetime
    groups: tuple[ActivityBinGroup, ...]
    queue_size: int = 0
    """How many evaluations in scope were in queue at the bin's end; 0 unless read."""


@dataclass(frozen=True)
class EvaluationActivity:
    evaluated_count: int
    failed_count: int
    cost: Optional[float]
    groups: tuple[ActivityGroup, ...]
    series: tuple[ActivityBin, ...]
    excludes_untraced_evaluators: bool = False
    """Whether an enabled project evaluator in scope has tracing off. Its evaluations write no
    trace, so they add nothing to any cost."""


async def load_evaluation_lags(
    db: DbSessionFactory,
    project_evaluator_ids: Sequence[int],
    start: datetime,
    end: datetime,
) -> dict[int, EvaluationLag]:
    """The lag of each project evaluator's evaluations completed in ``[start, end)``;
    evaluators with none are absent."""
    completed = _completed(project_evaluator_ids, start, end)
    group = completed.c.project_evaluator_id
    stmt = sa.select(group, *_lag_percentiles(db.dialect, completed.c.lag_seconds)).group_by(group)
    async with db.read() as session:
        return {
            project_evaluator_id: lag
            for project_evaluator_id, *percentiles in await session.execute(stmt)
            if (lag := _lag(*percentiles)) is not None
        }


@dataclass(frozen=True)
class EvaluationCountBin:
    """How many of a project evaluator's evaluations completed in one time bin."""

    timestamp: datetime
    evaluated_count: int = 0
    failed_count: int = 0


async def load_evaluation_count_series(
    db: DbSessionFactory,
    project_evaluator_ids: Sequence[int],
    start: datetime,
    end: datetime,
    time_bins: TimeBucketSpec,
) -> dict[int, list[EvaluationCountBin]]:
    """The evaluations each project evaluator completed in ``[start, end)``, per time bin.

    Args:
        db: The session factory to read with.
        project_evaluator_ids: The evaluators to read.
        start: The start of the range, inclusive.
        end: The end of the range, exclusive.
        time_bins: The bins to count in.

    Returns:
        Every bin in the range, oldest first, for each of the evaluators.
    """
    counts = _completed_counts(db.dialect, project_evaluator_ids, start, end, time_bins)
    stmt = sa.select(
        counts.c.project_evaluator_id,
        counts.c.timestamp,
        sa.func.sum(counts.c.evaluated_count),
        sa.func.sum(counts.c.failed_count),
    ).group_by(counts.c.project_evaluator_id, counts.c.timestamp)
    completed: dict[int, dict[datetime, tuple[int, int]]] = defaultdict(dict)
    async with db.read() as session:
        async for project_evaluator_id, timestamp, evaluated, failed in await session.stream(stmt):
            completed[project_evaluator_id][_as_datetime(timestamp)] = (
                int(evaluated),
                int(failed),
            )
    timestamps = list(time_bins.timestamps(start, end))
    return {
        project_evaluator_id: [
            EvaluationCountBin(timestamp, *completed[project_evaluator_id].get(timestamp, (0, 0)))
            for timestamp in timestamps
        ]
        for project_evaluator_id in project_evaluator_ids
    }


async def load_evaluation_activity(
    db: DbSessionFactory,
    *,
    project_id: Optional[int],
    start: datetime,
    end: datetime,
    time_bins: TimeBucketSpec,
    by_evaluator: bool = False,
    read_counts: bool = True,
    read_added: bool = True,
    read_cost: bool = True,
    read_evaluation_seconds: bool = True,
    read_queue_size: bool = False,
    read_series: bool = True,
) -> EvaluationActivity:
    """Activity of one project's evaluators, grouped by project evaluator, or, with no
    ``project_id``, of every project evaluator on the server, grouped by project, or by
    project evaluator with ``by_evaluator``.

    Each part of the activity is a read of its own, made only when asked for, and otherwise
    left at its zero or None:

    - ``read_counts``: evaluated and failed counts, and lag, from the work rows completed in
      the range. Groups are ordered by them, so without them groups keep a fixed order.
    - ``read_added``: evaluations added to the queue in each bin, and those that left it
      without running.
    - ``read_cost``: cost, from the evaluators' traces started in the range.
    - ``read_evaluation_seconds``: how long those traces took, summed per group.
    - ``read_queue_size``: the queue's size at each bin's end. It reads every evaluation in
      queue in the scope, so it costs as much as the queue is long.
    - ``read_series``: the bins. Without them the activity has no series, so a read of
      totals alone does no work per bin and group.

    A bin lists the groups with counts, additions, removals, or cost in it, so a caller reading
    a bin's groups reads all of them, or the bins would list fewer groups.
    """
    reader = _ActivityReader(
        dialect=db.dialect,
        by_project=project_id is None and not by_evaluator,
        scope=_scope(project_id),
        start=start,
        end=end,
        time_bins=time_bins,
        read_counts=read_counts,
        read_added=read_added,
        read_cost=read_cost,
        read_evaluation_seconds=read_evaluation_seconds,
        read_queue_size=read_queue_size,
        read_series=read_series,
    )
    async with db.read() as session:
        return await reader.read(session)


@dataclass(frozen=True)
class QueueFlow:
    """Evaluations that entered and left the queue over a range."""

    added: int
    completed: int
    removed: int
    """Left the queue without running: cleared, or their trace or session was gone."""


async def load_queue_flow(
    db: DbSessionFactory,
    *,
    project_id: Optional[int],
    start: datetime,
    end: datetime,
) -> QueueFlow:
    """Evaluations added to the queue in ``[start, end)``, and those completed or removed in
    it, of one project's evaluators or, with no ``project_id``, of every project evaluator:
    activity's added, completed, and removed counts over the whole range."""
    scope = _scope(project_id)
    added = sa.select(sa.func.count()).select_from(_added(scope, start, end))
    completed = sa.select(sa.func.count()).select_from(_completed(scope, start, end))
    removed = sa.select(sa.func.count()).select_from(_removed(scope, start, end))
    async with db.read() as session:
        return QueueFlow(
            added=(await session.scalar(added)) or 0,
            completed=(await session.scalar(completed)) or 0,
            removed=(await session.scalar(removed)) or 0,
        )


def _scope(project_id: Optional[int]) -> sa.Select[Any]:
    scope = (
        sa.select(models.ProjectEvaluator.id)
        .join(models.Project, models.Project.id == models.ProjectEvaluator.project_id)
        .where(
            models.ProjectEvaluator.deleted_at.is_(None),
            models.Project.deleted_at.is_(None),
        )
    )
    if project_id is not None:
        scope = scope.where(models.ProjectEvaluator.project_id == project_id)
    return scope


@dataclass
class _GroupBin:
    evaluated_count: int = 0
    failed_count: int = 0
    added_count: int = 0
    removed_count: int = 0
    lag_p95_seconds: Optional[float] = None
    cost: Optional[float] = None


@dataclass
class _GroupTotals:
    evaluated_count: int = 0
    failed_count: int = 0
    cost: Optional[float] = None
    evaluation_seconds: Optional[float] = None
    bins: dict[int, _GroupBin] = field(default_factory=dict)
    queue_sizes: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class _ActivityReader:
    dialect: SupportedSQLDialect
    by_project: bool
    scope: sa.Select[Any]
    start: datetime
    end: datetime
    time_bins: TimeBucketSpec
    read_counts: bool
    read_added: bool
    read_cost: bool
    read_evaluation_seconds: bool
    read_queue_size: bool
    read_series: bool

    async def read(self, session: AsyncSession) -> EvaluationActivity:
        bins = list(self.time_bins.timestamps(self.start, self.end))
        bin_index = {timestamp: i for i, timestamp in enumerate(bins)}
        project_ids: dict[_GroupKey, int] = {}
        group_keys_by_evaluator: dict[int, _GroupKey] = {}
        excludes_untraced_evaluators = False
        async for (
            project_evaluator_id,
            project_id,
            enabled,
            tracing_enabled,
        ) in await session.stream(
            sa.select(
                models.ProjectEvaluator.id,
                models.ProjectEvaluator.project_id,
                models.ProjectEvaluator.enabled,
                models.ProjectEvaluator.tracing_enabled,
            ).where(models.ProjectEvaluator.id.in_(self.scope))
        ):
            key = project_id if self.by_project else project_evaluator_id
            project_ids[key] = project_id
            group_keys_by_evaluator[project_evaluator_id] = key
            if enabled and not tracing_enabled:
                excludes_untraced_evaluators = True
        queue_bin_count = len(bins) if self.read_queue_size else 0
        groups = {key: _GroupTotals(queue_sizes=[0] * queue_bin_count) for key in project_ids}

        if self.read_counts:
            await self._read_counts(session, groups, bin_index)
        if self.read_added:
            await self._read_added(session, groups, group_keys_by_evaluator, bin_index)
            await self._read_removed(session, groups, group_keys_by_evaluator, bin_index)
        if self.read_queue_size:
            await self._read_queue_size(session, groups, group_keys_by_evaluator, bin_index)
        if self.read_cost:
            await self._read_cost(session, groups, bin_index)
        if self.read_evaluation_seconds:
            await self._read_evaluation_seconds(session, groups)

        group_keys = sorted(
            groups,
            key=lambda key: (-(groups[key].evaluated_count + groups[key].failed_count), key),
        )
        costs = [totals.cost for totals in groups.values() if totals.cost is not None]
        return EvaluationActivity(
            excludes_untraced_evaluators=excludes_untraced_evaluators,
            evaluated_count=sum(totals.evaluated_count for totals in groups.values()),
            failed_count=sum(totals.failed_count for totals in groups.values()),
            cost=sum(costs) if costs else None,
            groups=tuple(
                ActivityGroup(
                    *self._identity(key, project_ids[key]),
                    evaluated_count=groups[key].evaluated_count,
                    failed_count=groups[key].failed_count,
                    cost=groups[key].cost,
                    evaluation_seconds=groups[key].evaluation_seconds,
                )
                for key in group_keys
            ),
            series=tuple(
                ActivityBin(
                    timestamp=timestamp,
                    groups=tuple(
                        ActivityBinGroup(
                            *self._identity(key, project_ids[key]),
                            evaluated_count=bin_activity.evaluated_count,
                            failed_count=bin_activity.failed_count,
                            added_count=bin_activity.added_count,
                            removed_count=bin_activity.removed_count,
                            lag_p95_seconds=bin_activity.lag_p95_seconds,
                            cost=bin_activity.cost,
                        )
                        for key in group_keys
                        if i in groups[key].bins
                        for bin_activity in [groups[key].bins[i]]
                    ),
                    queue_size=sum(totals.queue_sizes[i] for totals in groups.values())
                    if self.read_queue_size
                    else 0,
                )
                for i, timestamp in enumerate(bins)
            )
            if self.read_series
            else (),
        )

    async def _read_counts(
        self,
        session: AsyncSession,
        groups: dict[_GroupKey, _GroupTotals],
        bin_index: dict[datetime, int],
    ) -> None:
        """Evaluations evaluated and failed in each bin, with their lag p95."""
        completed = _completed(self.scope, self.start, self.end)
        group = self._group(completed)
        bucket = self.time_bins.truncate(self.dialect, completed.c.completed_at)
        async for key, timestamp, evaluated_count, count, lag_p95 in await session.stream(
            sa.select(
                group,
                bucket,
                sa.func.sum(completed.c.evaluated),
                sa.func.count(),
                _percentile(self.dialect, completed.c.lag_seconds, 0.95),
            )
            .select_from(completed)
            .group_by(group, bucket)
        ):
            if (totals := groups.get(key)) is None:
                continue
            group_bin = totals.bins.setdefault(bin_index[_as_datetime(timestamp)], _GroupBin())
            group_bin.evaluated_count = evaluated_count
            group_bin.failed_count = count - evaluated_count
            group_bin.lag_p95_seconds = lag_p95
            totals.evaluated_count += evaluated_count
            totals.failed_count += count - evaluated_count

    async def _read_added(
        self,
        session: AsyncSession,
        groups: dict[_GroupKey, _GroupTotals],
        group_keys_by_evaluator: dict[int, _GroupKey],
        bin_index: dict[datetime, int],
    ) -> None:
        """Evaluations added to the queue in each bin."""
        added = _added(self.scope, self.start, self.end)
        bucket = self.time_bins.truncate(self.dialect, added.c.added_at)
        async for project_evaluator_id, timestamp, count in await session.stream(
            sa.select(added.c.project_evaluator_id, bucket, sa.func.count())
            .select_from(added)
            .group_by(added.c.project_evaluator_id, bucket)
        ):
            if (key := group_keys_by_evaluator.get(project_evaluator_id)) is None:
                continue
            index = bin_index[_as_datetime(timestamp)]
            groups[key].bins.setdefault(index, _GroupBin()).added_count += count

    async def _read_removed(
        self,
        session: AsyncSession,
        groups: dict[_GroupKey, _GroupTotals],
        group_keys_by_evaluator: dict[int, _GroupKey],
        bin_index: dict[datetime, int],
    ) -> None:
        """Evaluations that left the queue in each bin without running."""
        removed = _removed(self.scope, self.start, self.end)
        bucket = self.time_bins.truncate(self.dialect, removed.c.removed_at)
        async for project_evaluator_id, timestamp, count in await session.stream(
            sa.select(removed.c.project_evaluator_id, bucket, sa.func.count())
            .select_from(removed)
            .group_by(removed.c.project_evaluator_id, bucket)
        ):
            if (key := group_keys_by_evaluator.get(project_evaluator_id)) is None:
                continue
            index = bin_index[_as_datetime(timestamp)]
            groups[key].bins.setdefault(index, _GroupBin()).removed_count += count

    async def _read_queue_size(
        self,
        session: AsyncSession,
        groups: dict[_GroupKey, _GroupTotals],
        group_keys_by_evaluator: dict[int, _GroupKey],
        bin_index: dict[datetime, int],
    ) -> None:
        """The queue's size at each bin's end, from how many evaluations entered and left the
        queue in each bin."""
        in_queue = _in_queue(self.scope, self.start, self.end)
        entered_at, exited_at = in_queue.c.entered_at, in_queue.c.exited_at
        entered_bin = sa.case(
            (entered_at < self.start, None),
            else_=self.time_bins.truncate(self.dialect, entered_at),
        )
        exited_bin = sa.case(
            (sa.or_(exited_at.is_(None), exited_at >= self.end), None),
            else_=self.time_bins.truncate(self.dialect, exited_at),
        )
        bin_count = len(bin_index)
        changes: dict[_GroupKey, list[int]] = defaultdict(lambda: [0] * (bin_count + 1))
        project_evaluator_id = in_queue.c.project_evaluator_id
        async for evaluator_id, entered, exited, count in await session.stream(
            sa.select(project_evaluator_id, entered_bin, exited_bin, sa.func.count())
            .select_from(in_queue)
            .group_by(project_evaluator_id, entered_bin, exited_bin)
        ):
            if (key := group_keys_by_evaluator.get(evaluator_id)) is None:
                continue
            entered_index = -1 if entered is None else bin_index[_as_datetime(entered)]
            exited_index = bin_count if exited is None else bin_index[_as_datetime(exited)]
            changes[key][max(entered_index, 0)] += count
            changes[key][exited_index] -= count
        for key, deltas in changes.items():
            size = 0
            for i in range(bin_count):
                size += deltas[i]
                groups[key].queue_sizes[i] = size

    async def _read_cost(
        self,
        session: AsyncSession,
        groups: dict[_GroupKey, _GroupTotals],
        bin_index: dict[datetime, int],
    ) -> None:
        """Cost per trace project and bin, credited to each group the trace project belongs to.

        The trace projects are listed rather than joined from the evaluators: joined, the
        database reads each trace's costs one trace at a time instead of in one pass.
        """
        project_evaluator = models.ProjectEvaluator
        group = project_evaluator.project_id if self.by_project else project_evaluator.id
        group_keys_by_trace_project: defaultdict[int, list[_GroupKey]] = defaultdict(list)
        async for key, trace_project_id in await session.stream(
            sa.select(group, project_evaluator.trace_project_id).where(
                project_evaluator.id.in_(self.scope)
            )
        ):
            group_keys_by_trace_project[trace_project_id].append(key)
        if not group_keys_by_trace_project:
            return
        trace = models.Trace
        bucket = self.time_bins.truncate(self.dialect, trace.start_time)
        async for trace_project_id, timestamp, cost in await session.stream(
            sa.select(trace.project_rowid, bucket, sa.func.sum(models.SpanCost.total_cost))
            .select_from(trace)
            .join(models.SpanCost, models.SpanCost.trace_rowid == trace.id)
            .where(
                trace.project_rowid.in_(list(group_keys_by_trace_project)),
                trace.start_time >= self.start,
                trace.start_time < self.end,
            )
            .group_by(trace.project_rowid, bucket)
        ):
            cost = float(cost or 0)
            bin_position = bin_index[_as_datetime(timestamp)]
            for key in group_keys_by_trace_project[trace_project_id]:
                if (totals := groups.get(key)) is None:
                    continue
                group_bin = totals.bins.setdefault(bin_position, _GroupBin())
                group_bin.cost = (group_bin.cost or 0) + cost
                totals.cost = (totals.cost or 0) + cost

    async def _read_evaluation_seconds(
        self,
        session: AsyncSession,
        groups: dict[_GroupKey, _GroupTotals],
    ) -> None:
        """How long the evaluations' traces started in the range took, summed per group."""
        trace = models.Trace
        project_evaluator = models.ProjectEvaluator
        group = project_evaluator.project_id if self.by_project else project_evaluator.id
        async for key, milliseconds in await session.stream(
            sa.select(group, sa.func.sum(trace.latency_ms))
            .select_from(project_evaluator)
            .join(trace, trace.project_rowid == project_evaluator.trace_project_id)
            .where(
                project_evaluator.id.in_(self.scope),
                trace.start_time >= self.start,
                trace.start_time < self.end,
            )
            .group_by(group)
        ):
            if (totals := groups.get(key)) is None:
                continue
            totals.evaluation_seconds = float(milliseconds or 0) / 1000

    def _group(self, rows: sa.Subquery) -> sa.ColumnElement[int]:
        """The group of rows keyed by project evaluator. The project is looked up per row:
        joined instead, SQLite copies the rows into a temporary index to drive the join from
        the project evaluators, at several times the cost."""
        if not self.by_project:
            return rows.c.project_evaluator_id
        project_id: sa.ColumnElement[int] = (
            sa.select(models.ProjectEvaluator.project_id)
            .where(models.ProjectEvaluator.id == rows.c.project_evaluator_id)
            .scalar_subquery()
        )
        return project_id

    def _identity(self, key: _GroupKey, project_id: int) -> tuple[int, Optional[int]]:
        return project_id, None if self.by_project else key


def _completed(
    project_evaluator_ids: _ProjectEvaluatorIds,
    start: datetime,
    end: datetime,
) -> sa.Subquery:
    """Evaluations that produced an annotation or were given up on in ``[start, end)``, each
    with its lag, read through each table's ``ix_*_terminal`` index on ``updated_at``.

    The evaluator is matched as an expression so neither dialect reads by an evaluator index
    instead. SQLite estimates an IN subquery as many evaluators and then scans the whole
    table rather than search ``ix_*_project_evaluator_done`` once per evaluator.
    """
    branches: list[sa.Select[*tuple[Any, ...]]] = []
    for work_table in WORK_TABLES.values():
        model = work_table.work_unit_model
        branches.append(
            sa.select(
                model.project_evaluator_id.label("project_evaluator_id"),
                sa.case((model.status == "DONE", 1), else_=0).label("evaluated"),
                model.updated_at.label("completed_at"),
                (LatencyMs(model.created_at, model.updated_at) / 1000).label("lag_seconds"),
            ).where(
                status_in(model, work_table.terminal_statuses),
                status_in(model, COMPLETED_STATUSES),
                _evaluator_in(model, project_evaluator_ids),
                model.updated_at >= start,
                model.updated_at < end,
            )
        )
    return sa.union_all(*branches).subquery("completed")


def _completed_counts(
    dialect: SupportedSQLDialect,
    project_evaluator_ids: Sequence[int],
    start: datetime,
    end: datetime,
    time_bins: TimeBucketSpec,
) -> sa.Subquery:
    """Evaluations evaluated and given up on in ``[start, end)`` per evaluator and time bin.

    Each outcome is read through its own partial index, ``ix_*_project_evaluator_done`` or
    ``ix_*_project_evaluator_failed``, so the read costs what these evaluators completed in
    the range, however much the others did. SQLite matches the first only against the literal
    ``status = 'DONE'``, not against ``status IN ('DONE')``.
    """
    branches: list[sa.Select[*tuple[Any, ...]]] = []
    for work_table in WORK_TABLES.values():
        model = work_table.work_unit_model
        bucket = time_bins.truncate(dialect, model.updated_at)
        count: sa.ColumnElement[int] = sa.func.count()
        none: sa.ColumnElement[int] = sa.literal_column("0", sa.Integer)
        for outcome, evaluated_count, failed_count in (
            (model.status == sa.literal("DONE", literal_execute=True), count, none),
            (status_in(model, FAILED_STATUSES), none, count),
        ):
            branches.append(
                sa.select(
                    model.project_evaluator_id.label("project_evaluator_id"),
                    bucket.label("timestamp"),
                    evaluated_count.label("evaluated_count"),
                    failed_count.label("failed_count"),
                )
                .where(
                    outcome,
                    model.project_evaluator_id.in_(project_evaluator_ids),
                    model.updated_at >= start,
                    model.updated_at < end,
                )
                .group_by(model.project_evaluator_id, bucket)
            )
    return sa.union_all(*branches).subquery("completed_counts")


def _removed(
    project_evaluator_ids: _ProjectEvaluatorIds,
    start: datetime,
    end: datetime,
) -> sa.Subquery:
    """Evaluations that left the queue in ``[start, end)`` without running: cleared, or their
    trace or session was gone. Read through each table's ``ix_*_terminal`` index on
    ``updated_at``, as ``_completed`` reads."""
    branches: list[sa.Select[*tuple[Any, ...]]] = []
    for work_table in WORK_TABLES.values():
        model = work_table.work_unit_model
        branches.append(
            sa.select(
                model.project_evaluator_id.label("project_evaluator_id"),
                model.updated_at.label("removed_at"),
            ).where(
                status_in(model, work_table.terminal_statuses),
                status_in(model, REMOVED_STATUSES),
                _evaluator_in(model, project_evaluator_ids),
                model.updated_at >= start,
                model.updated_at < end,
            )
        )
    return sa.union_all(*branches).subquery("removed")


def _added(
    project_evaluator_ids: sa.Select[Any],
    start: datetime,
    end: datetime,
) -> sa.Subquery:
    """Evaluations added to the queue in ``[start, end)``: those still in queue, read through
    each evaluator's ``ix_*_project_evaluator_live`` index from ``start``, and those that have
    left it, through ``ix_*_terminal`` from ``start``. Rows inserted already declined never
    entered the queue, and no branch reads them."""
    branches: list[sa.Select[*tuple[Any, ...]]] = []
    for work_table in WORK_TABLES.values():
        model = work_table.work_unit_model
        added_in_range = (model.created_at >= start, model.created_at < end)
        branches.append(
            sa.select(
                model.project_evaluator_id.label("project_evaluator_id"),
                model.created_at.label("added_at"),
            ).where(
                status_in(model, QUEUED_STATUSES),
                model.project_evaluator_id.in_(project_evaluator_ids),
                *added_in_range,
            )
        )
        branches.append(
            sa.select(model.project_evaluator_id, model.created_at).where(
                status_in(model, work_table.terminal_statuses),
                _evaluator_in(model, project_evaluator_ids),
                model.updated_at >= start,
                *added_in_range,
            )
        )
    return sa.union_all(*branches).subquery("added")


def _in_queue(
    project_evaluator_ids: sa.Select[Any],
    start: datetime,
    end: datetime,
) -> sa.Subquery:
    """Evaluations in queue at any time in ``[start, end)``, with when each entered and left:
    those still in queue that entered before ``end``, read through each evaluator's
    ``ix_*_project_evaluator_live`` index, and those that left at or after ``start``, through
    ``ix_*_terminal``. Rows inserted already declined never entered the queue, and no branch
    reads them."""
    branches: list[sa.Select[*tuple[Any, ...]]] = []
    for work_table in WORK_TABLES.values():
        model = work_table.work_unit_model
        branches.append(
            sa.select(
                model.project_evaluator_id.label("project_evaluator_id"),
                model.created_at.label("entered_at"),
                sa.cast(sa.null(), models.UtcTimeStamp).label("exited_at"),
            ).where(
                status_in(model, QUEUED_STATUSES),
                model.project_evaluator_id.in_(project_evaluator_ids),
                model.created_at < end,
            )
        )
        branches.append(
            sa.select(model.project_evaluator_id, model.created_at, model.updated_at).where(
                status_in(model, work_table.terminal_statuses),
                _evaluator_in(model, project_evaluator_ids),
                model.updated_at >= start,
                model.created_at < end,
            )
        )
    return sa.union_all(*branches).subquery("in_queue")


def _lag_percentiles(
    dialect: SupportedSQLDialect, lag_seconds: sa.ColumnElement[float]
) -> tuple[sa.ColumnElement[float], ...]:
    return tuple(_percentile(dialect, lag_seconds, fraction) for fraction in (0.5, 0.95, 0.99))


def _percentile(
    dialect: SupportedSQLDialect, value: sa.ColumnElement[float], fraction: float
) -> sa.ColumnElement[float]:
    if dialect is SupportedSQLDialect.POSTGRESQL:
        return percentile_cont(fraction).within_group(value.asc())
    if dialect is SupportedSQLDialect.SQLITE:
        percentile: sa.ColumnElement[float] = sa.func.percentile(value, fraction * 100)
        return percentile
    assert_never(dialect)


def _lag(*percentiles: Optional[float]) -> Optional[EvaluationLag]:
    p50, p95, p99 = percentiles
    if p50 is None or p95 is None or p99 is None:
        return None
    return EvaluationLag(p50_seconds=p50, p95_seconds=p95, p99_seconds=p99)


def _evaluator_in(
    model: Any, project_evaluator_ids: _ProjectEvaluatorIds
) -> sa.ColumnElement[bool]:
    condition: sa.ColumnElement[bool] = (model.project_evaluator_id + sa.literal_column("0")).in_(
        project_evaluator_ids
    )
    return condition


def _as_datetime(value: Any) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime):
        raise ValueError(f"Cannot convert {value} to datetime")
    return normalize_datetime(value, timezone.utc)  # type: ignore[return-value]
