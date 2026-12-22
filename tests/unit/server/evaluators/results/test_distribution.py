from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.db import models
from phoenix.db.types.annotation_configs import (
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    ContinuousOutputConfig,
    FreeformOutputConfig,
    OptimizationDirection,
)
from phoenix.server.api.input_types.TimeRange import TimeRange
from phoenix.server.evaluators.results.distribution import (
    DistributionAccumulator,
    get_evaluator_distribution,
)
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _add_project, _add_trace


def test_histogram_covers_outliers_and_excludes_missing_scores() -> None:
    config = ContinuousOutputConfig(
        type="CONTINUOUS",
        name="score",
        optimization_direction=OptimizationDirection.MINIMIZE,
        lower_bound=0,
        upper_bound=1,
    )
    accumulator = DistributionAccumulator(config, -1, 2, 5, [], 0)
    for score in [-1, 0, 0.5, 1, 2, None, float("inf"), float("nan")]:
        accumulator.add(None, score)
    result = accumulator.result()
    assert result.evaluated_count == 8
    assert result.score_bin_edges is not None
    assert result.score_bin_edges[0] == -1
    assert result.score_bin_edges[-1] == 2
    assert result.score_bin_counts == [1, 0, 0, 1, 0, 1, 1, 0, 0, 1]
    assert result.mean_score == pytest.approx(0.5)
    assert result.score_value_counts is None
    assert result.label_counts is None


def test_histogram_edges_put_boundary_scores_in_correct_bins() -> None:
    config = ContinuousOutputConfig(
        type="CONTINUOUS",
        name="score",
        lower_bound=0,
        upper_bound=1,
        optimization_direction=OptimizationDirection.NONE,
    )
    accumulator = DistributionAccumulator(config, 0, 1, 3, [], 0)
    for score in [0, 0.5, 1]:
        accumulator.add(None, score)
    assert accumulator.result().score_bin_counts == [1, 0, 0, 0, 0, 1, 0, 0, 0, 1]


def test_mixed_outputs_preserve_label_only_results() -> None:
    config = CategoricalOutputConfig(
        type="CATEGORICAL",
        name="quality",
        optimization_direction=OptimizationDirection.MAXIMIZE,
        values=[
            CategoricalAnnotationValue(label="pass", score=1),
            CategoricalAnnotationValue(label="fail", score=0),
        ],
    )
    accumulator = DistributionAccumulator(config, 0, 1, 2, ["fail", "pass"], 2)
    accumulator.add("pass", 1)
    accumulator.add("fail", None)
    accumulator.add("fail", 0)
    result = accumulator.result()
    assert result.evaluated_count == 3
    assert result.score_bin_counts is result.score_bin_edges is None
    assert result.score_value_counts is not None
    assert [(point.score, point.count) for point in result.score_value_counts] == [(0, 1), (1, 1)]
    assert result.label_counts is not None
    assert [(point.label, point.score, point.count) for point in result.label_counts] == [
        ("pass", 1, 1),
        ("fail", 0, 2),
    ]
    assert result.mean_score == 0.5


def test_freeform_label_only_folding_keeps_literal_other_label_separate() -> None:
    config = FreeformOutputConfig(type="FREEFORM", name="topic")
    labels = ["Other labels", "a", "b", "c", "d", "e", "f"]
    accumulator = DistributionAccumulator(config, None, None, 0, labels, 20)
    for label in labels + ["exclusive category"]:
        accumulator.add(label, None)
    result = accumulator.result()
    assert result.score_value_counts is None
    assert result.score_bin_counts is None
    assert result.score_bin_edges is None
    assert result.mean_score is None
    assert result.label_counts is not None
    assert len(result.label_counts) == 7
    assert [
        (point.count, point.is_other)
        for point in result.label_counts
        if point.label == "Other labels"
    ] == [(1, False), (2, True)]


@pytest.mark.parametrize("minimum,maximum", [(-5, 5), (3, 3)])
def test_unbounded_continuous_domain_uses_observed_scores(minimum: float, maximum: float) -> None:
    config = ContinuousOutputConfig(
        type="CONTINUOUS", name="score", optimization_direction=OptimizationDirection.NONE
    )
    accumulator = DistributionAccumulator(config, minimum, maximum, 2, [], 0)
    accumulator.add(None, minimum)
    accumulator.add(None, maximum)
    result = accumulator.result()
    assert result.score_bin_counts is not None
    assert len(result.score_bin_counts) == 10
    assert sum(result.score_bin_counts) == 2
    assert result.score_bin_edges is not None
    assert all(
        start < end for start, end in zip(result.score_bin_edges, result.score_bin_edges[1:])
    )


def test_many_freeform_scores_switch_to_histogram() -> None:
    config = FreeformOutputConfig(type="FREEFORM", name="score")
    accumulator = DistributionAccumulator(config, 0, 100, 101, [], 0)
    for score in range(101):
        accumulator.add(None, score)
    result = accumulator.result()
    assert result.score_value_counts is None
    assert result.score_bin_counts is not None
    assert len(result.score_bin_counts) == 10
    assert sum(result.score_bin_counts) == 101


def _trace_annotation(
    trace: models.Trace,
    *,
    label: Optional[str],
    score: Optional[float],
    metadata: Optional[dict[str, Any]] = None,
) -> models.TraceAnnotation:
    return models.TraceAnnotation(
        trace_rowid=trace.id,
        name="judge",
        label=label,
        score=score,
        explanation=None,
        metadata_=metadata or {},
        annotator_kind="LLM",
        identifier="",
        source="API",
        user_id=None,
    )


@pytest.mark.parametrize("num_labels", [3, 7, 9])
async def test_leaving_scores_out_keeps_every_label_and_result_count(
    db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch, num_labels: int
) -> None:
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    refused = {"decision": {"status": "refused"}}
    async with db() as session:
        project = await _add_project(session)
        for label_index in range(num_labels):
            for _ in range(1 + label_index % 3):
                trace = await _add_trace(session, project, start_time=start)
                session.add(_trace_annotation(trace, label=f"label-{label_index}", score=0.5))
        for metadata in (refused, refused, {}):
            trace = await _add_trace(session, project, start_time=start)
            session.add(_trace_annotation(trace, label=None, score=None, metadata=metadata))
    config = CategoricalOutputConfig(
        type="CATEGORICAL",
        name="judge",
        optimization_direction=OptimizationDirection.MAXIMIZE,
        values=[
            CategoricalAnnotationValue(label="label-2", score=1),
            CategoricalAnnotationValue(label="label-0", score=0),
        ],
    )
    arguments: dict[str, Any] = dict(
        db=db,
        project_rowid=project.id,
        evaluation_target="TRACE",
        annotation_name="judge",
        config=config,
        time_range=TimeRange(start=start, end=start + timedelta(hours=1)),
    )
    full = await get_evaluator_distribution(**arguments)

    async def fail_to_stream(*_: Any, **__: Any) -> None:
        raise AssertionError("read the results one at a time")

    monkeypatch.setattr(AsyncSession, "stream", fail_to_stream)
    labels_only = await get_evaluator_distribution(**arguments, include_scores=False)

    assert full.mean_score == pytest.approx(0.5)
    assert full.refused_count == 2
    assert labels_only == replace(full, mean_score=None, score_value_counts=None)


async def test_decision_refusals_are_counted_apart_from_evaluated_results(
    db: DbSessionFactory,
) -> None:
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    rows: list[tuple[Optional[str], Optional[float], dict[str, Any]]] = [
        (None, None, {"decision": {"status": "refused"}}),
        (None, None, {"decision": {"status": "refused"}}),
        ("true", 0.9, {"decision": {"status": "answered"}}),
        (None, None, {}),
        (None, None, {"decision": "refused"}),
    ]
    async with db() as session:
        project = await _add_project(session)
        for label, score, metadata in rows:
            trace = await _add_trace(session, project, start_time=start)
            session.add(_trace_annotation(trace, label=label, score=score, metadata=metadata))
    summary = await get_evaluator_distribution(
        db=db,
        project_rowid=project.id,
        evaluation_target="TRACE",
        annotation_name="judge",
        config=None,
        time_range=TimeRange(start=start, end=start + timedelta(hours=1)),
    )
    assert summary.refused_count == 2
    assert summary.evaluated_count == 3
    assert summary.mean_score == pytest.approx(0.9)
