import random
from collections.abc import Callable, Collection, Hashable, Iterable
from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional, Sequence, TypeVar, TypeVarTuple, Union, cast

import sqlalchemy as sa
from sqlalchemy import (
    ColumnElement,
    Insert,
    Select,
    SQLColumnExpression,
    TextClause,
    Values,
    and_,
    case,
    column,
    exists,
    func,
    insert,
    literal,
    literal_column,
    or_,
    select,
    text,
    util,
)
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import QueryableAttribute, aliased
from sqlalchemy.sql.roles import InElementRole
from sqlalchemy.sql.selectable import CTE, Subquery
from typing_extensions import assert_never

from phoenix.config import (
    PLAYGROUND_PROJECT_NAME,
    get_env_database_schema,
)
from phoenix.datetime_utils import TimeBinUnit, multi_unit_time_bin_params
from phoenix.db import models
from phoenix.db.lifecycle import ProjectKindName

SupportedSQLDialectName = Literal["postgresql", "sqlite"]


class SupportedSQLDialect(Enum):
    SQLITE = "sqlite"
    POSTGRESQL = "postgresql"

    @property
    def name_literal(self) -> SupportedSQLDialectName:
        """The member as the `Literal` type. `value` is typed `str`, which the
        `Literal`-keyed consumers cannot accept under strict type checking."""
        if self is SupportedSQLDialect.POSTGRESQL:
            return "postgresql"
        if self is SupportedSQLDialect.SQLITE:
            return "sqlite"
        assert_never(self)

    @classmethod
    def _missing_(cls, v: Any) -> "SupportedSQLDialect":
        if isinstance(v, str) and v and v.isascii() and not v.islower():
            return cls(v.lower())
        raise ValueError(f"`{v}` is not a supported SQL backend/dialect.")


async def latest_code_evaluator_versions_by_evaluator_id(
    code_evaluator_ids: list[int],
    session: AsyncSession,
) -> dict[int, models.CodeEvaluatorVersion]:
    """Batch-resolve the latest CodeEvaluatorVersion row per code_evaluator_id."""
    if not code_evaluator_ids:
        return {}
    distinct_ids = list(set(code_evaluator_ids))
    dialect = SupportedSQLDialect(session.get_bind().dialect.name)
    if dialect == SupportedSQLDialect.POSTGRESQL:
        stmt = _latest_code_evaluator_versions_postgresql_stmt(distinct_ids)
    else:
        stmt = _latest_code_evaluator_versions_sqlite_stmt(distinct_ids)
    return {
        version.code_evaluator_id: version async for version in await session.stream_scalars(stmt)
    }


async def code_evaluator_with_latest_version(
    session: AsyncSession,
    code_evaluator_id: int,
) -> Optional[tuple[models.CodeEvaluator, Optional[models.CodeEvaluatorVersion]]]:
    """Resolve one evaluator and its latest version."""
    latest_version = aliased(models.CodeEvaluatorVersion)
    latest_version_id = (
        select(models.CodeEvaluatorVersion.id)
        .where(models.CodeEvaluatorVersion.code_evaluator_id == models.CodeEvaluator.id)
        .order_by(models.CodeEvaluatorVersion.id.desc())
        .limit(1)
        .correlate(models.CodeEvaluator)
        .scalar_subquery()
    )
    row = (
        await session.execute(
            select(models.CodeEvaluator, latest_version)
            .outerjoin(latest_version, latest_version.id == latest_version_id)
            .where(models.CodeEvaluator.id == code_evaluator_id)
        )
    ).one_or_none()
    if row is None:
        return None
    code_evaluator, code_evaluator_version = row
    return cast(
        tuple[models.CodeEvaluator, Optional[models.CodeEvaluatorVersion]],
        (code_evaluator, code_evaluator_version),
    )


def _latest_code_evaluator_versions_postgresql_stmt(keys: list[int]) -> Select[*tuple[Any, ...]]:
    keys_vals = (
        Values(column("code_evaluator_id", models.CodeEvaluatorVersion.code_evaluator_id.type))
        .data([(key,) for key in keys])
        .alias("keys")
    )
    latest = (
        select(models.CodeEvaluatorVersion.id)
        .where(models.CodeEvaluatorVersion.code_evaluator_id == keys_vals.c.code_evaluator_id)
        .order_by(models.CodeEvaluatorVersion.id.desc())
        .limit(1)
        .correlate(keys_vals)
        .lateral("latest")
    )
    return (
        select(models.CodeEvaluatorVersion)
        .select_from(keys_vals)
        .join(latest, literal_column("true"))
        .join(models.CodeEvaluatorVersion, models.CodeEvaluatorVersion.id == latest.c.id)
    )


def _latest_code_evaluator_versions_sqlite_stmt(keys: list[int]) -> Select[*tuple[Any, ...]]:
    ranked = (
        select(
            models.CodeEvaluatorVersion.id,
            func.row_number()
            .over(
                partition_by=models.CodeEvaluatorVersion.code_evaluator_id,
                order_by=models.CodeEvaluatorVersion.id.desc(),
            )
            .label("rn"),
        )
        .where(models.CodeEvaluatorVersion.code_evaluator_id.in_(keys))
        .subquery()
    )
    return (
        select(models.CodeEvaluatorVersion)
        .join(ranked, models.CodeEvaluatorVersion.id == ranked.c.id)
        .where(ranked.c.rn == 1)
    )


def get_eval_trace_ids_for_datasets(*dataset_ids: int) -> Select[Optional[str]]:
    return (
        select(models.ExperimentRunAnnotation.trace_id)
        .distinct()
        .join(models.ExperimentRun)
        .join_from(models.ExperimentRun, models.Experiment)
        .join(
            models.Trace,
            models.Trace.trace_id == models.ExperimentRunAnnotation.trace_id,
        )
        .join(models.Project, models.Project.id == models.Trace.project_rowid)
        .where(
            models.Experiment.dataset_id.in_(set(dataset_ids)),
            models.ExperimentRunAnnotation.trace_id.isnot(None),
            models.Project.deleted_at.is_(None),
            ~is_evaluator_project_condition(),
        )
    )


def get_eval_trace_ids_for_experiments(*experiment_ids: int) -> Select[Optional[str]]:
    return (
        select(models.ExperimentRunAnnotation.trace_id)
        .distinct()
        .join(models.ExperimentRun)
        .join(
            models.Trace,
            models.Trace.trace_id == models.ExperimentRunAnnotation.trace_id,
        )
        .join(models.Project, models.Project.id == models.Trace.project_rowid)
        .where(
            models.ExperimentRun.experiment_id.in_(set(experiment_ids)),
            models.ExperimentRunAnnotation.trace_id.isnot(None),
            models.Project.deleted_at.is_(None),
            ~is_evaluator_project_condition(),
        )
    )


_AnyT = TypeVar("_AnyT")
_KeyT = TypeVar("_KeyT", bound=Hashable)


def dedup(
    items: Iterable[_AnyT],
    key: Callable[[_AnyT], _KeyT],
) -> list[_AnyT]:
    """
    Discard subsequent duplicates after the first appearance in `items`.
    """
    ans = []
    seen: set[_KeyT] = set()
    for item in items:
        if (k := key(item)) in seen:
            continue
        else:
            ans.append(item)
            seen.add(k)
    return ans


def _build_ranked_revisions_query(
    dataset_version_id: int,
    /,
    *,
    dataset_id: Optional[int] = None,
    example_ids: Optional[Union[Sequence[int], InElementRole]] = None,
) -> Select[int]:
    """
    Build a query that ranks revisions per example within a dataset version.

    This performs the core ranking logic using ROW_NUMBER() to find the latest
    revision for each example within the specified dataset version.

    Args:
        dataset_version_id: Maximum dataset version to consider
        dataset_id: Optional dataset ID - if provided, avoids subquery lookup

    Returns:
        SQLAlchemy SELECT query with revision ranking and basic dataset filtering
    """
    stmt = (
        select(
            func.row_number()
            .over(
                partition_by=models.DatasetExampleRevision.dataset_example_id,
                order_by=models.DatasetExampleRevision.dataset_version_id.desc(),
            )
            .label("rn"),
        )
        .join(models.DatasetExample)
        .where(models.DatasetExampleRevision.dataset_version_id <= dataset_version_id)
    )

    if dataset_id is None:
        version_subquery = (
            select(models.DatasetVersion.dataset_id)
            .filter_by(id=dataset_version_id)
            .scalar_subquery()
        )
        stmt = stmt.where(models.DatasetExample.dataset_id == version_subquery)
    else:
        stmt = stmt.where(models.DatasetExample.dataset_id == dataset_id)

    if example_ids is not None:
        stmt = stmt.where(models.DatasetExampleRevision.dataset_example_id.in_(example_ids))

    return stmt


def get_dataset_example_revisions(
    dataset_version_id: int,
    /,
    *,
    dataset_id: Optional[int] = None,
    example_ids: Optional[Union[Sequence[int], InElementRole]] = None,
    split_ids: Optional[Union[Sequence[int], InElementRole]] = None,
    split_names: Optional[Union[Sequence[str], InElementRole]] = None,
) -> Select[models.DatasetExampleRevision]:
    """
    Get the latest revisions for all dataset examples within a specific dataset version.

    Excludes examples where the latest revision is a DELETE.

    Args:
        dataset_version_id: The dataset version to get revisions for
        dataset_id: Optional dataset ID - if provided, avoids extra subquery lookup
        example_ids: Optional filter by specific example IDs (subquery or list of IDs).
            - None = no filtering
            - Empty sequences/subqueries = no matches (strict filtering)
        split_ids: Optional filter by split IDs (subquery or list of split IDs).
            - None = no filtering
            - Empty sequences/subqueries = no matches (strict filtering)
        split_names: Optional filter by split names (subquery or list of split names).
            - None = no filtering
            - Empty sequences/subqueries = no matches (strict filtering)

    Note:
        - split_ids and split_names are mutually exclusive
        - Use split_ids for better performance when IDs are available (avoids JOIN)
        - Empty filters use strict behavior: empty inputs return zero results
    """
    if split_ids is not None and split_names is not None:
        raise ValueError(
            "Cannot specify both split_ids and split_names - they are mutually exclusive"
        )

    stmt = _build_ranked_revisions_query(
        dataset_version_id,
        dataset_id=dataset_id,
        example_ids=example_ids,
    ).add_columns(
        models.DatasetExampleRevision.id,
        models.DatasetExampleRevision.revision_kind,
    )

    if split_ids is not None or split_names is not None:
        if split_names is not None:
            split_example_ids_subquery = (
                select(models.DatasetSplitDatasetExample.dataset_example_id)
                .join(
                    models.DatasetSplit,
                    models.DatasetSplit.id == models.DatasetSplitDatasetExample.dataset_split_id,
                )
                .where(models.DatasetSplit.name.in_(split_names))
            )
            stmt = stmt.where(models.DatasetExample.id.in_(split_example_ids_subquery))
        else:
            assert split_ids is not None
            split_example_ids_subquery = select(
                models.DatasetSplitDatasetExample.dataset_example_id
            ).where(models.DatasetSplitDatasetExample.dataset_split_id.in_(split_ids))
            stmt = stmt.where(models.DatasetExample.id.in_(split_example_ids_subquery))

    ranked_subquery = stmt.subquery()
    return (
        select(models.DatasetExampleRevision)
        .join(
            ranked_subquery,
            models.DatasetExampleRevision.id == ranked_subquery.c.id,
        )
        .where(
            ranked_subquery.c.rn == 1,
            ranked_subquery.c.revision_kind != "DELETE",
        )
    )


def create_experiment_examples_snapshot_insert(
    experiment: models.Experiment,
    *,
    example_ids: Optional[Sequence[int]] = None,
) -> Insert:
    """
    Create an INSERT statement to snapshot dataset examples for an experiment.

    This captures which examples belong to the experiment at the time of creation,
    respecting any dataset splits assigned to the experiment.

    Args:
        experiment: The experiment to create the snapshot for
        example_ids: When given, only these examples are snapshotted (a run over
            chosen rows); None snapshots every example the splits allow

    Returns:
        SQLAlchemy INSERT statement ready for execution
    """
    stmt = _build_ranked_revisions_query(
        experiment.dataset_version_id,
        dataset_id=experiment.dataset_id,
    ).add_columns(
        models.DatasetExampleRevision.id,
        models.DatasetExampleRevision.dataset_example_id,
        models.DatasetExampleRevision.revision_kind,
    )

    experiment_splits_subquery = select(models.ExperimentDatasetSplit.dataset_split_id).where(
        models.ExperimentDatasetSplit.experiment_id == experiment.id
    )
    has_splits_condition = exists(experiment_splits_subquery)
    split_filtered_example_ids = select(models.DatasetSplitDatasetExample.dataset_example_id).where(
        models.DatasetSplitDatasetExample.dataset_split_id.in_(experiment_splits_subquery)
    )

    stmt = stmt.where(
        or_(
            ~has_splits_condition,  # No splits = include all examples
            models.DatasetExampleRevision.dataset_example_id.in_(
                split_filtered_example_ids
            ),  # Has splits = filter by splits
        )
    )

    if example_ids is not None:
        stmt = stmt.where(models.DatasetExampleRevision.dataset_example_id.in_(example_ids))

    ranked_subquery = stmt.subquery()
    return insert(models.ExperimentDatasetExample).from_select(
        [
            models.ExperimentDatasetExample.experiment_id,
            models.ExperimentDatasetExample.dataset_example_id,
            models.ExperimentDatasetExample.dataset_example_revision_id,
        ],
        select(
            literal(experiment.id),
            ranked_subquery.c.dataset_example_id,
            ranked_subquery.c.id,
        ).where(
            ranked_subquery.c.rn == 1,
            ranked_subquery.c.revision_kind != "DELETE",
        ),
    )


async def insert_experiment_with_examples_snapshot(
    session: AsyncSession,
    experiment: models.Experiment,
    *,
    example_ids: Optional[Sequence[int]] = None,
) -> None:
    """
    Insert an experiment with its snapshot of dataset examples, or of only
    `example_ids` when given.
    """
    session.add(experiment)
    await session.flush()
    insert_stmt = create_experiment_examples_snapshot_insert(experiment, example_ids=example_ids)
    await session.execute(insert_stmt)


_Ts = TypeVarTuple("_Ts")


def is_dataset_evaluator_project_condition() -> ColumnElement[bool]:
    """Correlated condition: the project holds the traces of a dataset evaluator."""
    return (
        select(models.DatasetEvaluators.id)
        .where(models.DatasetEvaluators.project_id == models.Project.id)
        .exists()
    )


def is_project_evaluator_trace_project_condition() -> ColumnElement[bool]:
    """Correlated condition: the project holds the traces of a project evaluator."""
    return (
        select(models.ProjectEvaluator.id)
        .where(models.ProjectEvaluator.trace_project_id == models.Project.id)
        .exists()
    )


def is_evaluator_project_condition() -> ColumnElement[bool]:
    """Correlated condition: the project holds the traces of any evaluator binding."""
    return or_(
        is_dataset_evaluator_project_condition(),
        is_project_evaluator_trace_project_condition(),
    )


def is_experiment_named_project_condition() -> ColumnElement[bool]:
    """Correlated condition: an experiment records its runs under the project's name."""
    return (
        select(models.Experiment.id)
        .where(models.Experiment.project_name == models.Project.name)
        .exists()
    )


def exclude_experiment_projects(
    stmt: Select[*_Ts],
) -> Select[*_Ts]:
    return stmt.where(
        or_(
            models.Project.name == PLAYGROUND_PROJECT_NAME,
            ~is_experiment_named_project_condition(),
        )
    )


def exclude_dataset_evaluator_projects(
    stmt: Select[*_Ts],
) -> Select[*_Ts]:
    return stmt.where(~is_dataset_evaluator_project_condition())


def exclude_project_evaluator_trace_projects(
    stmt: Select[*_Ts],
) -> Select[*_Ts]:
    return stmt.where(~is_project_evaluator_trace_project_condition())


def project_kind_expression() -> ColumnElement[ProjectKindName]:
    """
    A correlated expression that classifies each project by what writes its traces.

    A project is PLAYGROUND when it is the prompt playground project, EVALUATOR when it holds
    the traces of a dataset evaluator or a project evaluator, EXPERIMENT when an experiment
    records its runs in it, and STANDARD otherwise. The first matching kind wins. Tombstoned
    evaluator bindings still count until they are purged.
    """
    return case(
        (models.Project.name == PLAYGROUND_PROJECT_NAME, literal("PLAYGROUND")),
        (is_evaluator_project_condition(), literal("EVALUATOR")),
        (is_experiment_named_project_condition(), literal("EXPERIMENT")),
        else_=literal("STANDARD"),
    )


def date_trunc(
    dialect: SupportedSQLDialect,
    field: TimeBinUnit,
    source: Union[QueryableAttribute[datetime], sa.ColumnElement[datetime], sa.TextClause],
    utc_offset_minutes: int = 0,
    units_per_bin: int = 1,
) -> SQLColumnExpression[datetime]:
    """
    Truncate a datetime to the specified field with optional UTC offset adjustment.

    This function provides a cross-dialect way to truncate datetime values to a specific
    time unit (minute, hour, day, week, month, or year). It handles UTC offset conversion
    by applying the offset before truncation and then converting back to UTC.

    Args:
        dialect: The SQL dialect to use (PostgreSQL or SQLite).
        field: The time unit to truncate to. Valid values are:
            - "minute": Truncate to the start of the minute (seconds set to 0)
            - "hour": Truncate to the start of the hour (minutes and seconds set to 0)
            - "day": Truncate to the start of the day (time set to 00:00:00)
            - "week": Truncate to the start of the week (Monday at 00:00:00)
            - "month": Truncate to the first day of the month (day set to 1, time to 00:00:00)
            - "year": Truncate to the first day of the year (date set to Jan 1, time to 00:00:00)
        source: The datetime column or expression to truncate.
        utc_offset_minutes: UTC offset in minutes to apply before truncation.
            Positive values represent time zones ahead of UTC (e.g., +60 for UTC+1).
            Negative values represent time zones behind UTC (e.g., -300 for UTC-5).
            Defaults to 0 (no offset).
        units_per_bin: The number of `field` units per bucket. Defaults to 1. Values
            above 1 require a minute, hour, day, or week field.

    Returns:
        A SQL column expression representing the truncated datetime in UTC.

    Note:
        - For PostgreSQL, uses the native `date_trunc` function with timezone support.
        - For SQLite, uses `time_trunc` from sqlean's time extension.
        - Week truncation starts on Monday (ISO 8601 standard).
        - The result is always returned in UTC, regardless of the input offset.

    Examples:
        Truncate to the hour with no offset (PostgreSQL), rendered as SQL:

        >>> import sqlalchemy as sa
        >>> from sqlalchemy.dialects import postgresql, sqlite
        >>> kw = {"literal_binds": True}
        >>> source = sa.column("start_time")
        >>> expr = date_trunc(SupportedSQLDialect.POSTGRESQL, "hour", source)
        >>> print(expr.compile(dialect=postgresql.dialect(), compile_kwargs=kw))
        date_trunc('hour', start_time, '-0:00')

        Truncate to the day with a UTC-5 offset (Eastern Time) on SQLite:

        >>> expr = date_trunc(SupportedSQLDialect.SQLITE, "day", source, -300)
        >>> print(expr.compile(dialect=sqlite.dialect(), compile_kwargs=kw))
        time_fmt_datetime(time_add(time_trunc(time_add(time_parse(start_time),
        -18000000000000), 'day'), 18000000000000))

        Without an offset the two shifts are omitted:

        >>> expr = date_trunc(SupportedSQLDialect.SQLITE, "week", source)
        >>> print(expr.compile(dialect=sqlite.dialect(), compile_kwargs=kw))
        time_fmt_datetime(time_trunc(time_parse(start_time), 'week'))

        Truncate to 5-minute buckets with a UTC+5:30 offset (PostgreSQL):

        >>> expr = date_trunc(SupportedSQLDialect.POSTGRESQL, "minute", source, 330, 5)
        >>> print(expr.compile(dialect=postgresql.dialect(), compile_kwargs=kw))
        to_timestamp(floor((EXTRACT(epoch FROM start_time) + 19800) / CAST(300 AS NUMERIC))
        * 300 - 19800)

        The same on SQLite:

        >>> expr = date_trunc(SupportedSQLDialect.SQLITE, "minute", source, 330, 5)
        >>> print(expr.compile(dialect=sqlite.dialect(), compile_kwargs=kw))
        time_fmt_datetime(time_unix(((time_to_unix(time_parse(start_time)) + 19800) -
        ((time_to_unix(time_parse(start_time)) + 19800) % 300 + 300) % 300) - 19800))
    """
    if units_per_bin != 1:
        return _multi_unit_date_trunc(dialect, field, source, utc_offset_minutes, units_per_bin)
    if dialect is SupportedSQLDialect.POSTGRESQL:
        # Note: the usage of the timezone parameter in the form of e.g. "+05:00"
        # appears to be an undocumented feature of PostgreSQL's date_trunc function.
        # Below is an example query and its output executed on PostgreSQL v12 and v17.
        # SELECT date_trunc('day', TIMESTAMP WITH TIME ZONE '2001-02-16 15:38:40-05'),
        #        date_trunc('day', TIMESTAMP WITH TIME ZONE '2001-02-16 20:38:40+00', '+05:00'),
        #        date_trunc('day', TIMESTAMP WITH TIME ZONE '2001-02-16 20:38:40+00', '-05:00');
        # ┌────────────────────────┬────────────────────────┬────────────────────────┐
        # │       date_trunc       │       date_trunc       │       date_trunc       │
        # ├────────────────────────┼────────────────────────┼────────────────────────┤
        # │ 2001-02-16 00:00:00+00 │ 2001-02-16 05:00:00+00 │ 2001-02-16 19:00:00+00 │
        # └────────────────────────┴────────────────────────┴────────────────────────┘
        # (1 row)
        sign = "-" if utc_offset_minutes >= 0 else "+"
        timezone = f"{sign}{abs(utc_offset_minutes) // 60}:{abs(utc_offset_minutes) % 60:02d}"
        return sa.func.date_trunc(field, source, timezone)
    elif dialect is SupportedSQLDialect.SQLITE:
        return _date_trunc_for_sqlite(field, source, utc_offset_minutes)
    else:
        assert_never(dialect)


def _multi_unit_date_trunc(
    dialect: SupportedSQLDialect,
    field: TimeBinUnit,
    source: Union[QueryableAttribute[datetime], sa.ColumnElement[datetime], sa.TextClause],
    utc_offset_minutes: int,
    units_per_bin: int,
) -> SQLColumnExpression[datetime]:
    """Bucket `source` into bins of `units_per_bin` × `field`."""
    width, shift = multi_unit_time_bin_params(field, units_per_bin, utc_offset_minutes)
    if dialect is SupportedSQLDialect.POSTGRESQL:
        seconds = sa.extract("epoch", source) + shift
        return sa.func.to_timestamp(sa.func.floor(seconds / width) * width - shift)
    elif dialect is SupportedSQLDialect.SQLITE:
        # SQLite's `%` can be negative, so normalize the remainder before subtracting it.
        seconds = func.time_to_unix(func.time_parse(source)) + shift
        floored = seconds - (seconds % width + width) % width
        return func.time_fmt_datetime(func.time_unix(floored - shift))
    else:
        assert_never(dialect)


def _date_trunc_for_sqlite(
    field: TimeBinUnit,
    source: Union[QueryableAttribute[datetime], sa.ColumnElement[datetime], sa.TextClause],
    utc_offset_minutes: int = 0,
) -> SQLColumnExpression[datetime]:
    """
    SQLite implementation of date_trunc, built on sqlean's time extension (enabled in
    phoenix.db.engines): parse the stored text, shift by the UTC offset, truncate
    (time_trunc's "week" starts on Monday, like PostgreSQL), shift back, and render
    as 'YYYY-MM-DD HH:MM:SS'.
    """
    if field not in ("minute", "hour", "day", "week", "month", "year"):
        raise ValueError(f"Unsupported field for date truncation: {field}")
    # Durations in the time extension are integer nanoseconds.
    offset_ns = utc_offset_minutes * 60 * 1_000_000_000
    t = func.time_parse(source)
    if offset_ns:
        t = func.time_add(t, offset_ns)
    t = func.time_trunc(t, field)
    if offset_ns:
        t = func.time_add(t, -offset_ns)
    return func.time_fmt_datetime(t)


def get_ancestor_span_rowids(parent_id: str) -> Select[int]:
    """
    Get all ancestor span IDs for a given parent_id using recursive CTE.

    This function returns a query that finds all ancestors of a span with the given parent_id.
    It uses a recursive Common Table Expression (CTE) to traverse up the span hierarchy.

    Args:
        parent_id: The span_id of the parent span to start the ancestor search from.

    Returns:
        A Select query that returns tuples of (span_id,) for all ancestor spans.
    """
    ancestors = (
        select(models.Span.id, models.Span.parent_id)
        .where(models.Span.span_id == parent_id)
        .cte(recursive=True)
    )
    child = ancestors.alias()
    ancestors = ancestors.union_all(
        select(models.Span.id, models.Span.parent_id).join(
            child, models.Span.span_id == child.c.parent_id
        )
    )
    return select(ancestors.c.id)


# (start color, end color) pairs that mirror GRADIENT_PRESETS in
# js/app/src/pages/projects/ProjectForm.tsx so that the project form recognizes them.
PROJECT_GRADIENTS: tuple[tuple[str, str], ...] = (
    ("#3B82F6", "#6366F1"),  # blue-purple
    ("#10B981", "#06B6D4"),  # green-cyan
    ("#8B5CF6", "#EC4899"),  # purple-pink
    ("#F97316", "#FCD34D"),  # orange-yellow
    ("#EC4899", "#EF4444"),  # pink-red
    ("#06B6D4", "#3B82F6"),  # cyan-blue
    ("#10B981", "#14B8A6"),  # emerald-teal
    ("#8B5CF6", "#6366F1"),  # violet-indigo
    ("#F43F5E", "#EC4899"),  # rose-pink
    ("#F59E0B", "#F97316"),  # amber-orange
    ("#84CC16", "#10B981"),  # lime-green
    ("#0EA5E9", "#06B6D4"),  # sky-cyan
)


def random_project_gradient() -> dict[str, str]:
    """
    Picks a random gradient for a newly created project so that projects are easy to tell apart.
    """
    start_color, end_color = random.choice(PROJECT_GRADIENTS)
    return {"gradient_start_color": start_color, "gradient_end_color": end_color}


_DELETE_BATCH_SIZE = 1_000


async def delete_traces(
    session: AsyncSession,
    trace_filter: sa.ColumnElement[bool],
) -> None:
    """Delete the traces matching this filter in bounded batches."""
    while trace_rowids := tuple(
        await session.scalars(
            sa.select(models.Trace.id)
            .where(trace_filter)
            .order_by(models.Trace.id)
            .limit(_DELETE_BATCH_SIZE)
        )
    ):
        await session.execute(sa.delete(models.Trace).where(models.Trace.id.in_(trace_rowids)))


async def delete_spans(
    session: AsyncSession,
    span_filter: sa.ColumnElement[bool],
) -> None:
    """Delete the spans matching this filter in bounded batches."""
    while span_rowids := tuple(
        await session.scalars(
            sa.select(models.Span.id)
            .where(span_filter)
            .order_by(models.Span.id)
            .limit(_DELETE_BATCH_SIZE)
        )
    ):
        await session.execute(sa.delete(models.Span).where(models.Span.id.in_(span_rowids)))


def truncate_name(name: str, max_len: int = 63) -> str:
    # https://github.com/sqlalchemy/sqlalchemy/blob/e263825e3c5060bf4f47eed0e833c6660a31658e/lib/sqlalchemy/sql/compiler.py#L7844-L7845
    if len(name) > max_len:
        return name[0 : max_len - 8] + "_" + util.md5_hex(name)[-4:]
    return name


def get_successful_run_counts_subquery(
    experiment_id: int,
    repetitions: int,
) -> Subquery:
    """
    Build a subquery that counts successful runs per dataset example for an experiment.

    This subquery outer joins experiment dataset examples with their runs, counting only
    successful runs (runs that exist and have no error). The HAVING clause filters to only
    include examples with fewer successful runs than the total repetitions required.

    Args:
        experiment_id: The experiment ID to query runs for
        repetitions: The number of repetitions required per example

    Returns:
        SQLAlchemy subquery with columns:
        - dataset_example_revision_id: ID of the example revision
        - dataset_example_id: ID of the dataset example
        - successful_count: Count of successful runs for this example
    """
    # Use CASE to count only successful runs (run exists AND error IS NULL)
    # Important: Must check that run exists (id IS NOT NULL) to distinguish
    # "no run" from "successful run" in the outer join
    successful_run_case = case(
        (
            and_(
                models.ExperimentRun.id.is_not(None),  # Run exists
                models.ExperimentRun.error.is_(None),  # No error (successful)
            ),
            1,
        ),
        else_=0,
    )

    return (
        select(
            models.ExperimentDatasetExample.dataset_example_revision_id,
            models.ExperimentDatasetExample.dataset_example_id,
            func.sum(successful_run_case).label("successful_count"),
        )
        .select_from(models.ExperimentDatasetExample)
        .outerjoin(
            models.ExperimentRun,
            and_(
                models.ExperimentRun.experiment_id == experiment_id,
                models.ExperimentRun.dataset_example_id
                == models.ExperimentDatasetExample.dataset_example_id,
            ),
        )
        .where(models.ExperimentDatasetExample.experiment_id == experiment_id)
        .group_by(
            models.ExperimentDatasetExample.dataset_example_revision_id,
            models.ExperimentDatasetExample.dataset_example_id,
        )
        .having(
            # Only include incomplete examples (successful_count < repetitions)
            func.coalesce(func.sum(successful_run_case), 0) < repetitions
        )
        .subquery()
    )


def generate_expected_repetitions_cte(
    dialect: SupportedSQLDialect,
    run_counts_subquery: Subquery,
    repetitions: int,
) -> CTE:
    """
    Generate a CTE that produces all expected repetition numbers for partially complete examples.

    This generates a sequence of repetition numbers [1..repetitions] for each example that has
    at least one successful run (0 < successful_count < repetitions). The implementation varies
    by SQL dialect.

    Args:
        dialect: The SQL dialect to use (PostgreSQL or SQLite)
        run_counts_subquery: Subquery from get_successful_run_counts_subquery containing
            dataset_example_revision_id, dataset_example_id, and successful_count columns
        repetitions: The total number of repetitions required

    Returns:
        SQLAlchemy CTE with columns:
        - dataset_example_revision_id: ID of the example revision
        - dataset_example_id: ID of the dataset example
        - successful_count: Count of successful runs for this example
        - repetition_number: Expected repetition number (1..repetitions)

    Note:
        - For PostgreSQL: Uses generate_series function
        - For SQLite: Uses recursive CTE to generate the sequence
    """
    if dialect is SupportedSQLDialect.POSTGRESQL:
        # Generate expected repetition numbers only for partially complete examples
        # Use func.generate_series with direct parameter - SQLAlchemy handles this safely
        return (
            select(
                run_counts_subquery.c.dataset_example_revision_id,
                run_counts_subquery.c.dataset_example_id,
                run_counts_subquery.c.successful_count,
                func.generate_series(1, repetitions).label("repetition_number"),
            )
            .select_from(run_counts_subquery)
            .where(run_counts_subquery.c.successful_count > 0)  # Only partially complete!
            .cte("expected_runs")
        )
    elif dialect is SupportedSQLDialect.SQLITE:
        # Recursive CTE only for partially complete examples
        expected_runs_cte = (
            select(
                run_counts_subquery.c.dataset_example_revision_id,
                run_counts_subquery.c.dataset_example_id,
                run_counts_subquery.c.successful_count,
                literal_column("1").label("repetition_number"),
            )
            .select_from(run_counts_subquery)
            .where(run_counts_subquery.c.successful_count > 0)  # Only partially complete!
            .cte("expected_runs", recursive=True)
        )

        # Recursive part: increment repetition_number up to repetitions
        expected_runs_recursive = expected_runs_cte.union_all(
            select(
                expected_runs_cte.c.dataset_example_revision_id,
                expected_runs_cte.c.dataset_example_id,
                expected_runs_cte.c.successful_count,
                (expected_runs_cte.c.repetition_number + 1).label("repetition_number"),
            ).where(expected_runs_cte.c.repetition_number < repetitions)
        )

        return expected_runs_recursive
    else:
        assert_never(dialect)


def get_incomplete_repetitions_query(
    dialect: SupportedSQLDialect,
    expected_runs_cte: CTE,
    experiment_id: int,
) -> Select[Any, Any, Any]:
    """
    Build a query that finds incomplete repetitions for partially complete examples.

    This query outer joins the expected repetition numbers with actual successful runs to find
    which repetitions are missing or failed. It aggregates the incomplete repetitions into an
    array or JSON array depending on the dialect.

    Args:
        dialect: The SQL dialect to use (PostgreSQL or SQLite)
        expected_runs_cte: CTE from generate_expected_repetitions_cte containing expected
            repetition numbers for partially complete examples
        experiment_id: The experiment ID to query runs for

    Returns:
        SQLAlchemy SELECT query with columns:
        - dataset_example_revision_id: ID of the example revision
        - successful_count: Count of successful runs for this example
        - incomplete_reps: Array/JSON array of incomplete repetition numbers

    Note:
        - For PostgreSQL: Returns an array using array_agg
        - For SQLite: Returns a JSON string using json_group_array
    """
    if dialect is SupportedSQLDialect.POSTGRESQL:
        agg_func = func.coalesce(
            func.array_agg(expected_runs_cte.c.repetition_number),
            literal_column("ARRAY[]::int[]"),
        )
    elif dialect is SupportedSQLDialect.SQLITE:
        agg_func = func.coalesce(
            func.json_group_array(expected_runs_cte.c.repetition_number),
            literal_column("'[]'"),
        )
    else:
        assert_never(dialect)

    # Find incomplete runs for partially complete examples
    return (
        select(
            expected_runs_cte.c.dataset_example_revision_id,
            expected_runs_cte.c.successful_count,
            agg_func.label("incomplete_reps"),
        )
        .select_from(expected_runs_cte)
        .outerjoin(
            models.ExperimentRun,
            and_(
                models.ExperimentRun.experiment_id == experiment_id,
                models.ExperimentRun.dataset_example_id == expected_runs_cte.c.dataset_example_id,
                models.ExperimentRun.repetition_number == expected_runs_cte.c.repetition_number,
                # Only join successful runs
                models.ExperimentRun.error.is_(None),
            ),
        )
        .where(
            # Incomplete = no matching run (NULL)
            models.ExperimentRun.id.is_(None)
        )
        .group_by(
            expected_runs_cte.c.dataset_example_revision_id,
            expected_runs_cte.c.successful_count,
        )
    )


def get_incomplete_runs_with_revisions_query(
    incomplete_runs_subquery: Any,
    *,
    cursor_example_rowid: Optional[int] = None,
    limit: Optional[int] = None,
) -> Select[models.DatasetExampleRevision, Any, Any]:
    """
    Build the main query that joins incomplete runs with dataset example revisions.

    This query takes a subquery containing incomplete run information and joins it with
    the DatasetExampleRevision table to get the full example data. It also applies
    cursor-based pagination for efficient retrieval of large result sets.

    Args:
        incomplete_runs_subquery: Subquery with columns:
            - dataset_example_revision_id: ID of the example revision
            - successful_count: Count of successful runs for this example
            - incomplete_reps: Array/JSON array of incomplete repetition numbers
        cursor_example_rowid: Optional cursor position (dataset_example_id) for pagination.
            When provided, only returns examples with ID >= cursor_example_rowid
        limit: Optional maximum number of results to return. If provided, the query
            will fetch limit+1 rows to enable next-page detection

    Returns:
        SQLAlchemy SELECT query with columns:
        - DatasetExampleRevision: The full revision object
        - successful_count: Count of successful runs
        - incomplete_reps: Array/JSON array of incomplete repetition numbers

    Note:
        Results are ordered by dataset_example_id ascending for consistent pagination.
        When using limit, fetch one extra row to check if there's a next page.
    """
    stmt = (
        select(
            models.DatasetExampleRevision,
            incomplete_runs_subquery.c.successful_count,
            incomplete_runs_subquery.c.incomplete_reps,
        )
        .select_from(incomplete_runs_subquery)
        .join(
            models.DatasetExampleRevision,
            models.DatasetExampleRevision.id
            == incomplete_runs_subquery.c.dataset_example_revision_id,
        )
        .order_by(models.DatasetExampleRevision.dataset_example_id.asc())
    )

    # Apply cursor filter in SQL for efficiency with large datasets
    if cursor_example_rowid is not None:
        stmt = stmt.where(models.DatasetExampleRevision.dataset_example_id >= cursor_example_rowid)

    # Fetch limit+1 to check if there's a next page
    if limit is not None:
        stmt = stmt.limit(limit + 1)

    return stmt


def get_successful_experiment_runs_query(
    experiment_id: int,
    *,
    cursor_run_rowid: Optional[int] = None,
    limit: Optional[int] = None,
) -> Select[models.ExperimentRun, int]:
    """
    Build a query for successful experiment runs with their dataset example revision IDs.

    This query retrieves all experiment runs that completed successfully (error IS NULL)
    and joins them with the ExperimentDatasetExample table to get the revision IDs.
    Results are ordered by run ID ascending for consistent pagination.

    Args:
        experiment_id: The experiment ID to query runs for
        cursor_run_rowid: Optional cursor position (experiment_run_id) for pagination.
            When provided, only returns runs with ID >= cursor_run_rowid
        limit: Optional maximum number of results to return. If provided, the query
            will fetch limit+1 rows to enable next-page detection

    Returns:
        SQLAlchemy SELECT query with columns:
        - ExperimentRun: The full experiment run object
        - dataset_example_revision_id: ID of the dataset example revision (int)

    Note:
        - Only includes successful runs (error IS NULL)
        - Results ordered by run ID ascending for consistent pagination
        - When using limit, fetch one extra row to check if there's a next page
    """
    stmt = (
        select(
            models.ExperimentRun,
            models.ExperimentDatasetExample.dataset_example_revision_id,
        )
        .join(
            models.ExperimentDatasetExample,
            and_(
                models.ExperimentDatasetExample.experiment_id == experiment_id,
                models.ExperimentDatasetExample.dataset_example_id
                == models.ExperimentRun.dataset_example_id,
            ),
        )
        .where(
            and_(
                models.ExperimentRun.experiment_id == experiment_id,
                models.ExperimentRun.error.is_(None),  # Only successful task runs
            )
        )
        .order_by(models.ExperimentRun.id.asc())
    )

    if cursor_run_rowid is not None:
        stmt = stmt.where(models.ExperimentRun.id >= cursor_run_rowid)

    if limit is not None:
        stmt = stmt.limit(limit + 1)

    return stmt


def get_experiment_run_annotations_query(
    run_ids: Sequence[int],
    evaluation_names: Sequence[str],
) -> Select[int, str, Optional[str]]:
    """
    Build a query to get annotations for specific runs and evaluation names.

    This query retrieves annotations (evaluations) for a set of experiment runs,
    filtered by specific evaluation names. It returns only the essential fields
    needed to determine if an evaluation is complete or has errors.

    Args:
        run_ids: List of experiment run IDs to query annotations for
        evaluation_names: List of evaluation names to filter by

    Returns:
        SQLAlchemy SELECT query with columns:
        - experiment_run_id: ID of the experiment run (int)
        - name: Name of the evaluation (str)
        - error: Error message if evaluation failed, None if successful (Optional[str])

    Example:
        Build the query:

        >>> run_ids = [1, 2, 3]
        >>> eval_names = ["relevance", "coherence"]
        >>> query = get_experiment_run_annotations_query(run_ids, eval_names)

        Execute it against a session:

        .. code-block:: python

            results = await session.execute(query)
            for run_id, name, error in results:
                ...  # Process annotations
    """
    return (
        select(
            models.ExperimentRunAnnotation.experiment_run_id,
            models.ExperimentRunAnnotation.name,
            models.ExperimentRunAnnotation.error,
        )
        .where(models.ExperimentRunAnnotation.experiment_run_id.in_(run_ids))
        .where(models.ExperimentRunAnnotation.name.in_(evaluation_names))
    )


def get_runs_with_incomplete_evaluations_query(
    experiment_id: int,
    evaluation_names: Sequence[str],
    dialect: SupportedSQLDialect,
    *,
    cursor_run_rowid: Optional[int] = None,
    limit: Optional[int] = None,
    include_annotations_and_revisions: bool = False,
) -> Select[*tuple[Any, ...]]:
    """
    Get experiment runs that have incomplete evaluations.

    A run has incomplete evaluations if it's missing successful annotations for any of
    the requested evaluation names. Both missing (no annotation) and failed (error != NULL)
    evaluations are considered incomplete.

    Args:
        experiment_id: The experiment ID to query
        evaluation_names: Evaluation names to check for completeness
        dialect: SQL dialect (PostgreSQL or SQLite)
        cursor_run_rowid: Optional run ID for cursor-based pagination
        limit: Optional limit (fetches limit+1 for next-page detection)
        include_annotations_and_revisions: If True, also fetch revision and successful
            annotation names as JSON array

    Returns:
        Query returning (ExperimentRun, revision_id, [revision, annotations_json])
        Results ordered by run ID ascending
    """
    # Subquery: Count successful annotations per run
    successful_annotations_count = (
        select(
            models.ExperimentRunAnnotation.experiment_run_id,
            func.count().label("successful_count"),
        )
        .where(
            models.ExperimentRunAnnotation.name.in_(evaluation_names),
            models.ExperimentRunAnnotation.error.is_(None),
        )
        .group_by(models.ExperimentRunAnnotation.experiment_run_id)
        .subquery()
    )

    # Base query: Find runs where successful_count < required evaluations
    stmt = (
        select(
            models.ExperimentRun,
            models.ExperimentDatasetExample.dataset_example_revision_id,
        )
        .join(
            models.ExperimentDatasetExample,
            and_(
                models.ExperimentDatasetExample.experiment_id == experiment_id,
                models.ExperimentDatasetExample.dataset_example_id
                == models.ExperimentRun.dataset_example_id,
            ),
        )
        .outerjoin(
            successful_annotations_count,
            successful_annotations_count.c.experiment_run_id == models.ExperimentRun.id,
        )
        .where(
            models.ExperimentRun.experiment_id == experiment_id,
            models.ExperimentRun.error.is_(None),  # Only successful task runs
            func.coalesce(successful_annotations_count.c.successful_count, 0)
            < len(evaluation_names),
        )
    )

    # Optionally include revisions and successful annotation names
    if include_annotations_and_revisions:
        # Subquery: Aggregate successful annotation names as JSON array
        if dialect is SupportedSQLDialect.POSTGRESQL:
            json_agg_expr = func.cast(
                func.coalesce(
                    func.json_agg(models.ExperimentRunAnnotation.name),
                    literal_column("'[]'::json"),
                ),
                sa.String,
            )
        else:  # SQLite
            json_agg_expr = func.cast(
                func.coalesce(
                    func.json_group_array(models.ExperimentRunAnnotation.name),
                    literal_column("'[]'"),
                ),
                sa.String,
            )

        successful_annotations_json = (
            select(
                models.ExperimentRunAnnotation.experiment_run_id,
                json_agg_expr.label("annotations_json"),
            )
            .where(
                models.ExperimentRunAnnotation.name.in_(evaluation_names),
                models.ExperimentRunAnnotation.error.is_(None),
            )
            .group_by(models.ExperimentRunAnnotation.experiment_run_id)
            .subquery()
        )

        stmt = (
            stmt.add_columns(
                models.DatasetExampleRevision,
                successful_annotations_json.c.annotations_json,
            )
            .join(
                models.DatasetExampleRevision,
                models.DatasetExampleRevision.id
                == models.ExperimentDatasetExample.dataset_example_revision_id,
            )
            .outerjoin(
                successful_annotations_json,
                successful_annotations_json.c.experiment_run_id == models.ExperimentRun.id,
            )
        )

    # Apply ordering, cursor, and limit
    stmt = stmt.order_by(models.ExperimentRun.id.asc())

    if cursor_run_rowid is not None:
        stmt = stmt.where(models.ExperimentRun.id >= cursor_run_rowid)

    if limit is not None:
        stmt = stmt.limit(limit + 1)

    return stmt


def get_experiment_incomplete_runs_query(
    experiment: models.Experiment,
    dialect: SupportedSQLDialect,
    *,
    cursor_example_rowid: Optional[int] = None,
    limit: Optional[int] = None,
) -> Select[models.DatasetExampleRevision, Any, Any]:
    """
    High-level helper to build a complete query for incomplete runs in an experiment.

    This is the main entry point for querying incomplete runs. It encapsulates all the
    logic for finding runs that need to be completed, including both missing runs
    (not yet attempted) and failed runs (attempted but have errors).

    The function automatically chooses the optimal query strategy:
    - For repetitions=1: Simple fast path (no CTE needed)
    - For repetitions>1: Two-path optimization separating completely missing examples
      from partially complete examples

    Args:
        experiment: The Experiment model instance to query incomplete runs for
        dialect: The SQL dialect to use (PostgreSQL or SQLite)
        cursor_example_rowid: Optional cursor position (dataset_example_id) for pagination.
            When provided, only returns examples with ID >= cursor_example_rowid
        limit: Optional maximum number of results to return. If provided, the query
            will fetch limit+1 rows to enable next-page detection

    Returns:
        SQLAlchemy SELECT query with columns:
        - DatasetExampleRevision: The full revision object with example data
        - successful_count: Count of successful runs for this example (int)
        - incomplete_reps: Incomplete repetition numbers as:
            * PostgreSQL: Array of ints (or empty array for completely missing)
            * SQLite: JSON string array (or '[]' for completely missing)

    Note:
        For completely missing examples (successful_count=0), the incomplete_reps
        column will be an empty array/JSON. Callers should generate the full
        [1..repetitions] list when successful_count=0.

    Example:
        .. code-block:: python

            experiment = session.get(models.Experiment, experiment_id)
            dialect = SupportedSQLDialect(session.get_bind().dialect.name)
            query = get_experiment_incomplete_runs_query(
                experiment, dialect, cursor_example_rowid=100, limit=50
            )
            results = await session.execute(query)
            for revision, success_count, incomplete_reps in results:
                ...  # Process incomplete runs
    """
    # Step 1: Get successful run counts for incomplete examples
    run_counts_subquery = get_successful_run_counts_subquery(experiment.id, experiment.repetitions)

    # Step 2: Build the combined incomplete runs subquery
    # The strategy depends on whether repetitions=1 or >1
    if experiment.repetitions == 1:
        # Fast path optimization for repetitions=1:
        # All incomplete examples have successful_count=0, so we can skip the expensive CTE
        empty_array: Any
        if dialect is SupportedSQLDialect.POSTGRESQL:
            empty_array = literal_column("ARRAY[]::int[]")
        elif dialect is SupportedSQLDialect.SQLITE:
            empty_array = literal_column("'[]'")
        else:
            assert_never(dialect)

        combined_incomplete = (
            select(
                run_counts_subquery.c.dataset_example_revision_id,
                run_counts_subquery.c.successful_count,
                empty_array.label("incomplete_reps"),
            ).select_from(run_counts_subquery)
        ).subquery()
    else:
        # Two-path optimization for repetitions > 1:
        # Path 1: Completely missing examples (successful_count = 0) - no CTE needed
        # Path 2: Partially complete examples (0 < successful_count < R) - use CTE

        # Path 1: Completely missing examples
        empty_array_inner: Any
        if dialect is SupportedSQLDialect.POSTGRESQL:
            empty_array_inner = literal_column("ARRAY[]::int[]")
        elif dialect is SupportedSQLDialect.SQLITE:
            empty_array_inner = literal_column("'[]'")
        else:
            assert_never(dialect)

        completely_missing_stmt = (
            select(
                run_counts_subquery.c.dataset_example_revision_id,
                run_counts_subquery.c.successful_count,
                empty_array_inner.label("incomplete_reps"),
            )
            .select_from(run_counts_subquery)
            .where(run_counts_subquery.c.successful_count == 0)
        )

        # Path 2: Partially complete examples
        expected_runs_cte = generate_expected_repetitions_cte(
            dialect, run_counts_subquery, experiment.repetitions
        )
        partially_complete_stmt = get_incomplete_repetitions_query(
            dialect, expected_runs_cte, experiment.id
        )

        # Combine both paths
        from sqlalchemy import union_all

        combined_incomplete = union_all(completely_missing_stmt, partially_complete_stmt).subquery()

    # Step 3: Join with revisions and apply pagination
    return get_incomplete_runs_with_revisions_query(
        combined_incomplete,
        cursor_example_rowid=cursor_example_rowid,
        limit=limit,
    )


# Sums `llm_token_count_{prompt,completion}` from leaf LLM spans (`span_kind = 'LLM'`).
# Summing cumulative counts on root spans multi-counted tokens whenever frameworks
# (e.g. smolagents) propagated LLM token attributes up through wrapping agent/tool
# spans — the cumulative rollup at the root then included the same tokens at every
# level of the tree (#12768).  Aggregating leaf LLM spans matches what the detailed
# trace view surfaces and what frameworks log for a run.
#
# NULL columns coalesce to 0.  The GROUP BY emits no row for a key whose set of LLM
# spans is empty (e.g. a trace whose spans are all non-LLM), so callers must
# default missing keys to (0, 0) — an absent key means "zero", not "unknown".
# The per-session sibling lives in `phoenix.db.session_aggregates`.


def token_counts_by_trace(keys: Collection[int]) -> Select[*tuple[Any, ...]]:
    """Sum leaf-LLM token counts, grouped by trace rowid.

    Columns: `id_` (trace_rowid), `prompt`, `completion`.
    """
    return (
        select(
            models.Span.trace_rowid.label("id_"),
            func.sum(func.coalesce(models.Span.llm_token_count_prompt, 0)).label("prompt"),
            func.sum(func.coalesce(models.Span.llm_token_count_completion, 0)).label("completion"),
        )
        .where(func.upper(models.Span.span_kind) == "LLM")
        .where(models.Span.trace_rowid.in_(keys))
        .group_by(models.Span.trace_rowid)
    )


def is_wrapping_llm_span() -> ColumnElement[bool]:
    """True for an LLM span that has a direct LLM child.

    Some instrumentations place their own LLM span around the LLM span the model
    SDK emits, and both carry the same token counts and span cost. Summing every
    LLM span then counts that call twice, so token and cost aggregates skip the
    wrapping span and keep the child. The `span_kind` check keeps priced non-LLM
    spans (e.g. EMBEDDING or DECISION) that happen to wrap an LLM call.
    """
    child = aliased(models.Span, name="child_span")
    # Span IDs are unique across traces, so parent_id alone identifies the parent.
    return and_(
        func.upper(models.Span.span_kind) == "LLM",
        select(1)
        .where(child.parent_id == models.Span.span_id)
        .where(func.upper(child.span_kind) == "LLM")
        .exists(),
    )


# Ordinary tables in the schema Phoenix's ORM actually reads and writes.
# Resolution:
#   1. The schema env var (`models.Base.metadata.schema` is set from the same
#      var at import time, so when set it is authoritative).
#   2. The schema an unqualified reference to the `projects` table resolves
#      from on this connection (`to_regclass` follows search_path the same way
#      the ORM's unqualified queries do). This is NOT current_schema(): CREATE
#      targets the first *existing* schema in search_path, but reads resolve
#      from the first schema *containing* the table, e.g. when search_path
#      gained a leading entry after the tables were created.
# If neither resolves (pre-migration database), the filter matches nothing and
# usage reports zero: when the ORM can't see the tables, there is no Phoenix
# usage to report — deliberately not current_schema(), which could count an
# unrelated application's tables in a shared schema.
_PG_TABLES_IN_PHOENIX_SCHEMA = f"""\
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE c.relkind = 'r'
AND n.nspname = coalesce(
    cast(:nspname AS text),
    (SELECT pn.nspname
     FROM pg_class AS pc
     JOIN pg_namespace AS pn ON pn.oid = pc.relnamespace
     WHERE pc.oid = to_regclass('{models.Project.__tablename__}'))
)
"""


def pg_table_sizes_stmt() -> TextClause:
    """Rows of (table_name, total_bytes) for each ordinary table in Phoenix's
    PostgreSQL schema, including indexes and TOAST data."""
    return text(
        f"SELECT c.relname, pg_total_relation_size(c.oid)\n{_PG_TABLES_IN_PHOENIX_SCHEMA}"
    ).bindparams(nspname=get_env_database_schema())


def pg_total_table_size_stmt() -> TextClause:
    """Total bytes across all ordinary tables in Phoenix's PostgreSQL schema,
    including indexes and TOAST data. Returns 0 (not NULL) when no tables match."""
    return text(
        f"SELECT coalesce(sum(pg_total_relation_size(c.oid)), 0)\n{_PG_TABLES_IN_PHOENIX_SCHEMA}"
    ).bindparams(nspname=get_env_database_schema())


# PostgreSQL foreign_key_violation. SQLite has no SQLSTATE; its driver message is fixed
# and, unlike SQLAlchemy's str(IntegrityError), does not include the bound parameters.
_POSTGRES_FOREIGN_KEY_SQLSTATE = "23503"
_SQLITE_FOREIGN_KEY_MESSAGE = "FOREIGN KEY constraint failed"


def is_foreign_key_violation(error: BaseException) -> bool:
    """Whether an integrity error is a foreign-key failure, not a unique collision.

    SQLAlchemy appends the statement parameters to ``str(error)``, so a name or
    description containing "foreign" must not be what decides 404 versus 409.
    """
    candidate = getattr(error, "orig", None)
    if candidate is None:
        candidate = error
    sqlstate = getattr(candidate, "sqlstate", None) or getattr(candidate, "pgcode", None)
    if sqlstate == _POSTGRES_FOREIGN_KEY_SQLSTATE:
        return True
    return str(candidate) == _SQLITE_FOREIGN_KEY_MESSAGE


def get_sqlstate(error: DBAPIError) -> Optional[str]:
    """Read a driver's SQLSTATE without parsing its error message."""
    try:
        driver_error = error.driver_exception
    except ValueError:
        # SQLAlchemy's emulated errors can be constructed without a driver error.
        return None
    for name in ("sqlstate", "pgcode"):
        if isinstance(code := getattr(driver_error, name, None), str):
            return code
    return None


# PostgreSQL lock_not_available is what NOWAIT and lock_timeout raise; deadlock_detected
# is what the victim of a deadlock sees. SQLite never raises either because its single
# writer lock serializes transactions.
_POSTGRES_LOCK_NOT_AVAILABLE_SQLSTATE = "55P03"
_POSTGRES_DEADLOCK_DETECTED_SQLSTATE = "40P01"


def is_lock_not_available(error: BaseException) -> bool:
    """Whether a NOWAIT or lock_timeout request lost to another transaction's lock."""
    return (
        isinstance(error, DBAPIError)
        and get_sqlstate(error) == _POSTGRES_LOCK_NOT_AVAILABLE_SQLSTATE
    )


async def is_session_owner_tombstoned(session: AsyncSession, project_id: int) -> bool:
    """Whether the project that owns a session is tombstoned, being tombstoned, or already purged.

    A session owned by a tombstoned project is deleted with it, so a live trace must not join it.
    On PostgreSQL the owner is read under ``FOR KEY SHARE NOWAIT``: an in-flight tombstone holds
    ``FOR UPDATE`` on it, and a plain read would still see it as live. Failing to get the lock
    counts as tombstoned so ingest never waits on another project's lock.
    """
    stmt = select(models.Project.id, models.Project.deleted_at).where(
        models.Project.id == project_id
    )
    if session.get_bind().dialect.name != SupportedSQLDialect.POSTGRESQL.value:
        owner = (await session.execute(stmt)).first()
        return owner is None or owner.deleted_at is not None
    try:
        async with session.begin_nested():
            owner = (
                await session.execute(stmt.with_for_update(read=True, key_share=True, nowait=True))
            ).first()
    except DBAPIError as error:
        if is_lock_not_available(error):
            return True
        raise
    return owner is None or owner.deleted_at is not None


def is_lock_contention(error: BaseException) -> bool:
    """Whether another transaction held or deadlocked on the rows, so retrying later can succeed."""
    return isinstance(error, DBAPIError) and get_sqlstate(error) in (
        _POSTGRES_LOCK_NOT_AVAILABLE_SQLSTATE,
        _POSTGRES_DEADLOCK_DETECTED_SQLSTATE,
    )
