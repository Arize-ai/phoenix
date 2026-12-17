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
from typing import Any, Mapping, Protocol, cast

from typing_extensions import assert_never

from phoenix.client.__generated__ import v1


class TemplateFormatter(Protocol):
    def format(
        self,
        template: str,
        /,
        *,
        variables: Mapping[str, str],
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
        variables: Mapping[str, str] = MappingProxyType({}),
    ) -> str:
        """Format the template with the given variables.

        Args:
            template (str): The template string to format.
            variables (Mapping[str, str]): A mapping of variable names to their values.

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
        variables: Mapping[str, str] = MappingProxyType({}),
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
    """Checks whether a value is code or interpreter state rather than data."""
    return callable(value) or isinstance(value, _CODE_AND_INTERPRETER_TYPES)


def _get_field_root(field_name: str) -> str:
    """Returns the variable name a replacement field starts from."""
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


def _list_field_steps(*, field_name: str, root_name: str) -> list[tuple[bool, str | int]]:
    """Returns the attribute and index lookups that follow a field's variable name.

    The grammar matches `str.format`: `.name` is an attribute lookup, and
    `[key]` is an index lookup whose key is an int when it's all digits.

    Raises:
        TemplateRenderError: If the lookups aren't well formed.
    """
    steps: list[tuple[bool, str | int]] = []
    position = len(root_name)
    while position < len(field_name):
        match = _FIELD_STEP_PATTERN.match(field_name, position)
        if match is None:
            raise TemplateRenderError(f"Template field '{field_name}' isn't a valid field name")
        attribute, index = match.group("attribute"), match.group("index")
        if attribute is not None:
            steps.append((True, attribute))
        else:
            steps.append((False, int(index) if index.isdecimal() else index))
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
    value = variables[root_name]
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
                value = value[key]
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
    """Rejects a format spec whose width or precision exceeds the limit.

    Args:
        field_name: The replacement field the spec belongs to.
        format_spec: The spec as written in the template.
        rendered_spec: The spec after its own replacement fields are filled in.

    Raises:
        TemplateRenderError: If the width or precision is larger than
            `_MAX_FORMAT_SPEC_WIDTH`.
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

    Format specs are rendered recursively, so their replacement fields follow
    the same rules as top-level fields. Errors name the field and spec as
    written in the template, never the values substituted into them.

    Args:
        template: The template, or a format spec within it.
        variables: The variables that fields can read.
        nesting_depth: 0 for the template, 1 for a format spec inside it.

    Returns:
        The rendered text.

    Raises:
        TemplateRenderError: If a field, conversion, or format spec isn't
            allowed or can't be applied.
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
        """Parse the template and return the variable names its fields read.

        A field such as `{user.name}` reads the variable `user`. Fields inside
        format specs are included.

        Args:
            template (str): The template string to parse.

        Returns:
            set[str]: The variable names found in the template.
        """
        return set(_list_field_roots(template))

    def _format(
        self,
        template: str,
        variable_names: Iterable[str],
        variables: Mapping[str, str] = MappingProxyType({}),
    ) -> str:
        return _render_f_string(template=template, variables=variables, nesting_depth=0)


class MustacheBaseTemplateFormatter(BaseTemplateFormatter):
    """Mustache-style template formatter using double curly braces.

    This formatter uses Mustache-style syntax with double curly braces
    and optional whitespace to substitute variables in templates.

    Example::

        formatter = MustacheBaseTemplateFormatter()
        result = formatter.format("{{ hello }}", variables={"hello": "world"})
        # result == "world"
    """

    PATTERN = re.compile(r"(?<!\\){{\s*(\w+)\s*}}")

    def parse(self, template: str) -> set[str]:
        return set(match for match in re.findall(self.PATTERN, template))

    def _format(
        self,
        template: str,
        variable_names: Iterable[str],
        variables: Mapping[str, str] = MappingProxyType({}),
    ) -> str:
        return self.PATTERN.sub(repl=lambda match: variables[match.group(1)], string=template)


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
