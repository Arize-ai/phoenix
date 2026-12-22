"""A project evaluator's evaluations, read from the annotations under its names on its targets.

Each evaluated span, trace, or session is one evaluation. Evaluations are placed in time
the same way as the evaluator's distribution: spans and traces by their trace's start time,
sessions by the session's start time.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Sequence, Union

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from phoenix.db import models
from phoenix.server.evaluators.results.annotations import (
    EVALUATOR_RESULT_LEVELS,
    TimeWindow,
    evaluator_annotation_rows,
    project_annotation_rows,
)

TargetAnnotation = Union[
    models.SpanAnnotation, models.TraceAnnotation, models.ProjectSessionAnnotation
]


@dataclass(frozen=True)
class EvaluatedTarget:
    """A target the evaluator annotated, and the time that places it."""

    target_rowid: int
    start_time: datetime


@dataclass(frozen=True)
class ResultLabel:
    """A label a target's latest result under an annotation name can have."""

    annotation_name: str
    label: str


async def list_evaluated_targets(
    session: AsyncSession,
    *,
    project_rowid: int,
    evaluation_target: models.EvaluationTarget,
    annotation_names: Sequence[str],
    time_range: TimeWindow,
    after: Optional[EvaluatedTarget],
    limit: int,
    result_label: Optional[ResultLabel] = None,
) -> list[EvaluatedTarget]:
    """List the targets in the time range that carry an annotation under any of the annotation
    names, newest first, after ``after`` when it is given. With ``result_label``, only the
    targets whose latest annotation under its name has its label.

    Args:
        session: The database session to read with.
        project_rowid: The evaluated project.
        evaluation_target: What the evaluator evaluates.
        annotation_names: The names the evaluator writes its results under.
        time_range: The window of target start times. Its start is required.
        after: The last target of the previous page.
        limit: The most targets to return.
        result_label: The latest result to match, under one of the annotation names.

    Returns:
        The targets, ordered by start time and then row id, both descending.
    """
    level = EVALUATOR_RESULT_LEVELS[evaluation_target]
    stmt = evaluator_annotation_rows(
        level.entity_id.label("target_rowid"),
        level.time_col.label("start_time"),
        project_rowid=project_rowid,
        evaluation_target=evaluation_target,
        annotation_names=annotation_names
        if result_label is None
        else [result_label.annotation_name],
        time_range=time_range,
    )
    if result_label is not None:
        annotation = level.annotation
        newer = aliased(annotation)
        stmt = stmt.where(
            annotation.label == result_label.label,
            ~exists().where(
                getattr(newer, level.entity_id.key) == level.entity_id,
                newer.name == annotation.name,
                or_(
                    newer.updated_at > annotation.updated_at,
                    and_(newer.updated_at == annotation.updated_at, newer.id > annotation.id),
                ),
            ),
        )
    if after is not None:
        stmt = stmt.where(
            or_(
                level.time_col < after.start_time,
                and_(level.time_col == after.start_time, level.entity_id < after.target_rowid),
            )
        )
    stmt = (
        stmt.group_by(level.entity_id, level.time_col)
        .order_by(level.time_col.desc(), level.entity_id.desc())
        .limit(limit)
    )
    return [
        EvaluatedTarget(target_rowid=row.target_rowid, start_time=row.start_time)
        for row in await session.execute(stmt)
    ]


async def get_evaluated_target(
    session: AsyncSession,
    *,
    project_rowid: int,
    evaluation_target: models.EvaluationTarget,
    annotation_names: Sequence[str],
    target_rowid: int,
) -> Optional[EvaluatedTarget]:
    """Get one target of the project if it carries an annotation under any of the annotation
    names, or None."""
    level = EVALUATOR_RESULT_LEVELS[evaluation_target]
    row = (
        await session.execute(
            project_annotation_rows(
                level.time_col.label("start_time"),
                project_rowid=project_rowid,
                evaluation_target=evaluation_target,
                annotation_names=annotation_names,
            )
            .where(level.entity_id == target_rowid)
            .limit(1)
        )
    ).first()
    if row is None:
        return None
    return EvaluatedTarget(target_rowid=target_rowid, start_time=row.start_time)


async def get_latest_results(
    session: AsyncSession,
    *,
    evaluation_target: models.EvaluationTarget,
    annotation_names: Sequence[str],
    target_rowids: Sequence[int],
) -> dict[int, list[TargetAnnotation]]:
    """Get the latest annotation on each target under each annotation name.

    Returns:
        Each target's results by target row id, in the order of ``annotation_names``. A target
        with no results is left out.
    """
    if not target_rowids or not annotation_names:
        return {}
    level = EVALUATOR_RESULT_LEVELS[evaluation_target]
    annotation_model = level.annotation
    annotations = await session.scalars(
        select(annotation_model)
        .where(
            level.entity_id.in_(target_rowids),
            annotation_model.name.in_(annotation_names),
        )
        .order_by(annotation_model.updated_at.desc(), annotation_model.id.desc())
    )
    latest: dict[int, dict[str, TargetAnnotation]] = defaultdict(dict)
    for annotation in annotations:
        target_rowid: int = getattr(annotation, level.entity_id.key)
        latest[target_rowid].setdefault(annotation.name, annotation)
    return {
        target_rowid: [by_name[name] for name in annotation_names if name in by_name]
        for target_rowid, by_name in latest.items()
    }
