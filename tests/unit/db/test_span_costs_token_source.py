"""`span_costs` is the source of token statistics (#17142).

Spans go through real ingestion (`BulkInserter` with the real cost calculator), then every
aggregate token reader and the cost summaries are asked for the same trace and must give the
same totals.
"""

from datetime import datetime, timedelta, timezone
from queue import SimpleQueue
from typing import Any, Optional

import pytest
from sqlalchemy import func, select

from phoenix.db import models
from phoenix.db.bulk_inserter import BulkInserter
from phoenix.db.session_aggregates import cost_summary_by_session, token_counts_by_session
from phoenix.db.trace_aggregates import token_counts_by_trace
from phoenix.server.api.dataloaders.span_cost_summary_by_trace import (
    SpanCostSummaryByTraceDataLoader,
)
from phoenix.server.api.dataloaders.token_counts import TokenCountDataLoader
from phoenix.server.cost_tracking.span_cost_calculator import SpanCostCalculator
from phoenix.server.daemons.generative_model_store import GenerativeModelStore
from phoenix.server.dml_event import DmlEvent
from phoenix.server.types import DbSessionFactory
from phoenix.trace.schemas import Span, SpanContext, SpanKind, SpanStatusCode

_START = datetime(2026, 1, 1, tzinfo=timezone.utc)
_PROJECT = "token-source"


def _span(
    name: str,
    kind: SpanKind,
    parent_id: Optional[str] = None,
    **attributes: Any,
) -> Span:
    return Span(
        name=name,
        context=SpanContext(trace_id="trace", span_id=name),
        span_kind=kind,
        parent_id=parent_id,
        start_time=_START,
        end_time=_START + timedelta(seconds=1),
        status_code=SpanStatusCode.OK,
        status_message="",
        attributes={
            "openinference": {"span": {"kind": kind.value}},
            "session": {"id": "session"},
            **attributes,
        },
        events=[],
        conversation=None,
    )


def _llm(prompt: int, completion: int, model: Optional[str] = "gpt-test", **extra: Any) -> Any:
    llm: dict[str, Any] = {"token_count": {"prompt": prompt, "completion": completion, **extra}}
    if model is not None:
        llm["model_name"] = model
    return llm


# Each span's contribution to the totals is in the comment beside it.
_SPANS: dict[str, Span] = {
    span.name: span
    for span in (
        # A wrapper of another kind with copied counts gets no row: 0.
        _span("agent", SpanKind.AGENT, llm=_llm(100, 50, model=None)),
        # An LLM span that wraps an LLM span with the same counts is skipped: 0.
        _span("wrapper", SpanKind.LLM, "agent", llm=_llm(100, 50)),
        # 100 prompt, 50 completion.
        _span("leaf", SpanKind.LLM, "wrapper", llm=_llm(100, 50)),
        # No model name: tokens count, no model and no cost. 5 prompt, 6 completion.
        _span("no-model", SpanKind.LLM, "agent", llm=_llm(5, 6, model=None)),
        # A total larger than prompt + completion raises completion (`get_aggregated_tokens`),
        # as with reasoning tokens reported only in the total. 10 prompt, 30 completion.
        _span("total-exceeds", SpanKind.LLM, "agent", llm=_llm(10, 20, total=40)),
        # An LLM span with a DECISION child: both count. 7 prompt, 3 completion.
        _span("llm-with-decision", SpanKind.LLM, "agent", llm=_llm(7, 3)),
        # 2000 prompt (input), 4 completion (output).
        _span(
            "decision",
            SpanKind.DECISION,
            "llm-with-decision",
            decision={"model_name": "decision-test", "token_count": {"input": 2000, "output": 4}},
        ),
        # An EVALUATOR span with a DECISION child: the child counts. 300 prompt, 1 completion.
        _span("evaluator", SpanKind.EVALUATOR, "agent"),
        _span(
            "evaluator-decision",
            SpanKind.DECISION,
            "evaluator",
            decision={"model_name": "decision-test", "token_count": {"input": 300, "output": 1}},
        ),
        # Input tokens only. 40000 prompt.
        _span(
            "embedding",
            SpanKind.EMBEDDING,
            "agent",
            embedding={"model_name": "embed-test"},
            llm={"token_count": {"prompt": 40000}},
        ),
        # No token counts: no row. 0.
        _span("no-usage", SpanKind.LLM, "agent", llm={"model_name": "gpt-test"}),
    )
}
_EXPECTED = (100 + 5 + 10 + 7 + 2000 + 300 + 40000, 50 + 6 + 30 + 3 + 4 + 1)
_ROWLESS = {"agent", "evaluator", "no-usage"}


async def _ingest(db: DbSessionFactory, *names: str) -> None:
    store = GenerativeModelStore(db=db)
    await store._fetch_models()
    inserter = BulkInserter(
        db,
        event_queue=SimpleQueue[DmlEvent](),
        span_cost_calculator=SpanCostCalculator(model_store=store),
        initial_batch_of_spans=[(_SPANS[name], _PROJECT) for name in names],
        retry_delay_sec=0,
        span_retry_delay_sec=0,
        shutdown_drain_sec=0,
    )
    await inserter._insert_spans(len(names))


async def _token_totals(db: DbSessionFactory) -> dict[str, tuple[int, int, int]]:
    """Prompt, completion and total tokens of the one trace, from each aggregate token reader
    and from the cost summaries."""
    totals: dict[str, tuple[int, int, int]] = {}
    async with db() as session:
        project_id = await session.scalar(
            select(models.Project.id).where(models.Project.name == _PROJECT)
        )
        trace_id = await session.scalar(select(models.Trace.id))
        session_id = await session.scalar(select(models.ProjectSession.id))
        assert project_id is not None and trace_id is not None and session_id is not None
        trace_row = (
            await session.execute(token_counts_by_trace().as_grouped_subquery([trace_id]))
        ).one()
        totals["trace"] = (trace_row.prompt, trace_row.completion, trace_row.total)
        totals["trace (correlated)"] = (
            (
                await session.execute(
                    select(
                        *(
                            token_counts_by_trace().as_correlated_scalar(models.Trace.id, value)
                            for value in ("prompt", "completion", "total")
                        )
                    ).where(models.Trace.id == trace_id)
                )
            )
            .one()
            .tuple()
        )
        session_row = (
            await session.execute(token_counts_by_session().as_grouped_subquery([session_id]))
        ).one()
        totals["session"] = (session_row.prompt, session_row.completion, session_row.total)
        cost_row = (
            await session.execute(cost_summary_by_session().as_grouped_subquery([session_id]))
        ).one()
        totals["session cost summary"] = (
            cost_row.prompt_tokens,
            cost_row.completion_tokens,
            cost_row.total_tokens,
        )
    (summary,) = await SpanCostSummaryByTraceDataLoader(db)._load_fn([trace_id])
    totals["trace cost summary"] = (
        summary.prompt.tokens,
        summary.completion.tokens,
        summary.total.tokens,
    )
    prompt, completion, total = await TokenCountDataLoader(db)._load_fn(
        [(kind, project_id, None, None) for kind in ("prompt", "completion", "total")]
    )
    totals["project"] = (prompt, completion, total)
    return totals


@pytest.mark.parametrize(
    "batches",
    [
        pytest.param([list(_SPANS)], id="parents-first"),
        pytest.param([list(reversed(_SPANS))], id="children-first"),
        pytest.param(
            [
                [name for name in _SPANS if name not in ("wrapper", "llm-with-decision")],
                ["wrapper", "llm-with-decision"],
            ],
            id="wrappers-in-a-later-batch",
        ),
        pytest.param([list(_SPANS), list(_SPANS)], id="every-span-ingested-twice"),
    ],
)
async def test_every_aggregate_reader_reports_the_same_token_totals(
    db: DbSessionFactory,
    batches: list[list[str]],
) -> None:
    for names in batches:
        await _ingest(db, *names)

    async with db() as session:
        rows = {
            name: cost
            for name, cost in (
                await session.execute(
                    select(models.Span.name, models.SpanCost).join(
                        models.SpanCost, models.SpanCost.span_rowid == models.Span.id
                    )
                )
            ).all()
        }
        num_rows = await session.scalar(select(func.count(models.SpanCost.id)))
    # One row per span with token counts of a priced kind, however often it was ingested.
    assert set(rows) == set(_SPANS) - _ROWLESS
    assert num_rows == len(rows)
    # No model in the table matches, so every row has its tokens and no model or cost.
    assert all(cost.model_id is None and cost.total_cost is None for cost in rows.values())
    assert (rows["no-model"].prompt_tokens, rows["no-model"].completion_tokens) == (5, 6)
    assert (rows["embedding"].prompt_tokens, rows["embedding"].completion_tokens) == (40000, None)
    # The wrapper keeps its own row; aggregates skip it at query time.
    assert rows["wrapper"].total_tokens == 150

    prompt, completion = _EXPECTED
    totals = await _token_totals(db)
    assert totals == {reader: (prompt, completion, prompt + completion) for reader in totals}
