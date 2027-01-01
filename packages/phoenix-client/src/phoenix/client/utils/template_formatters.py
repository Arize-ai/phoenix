import re
import string
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator
from types import (
    AsyncGeneratorType,
    CodeType,
    CoroutineType,
    FrameType,
    GeneratorType,
    MappingProxyType,
    ModuleType,
    TracebackType,
)
from typing import Any, Mapping, NamedTuple, Protocol, cast

import pystache  # type: ignore[import-untyped]  # pyright: ignore[reportMissingTypeStubs]
import pystache.parser as pystache_parser  # type: ignore[import-untyped]  # pyright: ignore[reportMissingTypeStubs]
from typing_extensions import assert_never

from phoenix.client.__generated__ import v1

__all__ = [
    "TemplateFormatter",
    "BaseTemplateFormatter",
    "FStringBaseTemplateFormatter",
    "MustacheBaseTemplateFormatter",
    "TemplateFormatterError",
]


class TemplateFormatter(Protocol):
    def format(
        self,
        template: str,
        /,
        *,
        variables: Mapping[str, Any],
    ) -> str: ...


class BaseTemplateFormatter(ABC):
    @abstractmethod
    def parse(self, template: str) -> set[str]:
        """Parse the template and return a set of variable names.

        Args:
            template (str): The template string to parse.

        Returns:
            set[str]: A set of variable names found in the template.
        """
        raise NotImplementedError

    def format(
        self,
        template: str,
        /,
        *,
        variables: Mapping[str, Any] = MappingProxyType({}),
    ) -> str:
        """Format the template with the given variables.

        Args:
            template (str): The template string to format.
            variables (Mapping[str, Any]): A mapping of variable names to their values.

        Returns:
            str: The formatted template string.

        Raises:
            TemplateFormatterError: If required template variables are missing.
        """
        template_variable_names = self.parse(template)
        if missing_template_variables := template_variable_names - set(variables.keys()):
            raise TemplateFormatterError(
                f"Missing template variable(s): {', '.join(missing_template_variables)}"
            )
        return self._format(template, template_variable_names, variables)

    @abstractmethod
    def _format(
        self,
        template: str,
        variable_names: Iterable[str],
        variables: Mapping[str, Any] = MappingProxyType({}),
    ) -> str:
        raise NotImplementedError


class NoOpFormatterBase(BaseTemplateFormatter):
    """No-op template formatter that returns templates unchanged.

    This formatter does not perform any variable substitution and simply
    returns the template string as-is.

    Example::

        formatter = NoOpFormatterBase()
        result = formatter.format("hello")
        # result == "hello"
    """

    def parse(self, template: str) -> set[str]:
        return set()

    def _format(self, template: str, *args: Any, **kwargs: Any) -> str:
        return template


# Larger values let a short template build an arbitrarily long string.
_MAX_FORMAT_SPEC_WIDTH = 1_000

# The width and precision of Python's standard format spec:
# [[fill]align][sign]["z"]["#"]["0"][width][grouping]["." precision][type]
_FORMAT_SPEC_SIZE_PATTERN = re.compile(
    r"(?:.?[<>=^])?[-+ ]?z?#?0?(?P<width>\d*)[,_]?(?:\.(?P<precision>\d+))?",
    re.DOTALL,
)

_FIELD_ROOT_PATTERN = re.compile(r"[^.\[]*")
_FIELD_STEP_PATTERN = re.compile(r"\.(?P<attribute>[^.\[]+)|\[(?P<index>[^\]]+)\]")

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


def _get_field_root(field_name: str) -> str:
    return cast(re.Match[str], _FIELD_ROOT_PATTERN.match(field_name)).group(0)


def _list_field_roots(template: str) -> Iterator[str]:
    """Yields the variable names that a template's fields start from.

    Fields inside format specs, such as `w` in `{x:>{w}}`, are included.
    Positional fields are skipped.
    """
    for _, field_name, format_spec, _ in string.Formatter().parse(template):
        if field_name is None:
            continue
        root_name = _get_field_root(field_name)
        if root_name and not root_name.isdecimal():
            yield root_name
        if format_spec:
            yield from _list_field_roots(format_spec)


class _FieldStep(NamedTuple):
    is_attribute: bool
    key: str | int


def _list_field_steps(*, field_name: str, root_name: str) -> list[_FieldStep]:
    """Splits the lookups after a field's variable name the way `str.format` does.

    `.name` is an attribute lookup, and `[key]` is an index lookup whose key is
    an int when it's all digits.
    """
    steps: list[_FieldStep] = []
    position = len(root_name)
    while position < len(field_name):
        match = _FIELD_STEP_PATTERN.match(field_name, position)
        if match is None:
            raise TemplateRenderError(f"Template field '{field_name}' isn't a valid field name")
        attribute, index = match.group("attribute"), match.group("index")
        if attribute is not None:
            steps.append(_FieldStep(is_attribute=True, key=attribute))
        else:
            steps.append(
                _FieldStep(is_attribute=False, key=int(index) if index.isdecimal() else index)
            )
        position = match.end()
    return steps


def _resolve_f_string_field(*, field_name: str, variables: Mapping[str, Any]) -> Any:
    """Returns the value that a replacement field names.

    A field reads a variable, then optionally steps into it with attribute
    (`.name`) and index (`[key]`) lookups. An attribute lookup on a mapping
    reads the key of that name. A step can't name anything that starts with
    `_` and can't start from or land on code or interpreter state, so a
    template can only read data out of the variables it's given.

    Raises:
        TemplateRenderError: If the field is positional, names a missing
            variable, takes a step that isn't allowed, or names a path that
            doesn't exist.
    """
    root_name = _get_field_root(field_name)
    if root_name not in variables:
        if not root_name or root_name.isdecimal():
            raise TemplateRenderError(
                f"Positional field '{{{field_name}}}' isn't supported in templates. "
                "Use a variable name instead."
            )
        raise TemplateRenderError(f"Missing template variable(s): {root_name}")
    steps = _list_field_steps(field_name=field_name, root_name=root_name)
    value: Any = variables[root_name]
    if steps and _is_code_or_interpreter_state(value):
        raise TemplateRenderError(f"Template field '{field_name}' can only read into data values")
    for is_attribute, key in steps:
        if isinstance(key, str) and key.startswith("_"):
            raise TemplateRenderError(
                f"Template field '{field_name}' can't read '{key}': names that start "
                "with '_' aren't allowed in templates"
            )
        try:
            if is_attribute and not isinstance(value, Mapping):
                value = getattr(value, str(key))
            else:
                value = cast(Any, value)[key]
        except (AttributeError, IndexError, KeyError, TypeError):
            raise TemplateRenderError(
                f"Template field '{field_name}' could not be resolved"
            ) from None
        if _is_code_or_interpreter_state(value):
            raise TemplateRenderError(
                f"Template field '{field_name}' can only read into data values"
            )
    return value


def _check_format_spec_size(*, field_name: str, format_spec: str, rendered_spec: str) -> None:
    """Rejects a width or precision above `_MAX_FORMAT_SPEC_WIDTH` in `rendered_spec`.

    The error quotes `format_spec`, the spec as written in the template, because
    `rendered_spec` can hold a variable's value.
    """
    match = cast(re.Match[str], _FORMAT_SPEC_SIZE_PATTERN.match(rendered_spec))
    for size in (match.group("width"), match.group("precision")):
        if size and int(size) > _MAX_FORMAT_SPEC_WIDTH:
            raise TemplateRenderError(
                f"Format spec ':{format_spec}' on template field '{field_name}' sets a width "
                f"or precision larger than {_MAX_FORMAT_SPEC_WIDTH}"
            )


def _render_f_string(*, template: str, variables: Mapping[str, Any], nesting_depth: int) -> str:
    """Renders an f-string template the way `str.format` does, with field limits.

    `nesting_depth` is 0 for a template and 1 for a format spec inside it. Errors
    quote fields and specs as written in the template, never a substituted value.
    """
    formatter = string.Formatter()
    rendered_parts: list[str] = []
    for literal_text, field_name, format_spec, conversion in formatter.parse(template):
        rendered_parts.append(literal_text)
        if field_name is None:
            continue
        if nesting_depth > 1:
            # Same limit as str.format: a format spec can hold fields, but theirs can't.
            raise TemplateRenderError(
                f"Template field '{field_name}' is nested too deeply in a format spec"
            )
        value = _resolve_f_string_field(field_name=field_name, variables=variables)
        try:
            value = formatter.convert_field(value, conversion)
        except ValueError:
            raise TemplateRenderError(
                f"Conversion '!{conversion}' on template field '{field_name}' isn't supported"
            ) from None
        rendered_spec = (
            _render_f_string(
                template=format_spec, variables=variables, nesting_depth=nesting_depth + 1
            )
            if format_spec
            else ""
        )
        _check_format_spec_size(
            field_name=field_name, format_spec=format_spec or "", rendered_spec=rendered_spec
        )
        try:
            rendered_parts.append(format(value, rendered_spec))
        except (TypeError, ValueError):
            # The built-in message quotes the rendered spec, which can hold a value.
            raise TemplateRenderError(
                f"Format spec ':{format_spec}' isn't supported for the value of template "
                f"field '{field_name}'"
            ) from None
    return "".join(rendered_parts)


class FStringBaseTemplateFormatter(BaseTemplateFormatter):
    """F-string style template formatter using Python string formatting.

    This formatter uses Python's format string syntax with curly braces to
    substitute variables in templates. Fields support attribute and index
    lookups, such as `{user.name}` and `{items[0]}`. Positional fields, names
    that start with `_`, lookups that reach code or interpreter state, and
    widths or precisions above 1,000 raise `TemplateRenderError`.

    Example::

        formatter = FStringBaseTemplateFormatter()
        result = formatter.format("{hello}", variables={"hello": "world"})
        # result == "world"
    """

    def parse(self, template: str) -> set[str]:
        """Returns the variables the template's fields read, including fields in format specs.

        A field such as `{user.name}` reads the variable `user`.
        """
        return set(_list_field_roots(template))

    def _format(
        self,
        template: str,
        variable_names: Iterable[str],
        variables: Mapping[str, Any] = MappingProxyType({}),
    ) -> str:
        return _render_f_string(template=template, variables=variables, nesting_depth=0)


# pystache's node classes are private and untyped.
_SECTION_NODE_TYPE: type[Any] = pystache_parser._SectionNode  # pyright: ignore[reportPrivateUsage, reportUnknownMemberType]
_INVERTED_NODE_TYPE: type[Any] = pystache_parser._InvertedNode  # pyright: ignore[reportPrivateUsage, reportUnknownMemberType]
_PARTIAL_NODE_TYPE: type[Any] = pystache_parser._PartialNode  # pyright: ignore[reportPrivateUsage, reportUnknownMemberType]

# Partial, comment, and set-delimiter nodes read no variable.
_MUSTACHE_VARIABLE_NODE_TYPES: tuple[type[Any], ...] = (
    _SECTION_NODE_TYPE,
    _INVERTED_NODE_TYPE,
    pystache_parser._EscapeNode,  # pyright: ignore[reportPrivateUsage, reportUnknownMemberType]
    pystache_parser._LiteralNode,  # pyright: ignore[reportPrivateUsage, reportUnknownMemberType]
)


# The limits below match the server's in `phoenix.utilities.template_formatters`.
_MAX_RENDERED_MUSTACHE_LENGTH = 10_000_000
_MAX_MUSTACHE_SECTION_DEPTH = 100
# A lookup costs time for each context it searches, even when it renders nothing.
_CHARGE_PER_CONTEXT_SEARCHED = 20


class _MustacheRenderBudget:
    """Counts the characters one render produces and stops the render at the limit."""

    def __init__(self) -> None:
        self._remaining_length = _MAX_RENDERED_MUSTACHE_LENGTH

    def charge(self, length: int) -> None:
        self._remaining_length -= length
        if self._remaining_length < 0:
            raise TemplateFormatterError(
                "Rendered template exceeds the maximum length of "
                f"{_MAX_RENDERED_MUSTACHE_LENGTH:,} characters"
            )


class _ChargedMustacheNode:
    """A parsed node that charges the budget each time it renders."""

    def __init__(
        self,
        *,
        node: Any,
        charge: int,
        budget: _MustacheRenderBudget,
        charges_output: bool = False,
    ) -> None:
        self._node = node
        self._charge = charge
        self._budget = budget
        self._charges_output = charges_output

    def render(self, engine: Any, context: Any) -> str:
        self._budget.charge(self._charge)
        text = cast(str, self._node.render(engine, context))
        if self._charges_output:
            self._budget.charge(max(0, len(text) - self._charge))
        return text


def _charge_mustache_nodes(
    *, nodes: list[Any], budget: _MustacheRenderBudget, section_depth: int = 0
) -> None:
    """Wraps parsed nodes so that they charge the budget as they render.

    This edits pystache's private parse tree, as the server does.

    Raises:
        TemplateFormatterError: If sections are nested too deeply.
    """
    charge = _CHARGE_PER_CONTEXT_SEARCHED * (section_depth + 1)
    for index, node in enumerate(nodes):
        is_section = isinstance(node, _SECTION_NODE_TYPE)
        is_inverted = isinstance(node, _INVERTED_NODE_TYPE)
        if is_section or is_inverted:
            if section_depth >= _MAX_MUSTACHE_SECTION_DEPTH:
                raise TemplateFormatterError(
                    "Template sections are nested too deeply: at most "
                    f"{_MAX_MUSTACHE_SECTION_DEPTH} levels are allowed"
                )
            body = node.parsed if is_section else node.parsed_section
            _charge_mustache_nodes(
                nodes=body._parse_tree, budget=budget, section_depth=section_depth + 1
            )
            if is_section:
                # The body renders once for each item, so it charges its text every time.
                node.parsed = _ChargedMustacheNode(
                    node=body,
                    charge=max(charge, node.index_end - node.index_begin),
                    budget=budget,
                )
            nodes[index] = _ChargedMustacheNode(node=node, charge=charge, budget=budget)
        elif isinstance(node, _MUSTACHE_VARIABLE_NODE_TYPES):
            nodes[index] = _ChargedMustacheNode(
                node=node, charge=charge, budget=budget, charges_output=True
            )
        elif isinstance(node, _PARTIAL_NODE_TYPE):
            nodes[index] = _ChargedMustacheNode(node=node, charge=charge, budget=budget)


def _to_mustache_data(value: Any) -> Any:
    """Copies a variable as plain data, replacing any other object with its `str()`.

    pystache reads attributes with `getattr`, calls what it finds, and renders a
    callable's result as a template. Other users can edit prompt templates on the
    server, so a template must not reach the caller's objects.
    """
    if isinstance(value, Mapping):
        mapping: Mapping[Any, Any] = value
        return {key: _to_mustache_data(item) for key, item in mapping.items()}
    if isinstance(value, (list, tuple)):
        return [_to_mustache_data(item) for item in cast(Iterable[Any], value)]
    if value is None or type(value) in (str, int, float, bool):
        return value
    # Subclasses such as `StrEnum` and `numpy.float64` would still expose their
    # attributes and methods, so they become their base type.
    if isinstance(value, str):
        return str.__str__(value)
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        return float(value)
    return str(value)


def _get_mustache_root_name(tag_key: str) -> str:
    return tag_key.split(".")[0]


def _list_mustache_root_names(parsed_template: Any) -> Iterator[str]:
    """Skips tags inside sections, because they can resolve from the section's value."""
    for node in parsed_template._parse_tree:
        if isinstance(node, _MUSTACHE_VARIABLE_NODE_TYPES):
            tag_key = getattr(node, "key", None)
            if isinstance(tag_key, str) and tag_key and tag_key != ".":
                yield _get_mustache_root_name(tag_key)


def _parse_mustache(template: str) -> Any:
    try:
        parsed_template: Any = pystache.parse(template, raise_on_mismatch=True)  # pyright: ignore[reportUnknownMemberType]
    except pystache_parser.ParsingError as error:  # pyright: ignore[reportUnknownMemberType]
        raise TemplateFormatterError(str(error)) from error
    return parsed_template


def _render_value_unescaped(text: str) -> str:
    return text


class MustacheBaseTemplateFormatter(BaseTemplateFormatter):
    """A Mustache template formatter that renders templates the way the Phoenix server does.

    It renders with pystache, as the server does, so templates support dotted names
    such as `{{ input.query }}`, sections, inverted sections, and comments. Values are
    inserted without HTML escaping, and a value that contains `{{...}}` is never
    rendered as a template. Every partial, such as `{{> name}}`, renders empty.

    A template reads only data. Any object other than a mapping, list, tuple, string,
    number, boolean, or `None`, such as a Pydantic model, renders as its `str()`.

    Each variable that a top-level tag reads must be supplied. A missing key inside
    one, such as `query` in `{{ input.query }}`, renders as an empty string.

    As on the server, a render stops with a `TemplateFormatterError` at 10,000,000
    characters, and sections can nest at most 100 levels deep.

    Example::

        formatter = MustacheBaseTemplateFormatter()
        result = formatter.format(
            "{{ input.query }}", variables={"input": {"query": "hello"}}
        )
        # result == "hello"
    """

    def __init__(self) -> None:
        # Without a partials mapping, pystache reads partials from the filesystem.
        self._renderer: Any = pystache.Renderer(escape=_render_value_unescaped, partials={})

    def parse(self, template: str) -> set[str]:
        """Returns the variables that the template's top-level tags read.

        A dotted tag such as `{{ input.query }}` reads the variable `input`.

        Raises:
            TemplateFormatterError: If the template has an unclosed or mismatched section.
        """
        return set(_list_mustache_root_names(_parse_mustache(template)))

    def _format(
        self,
        template: str,
        variable_names: Iterable[str],
        variables: Mapping[str, Any] = MappingProxyType({}),
    ) -> str:
        budget = _MustacheRenderBudget()
        budget.charge(len(template))
        data = _to_mustache_data(variables)
        try:
            parsed_template = _parse_mustache(template)
            _charge_mustache_nodes(nodes=parsed_template._parse_tree, budget=budget)
            return cast(str, self._renderer.render(parsed_template, data))
        except RecursionError as error:
            raise TemplateFormatterError("Template sections are nested too deeply") from error


class TemplateFormatterError(Exception):
    """An error raised when template formatting fails.

    This exception is raised when required template variables are missing
    or when template formatting encounters other errors.
    """

    pass


class TemplateRenderError(TemplateFormatterError, ValueError):
    """A template field that the f-string formatter refuses to render.

    The message names the field as written in the template. It never includes
    a variable's value.
    """


F_STRING_TEMPLATE_FORMATTER = FStringBaseTemplateFormatter()
MUSTACHE_TEMPLATE_FORMATTER = MustacheBaseTemplateFormatter()
NO_OP_FORMATTER = NoOpFormatterBase()


def to_formatter(obj: v1.PromptVersionData) -> BaseTemplateFormatter:
    """Convert a PromptVersionData object to the appropriate template formatter.

    Args:
        obj (v1.PromptVersionData): The prompt version data containing template format information.

    Returns:
        BaseTemplateFormatter: The appropriate formatter based on the template format.
    """
    if (
        "template_format" not in obj
        or not obj["template_format"]
        or obj["template_format"] == "MUSTACHE"
    ):
        return MUSTACHE_TEMPLATE_FORMATTER
    elif obj["template_format"] == "F_STRING":
        return F_STRING_TEMPLATE_FORMATTER
    elif obj["template_format"] == "NONE":
        return NO_OP_FORMATTER
    else:
        assert_never(obj["template_format"])
