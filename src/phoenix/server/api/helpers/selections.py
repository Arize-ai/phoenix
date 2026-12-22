"""Which fields a GraphQL request selects, so a resolver can read only what is asked for."""

from typing import Any, Sequence

from strawberry.types import Info
from strawberry.types.nodes import SelectedField, Selection


def is_field_selected(info: Info[Any, Any], *path: str) -> bool:
    """Whether the request selects the field at ``path`` under the field being resolved.

    Args:
        info: The resolver's info.
        path: The field names to follow, as the schema spells them.
    """
    return any(_selects(field.selections, path) for field in info.selected_fields)


def _selects(selections: Sequence[Selection], path: Sequence[str]) -> bool:
    """Whether ``selections`` reach the field at ``path``, through any fragments."""
    for selection in selections:
        if not isinstance(selection, SelectedField):
            if _selects(selection.selections, path):
                return True
        elif selection.name == path[0] and (
            len(path) == 1 or _selects(selection.selections, path[1:])
        ):
            return True
    return False
