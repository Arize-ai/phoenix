from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.sql.functions import coalesce
from strawberry.dataloader import DataLoader

from phoenix.db import models
from phoenix.server.api.dataloaders.types import CostBreakdown, SpanCostDetailSummaryEntry
from phoenix.server.types import DbSessionFactory


class SpanCostDetailSummaryEntriesByProjectDataLoader(
    DataLoader[int, list[SpanCostDetailSummaryEntry]]
):
    def __init__(self, db: DbSessionFactory) -> None:
        super().__init__(load_fn=self._load_fn)
        self._db = db

    async def _load_fn(self, keys: list[int]) -> list[list[SpanCostDetailSummaryEntry]]:
        project_rowid = models.Trace.project_rowid
        detail = models.SpanCostDetail
        statement = (
            select(
                project_rowid,
                detail.token_type,
                detail.is_prompt,
                coalesce(func.sum(detail.tokens), 0),
                coalesce(func.sum(detail.cost), 0),
            )
            .select_from(detail)
            .join(models.SpanCost, detail.span_cost_id == models.SpanCost.id)
            .join(models.Trace, models.SpanCost.trace_rowid == models.Trace.id)
            .where(project_rowid.in_(keys))
            .group_by(project_rowid, detail.token_type, detail.is_prompt)
            .order_by(project_rowid, detail.is_prompt.desc(), detail.token_type)
        )
        results: defaultdict[int, list[SpanCostDetailSummaryEntry]] = defaultdict(list)
        async with self._db.read() as session:
            rows = await session.stream(statement)
            async for rowid, token_type, is_prompt, tokens, cost in rows:
                results[rowid].append(
                    SpanCostDetailSummaryEntry(
                        token_type=token_type,
                        is_prompt=is_prompt,
                        value=CostBreakdown(tokens=tokens, cost=cost),
                    )
                )
        return [results[rowid] for rowid in keys]
