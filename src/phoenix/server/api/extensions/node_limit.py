from collections.abc import Iterator, Mapping
from typing import Any, Optional

from graphql import (
    DocumentNode,
    FieldNode,
    FragmentDefinitionNode,
    FragmentSpreadNode,
    GraphQLError,
    GraphQLField,
    GraphQLInterfaceType,
    GraphQLNamedType,
    GraphQLObjectType,
    GraphQLSchema,
    InlineFragmentNode,
    SelectionSetNode,
    Undefined,
    get_named_type,
    get_operation_ast,
    value_from_ast_untyped,
)
from strawberry.extensions import SchemaExtension

# Relay requests up to 1,001,000 nodes for retention policies and their projects.
MAX_PAGINATED_NODES = 1_100_000


class GraphQLNodeLimitExtension(SchemaExtension):
    def on_validate(self) -> Iterator[None]:
        yield
        context = self.execution_context
        if context.pre_execution_errors or context.graphql_document is None:
            return
        num_nodes = estimate_paginated_nodes(
            schema=context.schema._schema,
            document=context.graphql_document,
            operation_name=context.operation_name,
            variables=context.variables or {},
        )
        if num_nodes > MAX_PAGINATED_NODES:
            raise GraphQLError(
                f"Operation exceeds the limit of {MAX_PAGINATED_NODES:,} paginated nodes. "
                "Reduce page sizes or split the operation."
            )


def estimate_paginated_nodes(
    *,
    schema: GraphQLSchema,
    document: DocumentNode,
    operation_name: Optional[str],
    variables: Mapping[str, Any],
) -> int:
    """Estimate a validated operation, conservatively including conditional selections."""
    operation = get_operation_ast(document, operation_name)
    if operation is None:
        return 0  # Execution reports an unknown or ambiguous operation.
    values = {
        definition.variable.name.value: value_from_ast_untyped(definition.default_value)
        for definition in operation.variable_definitions or ()
        if definition.default_value is not None
    }
    values.update(variables)
    fragments = {
        definition.name.value: definition
        for definition in document.definitions
        if isinstance(definition, FragmentDefinitionNode)
    }
    # Validation rules out cycles. Cache per-parent totals so repeated fragment
    # spreads cannot make the estimator expand a shared subtree exponentially.
    fragment_costs: dict[str, int] = {}

    def count_nodes(*, selections: SelectionSetNode, parent: Optional[GraphQLNamedType]) -> int:
        total = 0
        for selection in selections.selections:
            if isinstance(selection, FragmentSpreadNode):
                name = selection.name.value
                if name not in fragment_costs:
                    fragment = fragments[name]
                    fragment_costs[name] = count_nodes(
                        selections=fragment.selection_set,
                        parent=schema.get_type(fragment.type_condition.name.value),
                    )
                total += fragment_costs[name]
            elif isinstance(selection, InlineFragmentNode):
                condition = selection.type_condition
                total += count_nodes(
                    selections=selection.selection_set,
                    parent=schema.get_type(condition.name.value) if condition else parent,
                )
            elif isinstance(selection, FieldNode) and isinstance(
                parent, (GraphQLObjectType, GraphQLInterfaceType)
            ):
                field = parent.fields.get(selection.name.value)
                if field is None:
                    continue
                children = 0
                if selection.selection_set:
                    children = count_nodes(
                        selections=selection.selection_set, parent=get_named_type(field.type)
                    )
                if "first" in field.args or "last" in field.args:
                    page_size = _get_page_size(field=field, selection=selection, values=values)
                    total += page_size * (1 + children)
                else:
                    total += children
        return total

    return count_nodes(
        selections=operation.selection_set, parent=schema.get_root_type(operation.operation)
    )


def _get_page_size(*, field: GraphQLField, selection: FieldNode, values: dict[str, Any]) -> int:
    arguments = {
        argument.name.value: value_from_ast_untyped(argument.value, values)
        for argument in selection.arguments or ()
        if argument.name.value in ("first", "last")
    }
    sizes: list[int] = []
    for name in ("first", "last"):
        argument = field.args.get(name)
        if argument is None:
            continue
        size = arguments.get(name, Undefined)
        if isinstance(size, float) and size.is_integer():
            size = int(size)
        if size is not None and size is not Undefined and type(size) is not int:
            # GraphQL rejects invalid Int variables before resolving any fields.
            # Preserve its coercion error, including the variable name and location.
            return 0
        if size is Undefined:
            default = argument.default
            if default is None:
                size = argument.default_value
            elif default.literal is not None:
                size = value_from_ast_untyped(default.literal)
            else:
                size = default.value
        if isinstance(size, int) and size >= 0:
            sizes.append(size)
    if not sizes:
        raise GraphQLError("Provide a non-negative first or last page size.", nodes=[selection])
    return max(sizes)
