"""Whether a project evaluator's work can be scheduled, and whether what arrived for it was
declined by its filter or sampling rate."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional, Union

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.dataloader import DataLoader
from typing_extensions import TypeAlias

from phoenix.config import get_env_online_eval_retention_seconds
from phoenix.db import models
from phoenix.db.eval_work import DECLINED_STATUSES
from phoenix.server.types import DbSessionFactory

ProjectEvaluatorId: TypeAlias = int

_SPAN_ARRIVAL_LOOKBACK = timedelta(minutes=10)
"""How long before a span evaluator's last change to look for spans above its start. The
start is the newest span when the evaluator was created, enabled, or rescoped, but a span
above it can carry an earlier ingest time when its insert took its id before the change and
committed after."""

_TargetWorkUnitModel: TypeAlias = Union[
    type[models.EvalSessionWorkUnit],
    type[models.EvalTraceWorkUnit],
]


@dataclass(frozen=True)
class _ProjectEvaluatorRow:
    project_evaluator_id: int
    project_id: int
    evaluation_target: models.EvaluationTarget
    selects_every_span: bool
    updated_at: datetime
    span_start_rowid: Optional[int]


class ProjectEvaluatorBlockedDataLoader(DataLoader[ProjectEvaluatorId, bool]):
    """Whether a project evaluator is a CODE evaluator whose sandbox config was removed, or
    whose sandbox config or provider is turned off, so the producers schedule none of its
    work."""

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: Iterable[ProjectEvaluatorId]) -> list[bool]:
        keys = list(keys)
        async with self._db.read() as session:
            blocked_ids = await _load_blocked_ids(session, sorted(set(keys)))
        return [key in blocked_ids for key in keys]


class ProjectEvaluatorAllArrivalsDeclinedDataLoader(DataLoader[ProjectEvaluatorId, bool]):
    """Whether a project evaluator has no work other than work its filter or sampling rate
    declined since its settings last changed, and declined something: a SPAN evaluator's
    project has spans above its start that the span producer has scanned, or a TRACE or
    SESSION evaluator has declined targets.

    It assumes the producers scan the evaluator. A filtered or sampled SPAN evaluator the
    span producer skips, because it has no resolvable version, also reads as declined.
    """

    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: Iterable[ProjectEvaluatorId]) -> list[bool]:
        keys = list(keys)
        async with self._db.read() as session:
            all_declined_ids = await _load_all_declined_ids(session, sorted(set(keys)))
        return [key in all_declined_ids for key in keys]


async def _load_blocked_ids(
    session: AsyncSession, project_evaluator_ids: list[ProjectEvaluatorId]
) -> set[ProjectEvaluatorId]:
    if not project_evaluator_ids:
        return set()
    stmt = (
        sa.select(models.ProjectEvaluator.id)
        .join(models.CodeEvaluator, models.CodeEvaluator.id == models.ProjectEvaluator.evaluator_id)
        .outerjoin(
            models.SandboxConfig, models.SandboxConfig.id == models.CodeEvaluator.sandbox_config_id
        )
        .outerjoin(
            models.SandboxProvider,
            models.SandboxProvider.backend_type == models.SandboxConfig.backend_type,
        )
        .where(
            models.ProjectEvaluator.id.in_(project_evaluator_ids),
            models.ProjectEvaluator.enabled,
            sa.or_(
                models.SandboxConfig.id.is_(None),
                sa.not_(models.SandboxConfig.enabled),
                sa.not_(models.SandboxProvider.enabled),
            ),
        )
    )
    return set(await session.scalars(stmt))


async def _load_all_declined_ids(
    session: AsyncSession, project_evaluator_ids: list[ProjectEvaluatorId]
) -> set[ProjectEvaluatorId]:
    if not project_evaluator_ids:
        return set()
    rows = [
        _ProjectEvaluatorRow(
            project_evaluator_id=project_evaluator_id,
            project_id=project_id,
            evaluation_target=evaluation_target,
            selects_every_span=not filter_condition and sampling_rate >= 1.0,
            updated_at=updated_at,
            span_start_rowid=span_start_rowid,
        )
        for (
            project_evaluator_id,
            project_id,
            evaluation_target,
            filter_condition,
            sampling_rate,
            updated_at,
            span_start_rowid,
        ) in await session.execute(
            sa.select(
                models.ProjectEvaluator.id,
                models.ProjectEvaluator.project_id,
                models.ProjectEvaluator.evaluation_target,
                models.ProjectEvaluator.filter_condition,
                models.ProjectEvaluator.sampling_rate,
                models.ProjectEvaluator.updated_at,
                models.ProjectEvaluatorState.span_start_rowid,
            )
            .outerjoin(
                models.ProjectEvaluatorState,
                models.ProjectEvaluatorState.project_evaluator_id == models.ProjectEvaluator.id,
            )
            .where(
                models.ProjectEvaluator.id.in_(project_evaluator_ids),
                models.ProjectEvaluator.enabled,
            )
        )
    ]
    produced_through_id = await session.scalar(
        sa.select(models.EvalSpanCursor.produced_through_id).where(
            models.EvalSpanCursor.id == models.SPAN_CURSOR_ID
        )
    )
    # Retention deletes finished span work but keeps the traces, so only spans that arrived
    # inside the retention window show whether the filter declined them.
    retained_since = datetime.now(timezone.utc) - timedelta(
        seconds=get_env_online_eval_retention_seconds()
    )
    all_declined_by_id: dict[ProjectEvaluatorId, sa.ColumnElement[bool]] = {}
    for row in rows:
        if row.evaluation_target == "SPAN":
            # Every scanned span gets a work row, so none can have been declined.
            if row.selects_every_span or produced_through_id is None:
                continue
            all_declined_by_id[row.project_evaluator_id] = _span_evaluator_declined_all(
                row, produced_through_id=produced_through_id, retained_since=retained_since
            )
        elif row.evaluation_target == "TRACE":
            all_declined_by_id[row.project_evaluator_id] = _only_declined_work(
                models.EvalTraceWorkUnit, row
            )
        elif row.evaluation_target == "SESSION":
            all_declined_by_id[row.project_evaluator_id] = _only_declined_work(
                models.EvalSessionWorkUnit, row
            )
    if not all_declined_by_id:
        return set()
    project_evaluator_ids_with_checks = list(all_declined_by_id)
    results = (
        await session.execute(
            sa.select(
                *(
                    all_declined_by_id[project_evaluator_id]
                    for project_evaluator_id in project_evaluator_ids_with_checks
                )
            )
        )
    ).one()
    return {
        project_evaluator_id
        for project_evaluator_id, all_declined in zip(project_evaluator_ids_with_checks, results)
        if all_declined
    }


def _span_evaluator_declined_all(
    row: _ProjectEvaluatorRow, *, produced_through_id: int, retained_since: datetime
) -> sa.ColumnElement[bool]:
    span_start_rowid = (
        row.span_start_rowid if row.span_start_rowid is not None else models.SPAN_ROWID_FLOOR
    )
    scanned_span_arrived = sa.exists().where(
        models.Trace.project_rowid == row.project_id,
        models.Trace.last_span_ingested_at
        >= max(row.updated_at - _SPAN_ARRIVAL_LOOKBACK, retained_since),
        sa.exists().where(
            models.Span.trace_rowid == models.Trace.id,
            models.Span.id > span_start_rowid,
            models.Span.id <= produced_through_id,
        ),
    )
    has_work = sa.exists().where(
        models.EvalWorkUnit.project_evaluator_id == row.project_evaluator_id
    )
    return sa.and_(scanned_span_arrived, sa.not_(has_work))


def _only_declined_work(
    model: _TargetWorkUnitModel, row: _ProjectEvaluatorRow
) -> sa.ColumnElement[bool]:
    # Declined rows are final and outlive a rescope or a disable, so only rows decided since
    # the settings last changed count.
    current_work = sa.and_(
        model.project_evaluator_id == row.project_evaluator_id,
        model.created_at >= row.updated_at,
    )
    declined = sa.exists().where(current_work, model.status.in_(DECLINED_STATUSES))
    other_work = sa.exists().where(current_work, model.status.not_in(DECLINED_STATUSES))
    return sa.and_(declined, sa.not_(other_work))
