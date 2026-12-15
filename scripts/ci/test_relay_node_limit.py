import json
import re
from pathlib import Path

from graphql import build_schema, get_operation_ast, parse

from phoenix.server.api.extensions.node_limit import MAX_PAGINATED_NODES, estimate_paginated_nodes


def test_generated_relay_queries_fit_node_budget() -> None:
    app_dir = Path(__file__).resolve().parents[2] / "js" / "app"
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
