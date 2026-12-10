from datetime import datetime, timedelta
from typing import Literal, Optional

import pandas as pd
from sqlalchemy import func, insert, select

from phoenix.db import models
from phoenix.server.api.dataloaders.token_counts import Key, TokenCountDataLoader
from phoenix.server.api.input_types.TimeRange import TimeRange
from phoenix.server.types import DbSessionFactory


async def test_token_counts(
    db: DbSessionFactory,
    data_for_testing_dataloaders: None,
) -> None:
    start_time = datetime.fromisoformat("2021-01-01T00:00:10.000+00:00")
    end_time = datetime.fromisoformat("2021-01-01T00:10:00.000+00:00")
    async with db() as session:
        # The fixture's spans have token counts but no `span_costs` rows, which is where the
        # loader reads them, so add the row ingestion would have written for each span.
        await session.execute(
            insert(models.SpanCost).from_select(
                [
                    "span_rowid",
                    "trace_rowid",
                    "span_start_time",
                    "prompt_tokens",
                    "completion_tokens",
                    "total_tokens",
                ],
                select(
                    models.Span.id,
                    models.Span.trace_rowid,
                    models.Span.start_time,
                    models.Span.llm_token_count_prompt,
                    models.Span.llm_token_count_completion,
                    models.Span.llm_token_count_total,
                ),
            )
        )
        prompt = models.Span.attributes[["llm", "token_count", "prompt"]].as_float()
        completion = models.Span.attributes[["llm", "token_count", "completion"]].as_float()
        pid = models.Trace.project_rowid
        span_df = await session.run_sync(
            lambda s: pd.read_sql_query(
                select(
                    pid,
                    func.sum(prompt).label("prompt"),
                    func.sum(completion).label("completion"),
                )
                .join(models.Span)
                .group_by(pid)
                .order_by(pid)
                .where(models.Span.name.contains("_trace4_"))
                .where(start_time <= models.Span.start_time)
                .where(models.Span.start_time < end_time),
                s.connection(),
            )
        )
    expected = (
        span_df.loc[:, "prompt"].to_list()
        + span_df.loc[:, "completion"].to_list()
        + (span_df.loc[:, "prompt"] + span_df.loc[:, "completion"]).to_list()
    )
    kinds: list[Literal["prompt", "completion", "total"]] = ["prompt", "completion", "total"]
    keys: list[Key] = [
        (
            kind,
            id_ + 1,
            TimeRange(start=start_time, end=end_time),
            "'_trace4_' in name",
        )
        for kind in kinds
        for id_ in range(10)
    ]
    actual = await TokenCountDataLoader(db)._load_fn(keys)
    assert actual == expected


async def test_token_counts_come_from_span_costs_and_skip_same_kind_wrappers(
    db: DbSessionFactory,
) -> None:
    start_time = datetime.fromisoformat("2021-01-01T00:00:00.000+00:00")
    async with db() as session:
        project = models.Project(name="token-source")
        session.add(project)
        await session.flush()
        trace = models.Trace(
            trace_id="token-source-trace",
            project_rowid=project.id,
            start_time=start_time,
            end_time=start_time,
        )
        session.add(trace)
        await session.flush()

        async def _span(
            span_id: str,
            parent_id: Optional[str],
            span_kind: str,
            tokens: Optional[tuple[Optional[int], Optional[int]]],
            minutes: int = 0,
        ) -> None:
            span = models.Span(
                trace_rowid=trace.id,
                span_id=span_id,
                parent_id=parent_id,
                name=span_id,
                span_kind=span_kind,
                start_time=start_time + timedelta(minutes=minutes),
                end_time=start_time + timedelta(minutes=minutes),
                attributes={},
                events=[],
                status_code="OK",
                status_message="",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
                # The `spans` token columns are not read: 7s must not appear in any total.
                llm_token_count_prompt=7 if span_kind == "LLM" else None,
                llm_token_count_completion=7 if span_kind == "LLM" else None,
            )
            session.add(span)
            await session.flush()
            if tokens is None:
                return
            prompt_count, completion_count = tokens
            session.add(
                models.SpanCost(
                    span_rowid=span.id,
                    trace_rowid=trace.id,
                    span_start_time=span.start_time,
                    prompt_tokens=prompt_count,
                    completion_tokens=completion_count,
                    total_tokens=(prompt_count or 0) + (completion_count or 0),
                )
            )
            await session.flush()

        await _span("agent", None, "AGENT", None)
        # An LLM span that wraps an LLM span with a row of its own is skipped.
        await _span("wrapper", "agent", "LLM", (100, 50))
        await _span("leaf", "wrapper", "LLM", (100, 50))
        # A DECISION child counts next to its LLM parent.
        await _span("llm-with-decision", "agent", "LLM", (10, 5))
        await _span("decision", "llm-with-decision", "DECISION", (20, 2))
        # A DECISION span that wraps a DECISION span is skipped like an LLM wrapper.
        await _span("decision-wrapper", "agent", "DECISION", (20, 2))
        await _span("decision-leaf", "decision-wrapper", "DECISION", (20, 2))
        # An LLM parent whose LLM child has no row keeps its own counts.
        await _span("llm-with-untokened-child", "agent", "LLM", (1, 1))
        await _span("untokened-child", "llm-with-untokened-child", "LLM", None)
        # EMBEDDING spans have input tokens only.
        await _span("embedding", "agent", "EMBEDDING", (1000, None), minutes=30)

    kinds: tuple[Literal["prompt", "completion", "total"], ...] = ("prompt", "completion", "total")
    keys: list[Key] = [(kind, project.id, None, None) for kind in kinds]
    assert await TokenCountDataLoader(db)._load_fn(keys) == [1151, 60, 1211]

    # The time range is on the span's start time.
    time_range = TimeRange(start=start_time, end=start_time + timedelta(minutes=10))
    keys = [(kind, project.id, time_range, None) for kind in kinds]
    assert await TokenCountDataLoader(db)._load_fn(keys) == [151, 60, 211]

    # A span filter narrows which spans' rows count.
    keys = [(kind, project.id, None, "span_kind == 'DECISION'") for kind in kinds]
    assert await TokenCountDataLoader(db)._load_fn(keys) == [40, 4, 44]
