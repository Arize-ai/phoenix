import pytest
from fastapi import FastAPI
from graphql import parse

from phoenix.server.api.extensions.node_limit import estimate_paginated_nodes
from phoenix.server.api.graphql_execute import execute_operation
from tests.unit.graphql import AsyncGraphQLClient

_QUERY = """
query Projects($count: Int = 50) {
  projects(first: $count) {
    edges { node { ...Sessions } }
  }
}
fragment Sessions on Project {
  ... on Project { sessions(first: 10) { edges { node { id } } } }
}
"""

# 1,000 projects x (1 + 550 + num_older sessions) nodes; 549 hits the budget exactly.
_BUDGET_QUERY = """
query Budget($numOlder: Int!) {
  projects(first: 1000) {
    edges {
      node {
        recent: sessions(first: 550) { edges { node { id } } }
        older: sessions(first: $numOlder) { edges { node { id } } }
      }
    }
  }
}
"""


async def test_http_rejects_nested_pages_above_budget(gql_client: AsyncGraphQLClient) -> None:
    result = await gql_client.execute(_BUDGET_QUERY, variables={"numOlder": 550})
    assert result.data is None
    assert len(result.errors) == 1
    assert "1,100,000 paginated nodes" in result.errors[0].message


async def test_http_allows_exact_budget(gql_client: AsyncGraphQLClient) -> None:
    result = await gql_client.execute(_BUDGET_QUERY, variables={"numOlder": 549})
    assert not result.errors
    assert result.data is not None


async def test_internal_execution_checks_only_the_selected_operation(app: FastAPI) -> None:
    document = _BUDGET_QUERY + "query Small { __typename }"
    for operation in ("Small", "Budget"):
        result = await execute_operation(
            app.state.graphql_schema,
            query=document,
            variables={"numOlder": 550},
            operation_name=operation,
            context=app.state.build_graphql_context(None),
            allow_mutations=False,
        )
        if operation == "Small":
            assert result.data == {"__typename": "Query"}
        else:
            assert result.data is None
            assert "paginated nodes" in result.errors[0]["message"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (_QUERY, 550),
        ("{ projects(first: 0) { __typename } }", 0),
        ("query Test($size: Int! = 80) { projects(first: $size) { __typename } }", 80),
        (
            """{ one: projects(first: 2) { edges { node { ...Sessions } } }
                 two: projects(first: 3) { edges { node { ...Sessions } } } }
               fragment Sessions on Project { sessions(first: 4) { __typename } }""",
            25,
        ),
    ],
)
def test_count_paginated_nodes(app: FastAPI, query: str, expected: int) -> None:
    assert (
        estimate_paginated_nodes(
            schema=app.state.graphql_schema._schema,
            document=parse(query),
            operation_name=None,
            variables={},
        )
        == expected
    )


async def test_null_page_size_keeps_graphql_error(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHOENIX_MASK_INTERNAL_SERVER_ERRORS", "false")
    result = await gql_client.execute(_BUDGET_QUERY, variables={"numOlder": None})
    assert result.data is None
    assert "non-null type 'Int!'" in result.errors[0].message


async def test_zero_page_keeps_pagination_error(gql_client: AsyncGraphQLClient) -> None:
    result = await gql_client.execute(_QUERY, variables={"count": 0})
    assert result.data is None
    assert "`first` must be a positive integer" in result.errors[0].message


async def test_invalid_variable_keeps_graphql_error(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHOENIX_MASK_INTERNAL_SERVER_ERRORS", "false")
    result = await gql_client.execute(_QUERY, variables={"count": "100"})
    assert result.data is None
    assert "Int cannot represent" in result.errors[0].message
