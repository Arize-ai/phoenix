"""Bounded distributions over all results from an evaluator."""

import math
import sys
from bisect import bisect_right
from dataclasses import dataclass, replace
from typing import Optional, Sequence

from sqlalchemy import case, distinct, func, select
from sqlalchemy.sql.selectable import Subquery

from phoenix.db.types.annotation_configs import (
    CategoricalOutputConfig,
    ContinuousOutputConfig,
    FreeformOutputConfig,
    OutputConfigType,
)
from phoenix.server.evaluators.results.annotations import (
    EVALUATOR_RESULT_LEVELS,
    TimeWindow,
    evaluator_annotation_rows,
    latest_evaluator_annotations,
)
from phoenix.server.types import DbSessionFactory

SCORE_BIN_COUNT = 10
MAX_DISCRETE_SCORES = 20
MAX_DISTRIBUTION_LABELS = 7


@dataclass
class ScoreValueCount:
    score: float
    count: int = 0


@dataclass
class LabelCount:
    label: str
    score: Optional[float] = None
    is_other: bool = False
    count: int = 0


@dataclass(frozen=True)
class DistributionSummary:
    evaluated_count: int
    refused_count: int
    mean_score: Optional[float]
    score_bin_edges: Optional[list[float]]
    score_bin_counts: Optional[list[int]]
    score_value_counts: Optional[list[ScoreValueCount]]
    label_counts: Optional[list[LabelCount]]


class DistributionAccumulator:
    """Accumulate all results with SQL-derived bounds and a bounded label vocabulary.

    Args:
        config: The evaluator output configuration.
        minimum: Minimum finite score in the full population.
        maximum: Maximum finite score in the full population.
        distinct_scores: Number of distinct finite scores in the full population.
        labels: Most frequent labels, capped at MAX_DISTRIBUTION_LABELS.
        label_count: Number of distinct labels, before the cap.
    """

    def __init__(
        self,
        config: Optional[OutputConfigType],
        minimum: Optional[float],
        maximum: Optional[float],
        distinct_scores: int,
        labels: Sequence[str],
        label_count: int,
    ) -> None:
        self._has_scores = distinct_scores > 0 or isinstance(config, ContinuousOutputConfig)
        self._has_labels = label_count > 0 or isinstance(config, CategoricalOutputConfig)
        self._is_histogram = (
            isinstance(config, ContinuousOutputConfig) or distinct_scores > MAX_DISCRETE_SCORES
        )
        self._score_count = 0
        self._evaluated_count = 0
        self._refused_count = 0
        self._mean_score = 0.0
        self._discrete: dict[float, ScoreValueCount] = {}

        lower = upper = None
        if isinstance(config, (ContinuousOutputConfig, FreeformOutputConfig)):
            lower, upper = config.lower_bound, config.upper_bound
        lower = lower if lower is not None and math.isfinite(lower) else minimum
        upper = upper if upper is not None and math.isfinite(upper) else maximum
        lower = lower if lower is not None else 0.0
        upper = upper if upper is not None else max(lower + 1, 1.0)
        if minimum is not None:
            lower = min(lower, minimum)
        if maximum is not None:
            upper = max(upper, maximum)
        if lower >= upper:
            padding = max(abs(lower) * 0.1, 0.5)
            lower, upper = lower - padding, upper + padding
        self._edges = [
            lower * (1 - index / SCORE_BIN_COUNT) + upper * (index / SCORE_BIN_COUNT)
            for index in range(SCORE_BIN_COUNT + 1)
        ]
        self._histogram = [0] * SCORE_BIN_COUNT

        selected = set(
            labels[: MAX_DISTRIBUTION_LABELS - 1]
            if label_count > MAX_DISTRIBUTION_LABELS
            else labels
        )
        configured_order = (
            [value.label for value in config.values]
            if isinstance(config, CategoricalOutputConfig)
            else []
        )
        ordered = [label for label in configured_order if label in selected]
        ordered.extend(sorted(selected - set(ordered)))
        label_scores = (
            {value.label: value.score for value in config.values}
            if isinstance(config, CategoricalOutputConfig)
            else {}
        )
        self._labels = {
            label: LabelCount(label=label, score=label_scores.get(label)) for label in ordered
        }
        self._other = LabelCount(label="Other labels", is_other=True)

    def add_labels(self, label: Optional[str], count: int) -> None:
        """Count `count` evaluated results with the label, or without one, leaving scores out."""
        self._evaluated_count += count
        if label is not None:
            self._labels.get(label, self._other).count += count

    def add_refusals(self, count: int) -> None:
        """Count `count` decision refusals."""
        self._refused_count += count

    def add(self, label: Optional[str], score: Optional[float], *, refused: bool = False) -> None:
        """Count each available value independently; exclude missing and non-finite scores."""
        if refused:
            self.add_refusals(1)
            return
        self.add_labels(label, 1)
        if score is not None and math.isfinite(score):
            self._score_count += 1
            self._mean_score = (
                self._mean_score * ((self._score_count - 1) / self._score_count)
                + score / self._score_count
            )
            if self._is_histogram:
                index = min(max(bisect_right(self._edges, score) - 1, 0), SCORE_BIN_COUNT - 1)
                self._histogram[index] += 1
            else:
                self._discrete.setdefault(score, ScoreValueCount(score=score)).count += 1

    def result(self) -> DistributionSummary:
        """Return histogram arrays or exact score counts, plus independent label counts."""
        label_counts = None
        if self._has_labels:
            label_counts = list(self._labels.values())
            if self._other.count:
                label_counts.append(self._other)
        return DistributionSummary(
            evaluated_count=self._evaluated_count,
            refused_count=self._refused_count,
            mean_score=self._mean_score if self._score_count else None,
            score_bin_edges=list(self._edges) if self._has_scores and self._is_histogram else None,
            score_bin_counts=list(self._histogram)
            if self._has_scores and self._is_histogram
            else None,
            score_value_counts=[self._discrete[score] for score in sorted(self._discrete)]
            if self._has_scores and not self._is_histogram
            else None,
            label_counts=label_counts,
        )


async def get_evaluator_distribution(
    *,
    db: DbSessionFactory,
    project_rowid: int,
    evaluation_target: str,
    annotation_name: str,
    config: Optional[OutputConfigType],
    time_range: TimeWindow,
    shared_with_annotation_name: Optional[str] = None,
    include_scores: bool = True,
) -> DistributionSummary:
    """Summarize an evaluator's results in the selected target time range.

    With `shared_with_annotation_name`, only targets that also carry an
    annotation under that name in range count. Without `include_scores`, the
    counts are grouped in the database and every score field is None.
    """
    population = latest_evaluator_annotations(
        project_rowid=project_rowid,
        evaluation_target=evaluation_target,
        annotation_names=[annotation_name],
        time_range=time_range,
    )
    if shared_with_annotation_name is not None:
        shared_entity_ids = evaluator_annotation_rows(
            EVALUATOR_RESULT_LEVELS[evaluation_target].entity_id,
            project_rowid=project_rowid,
            evaluation_target=evaluation_target,
            annotation_names=[shared_with_annotation_name],
            time_range=time_range,
        )
        population = (
            select(population)
            .where(population.c.entity_id.in_(shared_entity_ids))
            .subquery("shared_evaluator_annotations")
        )
    if not include_scores:
        return await _get_label_distribution(db=db, population=population, config=config)
    score, label = population.c.score, population.c.label
    finite_score = case((score.between(-sys.float_info.max, sys.float_info.max), score))
    async with db.read() as session:
        minimum, maximum, distinct_scores, label_count = (
            await session.execute(
                select(
                    func.min(finite_score),
                    func.max(finite_score),
                    func.count(distinct(finite_score)),
                    func.count(distinct(label)),
                )
            )
        ).one()
        labels: Sequence[str] = (
            (
                await session.scalars(
                    select(label)
                    .where(label.is_not(None))
                    .group_by(label)
                    .order_by(func.count().desc(), label)
                    .limit(MAX_DISTRIBUTION_LABELS)
                )
            ).all()
            if label_count
            else []
        )
        accumulator = DistributionAccumulator(
            config, minimum, maximum, distinct_scores, labels, label_count
        )
        async for row in await session.stream(select(label, score, population.c.refused)):
            accumulator.add(row.label, row.score, refused=bool(row.refused))
    return accumulator.result()


async def _get_label_distribution(
    *,
    db: DbSessionFactory,
    population: Subquery,
    config: Optional[OutputConfigType],
) -> DistributionSummary:
    """Summarize the population's labels and refusals from one grouped read."""
    label, count = population.c.label, func.count()
    refused_count = func.sum(case((population.c.refused, 1), else_=0))
    async with db.read() as session:
        rows = (
            await session.execute(
                select(label, count, refused_count).group_by(label).order_by(count.desc(), label)
            )
        ).all()
    labels = [row_label for row_label, _, _ in rows if row_label is not None]
    accumulator = DistributionAccumulator(
        config,
        minimum=None,
        maximum=None,
        distinct_scores=0,
        labels=labels[:MAX_DISTRIBUTION_LABELS],
        label_count=len(labels),
    )
    for row_label, num_results, num_refused in rows:
        accumulator.add_refusals(num_refused)
        accumulator.add_labels(row_label, num_results - num_refused)
    return replace(
        accumulator.result(),
        score_bin_edges=None,
        score_bin_counts=None,
        score_value_counts=None,
    )
