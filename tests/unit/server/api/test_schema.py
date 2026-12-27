import asyncio
import json
import re
from typing import Optional

import pytest
import strawberry
from graphql import (
    GraphQLEnumType,
    GraphQLField,
    GraphQLInputType,
    GraphQLInterfaceType,
    GraphQLList,
    GraphQLNonNull,
    GraphQLObjectType,
    GraphQLScalarType,
    GraphQLSchema,
    Undefined,
    get_named_type,
)
from strawberry.relay import GlobalID
from strawberry.schema.schema_converter import GraphQLCoreConverter

from phoenix.server.api.extensions import RequireForwardPaginationExtension
from phoenix.server.api.extensions.pagination import DEFAULT_MAX_PAGE_SIZE
from phoenix.server.api.schema import build_graphql_schema
from tests.unit.graphql import AsyncGraphQLClient


@strawberry.type
class Item:
    id: strawberry.ID
    name: str
    extra: str


_ITEM = Item(id=strawberry.ID("1"), name="correctness", extra="DIST")


@strawberry.type
class Wrapper:
    pad: Optional[str] = None
    item: Optional[Item] = None


_WRAPPER = Wrapper(pad="x", item=_ITEM)


@strawberry.type
class Query:
    @strawberry.field
    async def slow(self) -> Optional[Wrapper]:
        await asyncio.sleep(0.01)
        return _WRAPPER

    @strawberry.field
    async def fast(self) -> Optional[Item]:
        await asyncio.sleep(0.001)
        return _ITEM


async def test_sibling_root_fields_keep_their_own_selection_sets() -> None:
    """
    Regression test for https://github.com/graphql-python/graphql-core/issues/284:
    a nested field returning the same type as a faster sibling root field must
    not reuse the sibling's cached subfield selection.
    """
    schema = strawberry.Schema(query=Query)
    query = "query { slow { pad item { id name } } fast { extra } }"
    for _ in range(20):
        result = await schema.execute(query)
        assert result.errors is None
        assert result.data == {
            "slow": {"pad": "x", "item": {"id": "1", "name": "correctness"}},
            "fast": {"extra": "DIST"},
        }


def test_the_evaluation_reporting_types_use_the_words_users_see() -> None:
    """The types that report on evaluation never name the pipeline that does the work."""
    reporting_prefixes = (
        "EvaluationQueue",
        "ProjectEvaluationQueue",
        "EvaluationActivity",
        "ProjectEvaluatorRunSummary",
        "ProjectEvaluatorRunStatus",
    )
    type_map = build_graphql_schema()._schema.type_map
    reporting_types = [
        named_type for name, named_type in type_map.items() if name.startswith(reporting_prefixes)
    ]
    assert all(
        any(named_type.name.startswith(prefix) for named_type in reporting_types)
        for prefix in reporting_prefixes
    )

    texts: list[str] = []
    for named_type in reporting_types:
        texts += [named_type.name, named_type.description or ""]
        if isinstance(named_type, GraphQLObjectType):
            for field_name, field in named_type.fields.items():
                texts += [field_name, field.description or ""]
                for argument_name, argument in field.args.items():
                    texts += [argument_name, argument.description or ""]
        elif isinstance(named_type, GraphQLEnumType):
            for value_name, value in named_type.values.items():
                texts += [value_name, value.description or ""]
    words = [re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text).lower() for text in texts]
    leaked = [
        (term, text)
        for term in ("sweep", "scan", "work unit", "frontier", "cursor")
        for text in words
        if term in text
    ]
    assert leaked == []


def _list_connection_fields(schema: GraphQLSchema) -> dict[str, GraphQLField]:
    connection_fields: dict[str, GraphQLField] = {}
    for type_name, named_type in schema.type_map.items():
        if not isinstance(named_type, (GraphQLObjectType, GraphQLInterfaceType)):
            continue
        for field_name, field in named_type.fields.items():
            if get_named_type(field.type).name.endswith("Connection"):
                connection_fields[f"{type_name}.{field_name}"] = field
    return connection_fields


def test_every_connection_field_requires_bounded_forward_pagination() -> None:
    connection_fields = _list_connection_fields(build_graphql_schema()._schema)
    assert connection_fields
    violations: list[str] = []
    for field_path, field in connection_fields.items():
        first_argument = field.args.get("first")
        if first_argument is None:
            violations.append(f"{field_path} has no `first` argument")
        else:
            if str(first_argument.type) != "Int!":
                violations.append(f"{field_path}(first:) is {first_argument.type}, not Int!")
            if first_argument.default_value is not Undefined:
                violations.append(f"{field_path}(first:) has a default value")
        for backward_argument_name in ("last", "before"):
            if backward_argument_name in field.args:
                violations.append(f"{field_path} has a `{backward_argument_name}` argument")
        strawberry_field = field.extensions[GraphQLCoreConverter.DEFINITION_BACKREF]
        if not any(
            isinstance(extension, RequireForwardPaginationExtension)
            for extension in strawberry_field.extensions
        ):
            violations.append(f"{field_path} does not use RequireForwardPaginationExtension")
    assert violations == []


@pytest.mark.parametrize("backward_argument_name", ["last", "before"])
def test_forward_pagination_extension_rejects_backward_pagination_arguments(
    backward_argument_name: str,
) -> None:
    @strawberry.type
    class Edge:
        id: strawberry.ID

    async def list_edges(first: int, last: Optional[int] = None) -> list[Edge]:
        return []

    async def list_edges_before(first: int, before: Optional[str] = None) -> list[Edge]:
        return []

    resolver = list_edges if backward_argument_name == "last" else list_edges_before

    @strawberry.type
    class BackwardQuery:
        edges: list[Edge] = strawberry.field(
            resolver=resolver, extensions=[RequireForwardPaginationExtension()]
        )

    with pytest.raises(TypeError, match=f"`{backward_argument_name}`"):
        strawberry.Schema(query=BackwardQuery)


def _build_placeholder_literal(argument_type: GraphQLInputType) -> str:
    if isinstance(argument_type, GraphQLNonNull):
        return _build_placeholder_literal(argument_type.of_type)
    if isinstance(argument_type, GraphQLList):
        return f"[{_build_placeholder_literal(argument_type.of_type)}]"
    if isinstance(argument_type, GraphQLEnumType):
        return str(next(iter(argument_type.values)))
    if isinstance(argument_type, GraphQLScalarType):
        placeholder_by_scalar_name = {
            "ID": json.dumps(str(GlobalID("Node", "1"))),
            "String": json.dumps("placeholder"),
            "Boolean": "true",
            "Int": "1",
            "Float": "1.0",
        }
        return placeholder_by_scalar_name[argument_type.name]
    raise TypeError(f"no placeholder for required argument type {argument_type}")


def _build_root_connection_query(*, field_name: str, field: GraphQLField, first: str) -> str:
    arguments = [f"first: {first}"]
    for argument_name, argument in field.args.items():
        is_required = (
            isinstance(argument.type, GraphQLNonNull) and argument.default_value is Undefined
        )
        if argument_name != "first" and is_required:
            arguments.append(f"{argument_name}: {_build_placeholder_literal(argument.type)}")
    return f"query {{ {field_name}({', '.join(arguments)}) {{ __typename }} }}"


@pytest.mark.parametrize(
    "first, expected_message",
    [
        ("0", "`first` must be a positive integer"),
        ("-1", "`first` must be a positive integer"),
        (
            str(DEFAULT_MAX_PAGE_SIZE + 1),
            f"`first` must be less than or equal to {DEFAULT_MAX_PAGE_SIZE}",
        ),
    ],
)
async def test_root_connection_fields_reject_out_of_range_first(
    first: str,
    expected_message: str,
    gql_client: AsyncGraphQLClient,
) -> None:
    query_type = build_graphql_schema()._schema.query_type
    assert query_type is not None
    root_connection_fields = {
        field_path.removeprefix(f"{query_type.name}."): field
        for field_path, field in _list_connection_fields(build_graphql_schema()._schema).items()
        if field_path.startswith(f"{query_type.name}.")
        and not field.extensions[GraphQLCoreConverter.DEFINITION_BACKREF].permission_classes
    }
    assert root_connection_fields
    messages_by_field_name: dict[str, list[str]] = {}
    for field_name, field in root_connection_fields.items():
        response = await gql_client.execute(
            query=_build_root_connection_query(field_name=field_name, field=field, first=first)
        )
        messages_by_field_name[field_name] = [error.message for error in response.errors or []]
    assert messages_by_field_name == {
        field_name: [expected_message] for field_name in root_connection_fields
    }


@pytest.mark.parametrize("first", [None, "null"])
async def test_root_connection_fields_require_first(
    first: Optional[str],
    gql_client: AsyncGraphQLClient,
) -> None:
    first_argument = "" if first is None else f"(first: {first})"
    response = await gql_client.execute(
        query=f"query {{ projects{first_argument} {{ __typename }} }}"
    )
    assert response.errors
    assert len(response.errors) == 1
    assert "'Int!'" in response.errors[0].message


async def test_root_connection_fields_reject_nullable_first_variable(
    gql_client: AsyncGraphQLClient,
) -> None:
    response = await gql_client.execute(
        query="query ($first: Int) { projects(first: $first) { __typename } }",
        variables={"first": None},
    )
    assert response.errors
    assert len(response.errors) == 1
    assert "'Int!'" in response.errors[0].message
