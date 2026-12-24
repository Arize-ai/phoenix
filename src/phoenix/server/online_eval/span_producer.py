"""The span evaluation producer: adds span evaluations to the queue as spans arrive.

The producer runs on every replica. The ``span-producer`` scan lease is advisory: it keeps
one replica scanning at a time so scans aren't repeated, but no write is fenced on it.
The unique (span, project evaluator) work-unit key absorbs duplicate inserts. Each tick
takes the lease and runs retention cleanup, which deletes old finished work.

Each tick reads the next scan window, the span ids above the last window it read and at
most ``max_span_ids_per_tick`` ids wide, and queues the window's work per project evaluator
at once. It keeps the window as an observation: the window's high water, where it ends, its
gaps (the ids in the window that were not there when it was read), and the database time of
the read. When more span ids are there to read than the window took, the next tick starts at
once. Every tick whose last window was not cut queues work for the gap ids that have appeared
since, so a span that commits after its window was read waits one tick. Once an observation is
older than the visibility lag, a tick settles it: it looks at the remaining gaps once more and
moves the span cursor to the window's high water. A gap id still absent then is left to the
hourly catch-up scan, which re-reads a bounded id window behind the span cursor for spans an
earlier scan passed over: those read by a tick that loaded the evaluators before one was
enabled, those of an evaluator whose filter failed when run, and spans that committed later
than the visibility lag.

Observations are kept in memory, so a replica that takes the lease over, or a producer that
restarts, reads again from the span cursor; spans that already have work are not queued
again.

Every cursor write is compare-and-set on the position it read, a scan commits only if the
cursor still holds the position it scanned against, and observations that no longer start
at the cursor are discarded. Retention cleanup deletes finished span work below the
retention floor, the cursor minus ``catch_up_scan_lookback_span_ids``, so no scan may commit
against a position the cursor has left: its inserts could recreate work whose finished rows
were already deleted.
"""

from __future__ import annotations

import asyncio
import logging
import time
from bisect import bisect_right
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from operator import itemgetter
from secrets import token_hex
from typing import Optional

from sqlalchemy import Select, delete, exists, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.config import get_env_enable_prometheus, get_env_online_eval_retention_seconds
from phoenix.db import models
from phoenix.db.eval_work import terminal_index_predicate
from phoenix.db.helpers import current_database_time
from phoenix.db.insertion.helpers import OnConflict, insert_on_conflict
from phoenix.server.online_eval.clock import VISIBILITY_LAG_SECONDS
from phoenix.server.online_eval.derivation import sample_key
from phoenix.server.online_eval.leases import ScanLease
from phoenix.server.online_eval.project_evaluator_resolution import (
    load_enabled_project_evaluator_pairs,
    resolve_project_evaluators_bulk,
)
from phoenix.server.online_eval.project_evaluator_state import (
    load_span_high_water,
    load_states,
    lower_span_starts,
)
from phoenix.server.prometheus import (
    ONLINE_EVAL_ADDED_WORK_UNITS,
    ONLINE_EVAL_INGEST_SPANS_PER_SECOND,
    ONLINE_EVAL_SPAN_CURSOR_LAG_SPAN_IDS,
)
from phoenix.server.types import DaemonTask, DbSessionFactory
from phoenix.trace.dsl.filter import SpanFilter

logger = logging.getLogger(__name__)

TICK_INTERVAL_SECONDS = 10.0
CATCH_UP_SCAN_INTERVAL_SECONDS = 3600.0
CATCH_UP_SCAN_LOOKBACK_SPAN_IDS = 100_000
"""How far behind the cursor the catch-up scan reads. Retention cleanup keeps finished work
this far behind the cursor, so a catch-up scan never queues a span whose finished work was
deleted."""
MAX_SPAN_IDS_PER_TICK = 10_000

_INSERT_BATCH_SIZE = 1000
_WORK_UNIT_UNIQUE_BY = ("span_rowid", "project_evaluator_id")


@dataclass(frozen=True)
class _ActiveProjectEvaluator:
    project_evaluator_id: int
    project_id: int
    sampling_rate: float
    span_filter: SpanFilter
    span_start_rowid: Optional[int] = None

    def scan_stmt(self, low_exclusive: int, high_inclusive: int) -> Select[int]:
        if self.span_start_rowid is not None:
            low_exclusive = max(low_exclusive, self.span_start_rowid)
        stmt = (
            select(models.Span.id)
            .join(models.Trace, models.Span.trace_rowid == models.Trace.id)
            .where(models.Trace.project_rowid == self.project_id)
            .where(models.Span.id > low_exclusive, models.Span.id <= high_inclusive)
        )
        return self.span_filter(stmt)

    def new_work_scan_stmt(self, low_exclusive: int, high_inclusive: int) -> Select[int]:
        return self.scan_stmt(low_exclusive, high_inclusive).where(
            ~exists(
                select(1).where(
                    models.EvalWorkUnit.span_rowid == models.Span.id,
                    models.EvalWorkUnit.project_evaluator_id == self.project_evaluator_id,
                )
            ),
        )

    def sampled(self, span_ids: list[int]) -> list[int]:
        return [sid for sid in span_ids if sample_key(sid) < self.sampling_rate]


@dataclass(frozen=True)
class _Observation:
    """A scan window as it was read: the span ids above ``low_exclusive`` through the high
    water, where the window ends, its gaps as the first and last id of each run of ids that
    were absent, and the database time just after the ids were read."""

    low_exclusive: int
    high_water: int
    gaps: tuple[tuple[int, int], ...]
    observed_at: datetime


def _gaps_without(
    gaps: tuple[tuple[int, int], ...], span_ids: list[int]
) -> tuple[tuple[int, int], ...]:
    """The gaps left once ``span_ids``, ascending ids inside them, are no longer absent."""
    remaining_gaps: list[tuple[int, int]] = []
    remaining_span_ids = iter(span_ids)
    span_id = next(remaining_span_ids, None)
    for first_gap_id, last_gap_id in gaps:
        while span_id is not None and span_id <= last_gap_id:
            if span_id > first_gap_id:
                remaining_gaps.append((first_gap_id, span_id - 1))
            first_gap_id = span_id + 1
            span_id = next(remaining_span_ids, None)
        if first_gap_id <= last_gap_id:
            remaining_gaps.append((first_gap_id, last_gap_id))
    return tuple(remaining_gaps)


class SpanEvaluationProducer(DaemonTask):
    """Add span evaluations from the span arrival log.

    The span cursor, ``produced_through_id``, is a position in that log: every span at or
    below it has had the full visibility lag, so it was scanned when its window was read or,
    if it committed after that, when the window was settled. Spans above it may already
    have work. The cursor starts at the newest span, so older spans are reached only by the
    catch-up scan's lookback (``catch_up_scan_lookback_span_ids``), and no scan reaches an
    evaluator's span start (``project_evaluator_state.span_start_rowid``), the newest span
    when the evaluator was created, enabled, or given a new filter or sampling rate. Trace
    and session evaluations are added by the sweeping producers instead: a trace or session
    is due when it goes quiet, which no position in an arrival log can express.
    """

    def __init__(
        self,
        db: DbSessionFactory,
        *,
        tick_interval_seconds: float = TICK_INTERVAL_SECONDS,
        visibility_lag_seconds: float = VISIBILITY_LAG_SECONDS,
        catch_up_scan_interval_seconds: float = CATCH_UP_SCAN_INTERVAL_SECONDS,
        catch_up_scan_lookback_span_ids: int = CATCH_UP_SCAN_LOOKBACK_SPAN_IDS,
        max_span_ids_per_tick: int = MAX_SPAN_IDS_PER_TICK,
    ) -> None:
        super().__init__()
        self._db = db
        self._tick_interval_seconds = tick_interval_seconds
        self._lease = ScanLease(db, name="span-producer", holder=f"span-producer-{token_hex(8)}")
        self._visibility_lag_seconds = visibility_lag_seconds
        self._catch_up_scan_interval_seconds = catch_up_scan_interval_seconds
        self._catch_up_scan_lookback_span_ids = catch_up_scan_lookback_span_ids
        self._max_span_ids_per_tick = max_span_ids_per_tick
        self._retention_seconds = get_env_online_eval_retention_seconds()
        self._last_catch_up_scan_at = time.monotonic()
        self._publish_metrics = get_env_enable_prometheus()
        ONLINE_EVAL_ADDED_WORK_UNITS.labels(evaluation_target="SPAN")
        self._last_ingest_sample: Optional[tuple[int, datetime]] = None
        self._observations: deque[_Observation] = deque()
        self._window_was_cut = False

    async def _run(self) -> None:
        try:
            while self._running:
                window_was_cut = False
                try:
                    window_was_cut = await self._tick()
                except Exception:
                    logger.exception("Online-eval span producer tick failed")
                await asyncio.sleep(0 if window_was_cut else self._tick_interval_seconds)
        finally:
            # A second cancellation while stop() drains would abort the release and leave the
            # lease held until its 90 s TTL expires; the shield keeps the release running.
            await asyncio.shield(asyncio.ensure_future(self._lease.release()))

    async def _tick(self) -> bool:
        """Run one tick, returning whether its scan window was cut, so that more spans are
        already there to read."""
        if not await self._lease.acquire():
            return False
        async with self._db() as session:
            now = await current_database_time(session, self._db.dialect)
            cursor = await self._load_cursor(session)
        if cursor is None:
            return False
        if self._db.should_not_insert_or_update:
            await self._retention_cleanup(now)
            return False
        cursor = await self._clamp_cursor(cursor)
        if cursor is None:
            return False
        produced_through_id = cursor.produced_through_id
        if self._observations and self._observations[0].low_exclusive != produced_through_id:
            self._observations.clear()

        await self._retention_cleanup(now)

        active = await self._load_active_project_evaluators()
        if not await self._lease.renew():
            return False

        while (
            self._observations
            and (now - self._observations[0].observed_at).total_seconds()
            >= self._visibility_lag_seconds
        ):
            observation = self._observations[0]
            if not await self._settle_observation(active, observation):
                return False
            produced_through_id = observation.high_water

        # While the producer is behind, the unsettled range is long; its gaps wait for the settle.
        if not self._window_was_cut and not await self._scan_gaps(active, produced_through_id):
            return False

        window_was_cut = await self._scan_next_window(active, produced_through_id)
        if window_was_cut is None:
            return False
        self._window_was_cut = window_was_cut

        if time.monotonic() - self._last_catch_up_scan_at >= self._catch_up_scan_interval_seconds:
            if not await self._lease.renew():
                return False
            await self._catch_up_scan(active, produced_through_id)
            self._last_catch_up_scan_at = time.monotonic()
        return window_was_cut

    async def _load_cursor(self, session: AsyncSession) -> Optional[models.EvalSpanCursor]:
        """Read the cursor, starting it at the current span high water on first use."""
        cursor = await session.get(models.EvalSpanCursor, models.SPAN_CURSOR_ID)
        if cursor is not None or self._db.should_not_insert_or_update:
            return cursor
        high_water = await load_span_high_water(session)
        await session.execute(
            insert_on_conflict(
                {"id": models.SPAN_CURSOR_ID, "produced_through_id": high_water},
                table=models.EvalSpanCursor,
                dialect=self._db.dialect,
                unique_by=("id",),
                on_conflict=OnConflict.DO_NOTHING,
                constraint_name="pk_eval_span_cursors",
            )
        )
        return await session.get(models.EvalSpanCursor, models.SPAN_CURSOR_ID)

    async def _clamp_cursor(self, cursor: models.EvalSpanCursor) -> Optional[models.EvalSpanCursor]:
        """Lower the cursor and every span start above the live span high water to it, or
        return None if another producer moved the cursor since it was loaded. SQLite reuses
        the ids of deleted newest spans, so new spans arrive at or below the old positions."""
        async with self._db() as session:
            max_span_id = await load_span_high_water(session)
            await lower_span_starts(session, max_span_id)
            if self._observations and max_span_id < self._observations[-1].high_water:
                # The reused ids can fall inside windows already read.
                self._observations.clear()
            if max_span_id >= cursor.produced_through_id:
                return cursor
            return await session.scalar(
                update(models.EvalSpanCursor)
                .where(
                    models.EvalSpanCursor.id == models.SPAN_CURSOR_ID,
                    models.EvalSpanCursor.produced_through_id == cursor.produced_through_id,
                )
                .values(produced_through_id=max_span_id)
                .returning(models.EvalSpanCursor)
            )

    async def _retention_cleanup(self, now: datetime) -> None:
        retention_cutoff = now - timedelta(seconds=self._retention_seconds)
        # Finished rows inside the catch-up scan's lookback are never deleted, regardless of
        # age: they keep the catch-up scan from queueing their spans again.
        retention_floor = (
            select(
                models.EvalSpanCursor.produced_through_id - self._catch_up_scan_lookback_span_ids
            )
            .where(models.EvalSpanCursor.id == models.SPAN_CURSOR_ID)
            .scalar_subquery()
        )
        async with self._db() as session:
            await session.execute(
                delete(models.EvalWorkUnit).where(
                    # SQLite reads a partial index only when the query repeats its predicate.
                    text(terminal_index_predicate()),
                    models.EvalWorkUnit.updated_at < retention_cutoff,
                    models.EvalWorkUnit.span_rowid < retention_floor,
                )
            )

    async def _load_active_project_evaluators(self) -> list[_ActiveProjectEvaluator]:
        """Load and resolve enabled project evaluators into scan-ready form.

        Skip policy: only *persistent* per-evaluator conditions (no resolvable
        version, filter fails to compile) are logged and skipped, so one bad
        project evaluator cannot stall the shared cursor forever. Anything else — e.g. a
        transient DB error during version resolution — propagates and aborts
        the tick without advancing the cursor (fail closed): advancing is an
        implicit claim that every enabled project evaluator either queued or
        deliberately skipped the window, and a project evaluator that failed to load
        transiently did neither.
        """
        active: list[_ActiveProjectEvaluator] = []
        async with self._db() as session:
            project_evaluator_pairs = await load_enabled_project_evaluator_pairs(session, "SPAN")
            resolved_project_evaluators = await resolve_project_evaluators_bulk(
                session, project_evaluator_pairs
            )
            states = await load_states(
                session, [project_evaluator.id for project_evaluator, _ in project_evaluator_pairs]
            )
            for (project_evaluator, evaluator), resolved in zip(
                project_evaluator_pairs,
                resolved_project_evaluators,
                strict=True,
            ):
                # NOT wrapped in a per-evaluator except: an unexpected exception
                # here (e.g. a transient DB error on a version lookup) must
                # abort the tick so the cursor cannot advance past a window
                # this project evaluator never scanned. See the docstring's skip policy.
                if resolved is None:
                    logger.warning(
                        f"Skipping project evaluator {project_evaluator.id}: "
                        f"no resolvable version for evaluator {evaluator.id}"
                    )
                    continue
                try:
                    span_filter = SpanFilter(resolved.filter_condition)
                except Exception:
                    # SpanFilter construction is pure parsing (no I/O), so a
                    # failure here is deterministic — a persistent condition,
                    # same as an unresolvable version: skip-and-advance rather
                    # than stalling every other project evaluator on one bad DSL string.
                    logger.exception(
                        f"Skipping project evaluator {project_evaluator.id}: "
                        "filter_condition failed to compile"
                    )
                    continue
                active.append(
                    _ActiveProjectEvaluator(
                        project_evaluator_id=project_evaluator.id,
                        project_id=project_evaluator.project_id,
                        sampling_rate=project_evaluator.sampling_rate,
                        span_filter=span_filter,
                        span_start_rowid=(
                            state.span_start_rowid
                            if (state := states.get(project_evaluator.id))
                            else None
                        ),
                    )
                )
        return active

    async def _scan_next_window(
        self,
        active: list[_ActiveProjectEvaluator],
        produced_through_id: int,
    ) -> Optional[bool]:
        """Read the next scan window, queue its work, and keep it as an observation, returning
        whether the window was cut with more span ids there to read. If another producer moved
        the cursor, nothing is written, the observations are discarded, and None is returned."""
        low_exclusive = (
            self._observations[-1].high_water if self._observations else produced_through_id
        )
        async with self._db() as session:
            # The ids are read before the evaluator scans. Under READ COMMITTED each statement
            # reads its own snapshot, so a span that commits in between is both a gap and
            # scanned; read after the scans, it would be neither.
            read_span_ids = list(
                await session.scalars(
                    select(models.Span.id)
                    .where(models.Span.id > low_exclusive)
                    .order_by(models.Span.id)
                    .limit(self._max_span_ids_per_tick)
                )
            )
            observed_at = await current_database_time(session, self._db.dialect)
            # Below the first span of a table that was empty there is no run of ids to bound.
            window_start = (
                read_span_ids[0] - 1
                if read_span_ids and low_exclusive == models.SPAN_ROWID_FLOOR
                else low_exclusive
            )
            high_water = min(
                read_span_ids[-1] if read_span_ids else low_exclusive,
                window_start + self._max_span_ids_per_tick,
            )
            span_ids = read_span_ids[: bisect_right(read_span_ids, high_water)]
            queued_count = 0
            if span_ids:
                queued_count = await self._queue_window(session, active, low_exclusive, high_water)
                if not await self._cursor_is_at(session, produced_through_id):
                    await session.rollback()
                    self._observations.clear()
                    logger.warning("Online-eval span producer scan rolled back: the cursor moved")
                    return None
        self._count_queued(queued_count)
        if read_span_ids:
            self._observations.append(
                _Observation(
                    low_exclusive=low_exclusive,
                    high_water=high_water,
                    gaps=tuple(
                        (previous_id + 1, span_id - 1)
                        for previous_id, span_id in zip(
                            [low_exclusive, *span_ids], [*span_ids, high_water + 1]
                        )
                        if span_id > previous_id + 1
                    ),
                    observed_at=observed_at,
                )
            )
        oldest_span_position = produced_through_id
        for first_gap_id, last_gap_id in (
            gap for observation in self._observations for gap in observation.gaps
        ):
            if first_gap_id != oldest_span_position + 1:
                break
            oldest_span_position = last_gap_id
        self._publish_span_cursor_lag(high_water - oldest_span_position)
        read_was_full = len(read_span_ids) == self._max_span_ids_per_tick
        window_was_cut = read_was_full or len(span_ids) < len(read_span_ids)
        if not window_was_cut and high_water != models.SPAN_ROWID_FLOOR:
            self._publish_ingest_rate(high_water, observed_at)
        return window_was_cut

    async def _scan_gaps(
        self,
        active: list[_ActiveProjectEvaluator],
        produced_through_id: int,
    ) -> bool:
        """Queue work for the gap ids that now exist in the observations not yet settled, and
        take those ids out of their gaps. If another producer moved the cursor, nothing is
        written, the observations are discarded, and False is returned."""
        gaps = tuple(gap for observation in self._observations for gap in observation.gaps)
        if not gaps:
            return True
        async with self._db() as session:
            queued_count, gap_span_ids = await self._queue_gap_spans(session, active, gaps)
            if queued_count and not await self._cursor_is_at(session, produced_through_id):
                await session.rollback()
                self._observations.clear()
                logger.warning("Online-eval span producer scan rolled back: the cursor moved")
                return False
        self._count_queued(queued_count)
        if gap_span_ids:
            self._observations = deque(
                replace(
                    observation,
                    gaps=_gaps_without(
                        observation.gaps,
                        gap_span_ids[
                            bisect_right(gap_span_ids, observation.low_exclusive) : bisect_right(
                                gap_span_ids, observation.high_water
                            )
                        ],
                    ),
                )
                for observation in self._observations
            )
        return True

    async def _queue_gap_spans(
        self,
        session: AsyncSession,
        active: list[_ActiveProjectEvaluator],
        gaps: tuple[tuple[int, int], ...],
    ) -> tuple[int, list[int]]:
        """Queue work for the ids in ``gaps`` that now exist, returning how many rows were
        queued and those ids."""
        if not gaps:
            return 0, []
        gap_span_ids: list[int] = []
        for span_id in await session.scalars(
            select(models.Span.id)
            .where(models.Span.id.between(gaps[0][0], gaps[-1][1]))
            .order_by(models.Span.id)
        ):
            _, last_gap_id = gaps[bisect_right(gaps, span_id, key=itemgetter(0)) - 1]
            if span_id <= last_gap_id:
                gap_span_ids.append(span_id)
        if not gap_span_ids:
            return 0, []
        queued_count = await self._queue_window(
            session, active, gap_span_ids[0] - 1, gap_span_ids[-1], span_ids=gap_span_ids
        )
        return queued_count, gap_span_ids

    async def _settle_observation(
        self,
        active: list[_ActiveProjectEvaluator],
        observation: _Observation,
    ) -> bool:
        """Queue work for the observation's remaining gap ids that now exist and move the cursor
        to its high water, returning whether the cursor moved. If another producer moved the cursor,
        nothing is written and the observations are discarded."""
        async with self._db() as session:
            queued_count, _ = await self._queue_gap_spans(session, active, observation.gaps)
            advanced = (
                await session.scalar(
                    update(models.EvalSpanCursor)
                    .where(
                        models.EvalSpanCursor.id == models.SPAN_CURSOR_ID,
                        models.EvalSpanCursor.produced_through_id == observation.low_exclusive,
                    )
                    .values(produced_through_id=observation.high_water)
                    .returning(models.EvalSpanCursor.id)
                )
                is not None
            )
            if not advanced:
                await session.rollback()
                self._observations.clear()
                logger.warning("Online-eval span producer scan rolled back: the cursor moved")
                return False
        self._count_queued(queued_count)
        self._observations.popleft()
        return True

    def _publish_span_cursor_lag(self, lag: int) -> None:
        """How far the high water has run ahead of the span cursor, counted from the oldest span
        above it."""
        if self._publish_metrics:
            ONLINE_EVAL_SPAN_CURSOR_LAG_SPAN_IDS.set(lag)

    def _publish_ingest_rate(self, high_water: int, observed_at: datetime) -> None:
        """Span arrival rate, differenced across this producer's reads that reached the newest
        span.

        Sampled at the producer's tick because the producer is what observes the high
        water; reading it from a consumer took the sample at the wrong cadence and went dark
        whenever consumers did.
        """
        previous, self._last_ingest_sample = self._last_ingest_sample, (high_water, observed_at)
        if not self._publish_metrics or previous is None:
            return
        last_high_water, last_observed_at = previous
        elapsed = (observed_at - last_observed_at).total_seconds()
        if elapsed > 0:
            ONLINE_EVAL_INGEST_SPANS_PER_SECOND.set(max(high_water - last_high_water, 0) / elapsed)

    async def _catch_up_scan(
        self,
        active: list[_ActiveProjectEvaluator],
        span_cursor: int,
    ) -> None:
        """Queue the work the lookback window still needs."""
        if span_cursor <= models.SPAN_ROWID_FLOOR:
            return
        # Window is [span_cursor - lookback, span_cursor], matching the retention floor
        # exactly so every retained finished row is inside the scanned range.
        low_exclusive = max(
            span_cursor - self._catch_up_scan_lookback_span_ids - 1, models.SPAN_ROWID_FLOOR
        )
        async with self._db() as session:
            queued_count = await self._queue_window(session, active, low_exclusive, span_cursor)
            if not await self._cursor_is_at(session, span_cursor):
                await session.rollback()
                logger.warning("Online-eval catch-up scan rolled back: the cursor moved")
                return
        self._count_queued(queued_count)

    async def _cursor_is_at(self, session: AsyncSession, position: int) -> bool:
        """Whether the cursor still holds the position a scan was taken against.

        Once the cursor moves, its holder's retention cleanup may delete finished work in the
        scanned window before a scan reads it, and committing that scan's inserts recreates
        the work.
        """
        produced_through_id = await session.scalar(
            select(models.EvalSpanCursor.produced_through_id).where(
                models.EvalSpanCursor.id == models.SPAN_CURSOR_ID
            )
        )
        return produced_through_id == position

    async def _queue_window(
        self,
        session: AsyncSession,
        active: list[_ActiveProjectEvaluator],
        low_exclusive: int,
        high_inclusive: int,
        *,
        span_ids: Optional[list[int]] = None,
    ) -> int:
        """Queue every sampled span in the window, or among ``span_ids`` in it, that has no
        work yet, evaluator by evaluator, returning how many rows were queued."""
        queued_count = 0
        for project_evaluator in active:
            sampled_span_ids = project_evaluator.sampled(
                await self._scan(
                    session, project_evaluator, low_exclusive, high_inclusive, span_ids=span_ids
                )
            )
            queued_count += await self._insert_work_units(
                session, project_evaluator, sampled_span_ids
            )
        return queued_count

    async def _scan(
        self,
        session: AsyncSession,
        project_evaluator: _ActiveProjectEvaluator,
        low_exclusive: int,
        high_inclusive: int,
        *,
        span_ids: Optional[list[int]] = None,
    ) -> list[int]:
        """Span ids in the window, or among ``span_ids`` in it, that still need work for this
        evaluator; none when its filter fails when run, so one broken filter does not hold the
        cursor for the rest."""
        try:
            stmt = project_evaluator.new_work_scan_stmt(low_exclusive, high_inclusive)
            if span_ids is not None:
                stmt = stmt.where(models.Span.id.in_(span_ids))
            async with session.begin_nested():
                return list(await session.scalars(stmt))
        except (DBAPIError, OverflowError) as error:
            logger.warning(
                f"Skipping project evaluator {project_evaluator.project_evaluator_id} for span "
                f"ids {low_exclusive + 1} to {high_inclusive}: its filter condition failed when "
                f"run: {error.orig if isinstance(error, DBAPIError) else error}"
            )
            return []

    async def _insert_work_units(
        self,
        session: AsyncSession,
        project_evaluator: _ActiveProjectEvaluator,
        span_ids: list[int],
    ) -> int:
        """Insert PENDING work for the spans that have none, returning how many rows."""
        if not span_ids:
            return 0
        inserted_count = 0
        records = [
            {
                "span_rowid": span_rowid,
                "project_evaluator_id": project_evaluator.project_evaluator_id,
            }
            for span_rowid in span_ids
        ]
        for start in range(0, len(records), _INSERT_BATCH_SIZE):
            batch = records[start : start + _INSERT_BATCH_SIZE]
            inserted_ids = await session.scalars(
                insert_on_conflict(
                    *batch,
                    table=models.EvalWorkUnit,
                    dialect=self._db.dialect,
                    unique_by=_WORK_UNIT_UNIQUE_BY,
                    on_conflict=OnConflict.DO_NOTHING,
                ).returning(models.EvalWorkUnit.id)
            )
            inserted_count += len(inserted_ids.all())
        return inserted_count

    def _count_queued(self, queued_count: int) -> None:
        """Count work queued by a scan whose transaction has committed."""
        if self._publish_metrics and queued_count:
            ONLINE_EVAL_ADDED_WORK_UNITS.labels(evaluation_target="SPAN").inc(queued_count)
