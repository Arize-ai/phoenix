import json
import re
from abc import ABC, abstractmethod
from argparse import Namespace
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from string import Formatter
from types import (
    AsyncGeneratorType,
    CodeType,
    CoroutineType,
    FrameType,
    GeneratorType,
    ModuleType,
    TracebackType,
)
from typing import Any, Literal, cast

import pystache
from pystache.parser import (  # type: ignore[import-untyped]
    ParsingError,
    _EscapeNode,
    _InvertedNode,
    _LiteralNode,
    _SectionNode,
)
from typing_extensions import assert_never

from phoenix.db.types.prompts import PromptTemplateFormat

VariableType = Literal["string", "traversed", "section"]

# A root named by more than one kind of token takes the widest of them: a section
# and a traversal both read the value's structure, so neither can be a string.
_VARIABLE_TYPE_PRECEDENCE: dict[VariableType, int] = {
    "string": 0,
    "traversed": 1,
    "section": 2,
}


def _widen_variable_type(
    variables: dict[str, VariableType], name: str, variable_type: VariableType
) -> None:
    current = variables.get(name)
    if current is None or (
        _VARIABLE_TYPE_PRECEDENCE[variable_type] > _VARIABLE_TYPE_PRECEDENCE[current]
    ):
        variables[name] = variable_type


@dataclass(frozen=True)
class ParsedVariable:
    """Represents a parsed template variable with type information."""

    name: str
    variable_type: VariableType


@dataclass
class ParsedVariables:
    """Container for parsed variables with helper methods."""

    variables: frozenset[ParsedVariable]

    def names(self) -> set[str]:
        """Return just the variable names (for backward compatibility)."""
        return {v.name for v in self.variables}

    def section_variables(self) -> set[str]:
        """Return names of variables expecting structured data."""
        return {v.name for v in self.variables if v.variable_type == "section"}

    def traversed_variables(self) -> set[str]:
        """Return names of variables a dotted token reads into, e.g. ``{{input.input}}``."""
        return {v.name for v in self.variables if v.variable_type == "traversed"}

    def string_variables(self) -> set[str]:
        """Return names of variables expecting string data."""
        return {v.name for v in self.variables if v.variable_type == "string"}


def _serialize_value(value: Any) -> str:
    """
    Serialize a value for string output in f-string templates.

    - Strings are returned as-is (no quotes)
    - Other types are JSON serialized
    """
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


class DotDict(Namespace):
    """
    A simple class that builds upon `argparse.Namespace`
    in order to make chained attributes possible.

    This allows f-string templates like `{reference.label}` to work with
    dict variables like `{"reference": {"label": "value"}}`.

    Examples:

    >>> dd = DotDict.from_dict({"user": {"name": "Alice"}})
    >>> dd.user.name
    'Alice'
    >>> dd["user"]["name"]
    'Alice'
    """

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DotDict):
            return NotImplemented
        return vars(self) == vars(other)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        raise AttributeError(f"No attribute '{name}'")

    def __getitem__(self, key: Any) -> Any:
        value = self._data[key]
        return _wrap_value(value)

    def __repr__(self) -> str:
        item_keys = [k for k in self.__dict__ if not k.startswith("_")]

        if len(item_keys) == 0:
            return "DotDict()"
        elif len(item_keys) == 1:
            key = item_keys[0]
            val = self.__dict__[key]
            return f"DotDict({key}={val!r})"
        else:
            items = ", ".join(
                f"{key}={val!r}" for key, val in self.__dict__.items() if not key.startswith("_")
            )
            return f"DotDict({items})"

    def __str__(self) -> str:
        return _serialize_value(self._data)

    @classmethod
    def from_dict(cls, original: Mapping[str, Any]) -> "DotDict":
        """Create a DotDict from a (possibly nested) dict `original`.
        Warning: this method should not be used on very deeply nested inputs,
        since it's recursively traversing the nested dictionary values.
        """
        dd = DotDict()
        dd._data = dict(original)  # Store original data for bracket access and str()
        for key, value in original.items():
            if isinstance(value, Mapping):
                value = cls.from_dict(value)
            elif isinstance(value, list):
                value = ListWrapper(value)
            setattr(dd, key, value)
        return dd


class ListWrapper:
    """
    Wraps a list to support indexed access with recursive wrapping.

    This allows f-string templates like `{items[0].name}` to work with
    list variables containing dicts.
    """

    _data: list[Any]

    def __init__(self, data: list[Any]) -> None:
        self._data = data

    def __getitem__(self, key: Any) -> Any:
        value = self._data[key]
        return _wrap_value(value)

    def __repr__(self) -> str:
        return f"ListWrapper({self._data!r})"

    def __str__(self) -> str:
        return _serialize_value(self._data)


def _wrap_value(value: Any) -> Any:
    """Recursively wrap dicts and lists for attribute access."""
    if isinstance(value, dict):
        return DotDict.from_dict(value)
    if isinstance(value, list):
        return ListWrapper(value)
    return value


def _extract_root_variable(path: str) -> str:
    """
    Extract the root variable name from a path expression.

    Examples:
        - "reference.label" -> "reference"
        - "reference[label]" -> "reference"
        - "user.address.city" -> "user"
        - "items[0].name" -> "items"
        - "simple" -> "simple"
    """
    match = re.match(r"^([^.\[]+)", path)
    return match.group(1) if match else path


class TemplateFormatter(ABC):
    @abstractmethod
    def parse(self, template: str) -> set[str]:
        """
        Parse the template and return a set of variable names.
        """
        raise NotImplementedError

    def parse_with_types(self, template: str) -> ParsedVariables:
        """
        Parse the template and return variables with type information.

        Default implementation treats all variables as string type.
        Subclasses can override for richer type information.
        """
        names = self.parse(template)
        return ParsedVariables(
            variables=frozenset(ParsedVariable(name=name, variable_type="string") for name in names)
        )

    def format(self, template: str, **variables: Any) -> str:
        """
        Formats the template with the given variables.
        """
        template_variable_names = self.parse(template)
        # Extract root variable names from paths (e.g., "reference.label" -> "reference")
        required_root_variables = {_extract_root_variable(var) for var in template_variable_names}
        if missing_root_variables := required_root_variables - set(variables.keys()):
            raise TemplateFormatterError(
                f"Missing template variable(s): {', '.join(sorted(missing_root_variables))}"
            )
        return self._format(template, template_variable_names, **variables)

    @abstractmethod
    def _format(self, template: str, variable_names: Iterable[str], **variables: Any) -> str:
        raise NotImplementedError


class NoOpFormatter(TemplateFormatter):
    """
    No-op template formatter.

    Examples:

    >>> formatter = NoOpFormatter()
    >>> formatter.format("hello")
    'hello'
    """

    def parse(self, template: str) -> set[str]:
        return set()

    def _format(self, template: str, *args: Any, **variables: Any) -> str:
        return template


_FIELD_NAME_PART_RE = re.compile(r"\.([^.\[\]]+)|\[([^\[\]]+)\]")

_LITERAL_BRACE_HINT = "To include a literal brace, double it: '{{' or '}}'."

_CODE_AND_INTERPRETER_TYPES = (
    type,
    ModuleType,
    CodeType,
    FrameType,
    TracebackType,
    GeneratorType,
    CoroutineType,
    AsyncGeneratorType,
)


def _is_code_or_interpreter_state(value: Any) -> bool:
    return callable(value) or isinstance(value, _CODE_AND_INTERPRETER_TYPES)


def _build_code_access_error(field_name: str) -> "TemplateFormatterError":
    return TemplateFormatterError(
        f"Template variable '{field_name}' can only read data, "
        "not functions, classes, modules, or interpreter state"
    )


class _SafeFieldFormatter(Formatter):
    """
    A :class:`string.Formatter` whose fields can only read data out of the variables.

    Python's ``str.format`` resolves ``{x.attr}`` and ``{x[key]}`` on any object, so
    a template could walk from a variable to module globals and read process state
    such as environment variables. Not every path needs a ``_`` name: a generator's
    ``gi_frame.f_globals`` reaches the same place. So a field can't name anything
    that starts with ``_``, and an attribute or index lookup can't start from or land
    on code or interpreter state. ``{user.name}`` and ``{items[0].value}`` still work.
    """

    def get_field(self, field_name: str, args: Any, kwargs: Any) -> Any:
        first = re.match(r"^[^.\[\]]*", field_name).group(0)  # type: ignore[union-attr]
        rest = field_name[len(first) :]
        if not first or (first.isdigit() and first not in kwargs):
            raise TemplateFormatterError(
                f"Positional field '{{{field_name}}}' is not supported in templates; "
                f"use a named variable. {_LITERAL_BRACE_HINT}"
            )
        try:
            obj = self.get_value(first, args, kwargs)
            steps = _FIELD_NAME_PART_RE.findall(rest)
            if steps and _is_code_or_interpreter_state(obj):
                raise _build_code_access_error(field_name)
            for attr, index in steps:
                if attr:
                    if attr.startswith("_"):
                        raise TemplateFormatterError(
                            f"Access to attribute '{attr}' is not permitted in templates"
                        )
                    obj = getattr(obj, attr)
                else:
                    obj = obj[int(index) if index.lstrip("-").isdigit() else index]
                if _is_code_or_interpreter_state(obj):
                    raise _build_code_access_error(field_name)
        except (AttributeError, IndexError, KeyError, TypeError) as exc:
            # The exception text names wrapper classes such as DotDict, so it is not reused.
            raise TemplateFormatterError(
                f"Template variable '{field_name}' could not be resolved"
            ) from exc
        return obj, first

    def render(self, *, template: str, variables: Mapping[str, Any], nesting_depth: int = 0) -> str:
        """
        Render the template the way ``str.format`` does, raising TemplateFormatterError
        that names the offending field for unresolved paths, positional fields, and
        unsupported conversions or format specs.
        """
        rendered_parts: list[str] = []
        for literal_text, field_name, format_spec, conversion in _parse_f_string(template):
            rendered_parts.append(literal_text)
            if field_name is None:
                continue
            if nesting_depth > 1:
                # Same limit as str.format: a format spec may contain fields, theirs may not.
                raise TemplateFormatterError(
                    f"Template variable '{field_name}' is nested too deeply in a format spec"
                )
            value, _ = self.get_field(field_name, (), variables)
            try:
                value = self.convert_field(value, conversion)
            except ValueError as exc:
                raise TemplateFormatterError(
                    f"Conversion '!{conversion}' on template variable '{field_name}' "
                    "is not supported"
                ) from exc
            rendered_format_spec = (
                self.render(
                    template=format_spec, variables=variables, nesting_depth=nesting_depth + 1
                )
                if format_spec
                else ""
            )
            try:
                rendered_parts.append(self.format_field(value, rendered_format_spec))
            except (TypeError, ValueError) as exc:
                # Name the spec as written in the template, not as substituted.
                raise TemplateFormatterError(
                    f"Format spec ':{format_spec}' is not supported for the value of "
                    f"template variable '{field_name}'"
                ) from exc
        return "".join(rendered_parts)


def _parse_f_string(template: str) -> list[tuple[str, str | None, str | None, str | None]]:
    try:
        return list(Formatter().parse(template))
    except ValueError as exc:
        raise TemplateFormatterError(
            f"Invalid f-string template: {exc}. {_LITERAL_BRACE_HINT}"
        ) from exc


class FStringTemplateFormatter(TemplateFormatter):
    """
    Regular f-string template formatter.

    Supports path variables like `{reference.label}` with dict variables.
    Dicts are automatically wrapped to support attribute access.

    Supported syntax:
        - Dot notation for dict access: `{user.name}`, `{input.messages}`
        - Bracket notation for integer indices: `{items[0]}`, `{messages[0].content}`
        - Combinations: `{input.messages[0].content}`

    NOT supported (Python format string limitation):
        - Quoted string keys in brackets: `{user['name']}` or `{input["key"]}`
        - Python's format mini-language only allows unquoted identifiers or integers
          in brackets, not string literals

    Examples:

    >>> formatter = FStringTemplateFormatter()
    >>> formatter.format("{hello}", hello="world")
    'world'
    >>> formatter.format("{user.name}", user={"name": "Alice"})
    'Alice'
    >>> formatter.format("{items[0].value}", items=[{"value": "first"}])
    'first'
    """

    def parse(self, template: str) -> set[str]:
        return set(field_name for _, field_name, _, _ in _parse_f_string(template) if field_name)

    def parse_with_types(self, template: str) -> ParsedVariables:
        """
        Extract root variable names with type info from an f-string template.

        A path variable like ``{reference.label}`` or ``{items[0]}`` names the
        root (``reference``, ``items``) and types it as "traversed", since the
        rest of the path is read off the root's structure.
        """
        variables: dict[str, VariableType] = {}
        for field_name in self.parse(template):
            root_name = _extract_root_variable(field_name)
            _widen_variable_type(
                variables, root_name, "string" if root_name == field_name else "traversed"
            )
        return ParsedVariables(
            variables=frozenset(
                ParsedVariable(name=name, variable_type=variable_type)
                for name, variable_type in variables.items()
            )
        )

    # Shared formatter that blocks traversal into "private"/dunder attributes,
    # preventing format-string injection (e.g. {x.__class__.__init__.__globals__}).
    _formatter = _SafeFieldFormatter()

    def _format(self, template: str, variable_names: Iterable[str], **variables: Any) -> str:
        # Wrap dict and list variables to support attribute access (e.g., {user.name})
        wrapped_variables = {key: _wrap_value(value) for key, value in variables.items()}
        return self._formatter.render(template=template, variables=wrapped_variables)


class MustacheTemplateFormatter(TemplateFormatter):
    """
    Mustache template formatter using pystache.

    Supports full Mustache syntax including sections ({{#list}}...{{/list}}),
    inverted sections ({{^field}}...{{/field}}), and nested properties.

    HTML escaping is disabled - values are rendered as-is.

    Uses a native-parser-first approach: relies on pystache.parse() for
    spec-consistent parsing. Invalid templates raise errors.

    Examples:

    >>> formatter = MustacheTemplateFormatter()
    >>> formatter.format("{{ hello }}", hello="world")
    'world'
    """

    def __init__(self) -> None:
        # Without a partials mapping, pystache loads `{{> name}}` from the filesystem.
        # An empty mapping renders every partial as an empty string.
        self._renderer = pystache.Renderer(escape=lambda x: x, partials={})

    @staticmethod
    def _get_root_variable_name(variable_path: str) -> str:
        """
        Extract the root variable name from a dotted path.

        Mustache uses dot notation to traverse nested properties (e.g., output.available_tools
        means context["output"]["available_tools"]). For validation purposes, we only need
        to check that the root variable exists.

        Examples:
            "output.available_tools" -> "output"
            "user.name" -> "user"
            "simple" -> "simple"
        """
        if variable_path == ".":
            return variable_path
        return variable_path.split(".")[0]

    @staticmethod
    def _extract_key(node: Any) -> str | None:
        key = getattr(node, "key", None)
        if not isinstance(key, str) or not key:
            return None
        return key

    def _extract_variables_from_parse_tree_with_types(
        self, parse_tree: list[Any]
    ) -> dict[str, VariableType]:
        """
        Extract top-level variable names with type info from a pystache parse tree.

        Section variables ({{#name}} or {{^name}}) are typed as "section".
        A dotted token ({{name.member}}) types its root as "traversed", since
        Mustache reaches the member by walking the root's structure.
        Regular variables are typed as "string", including:
          - Escaped variables: {{name}}
          - Unescaped triple-brace: {{{name}}}
          - Unescaped ampersand: {{& name}}
        """
        variables: dict[str, VariableType] = {}
        for node in parse_tree:
            if isinstance(node, (_SectionNode, _InvertedNode)):
                key = self._extract_key(node)
                if key:
                    _widen_variable_type(variables, self._get_root_variable_name(key), "section")
                continue
            if isinstance(node, (_EscapeNode, _LiteralNode)):
                key = self._extract_key(node)
                if key:
                    root_name = self._get_root_variable_name(key)
                    _widen_variable_type(
                        variables, root_name, "string" if root_name == key else "traversed"
                    )
        return variables

    def parse(self, template: str) -> set[str]:
        """
        Extract top-level variable names from mustache template.

        Delegates to parse_with_types() and returns just the variable names.
        See parse_with_types() for full documentation.
        """
        return self.parse_with_types(template).names()

    def parse_with_types(self, template: str) -> ParsedVariables:
        """
        Extract top-level variable names with type info from mustache template.

        Uses native parsing for spec-consistent extraction. Invalid templates
        raise TemplateFormatterError.

        Section variables ({{#name}} or {{^name}}) are typed as "section".
        Regular variables are typed as "string", including:
          - Escaped variables: {{name}}
          - Unescaped triple-brace: {{{name}}}
          - Unescaped ampersand: {{& name}}

        For dotted paths like {{output.available_tools}}, only the root variable
        name (output) is extracted, since Mustache traverses nested properties
        starting from the root.
        """
        try:
            parsed = pystache.parse(template, raise_on_mismatch=True)
        except ParsingError as exc:
            raise TemplateFormatterError(str(exc)) from exc

        parse_tree = getattr(parsed, "_parse_tree", None)
        if parse_tree is None:
            if isinstance(parsed, list):
                parse_tree = parsed
            else:
                raise TemplateFormatterError("Unable to access pystache parse tree.")
        if not isinstance(parse_tree, list):
            raise TemplateFormatterError("Unexpected pystache parse tree format.")

        variables = self._extract_variables_from_parse_tree_with_types(parse_tree)

        parsed = {
            ParsedVariable(name=name, variable_type=var_type)
            for name, var_type in variables.items()
        }
        return ParsedVariables(variables=frozenset(parsed))

    def _format(self, template: str, variable_names: Iterable[str], **variables: Any) -> str:
        # Render with pystache (no HTML escaping)
        result = self._renderer.render(template, variables)
        return cast(str, result)


class TemplateFormatterError(Exception):
    """
    An error raised when template formatting fails.
    """

    pass


def get_template_formatter(template_format: PromptTemplateFormat) -> TemplateFormatter:
    if template_format is PromptTemplateFormat.MUSTACHE:
        return MustacheTemplateFormatter()
    if template_format is PromptTemplateFormat.F_STRING:
        return FStringTemplateFormatter()
    if template_format is PromptTemplateFormat.NONE:
        return NoOpFormatter()
    assert_never(template_format)
