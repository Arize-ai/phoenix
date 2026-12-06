from datetime import datetime
from typing import Optional

import pytest
from sqlalchemy import select
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.dataloaders.span_cost_detail_summary_entries_by_trace import (
    SpanCostDetailSummaryEntriesByTraceDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_project import (
    Key as ProjectKey,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_project import (
    SpanCostSummaryByProjectDataLoader,
)
from phoenix.server.api.dataloaders.span_cost_summary_by_trace import (
    SpanCostSummaryByTraceDataLoader,
)
from phoenix.server.api.dataloaders.token_counts import TokenCountDataLoader
from phoenix.server.api.dataloaders.types import (
    CostBreakdown,
    SpanCostDetailSummaryEntry,
    SpanCostSummary,
)
from phoenix.server.api.input_types.SpanSort import SpanColumn
from phoenix.server.api.input_types.TimeRange import TimeRange
from phoenix.server.types import DbSessionFactory
from tests.unit.graphql import AsyncGraphQLClient

start_time = datetime.fromisoformat("2021-01-01T00:00:00.000+00:00")

# Each LLM span below reports 1,000 prompt and 200 completion tokens.
PROMPT_TOKENS = 1000
COMPLETION_TOKENS = 200
PROMPT_COST = 0.010
COMPLETION_COST = 0.002


def _summary(llm_spans_counted: int) -> SpanCostSummary:
    """The expected summary when `llm_spans_counted` LLM spans are counted once each."""
    return SpanCostSummary(
        prompt=CostBreakdown(
            tokens=PROMPT_TOKENS * llm_spans_counted, cost=PROMPT_COST * llm_spans_counted
        ),
        completion=CostBreakdown(
            tokens=COMPLETION_TOKENS * llm_spans_counted, cost=COMPLETION_COST * llm_spans_counted
        ),
        total=CostBreakdown(
            tokens=(PROMPT_TOKENS + COMPLETION_TOKENS) * llm_spans_counted,
            cost=(PROMPT_COST + COMPLETION_COST) * llm_spans_counted,
        ),
    )


def _span(
    trace_rowid: int,
    span_id: str,
    parent_id: Optional[str],
    span_kind: str = "LLM",
) -> models.Span:
    is_llm = span_kind == "LLM"
    return models.Span(
        trace_rowid=trace_rowid,
        span_id=span_id,
        parent_id=parent_id,
        name=span_id,
        span_kind=span_kind,
        start_time=start_time,
        end_time=start_time,
        attributes={},
        events=[],
        status_code="OK",
        status_message="",
        cumulative_error_count=0,
        cumulative_llm_token_count_prompt=0,
        cumulative_llm_token_count_completion=0,
        llm_token_count_prompt=PROMPT_TOKENS if is_llm else 0,
        llm_token_count_completion=COMPLETION_TOKENS if is_llm else 0,
    )


def _span_cost(span_rowid: int, trace_rowid: int) -> models.SpanCost:
    return models.SpanCost(
        span_rowid=span_rowid,
        trace_rowid=trace_rowid,
        span_start_time=start_time,
        prompt_cost=PROMPT_COST,
        completion_cost=COMPLETION_COST,
        total_cost=PROMPT_COST + COMPLETION_COST,
        prompt_tokens=PROMPT_TOKENS,
        completion_tokens=COMPLETION_TOKENS,
        total_tokens=PROMPT_TOKENS + COMPLETION_TOKENS,
    )


@pytest.fixture
async def nested_llm_spans(db: DbSessionFactory) -> tuple[int, int, int]:
    """Two projects, each with one trace. Returns (project rowid, trace rowid, other trace rowid).

    The first trace holds a wrapping LLM span (`wrapper`) that repeats the token counts of
    its LLM child (`leaf`), a standalone LLM span (`solo`), and an agent span whose LLM child
    (`agent-leaf`) is not a wrapper situation. Each LLM span has one span cost. The second
    trace holds only a wrapping LLM span and its LLM child.
    """
    async with db() as session:
        project_rowids = []
        trace_rowids = []
        for name in ("nested", "nested-only"):
            project = models.Project(name=name)
            session.add(project)
            await session.flush()
            trace = models.Trace(
                trace_id=f"{name}-trace",
                project_rowid=project.id,
                start_time=start_time,
                end_time=start_time,
            )
            session.add(trace)
            await session.flush()
            project_rowids.append(project.id)
            trace_rowids.append(trace.id)

        # Token counts on a non-LLM span are never part of the project token total.
        spans = [
            _span(trace_rowids[0], "wrapper", None),
            _span(trace_rowids[0], "leaf", "wrapper"),
            _span(trace_rowids[0], "solo", None),
            _span(trace_rowids[0], "agent", None, span_kind="AGENT"),
            _span(trace_rowids[0], "agent-leaf", "agent"),
            _span(trace_rowids[1], "other-wrapper", None),
            _span(trace_rowids[1], "other-leaf", "other-wrapper"),
        ]
        spans[3].llm_token_count_prompt = 7
        session.add_all(spans)
        await session.flush()
        session.add_all(
            _span_cost(span_rowid=span.id, trace_rowid=span.trace_rowid)
            for span in spans
            if span.span_kind == "LLM"
        )
        await session.flush()
    return project_rowids[0], trace_rowids[0], trace_rowids[1]


async def test_trace_cost_summary_skips_wrapping_llm_span(
    db: DbSessionFactory,
    nested_llm_spans: tuple[int, int, int],
) -> None:
    _, trace_rowid, other_trace_rowid = nested_llm_spans

    actual = await SpanCostSummaryByTraceDataLoader(db)._load_fn([trace_rowid, other_trace_rowid])

    # `wrapper` repeats what `leaf` already reports, so it is not counted.
    assert actual == [_summary(llm_spans_counted=3), _summary(llm_spans_counted=1)]


async def test_project_cost_summary_skips_wrapping_llm_span(
    db: DbSessionFactory,
    nested_llm_spans: tuple[int, int, int],
) -> None:
    project_rowid, _, _ = nested_llm_spans
    keys: list[ProjectKey] = [(project_rowid, None, None, None)]

    actual = await SpanCostSummaryByProjectDataLoader(db)._load_fn(keys)

    assert actual == [_summary(llm_spans_counted=3)]


async def test_project_cost_summary_total_matches_token_count_total(
    db: DbSessionFactory,
    nested_llm_spans: tuple[int, int, int],
) -> None:
    project_rowid, _, _ = nested_llm_spans
    time_range = TimeRange(start=start_time, end=start_time)

    project_summary, filtered_summary, empty_summary = await SpanCostSummaryByProjectDataLoader(
        db
    )._load_fn(
        [
            (project_rowid, None, None, None),
            (project_rowid, None, "'leaf' in name", None),
            (project_rowid, time_range, None, None),
        ]
    )
    token_counts = await TokenCountDataLoader(db)._load_fn(
        [
            ("total", project_rowid, None, None),
            ("total", project_rowid, None, "'leaf' in name"),
            ("total", project_rowid, time_range, None),
        ]
    )

    # `in name` is a substring match, so `'leaf'` selects `leaf` and `agent-leaf`.
    assert token_counts == [3600, 2400, 0]
    # The cost summary counts the same spans as the token count, with and without filters.
    assert project_summary.total.tokens == token_counts[0]
    assert filtered_summary.total.tokens == token_counts[1]
    assert empty_summary == SpanCostSummary()
    assert token_counts[2] == 0


@pytest.mark.parametrize("span_kind", ["EMBEDDING", "DECISION"])
async def test_cost_summary_keeps_non_llm_span_with_an_llm_child(
    db: DbSessionFactory,
    span_kind: str,
) -> None:
    """Only LLM spans are skipped; a priced non-LLM span keeps its own cost."""
    async with db() as session:
        project = models.Project(name=span_kind.lower())
        session.add(project)
        await session.flush()
        trace = models.Trace(
            trace_id=f"{span_kind}-trace",
            project_rowid=project.id,
            start_time=start_time,
            end_time=start_time,
        )
        session.add(trace)
        await session.flush()
        parent = _span(trace.id, "parent", None, span_kind=span_kind)
        child = _span(trace.id, "child", "parent")
        session.add_all([parent, child])
        await session.flush()
        costs = [_span_cost(span_rowid=span.id, trace_rowid=trace.id) for span in (parent, child)]
        session.add_all(costs)
        await session.flush()
        for cost in costs:
            session.add_all(_span_cost_details(cost))
        await session.flush()

    expected = [_summary(llm_spans_counted=2)]
    assert await SpanCostSummaryByTraceDataLoader(db)._load_fn([trace.id]) == expected
    project_keys: list[ProjectKey] = [(project.id, None, None, None)]
    assert await SpanCostSummaryByProjectDataLoader(db)._load_fn(project_keys) == expected
    (details,) = await SpanCostDetailSummaryEntriesByTraceDataLoader(db)._load_fn([trace.id])
    assert {entry.is_prompt: entry.value for entry in details} == {
        True: expected[0].prompt,
        False: expected[0].completion,
    }
    assert len(details) == 2


@pytest.mark.parametrize(
    "filter_condition,expected",
    [
        pytest.param("'solo' in name", _summary(llm_spans_counted=1), id="standalone-llm-span"),
        pytest.param("'wrapper' in name", SpanCostSummary(), id="wrapping-llm-span-only"),
        pytest.param(
            "'agent-leaf' in name", _summary(llm_spans_counted=1), id="llm-child-of-agent"
        ),
        pytest.param("span_kind == 'AGENT'", SpanCostSummary(), id="no-llm-span"),
    ],
)
async def test_project_cost_summary_with_span_filter(
    db: DbSessionFactory,
    nested_llm_spans: tuple[int, int, int],
    filter_condition: Optional[str],
    expected: SpanCostSummary,
) -> None:
    project_rowid, _, _ = nested_llm_spans

    actual = await SpanCostSummaryByProjectDataLoader(db)._load_fn(
        [(project_rowid, None, filter_condition, None)]
    )

    assert actual == [expected]


def _span_cost_details(span_cost: models.SpanCost) -> list[models.SpanCostDetail]:
    return [
        models.SpanCostDetail(
            span_cost_id=span_cost.id,
            token_type=token_type,
            is_prompt=is_prompt,
            cost=cost,
            tokens=tokens,
            cost_per_token=cost / tokens,
        )
        for token_type, is_prompt, cost, tokens in (
            ("input", True, PROMPT_COST, PROMPT_TOKENS),
            ("output", False, COMPLETION_COST, COMPLETION_TOKENS),
        )
    ]


async def test_trace_cost_detail_summary_skips_wrapping_llm_span(
    db: DbSessionFactory,
    nested_llm_spans: tuple[int, int, int],
) -> None:
    """The breakdown shown with the trace cost summary adds up to that summary."""
    _, trace_rowid, other_trace_rowid = nested_llm_spans
    async with db() as session:
        span_costs = [
            span_cost
            async for span_cost in await session.stream_scalars(
                select(models.SpanCost).where(
                    models.SpanCost.trace_rowid.in_([trace_rowid, other_trace_rowid])
                )
            )
        ]
        for span_cost in span_costs:
            session.add_all(_span_cost_details(span_cost))
        await session.flush()

    def _entries(llm_spans_counted: int) -> list[SpanCostDetailSummaryEntry]:
        return [
            SpanCostDetailSummaryEntry(
                token_type=token_type,
                is_prompt=is_prompt,
                value=CostBreakdown(
                    tokens=tokens * llm_spans_counted, cost=cost * llm_spans_counted
                ),
            )
            for token_type, is_prompt, cost, tokens in (
                ("input", True, PROMPT_COST, PROMPT_TOKENS),
                ("output", False, COMPLETION_COST, COMPLETION_TOKENS),
            )
        ]

    actual = await SpanCostDetailSummaryEntriesByTraceDataLoader(db)._load_fn(
        [trace_rowid, other_trace_rowid]
    )
    for entries in actual:
        entries.sort(key=lambda entry: (not entry.is_prompt, entry.token_type))
    summary = await SpanCostSummaryByTraceDataLoader(db)._load_fn([trace_rowid, other_trace_rowid])

    assert actual == [_entries(llm_spans_counted=3), _entries(llm_spans_counted=1)]
    breakdown_totals = [
        sum(entry.value.tokens for entry in entries if entry.value.tokens is not None)
        for entries in actual
    ]
    assert breakdown_totals == [s.total.tokens for s in summary]


@pytest.mark.parametrize("kind", ["LLM", "EMBEDDING"])
async def test_chart_can_detect_unpriced_usage_excluded_from_project_token_total(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient, kind: str
) -> None:
    async with db() as session:
        project = models.Project(name="unpriced")
        session.add(project)
        await session.flush()
        trace = models.Trace(
            trace_id="unpriced",
            project_rowid=project.id,
            start_time=start_time,
            end_time=start_time,
        )
        session.add(trace)
        await session.flush()
        span = _span(trace.id, "parent", None, span_kind=kind)
        session.add(span)
        if kind == "LLM":
            child = _span(trace.id, "child", "parent")
            child.llm_token_count_prompt = child.llm_token_count_completion = 0
            session.add(child)
        await session.flush()
        cost = _span_cost(span.id, trace.id)
        cost.model_id = None
        cost.prompt_cost = cost.completion_cost = cost.total_cost = 0.0
        session.add(cost)

    result = await gql_client.execute(
        query="""
        query($id: ID!, $range: TimeRange!) {
          node(id: $id) {
            ... on Project {
              tokenCountTotal(timeRange: $range)
              costSummary(timeRange: $range) { total { tokens } }
              traceTokenCountTimeSeries(timeRange: $range, timeBinConfig: {scale: YEAR}) {
                data { totalTokenCount }
              }
              topModelsByCost(timeRange: $range) { name }
              sorted: spans(first: 20, sort: {col: cumulativeTokenCostTotal, dir: desc}) {
                edges { node { name } }
              }
            }
          }
        }
        """,
        variables={
            "id": str(GlobalID(type_name="Project", node_id=str(project.id))),
            "range": {"start": start_time.isoformat()},
        },
    )
    assert not result.errors
    assert result.data is not None
    node = result.data["node"]
    assert node["tokenCountTotal"] == 0
    assert node["costSummary"] == {"total": {"tokens": None if kind == "LLM" else 1200}}
    assert node["topModelsByCost"] == []
    assert {edge["node"]["name"] for edge in node["sorted"]["edges"]} == (
        {"parent", "child"} if kind == "LLM" else {"parent"}
    )
    populated_buckets = [
        bucket["totalTokenCount"]
        for bucket in node["traceTokenCountTimeSeries"]["data"]
        if bucket["totalTokenCount"] is not None
    ]
    assert populated_buckets == [1200]


async def test_trace_cost_sort_keeps_trace_whose_only_cost_is_a_wrapper(
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = models.Project(name="sort-wrapper-only")
        session.add(project)
        await session.flush()
        for name in ("wrapper", "zero", "positive"):
            trace = models.Trace(
                trace_id=f"sort-{name}",
                project_rowid=project.id,
                start_time=start_time,
                end_time=start_time,
            )
            session.add(trace)
            await session.flush()
            parent = _span(trace.id, f"{name}-parent", None)
            session.add(parent)
            if name == "wrapper":
                session.add(_span(trace.id, "wrapper-child", "wrapper-parent"))
            await session.flush()
            cost = _span_cost(parent.id, trace.id)
            if name == "zero":
                cost.total_cost = 0
            session.add(cost)
        await session.flush()

    col = SpanColumn.cumulativeTokenCostTotal
    stmt, joined = col.join_tables(select(models.Span.name))
    value = col.as_orm_expression(joined)
    stmt = stmt.add_columns(value).where(models.Span.name.like("%-parent"))
    async with db.read() as session:
        ascending = (await session.execute(stmt.order_by(value.asc()))).all()
        descending = (await session.execute(stmt.order_by(value.desc()))).all()
    costs = {row[0]: row[1] for row in ascending}
    # The wrapper's cost row is skipped, but its trace stays in the sorted result, as zero.
    assert costs == {
        "zero-parent": 0,
        "wrapper-parent": 0,
        "positive-parent": PROMPT_COST + COMPLETION_COST,
    }
    assert [row[0] for row in ascending][-1] == "positive-parent"
    assert [row[0] for row in descending][0] == "positive-parent"


async def test_cost_sorted_pagination_reaches_wrapper_only_trace(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    async with db() as session:
        project = models.Project(name="pagination-null")
        session.add(project)
        await session.flush()
        for name in ("positive", "wrapper"):
            trace = models.Trace(
                trace_id=f"pagination-{name}",
                project_rowid=project.id,
                start_time=start_time,
                end_time=start_time,
            )
            session.add(trace)
            await session.flush()
            parent = _span(trace.id, f"{name}-parent", None)
            session.add(parent)
            if name == "wrapper":
                session.add(_span(trace.id, "wrapper-child", "wrapper-parent"))
            await session.flush()
            session.add(_span_cost(parent.id, trace.id))
        project_id = project.id

    query = """
      query($id: ID!, $after: String) {
        node(id: $id) { ... on Project {
          spans(first: 1, after: $after, filterCondition: "parent_id is None",
            sort: {col: cumulativeTokenCostTotal, dir: desc}) {
            edges { cursor node { name } } pageInfo { hasNextPage }
          }
        } }
      }
    """
    variables = {"id": str(GlobalID(type_name="Project", node_id=str(project_id)))}
    first = await gql_client.execute(query=query, variables=variables)
    assert not first.errors
    assert first.data is not None
    page = first.data["node"]["spans"]
    assert page["edges"][0]["node"]["name"] == "positive-parent"
    assert page["pageInfo"]["hasNextPage"]
    second = await gql_client.execute(
        query=query, variables={**variables, "after": page["edges"][0]["cursor"]}
    )
    assert not second.errors
    assert second.data is not None
    assert [edge["node"]["name"] for edge in second.data["node"]["spans"]["edges"]] == [
        "wrapper-parent"
    ]


async def test_trace_sort_and_filter_use_the_displayed_cost(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    nested_llm_spans: tuple[int, int, int],
) -> None:
    project_rowid, _, _ = nested_llm_spans
    async with db() as session:
        trace = models.Trace(
            trace_id="sort-control",
            project_rowid=project_rowid,
            start_time=start_time,
            end_time=start_time,
        )
        session.add(trace)
        await session.flush()
        span = _span(trace.id, "sort-control", None)
        session.add(span)
        await session.flush()
        cost = _span_cost(span.id, trace.id)
        cost.total_cost = 0.04
        session.add(cost)

    result = await gql_client.execute(
        query="""
        query($id: ID!) {
          node(id: $id) {
            ... on Project {
              sorted: spans(
                first: 20
                filterCondition: "name == 'wrapper' or name == 'sort-control'"
                sort: {col: cumulativeTokenCostTotal, dir: desc}
              ) { edges { node { name trace { costSummary { total { cost } } } } } }
              filtered: spans(
                first: 20
                filterCondition: "name == 'wrapper'"
                traceFilterCondition: "total_cost > 0.04"
              ) { edges { node { name } } }
            }
          }
        }
        """,
        variables={"id": str(GlobalID(type_name="Project", node_id=str(project_rowid)))},
    )
    assert not result.errors
    assert result.data is not None
    sorted_spans = [edge["node"] for edge in result.data["node"]["sorted"]["edges"]]
    assert [span["name"] for span in sorted_spans] == ["sort-control", "wrapper"]
    assert [
        span["trace"]["costSummary"]["total"]["cost"] for span in sorted_spans
    ] == pytest.approx([0.04, 0.036])
    assert result.data["node"]["filtered"]["edges"] == []
