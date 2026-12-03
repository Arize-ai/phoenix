"""Aggregate span costs by project."""

from collections.abc import Collection
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.sql.functions import coalesce

from phoenix.db import models


def select_project_cost_summary(project_rowids: Collection[int]) -> Select[*tuple[Any, ...]]:
    """Select stored costs and tokens grouped by project."""
    return (
        select(
            models.Trace.project_rowid,
            coalesce(func.sum(models.SpanCost.prompt_cost), 0).label("prompt_cost"),
            coalesce(func.sum(models.SpanCost.completion_cost), 0).label("completion_cost"),
            coalesce(func.sum(models.SpanCost.total_cost), 0).label("total_cost"),
            coalesce(func.sum(models.SpanCost.prompt_tokens), 0).label("prompt_tokens"),
            coalesce(func.sum(models.SpanCost.completion_tokens), 0).label("completion_tokens"),
            coalesce(func.sum(models.SpanCost.total_tokens), 0).label("total_tokens"),
        )
        .select_from(models.Trace)
        .join(models.SpanCost, models.Trace.id == models.SpanCost.trace_rowid)
        .where(models.Trace.project_rowid.in_(project_rowids))
        .group_by(models.Trace.project_rowid)
    )
