from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Any, NamedTuple, Optional

import pytest
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.types.pagination import Cursor
from phoenix.server.api.types.Project import Project
from phoenix.server.api.types.Span import Span
from phoenix.server.types import DbSessionFactory
from tests.unit.graphql import AsyncGraphQLClient


class _Tokens(NamedTuple):
    total: Optional[int]
    prompt: Optional[int]
    completion: Optional[int]


class _TokenCountSpans(NamedTuple):
    project: models.Project
    spans: dict[str, models.Span]
    # What `Span.tokenCountTotal`, `tokenCountPrompt` and `tokenCountCompletion` report.
    tokens: dict[str, _Tokens]
    # `span_costs.total_cost` of each span; None for a span with no row.
    costs: dict[str, Optional[float]]
    # The wrapper-free sum of `span_costs.total_cost` over each span's trace.
    trace_costs: dict[str, Optional[float]]

    def name_by_rowid(self) -> dict[int, str]:
        return {span.id: name for name, span in self.spans.items()}


@pytest.fixture
async def _token_count_spans(db: DbSessionFactory) -> _TokenCountSpans:
    """
    Two traces in one project.

    The first has a root CHAIN span with no token counts and, under it:

    - `llm_wrapper`: an LLM span with a `span_costs` row that wraps `llm_with_row` and
      carries a copy of its counts.
    - `llm_with_row`: an LLM span whose row differs from its `spans` columns.
    - `llm_without_row`: an LLM span with `spans` columns and no row, as ingested before
      `span_costs` held token counts.
    - `decision`: a DECISION span with a row and NULL `spans` columns.
    - `embedding`: an EMBEDDING span with a row whose completion tokens are NULL, and NULL
      `spans` columns.

    The second trace has one CHAIN span and no `span_costs` rows at all.
    """
    spans: dict[str, models.Span] = {}
    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()
        now = datetime.now(timezone.utc)

        async def _new_trace() -> models.Trace:
            trace = models.Trace(
                trace_id=token_hex(16),
                project_rowid=project.id,
                start_time=now,
                end_time=now,
            )
            session.add(trace)
            await session.flush()
            return trace

        async def _new_span(
            name: str,
            trace: models.Trace,
            span_kind: str,
            parent: Optional[models.Span] = None,
            prompt: Optional[int] = None,
            completion: Optional[int] = None,
        ) -> models.Span:
            span = models.Span(
                trace_rowid=trace.id,
                span_id=token_hex(8),
                parent_id=None if parent is None else parent.span_id,
                name=name,
                span_kind=span_kind,
                start_time=now + timedelta(seconds=len(spans)),
                end_time=now + timedelta(seconds=len(spans) + 1),
                attributes={},
                events=[],
                status_code="OK",
                status_message="",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
                llm_token_count_prompt=prompt,
                llm_token_count_completion=completion,
            )
            session.add(span)
            await session.flush()
            spans[name] = span
            return span

        def _add_cost(
            span: models.Span,
            total_cost: float,
            total: float,
            prompt: Optional[float],
            completion: Optional[float],
        ) -> None:
            session.add(
                models.SpanCost(
                    span_rowid=span.id,
                    trace_rowid=span.trace_rowid,
                    span_start_time=span.start_time,
                    model_id=None,
                    total_cost=total_cost,
                    total_tokens=total,
                    prompt_tokens=prompt,
                    completion_tokens=completion,
                )
            )

        trace = await _new_trace()
        root = await _new_span("chain_root", trace, "CHAIN")
        llm_wrapper = await _new_span("llm_wrapper", trace, "LLM", root, 100, 50)
        llm_with_row = await _new_span("llm_with_row", trace, "LLM", llm_wrapper, 10, 5)
        await _new_span("llm_without_row", trace, "LLM", root, 20, 7)
        decision = await _new_span("decision", trace, "DECISION", root)
        embedding = await _new_span("embedding", trace, "EMBEDDING", root)
        _add_cost(llm_wrapper, 3.0, 150, 100, 50)
        _add_cost(llm_with_row, 3.0, 150, 100, 50)
        _add_cost(decision, 1.0, 40, 30, 10)
        _add_cost(embedding, 0.5, 60, 60, None)

        costless_trace = await _new_trace()
        await _new_span("costless_trace_chain", costless_trace, "CHAIN")
        await session.flush()

    tokens = {
        # A span with no row and NULL columns reports a total of 0 and no prompt or
        # completion count, as it did before `span_costs` was read.
        "chain_root": _Tokens(0, None, None),
        "costless_trace_chain": _Tokens(0, None, None),
        # A wrapper reports its own counts; only aggregates skip it.
        "llm_wrapper": _Tokens(150, 100, 50),
        # The row wins over the columns (15, 10, 5).
        "llm_with_row": _Tokens(150, 100, 50),
        "llm_without_row": _Tokens(27, 20, 7),
        "decision": _Tokens(40, 30, 10),
        # `span_costs.completion_tokens` is NULL for an embedding, and so is the field.
        "embedding": _Tokens(60, 60, None),
    }
    costs: dict[str, Optional[float]] = {
        "chain_root": None,
        "costless_trace_chain": None,
        "llm_wrapper": 3.0,
        "llm_with_row": 3.0,
        "llm_without_row": None,
        "decision": 1.0,
        "embedding": 0.5,
    }
    # llm_with_row + decision + embedding; llm_wrapper is skipped.
    trace_costs: dict[str, Optional[float]] = {name: 4.5 for name in spans}
    trace_costs["costless_trace_chain"] = None
    return _TokenCountSpans(project, spans, tokens, costs, trace_costs)


_TOKEN_COUNTS_FRAGMENT = """
  fragment TokenCounts on Span {
    id
    name
    tokenCountTotal
    tokenCountPrompt
    tokenCountCompletion
  }
"""


def _reported_tokens(node: dict[str, Any]) -> _Tokens:
    return _Tokens(
        node["tokenCountTotal"],
        node["tokenCountPrompt"],
        node["tokenCountCompletion"],
    )


async def test_span_token_counts_read_span_costs_and_fall_back_to_span_columns(
    gql_client: AsyncGraphQLClient,
    _token_count_spans: _TokenCountSpans,
) -> None:
    # By node ID, where the resolver has only the span's rowid.
    query = (
        """
      query ($id: ID!) {
        node(id: $id) {
          ... on Span {
            ...TokenCounts
          }
        }
      }
    """
        + _TOKEN_COUNTS_FRAGMENT
    )
    for name, span in _token_count_spans.spans.items():
        response = await gql_client.execute(
            query=query,
            variables={"id": str(GlobalID(Span.__name__, str(span.id)))},
        )
        assert not response.errors
        assert response.data
        assert _reported_tokens(response.data["node"]) == _token_count_spans.tokens[name], name
        for value in _reported_tokens(response.data["node"]):
            assert value is None or isinstance(value, int)

    # Through the trace, where the resolver is handed the loaded `spans` row.
    query = (
        """
      query ($id: ID!) {
        node(id: $id) {
          ... on Span {
            trace {
              spans(first: 100) {
                edges {
                  node {
                    ...TokenCounts
                  }
                }
              }
            }
          }
        }
      }
    """
        + _TOKEN_COUNTS_FRAGMENT
    )
    response = await gql_client.execute(
        query=query,
        variables={
            "id": str(GlobalID(Span.__name__, str(_token_count_spans.spans["chain_root"].id)))
        },
    )
    assert not response.errors
    assert response.data
    edges = response.data["node"]["trace"]["spans"]["edges"]
    assert {edge["node"]["name"]: _reported_tokens(edge["node"]) for edge in edges} == {
        name: tokens
        for name, tokens in _token_count_spans.tokens.items()
        if name != "costless_trace_chain"
    }


_PROJECT_SPANS_QUERY = (
    """
  query (
    $projectId: ID!
    $first: Int!
    $after: String
    $sort: SpanSort
    $filterCondition: String
  ) {
    node(id: $projectId) {
      ... on Project {
        spans(
          first: $first
          after: $after
          sort: $sort
          filterCondition: $filterCondition
        ) {
          edges {
            cursor
            node {
              ...TokenCounts
            }
          }
          pageInfo {
            hasNextPage
            endCursor
          }
        }
      }
    }
  }
"""
    + _TOKEN_COUNTS_FRAGMENT
)


async def _all_pages(
    gql_client: AsyncGraphQLClient,
    project: models.Project,
    sort: dict[str, str],
    first: int,
    filter_condition: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Page through the project's spans and return every edge, in order."""
    edges: list[dict[str, Any]] = []
    after: Optional[str] = None
    for _ in range(20):
        response = await gql_client.execute(
            query=_PROJECT_SPANS_QUERY,
            variables={
                "projectId": str(GlobalID(Project.__name__, str(project.id))),
                "first": first,
                "after": after,
                "sort": sort,
                "filterCondition": filter_condition,
            },
        )
        assert not response.errors
        assert response.data
        connection = response.data["node"]["spans"]
        assert len(connection["edges"]) <= first
        edges.extend(connection["edges"])
        if not connection["pageInfo"]["hasNextPage"]:
            return edges
        after = connection["pageInfo"]["endCursor"]
    raise AssertionError("pagination did not terminate")


def _sort_values(edges: list[dict[str, Any]]) -> list[Any]:
    values = []
    for edge in edges:
        sort_column = Cursor.from_string(edge["cursor"]).sort_column
        assert sort_column is not None
        values.append(sort_column.value)
    return values


@pytest.mark.parametrize("direction", ["asc", "desc"])
@pytest.mark.parametrize("first", [2, 3, 100])
@pytest.mark.parametrize(
    "column, field",
    [
        pytest.param("tokenCountTotal", "tokenCountTotal", id="total"),
        pytest.param("tokenCountPrompt", "tokenCountPrompt", id="prompt"),
        pytest.param("tokenCountCompletion", "tokenCountCompletion", id="completion"),
    ],
)
async def test_sorting_project_spans_by_token_count_matches_the_displayed_value(
    column: str,
    field: str,
    first: int,
    direction: str,
    gql_client: AsyncGraphQLClient,
    _token_count_spans: _TokenCountSpans,
) -> None:
    edges = await _all_pages(
        gql_client,
        _token_count_spans.project,
        {"col": column, "dir": direction},
        first,
    )
    names = [edge["node"]["name"] for edge in edges]
    displayed = [edge["node"][field] for edge in edges]
    for edge in edges:
        name = edge["node"]["name"]
        assert _reported_tokens(edge["node"]) == _token_count_spans.tokens[name], name
    # The cursor carries the value the rows were sorted by.
    assert _sort_values(edges) == displayed

    if first == 100:
        # In one page, every span is returned once, and spans with no value come last.
        assert sorted(names) == sorted(_token_count_spans.spans)
    else:
        # Known gap, in `Project.spans` and not in the sort: a cursor on a non-null value
        # does not reach the rows whose value is null, so they are missing from later
        # pages. Total is never null, so its pages are complete.
        assert len(names) == len(set(names))
        expected_names = {
            name
            for name, tokens in _token_count_spans.tokens.items()
            if getattr(tokens, field.removeprefix("tokenCount").lower()) is not None
        }
        assert expected_names <= set(names)
        if column == "tokenCountTotal":
            assert sorted(names) == sorted(_token_count_spans.spans)
    non_null = [value for value in displayed if value is not None]
    assert displayed[: len(non_null)] == non_null
    assert non_null == sorted(non_null, reverse=direction == "desc")
    # Ties break by rowid, in the direction of the sort.
    rowids = _token_count_spans.name_by_rowid()
    rowid_by_name = {name: rowid for rowid, name in rowids.items()}
    keyed = [
        (edge["node"][field], rowid_by_name[edge["node"]["name"]])
        for edge in edges
        if edge["node"][field] is not None
    ]
    assert keyed == sorted(keyed, reverse=direction == "desc")


@pytest.mark.parametrize("direction", ["asc", "desc"])
async def test_sorting_project_spans_by_cumulative_token_cost_skips_wrappers(
    direction: str,
    gql_client: AsyncGraphQLClient,
    _token_count_spans: _TokenCountSpans,
) -> None:
    edges = await _all_pages(
        gql_client,
        _token_count_spans.project,
        {"col": "cumulativeTokenCostTotal", "dir": direction},
        first=100,
    )
    names = [edge["node"]["name"] for edge in edges]
    # The sort joins the per-trace cost, so the span of the trace with no costs is left out.
    assert sorted(names) == sorted(set(_token_count_spans.spans) - {"costless_trace_chain"})
    # Every span sorts by its trace's cost, which leaves out the LLM span that wraps an LLM
    # span.
    assert _sort_values(edges) == [_token_count_spans.trace_costs[name] for name in names]


@pytest.mark.parametrize("direction", ["asc", "desc"])
@pytest.mark.parametrize("first", [1, 100])
async def test_filtering_on_cost_and_sorting_by_token_count_do_not_collide(
    first: int,
    direction: str,
    gql_client: AsyncGraphQLClient,
    _token_count_spans: _TokenCountSpans,
) -> None:
    # The filter outer joins its own alias of `span_costs`; the sort outer joins the table.
    edges = await _all_pages(
        gql_client,
        _token_count_spans.project,
        {"col": "tokenCountTotal", "dir": direction},
        first,
        filter_condition="total_cost >= 1",
    )
    names = [edge["node"]["name"] for edge in edges]
    assert sorted(names) == ["decision", "llm_with_row", "llm_wrapper"]
    displayed = [edge["node"]["tokenCountTotal"] for edge in edges]
    assert displayed == sorted([40, 150, 150], reverse=direction == "desc")
    assert _sort_values(edges) == displayed

    # A span with no row has a cost of 0 to the filter, and still sorts by its columns.
    edges = await _all_pages(
        gql_client,
        _token_count_spans.project,
        {"col": "tokenCountTotal", "dir": direction},
        first,
        filter_condition="total_cost == 0",
    )
    displayed = [edge["node"]["tokenCountTotal"] for edge in edges]
    assert sorted(edge["node"]["name"] for edge in edges) == [
        "chain_root",
        "costless_trace_chain",
        "llm_without_row",
    ]
    assert displayed == sorted([0, 0, 27], reverse=direction == "desc")
