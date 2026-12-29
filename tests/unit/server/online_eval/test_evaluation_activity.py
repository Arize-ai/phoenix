from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import pytest
import sqlalchemy as sa
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.input_types.TimeBinConfig import TimeBucketSpec
from phoenix.server.online_eval.evaluation_activity import (
    ActivityBinGroup,
    ActivityGroup,
    EvaluationCountBin,
    EvaluationLag,
    load_evaluation_activity,
    load_evaluation_count_series,
    load_evaluation_lags,
)
from phoenix.server.types import DbSessionFactory
from tests.unit.graphql import AsyncGraphQLClient

from ..._helpers import _add_project, _add_project_session, _add_span, _add_trace
from .test_span_producer import _seed_criteria

_NOON = datetime(2026, 10, 1, 12, tzinfo=timezone.utc)
_HOURLY = TimeBucketSpec()
_EVERY_BIN_FIELD: dict[str, Any] = dict(time_bins=_HOURLY, read_queue_size=True)


def _at(hour: int, minute: int = 0) -> datetime:
    return _NOON.replace(hour=hour, minute=minute)


def _approx(value: float) -> Any:
    return pytest.approx(value)


def _lag(p50: float, p95: float, p99: float) -> EvaluationLag:
    return EvaluationLag(
        p50_seconds=_approx(p50), p95_seconds=_approx(p95), p99_seconds=_approx(p99)
    )


@dataclass(frozen=True)
class _Seeded:
    first_project_id: int
    second_project_id: int
    span_evaluator_id: int
    trace_evaluator_id: int
    session_evaluator_id: int


async def _seed(db: DbSessionFactory) -> _Seeded:
    """Two projects: the first with a span and a trace evaluator, the second with a session
    evaluator. Times are on 2026-10-01; queued -> result in each comment."""
    async with db() as session:
        first, second = await _add_project(session), await _add_project(session)
    _, span_evaluator_id = await _seed_criteria(db, first.id)
    _, trace_evaluator_id = await _seed_criteria(db, first.id, evaluation_target="TRACE")
    _, session_evaluator_id = await _seed_criteria(db, second.id, evaluation_target="SESSION")

    async with db() as session:
        trace = await _add_trace(session, first)

        async def span_unit(
            status: str, created_at: datetime, updated_at: Optional[datetime] = None
        ) -> models.EvalWorkUnit:
            return models.EvalWorkUnit(
                span_rowid=(await _add_span(session, trace)).id,
                project_evaluator_id=span_evaluator_id,
                status=status,
                created_at=created_at,
                updated_at=updated_at or created_at,
            )

        async def trace_unit(
            status: str, created_at: datetime, updated_at: Optional[datetime] = None
        ) -> models.EvalTraceWorkUnit:
            return models.EvalTraceWorkUnit(
                trace_rowid=(await _add_trace(session, first)).id,
                project_evaluator_id=trace_evaluator_id,
                decided_through=created_at,
                status=status,
                created_at=created_at,
                updated_at=updated_at or created_at,
            )

        async def session_unit(
            status: str, created_at: datetime, updated_at: datetime
        ) -> models.EvalSessionWorkUnit:
            return models.EvalSessionWorkUnit(
                project_session_rowid=(await _add_project_session(session, second)).id,
                project_evaluator_id=session_evaluator_id,
                decided_through=created_at,
                status=status,
                created_at=created_at,
                updated_at=updated_at,
            )

        session.add_all(
            [
                await span_unit("DONE", _at(11, 50), _at(12, 10)),  # 1200 s
                await span_unit("DONE", _at(12, 20), _at(13, 5)),  # 2700 s
                await span_unit("FAILED", _at(13, 10), _at(13, 20)),  # 600 s
                await span_unit("PENDING", _at(14, 30)),
                await span_unit("RUNNING", _at(11)),
                # Cleared before it ran: in the queue for 10 minutes, but never evaluated.
                await span_unit("DROPPED", _at(12, 40), _at(12, 50)),
                await trace_unit("DONE", _at(12, 5), _at(12, 15)),  # 600 s
                # Declined when scheduled: never in the queue.
                await trace_unit("SAMPLED_OUT", _at(12, 30)),
                await trace_unit("ERROR", _at(14, 10)),
                await session_unit("EXPIRED", _at(13, 30), _at(14, 30)),  # 3600 s
                # Completed after the range.
                await session_unit("DONE", _at(15, 30), _at(15, 40)),
            ]
        )
        await session.flush()

        trace_project_ids = {
            project_evaluator.id: project_evaluator.trace_project_id
            for project_evaluator in [
                await session.get_one(models.ProjectEvaluator, span_evaluator_id),
                await session.get_one(models.ProjectEvaluator, session_evaluator_id),
            ]
        }
        for project_evaluator_id, started_at, costs in (
            (span_evaluator_id, _at(12, 30), (0.5, 0.25)),
            (span_evaluator_id, _at(14, 10), (1.0,)),
            (span_evaluator_id, _at(11), (100.0,)),
            (session_evaluator_id, _at(13, 15), (2.0,)),
        ):
            evaluator_trace = models.Trace(
                trace_id=f"{project_evaluator_id}-{started_at.isoformat()}",
                project_rowid=trace_project_ids[project_evaluator_id],
                start_time=started_at,
                end_time=started_at + timedelta(seconds=1),
            )
            session.add(evaluator_trace)
            await session.flush()
            for cost in costs:
                span = await _add_span(session, evaluator_trace, start_time=started_at)
                session.add(
                    models.SpanCost(
                        span_rowid=span.id,
                        trace_rowid=evaluator_trace.id,
                        span_start_time=started_at,
                        total_cost=cost,
                    )
                )
    return _Seeded(
        first_project_id=first.id,
        second_project_id=second.id,
        span_evaluator_id=span_evaluator_id,
        trace_evaluator_id=trace_evaluator_id,
        session_evaluator_id=session_evaluator_id,
    )


async def test_lag_percentiles_over_evaluations_that_ran(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    lags = await load_evaluation_lags(
        db,
        [seeded.span_evaluator_id, seeded.trace_evaluator_id, seeded.session_evaluator_id],
        _at(12),
        _at(15),
    )
    assert lags == {
        # 600, 1200, 2700: the DROPPED, queued, and running evaluations have no lag.
        seeded.span_evaluator_id: _lag(1200, 2550, 2670),
        seeded.trace_evaluator_id: _lag(600, 600, 600),
        seeded.session_evaluator_id: _lag(3600, 3600, 3600),
    }
    # Completed at 13:05 and 13:20; the range end is exclusive.
    assert await load_evaluation_lags(db, [seeded.span_evaluator_id], _at(13), _at(13, 20)) == {
        seeded.span_evaluator_id: _lag(2700, 2700, 2700)
    }


async def test_count_series_has_every_bin_for_every_evaluator(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    span, trace, session = (
        seeded.span_evaluator_id,
        seeded.trace_evaluator_id,
        seeded.session_evaluator_id,
    )

    assert await load_evaluation_count_series(
        db, [span, trace, session], _at(12), _at(15), _HOURLY
    ) == {
        span: [
            EvaluationCountBin(_at(12), 1, 0),
            EvaluationCountBin(_at(13), 1, 1),
            EvaluationCountBin(_at(14)),
        ],
        trace: [
            EvaluationCountBin(_at(12), 1, 0),
            EvaluationCountBin(_at(13)),
            EvaluationCountBin(_at(14)),
        ],
        # Expired at 14:30.
        session: [
            EvaluationCountBin(_at(12)),
            EvaluationCountBin(_at(13)),
            EvaluationCountBin(_at(14), 0, 1),
        ],
    }
    # Completed at 13:05 and given up on at 13:20; the range end is exclusive.
    assert await load_evaluation_count_series(db, [span], _at(13, 5), _at(13, 20), _HOURLY) == {
        span: [EvaluationCountBin(_at(13), 1, 0)]
    }


async def test_project_activity_is_grouped_by_evaluator(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    activity = await load_evaluation_activity(
        db, project_id=seeded.first_project_id, start=_at(12), end=_at(15), **_EVERY_BIN_FIELD
    )
    project_id = seeded.first_project_id
    span, trace = seeded.span_evaluator_id, seeded.trace_evaluator_id

    assert (activity.evaluated_count, activity.failed_count) == (3, 1)
    assert activity.cost == _approx(1.75)
    assert activity.groups == (
        # Evaluator traces of 1 second each started at 12:30 and 14:10.
        ActivityGroup(project_id, span, 2, 1, _approx(1.75), _approx(2)),
        ActivityGroup(project_id, trace, 1, 0, None, None),
    )
    assert [activity_bin.timestamp for activity_bin in activity.series] == [
        _at(12),
        _at(13),
        _at(14),
    ]
    assert [activity_bin.groups for activity_bin in activity.series] == [
        (
            ActivityBinGroup(
                project_id, span, 1, 0, 2, _approx(1200), _approx(0.75), removed_count=1
            ),
            ActivityBinGroup(project_id, trace, 1, 0, 1, _approx(600), None),
        ),
        (ActivityBinGroup(project_id, span, 1, 1, 1, _approx(2595), None),),
        (
            ActivityBinGroup(project_id, span, 0, 0, 1, None, _approx(1.0)),
            ActivityBinGroup(project_id, trace, 0, 0, 1, None, None),
        ),
    ]
    assert [activity_bin.queue_size for activity_bin in activity.series] == [2, 1, 3]


async def test_server_activity_is_grouped_by_project(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    activity = await load_evaluation_activity(
        db, project_id=None, start=_at(12), end=_at(15), **_EVERY_BIN_FIELD
    )
    first, second = seeded.first_project_id, seeded.second_project_id

    assert (activity.evaluated_count, activity.failed_count) == (3, 2)
    assert activity.cost == _approx(3.75)
    assert activity.groups == (
        ActivityGroup(first, None, 3, 1, _approx(1.75), _approx(2)),
        ActivityGroup(second, None, 0, 1, _approx(2.0), _approx(1)),
    )
    assert [activity_bin.groups for activity_bin in activity.series] == [
        (ActivityBinGroup(first, None, 2, 0, 3, _approx(1170), _approx(0.75), removed_count=1),),
        (
            ActivityBinGroup(first, None, 1, 1, 1, _approx(2595), None),
            ActivityBinGroup(second, None, 0, 0, 1, None, _approx(2.0)),
        ),
        (
            ActivityBinGroup(first, None, 0, 0, 2, None, _approx(1.0)),
            ActivityBinGroup(second, None, 0, 1, 0, _approx(3600), None),
        ),
    ]
    assert [activity_bin.queue_size for activity_bin in activity.series] == [2, 2, 3]


async def test_server_activity_can_be_grouped_by_evaluator(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    activity = await load_evaluation_activity(
        db,
        project_id=None,
        start=_at(12),
        end=_at(15),
        by_evaluator=True,
        **_EVERY_BIN_FIELD,
    )
    first, second = seeded.first_project_id, seeded.second_project_id
    span, trace = seeded.span_evaluator_id, seeded.trace_evaluator_id
    session = seeded.session_evaluator_id

    assert (activity.evaluated_count, activity.failed_count) == (3, 2)
    assert activity.cost == _approx(3.75)
    assert activity.groups == (
        ActivityGroup(first, span, 2, 1, _approx(1.75), _approx(2)),
        ActivityGroup(first, trace, 1, 0, None, None),
        ActivityGroup(second, session, 0, 1, _approx(2.0), _approx(1)),
    )
    assert [activity_bin.groups for activity_bin in activity.series][1] == (
        ActivityBinGroup(first, span, 1, 1, 1, _approx(2595), None),
        ActivityBinGroup(second, session, 0, 0, 1, None, _approx(2.0)),
    )


async def test_activity_says_when_it_leaves_out_untraced_evaluators(
    db: DbSessionFactory,
) -> None:
    """An enabled evaluator with tracing off adds no cost, and the activity of its scope says
    so; a disabled one, or one in another project, does not count."""
    seeded = await _seed(db)
    first_project = await load_evaluation_activity(
        db, project_id=seeded.first_project_id, start=_at(12), end=_at(15), time_bins=_HOURLY
    )
    assert first_project.excludes_untraced_evaluators is False

    async with db() as session:
        await session.execute(
            sa.update(models.ProjectEvaluator)
            .where(models.ProjectEvaluator.id == seeded.trace_evaluator_id)
            .values(tracing_enabled=False)
        )
    first_project, second_project, server = [
        await load_evaluation_activity(
            db, project_id=project_id, start=_at(12), end=_at(15), time_bins=_HOURLY
        )
        for project_id in (seeded.first_project_id, seeded.second_project_id, None)
    ]
    assert first_project.excludes_untraced_evaluators is True
    assert second_project.excludes_untraced_evaluators is False
    assert server.excludes_untraced_evaluators is True

    async with db() as session:
        await session.execute(
            sa.update(models.ProjectEvaluator)
            .where(models.ProjectEvaluator.id == seeded.trace_evaluator_id)
            .values(enabled=False)
        )
    server = await load_evaluation_activity(
        db, project_id=None, start=_at(12), end=_at(15), time_bins=_HOURLY
    )
    assert server.excludes_untraced_evaluators is False


@pytest.mark.parametrize(
    "time_bins",
    [
        pytest.param(TimeBucketSpec(unit="minute", units_per_bin=30), id="30-minute"),
        pytest.param(TimeBucketSpec(unit="hour", utc_offset_minutes=330), id="hour-utc+5:30"),
        pytest.param(TimeBucketSpec(unit="day", utc_offset_minutes=-300), id="day-utc-5"),
    ],
)
async def test_activity_bins_follow_the_time_bin_config(
    db: DbSessionFactory, time_bins: TimeBucketSpec
) -> None:
    seeded = await _seed(db)
    activity = await load_evaluation_activity(
        db,
        project_id=seeded.first_project_id,
        start=_at(12),
        end=_at(15),
        time_bins=time_bins,
        read_queue_size=True,
    )
    assert [activity_bin.timestamp for activity_bin in activity.series] == list(
        time_bins.timestamps(_at(12), _at(15))
    )
    bin_groups = [group for activity_bin in activity.series for group in activity_bin.groups]
    assert sum(group.evaluated_count for group in bin_groups) == activity.evaluated_count == 3
    assert sum(group.failed_count for group in bin_groups) == activity.failed_count == 1
    # Queued in the range: two span evaluations at 12:20 and 12:40, one at 13:10 and one at
    # 14:30; trace evaluations at 12:05 and 14:10.
    assert sum(group.added_count for group in bin_groups) == 6
    assert sum(group.cost or 0 for group in bin_groups) == _approx(1.75)
    # Queued or running at 15:00: one PENDING and one RUNNING span evaluation, one trace
    # evaluation awaiting a retry.
    assert activity.series[-1].queue_size == 3


async def test_queue_size_is_read_only_when_asked(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    activity = await load_evaluation_activity(
        db, project_id=seeded.first_project_id, start=_at(12), end=_at(15), time_bins=_HOURLY
    )
    assert activity.series
    assert {activity_bin.queue_size for activity_bin in activity.series} == {0}
    assert activity.evaluated_count == 3


async def _seed_pending(
    db: DbSessionFactory, project: models.Project, created_at: list[datetime]
) -> int:
    _, project_evaluator_id = await _seed_criteria(db, project.id)
    async with db() as session:
        trace = await _add_trace(session, project)
        for at in created_at:
            session.add(
                models.EvalWorkUnit(
                    span_rowid=(await _add_span(session, trace)).id,
                    project_evaluator_id=project_evaluator_id,
                    created_at=at,
                )
            )
    return project_evaluator_id


async def test_queue_size_counts_only_the_projects_own_work(db: DbSessionFactory) -> None:
    async with db() as session:
        project, other_project = await _add_project(session), await _add_project(session)
    await _seed_pending(db, project, [_at(12, 10)])
    await _seed_pending(db, other_project, [_at(12, 20)] * 2)

    activity = await load_evaluation_activity(
        db, project_id=project.id, start=_at(12), end=_at(13), **_EVERY_BIN_FIELD
    )

    assert activity.series[-1].queue_size == 1


async def test_queue_size_counts_only_work_queued_before_the_range_end(
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session)
    await _seed_pending(db, project, [_at(12, 10), _at(14), _at(14)])

    activity = await load_evaluation_activity(
        db, project_id=project.id, start=_at(12), end=_at(13), **_EVERY_BIN_FIELD
    )

    assert activity.series[-1].queue_size == 1


async def test_activity_over_an_empty_range(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    activity = await load_evaluation_activity(
        db, project_id=seeded.first_project_id, start=_at(10), end=_at(11), time_bins=_HOURLY
    )
    assert (activity.evaluated_count, activity.failed_count) == (0, 0)
    assert activity.cost is None
    assert [(group.project_evaluator_id, group.evaluated_count) for group in activity.groups] == [
        (seeded.span_evaluator_id, 0),
        (seeded.trace_evaluator_id, 0),
    ]
    assert [(activity_bin.timestamp, activity_bin.groups) for activity_bin in activity.series] == [
        (_at(10), ())
    ]


async def test_evaluation_activity_group_ids_follow_the_request_not_the_order(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Clients cache groups by ID, so a group's ID names its evaluator within one scope, range
    and grouping: the same in another request for that activity, and different in any other."""
    await _seed(db)
    query = """query ($range: TimeRange!, $otherRange: TimeRange!) {
        timeOnly: evaluationActivity(timeRange: $range, groupBy: PROJECT_EVALUATOR) {
            groups { id projectEvaluator { id } evaluationSeconds }
        }
        withCost: evaluationActivity(timeRange: $range, groupBy: PROJECT_EVALUATOR) {
            groups { id projectEvaluator { id } cost }
        }
        otherRange: evaluationActivity(timeRange: $otherRange, groupBy: PROJECT_EVALUATOR) {
            groups { id projectEvaluator { id } }
        }
        byProject: evaluationActivity(timeRange: $range) {
            groups { id }
        }
    }"""
    response = await gql_client.execute(
        query,
        {
            "range": {"start": _at(12).isoformat(), "end": _at(15).isoformat()},
            "otherRange": {"start": _at(12).isoformat(), "end": _at(14).isoformat()},
        },
    )
    assert not response.errors and response.data

    def ids_by_evaluator(alias: str) -> dict[str, str]:
        assert response.data
        return {
            group["projectEvaluator"]["id"]: group["id"] for group in response.data[alias]["groups"]
        }

    ids = ids_by_evaluator("timeOnly")
    assert len(set(ids.values())) == len(ids) == 3
    assert ids_by_evaluator("withCost") == ids
    other_range_ids = ids_by_evaluator("otherRange")
    assert other_range_ids.keys() == ids.keys()
    assert not set(other_range_ids.values()) & set(ids.values())
    by_project_ids = {group["id"] for group in response.data["byProject"]["groups"]}
    assert not by_project_ids & set(ids.values())


async def test_evaluation_activity_graphql(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    seeded = await _seed(db)
    time_range = {"start": _at(12).isoformat(), "end": _at(15).isoformat()}
    response = await gql_client.execute(
        """query ($projectId: ID!, $timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) {
                evaluatedCount
                groups { project { id } projectEvaluator { id } }
            }
            byEvaluator: evaluationActivity(timeRange: $timeRange, groupBy: PROJECT_EVALUATOR) {
                groups { projectEvaluator { id } evaluationSeconds }
            }
            project: node(id: $projectId) {
                ... on Project {
                    evaluationActivity(timeRange: $timeRange, timeBinConfig: {scale: HOUR}) {
                        evaluatedCount
                        failedCount
                        cost
                        groups { projectEvaluator { id } evaluatedCount failedCount cost }
                        series {
                            timestamp
                            queueSize
                            groups { projectEvaluator { id } addedCount lagP95Seconds }
                        }
                    }
                }
            }
        }""",
        {
            "projectId": str(GlobalID("Project", str(seeded.first_project_id))),
            "timeRange": time_range,
        },
    )
    assert not response.errors and response.data
    span = str(GlobalID("ProjectEvaluator", str(seeded.span_evaluator_id)))
    trace = str(GlobalID("ProjectEvaluator", str(seeded.trace_evaluator_id)))

    server = response.data["evaluationActivity"]
    assert server["evaluatedCount"] == 3
    assert server["groups"] == [
        {"project": {"id": str(GlobalID("Project", str(project_id)))}, "projectEvaluator": None}
        for project_id in (seeded.first_project_id, seeded.second_project_id)
    ]
    session = str(GlobalID("ProjectEvaluator", str(seeded.session_evaluator_id)))
    assert response.data["byEvaluator"]["groups"] == [
        {"projectEvaluator": {"id": span}, "evaluationSeconds": _approx(2)},
        {"projectEvaluator": {"id": trace}, "evaluationSeconds": None},
        {"projectEvaluator": {"id": session}, "evaluationSeconds": _approx(1)},
    ]

    project: dict[str, Any] = response.data["project"]["evaluationActivity"]
    assert (project["evaluatedCount"], project["failedCount"]) == (3, 1)
    assert project["cost"] == _approx(1.75)
    assert project["groups"] == [
        {"projectEvaluator": {"id": span}, "evaluatedCount": 2, "failedCount": 1, "cost": 1.75},
        {"projectEvaluator": {"id": trace}, "evaluatedCount": 1, "failedCount": 0, "cost": None},
    ]
    assert [
        datetime.fromisoformat(activity_bin["timestamp"]) for activity_bin in project["series"]
    ] == [_at(12), _at(13), _at(14)]
    assert [activity_bin["queueSize"] for activity_bin in project["series"]] == [2, 1, 3]
    assert project["series"][2]["groups"] == [
        {"projectEvaluator": {"id": span}, "addedCount": 1, "lagP95Seconds": None},
        {"projectEvaluator": {"id": trace}, "addedCount": 1, "lagP95Seconds": None},
    ]


async def test_evaluation_activity_graphql_reads_only_what_is_selected(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from phoenix.server.online_eval import evaluation_activity

    reads: list[set[str]] = []
    load = evaluation_activity.load_evaluation_activity

    async def recording_load(*args: Any, **kwargs: Any) -> Any:
        reads.append({name for name, value in kwargs.items() if name.startswith("read_") and value})
        return await load(*args, **kwargs)

    monkeypatch.setattr(evaluation_activity, "load_evaluation_activity", recording_load)
    time_range = {"start": _at(12).isoformat(), "end": _at(15).isoformat()}
    for query in (
        # A bin's groups are listed from its counts, additions, and cost, so all three are read.
        """query ($timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) { series { groups { addedCount } } }
        }""",
        """query ($timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) { series { timestamp ...Bin } }
        }
        fragment Bin on EvaluationActivityBin { queueSize }""",
        # Groups are ordered by their counts only when a count is selected.
        """query ($timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) { groups { evaluationSeconds } }
        }""",
        """query ($timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) { groups { failedCount } }
        }""",
        """query ($timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) { cost excludesUntracedEvaluators }
        }""",
    ):
        response = await gql_client.execute(query, {"timeRange": time_range})
        assert not response.errors
    assert reads == [
        {"read_counts", "read_added", "read_cost", "read_series"},
        {"read_queue_size", "read_series"},
        {"read_evaluation_seconds"},
        {"read_counts"},
        {"read_cost"},
    ]


async def test_activity_left_unread_stays_empty(db: DbSessionFactory) -> None:
    seeded = await _seed(db)
    activity = await load_evaluation_activity(
        db,
        project_id=None,
        start=_at(12),
        end=_at(15),
        time_bins=_HOURLY,
        read_counts=False,
        read_added=False,
        read_cost=False,
        read_evaluation_seconds=False,
        read_queue_size=True,
    )
    assert (activity.evaluated_count, activity.failed_count, activity.cost) == (0, 0, None)
    # Without counts, groups keep a fixed order.
    assert [group.project_id for group in activity.groups] == [
        seeded.first_project_id,
        seeded.second_project_id,
    ]
    assert all(activity_bin.groups == () for activity_bin in activity.series)
    assert [activity_bin.queue_size for activity_bin in activity.series] == [2, 2, 3]


async def test_project_evaluator_lag_graphql(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    seeded = await _seed(db)
    response = await gql_client.execute(
        """query ($id: ID!, $timeRange: TimeRange!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    lag(timeRange: $timeRange) { p50Seconds p95Seconds p99Seconds }
                    recent: lag { p50Seconds }
                }
            }
        }""",
        {
            "id": str(GlobalID("ProjectEvaluator", str(seeded.span_evaluator_id))),
            "timeRange": {"start": _at(12).isoformat(), "end": _at(15).isoformat()},
        },
    )
    assert not response.errors and response.data
    assert response.data["node"] == {
        "lag": {
            "p50Seconds": _approx(1200),
            "p95Seconds": _approx(2550),
            "p99Seconds": _approx(2670),
        },
        # Nothing completed in the last hour.
        "recent": None,
    }


async def test_lag_without_a_range_reads_every_evaluator_at_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from phoenix.server.api.dataloaders import project_evaluator_lags

    reads: list[tuple[list[int], timedelta]] = []

    async def fake_load_evaluation_lags(
        db: Any, ids: list[int], start: datetime, end: datetime
    ) -> dict[int, EvaluationLag]:
        reads.append((ids, end - start))
        return {id_: _lag(1, 2, 3) for id_ in ids}

    monkeypatch.setattr(project_evaluator_lags, "load_evaluation_lags", fake_load_evaluation_lags)
    loader = project_evaluator_lags.ProjectEvaluatorLagsDataLoader(db=None)  # type: ignore[arg-type]
    lags = await loader.load_many([(1, None, None), (2, None, None), (3, _at(12), None)])
    assert [ids for ids, _ in reads] == [[1, 2], [3]]
    assert reads[0][1] == project_evaluator_lags.DEFAULT_LAG_WINDOW
    assert lags == [_lag(1, 2, 3)] * 3


@pytest.mark.parametrize(
    "time_range, message",
    [
        pytest.param({"end": _at(15)}, "Start time is required", id="no-start"),
        pytest.param(
            {"start": _at(15), "end": _at(12)},
            "End time must not be before start time",
            id="end-first",
        ),
    ],
)
async def test_evaluation_activity_rejects_a_bad_range(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    time_range: dict[str, datetime],
    message: str,
) -> None:
    response = await gql_client.execute(
        """query ($timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) { evaluatedCount }
        }""",
        {"timeRange": {key: value.isoformat() for key, value in time_range.items()}},
    )
    assert response.errors and message in response.errors[0].message


async def test_evaluation_activity_over_a_zero_length_range_is_empty(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    await _seed(db)
    response = await gql_client.execute(
        """query ($timeRange: TimeRange!) {
            evaluationActivity(timeRange: $timeRange) {
                evaluatedCount
                groups { evaluatedCount evaluationSeconds }
            }
        }""",
        {"timeRange": {"start": _at(12).isoformat(), "end": _at(12).isoformat()}},
    )
    assert not response.errors
    assert response.data is not None
    activity = response.data["evaluationActivity"]
    assert activity["evaluatedCount"] == 0
    assert all(group["evaluatedCount"] == 0 for group in activity["groups"])


async def test_count_series_is_read_through_the_project_evaluator(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    seeded = await _seed(db)
    query = """query ($id: ID!, $timeRange: TimeRange!) {
        node(id: $id) {
            ... on ProjectEvaluator {
                evaluationCountTimeSeries(
                    timeRange: $timeRange
                    timeBinConfig: { scale: HOUR, utcOffsetMinutes: 0 }
                ) {
                    data { timestamp evaluatedCount failedCount }
                }
            }
        }
    }"""
    response = await gql_client.execute(
        query,
        variables={
            "id": str(GlobalID("ProjectEvaluator", str(seeded.span_evaluator_id))),
            "timeRange": {"start": _at(12).isoformat(), "end": _at(14).isoformat()},
        },
    )

    assert not response.errors and response.data
    assert response.data["node"]["evaluationCountTimeSeries"]["data"] == [
        {"timestamp": _at(12).isoformat(), "evaluatedCount": 1, "failedCount": 0},
        {"timestamp": _at(13).isoformat(), "evaluatedCount": 1, "failedCount": 1},
    ]


async def test_open_ended_count_series_of_several_evaluators_share_one_read(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from phoenix.server.api.dataloaders import project_evaluator_evaluation_counts

    seeded = await _seed(db)
    reads: list[list[int]] = []

    async def record_read(db: Any, ids: list[int], *args: Any) -> Any:
        reads.append(ids)
        return await load_evaluation_count_series(db, ids, *args)

    monkeypatch.setattr(
        project_evaluator_evaluation_counts, "load_evaluation_count_series", record_read
    )
    response = await gql_client.execute(
        """query ($id: ID!, $timeRange: TimeRange!) {
            node(id: $id) {
                ... on Project {
                    evaluators(first: 10) {
                        edges {
                            node {
                                evaluationCountTimeSeries(
                                    timeRange: $timeRange
                                    timeBinConfig: { scale: YEAR, utcOffsetMinutes: 0 }
                                ) {
                                    data { evaluatedCount }
                                }
                            }
                        }
                    }
                }
            }
        }""",
        variables={
            "id": str(GlobalID("Project", str(seeded.first_project_id))),
            "timeRange": {"start": _at(12).isoformat()},
        },
    )
    assert not response.errors
    assert reads == [sorted([seeded.span_evaluator_id, seeded.trace_evaluator_id])]
