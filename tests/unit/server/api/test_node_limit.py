import json
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from graphql import GraphQLError, build_schema, get_operation_ast, parse

from phoenix.server.api.extensions.node_limit import MAX_PAGINATED_NODES, estimate_paginated_nodes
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


async def test_http_rejects_nested_pages_above_budget(gql_client: AsyncGraphQLClient) -> None:
    result = await gql_client.execute(_QUERY, variables={"count": 100_001})
    assert result.data is None
    assert len(result.errors) == 1
    assert "1,100,000 paginated nodes" in result.errors[0].message


async def test_http_allows_exact_budget(gql_client: AsyncGraphQLClient) -> None:
    result = await gql_client.execute(_QUERY, variables={"count": 100_000})
    assert not result.errors
    assert result.data is not None


async def test_internal_execution_checks_only_the_selected_operation(app: FastAPI) -> None:
    document = _QUERY + "query Small { __typename }"
    for operation in ("Small", "Projects"):
        result = await execute_operation(
            app.state.graphql_schema,
            query=document,
            variables={"count": 100_001},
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
        ("{ projects { __typename } }", 50),
        ("query Test($size: Int) { projects(first: $size) { __typename } }", 50),
        ("{ projects(first: null, last: 80) { __typename } }", 80),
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


def test_explicit_null_cannot_remove_the_only_bound(app: FastAPI) -> None:
    with pytest.raises(GraphQLError, match="positive first or last"):
        estimate_paginated_nodes(
            schema=app.state.graphql_schema._schema,
            document=parse(_QUERY),
            operation_name=None,
            variables={"count": None},
        )


def test_generated_relay_queries_fit_node_budget() -> None:
    app_dir = Path(__file__).resolve().parents[4] / "js" / "app"
    schema = build_schema((app_dir / "schema.graphql").read_text())
    num_queries = 0
    for path in app_dir.glob("src/**/__generated__/*.graphql.ts"):
        source = path.read_text()
        if '"operationKind": "query"' not in source:
            continue
        num_queries += 1
        match = re.search(r'"text": (".*")', source)
        assert match, path
        query = json.loads(match.group(1))
        document = parse(query)
        # Relay supplies some sizes only at runtime. Exercise declared defaults
        # and a large-page scenario matching the largest literal in the UI.
        operation = get_operation_ast(document)
        assert operation is not None, path
        defaults = {
            definition.variable.name.value
            for definition in operation.variable_definitions or ()
            if definition.default_value is not None
        }
        names = set(re.findall(r"(?:first|last): \$(\w+)", query))
        for size in (100, 1000):
            variables = {name: size for name in names if size == 1000 or name not in defaults}
            num_nodes = estimate_paginated_nodes(
                schema=schema, document=document, operation_name=None, variables=variables
            )
            assert num_nodes <= MAX_PAGINATED_NODES, (path.name, variables, num_nodes)
    assert num_queries > 0
