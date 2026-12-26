"""
Prompt and message template abstractions for LLM interactions.

This module provides a unified interface for working with prompts in various formats:
- Simple string prompts
- OpenAI-style message lists
- Structured content parts (text, image_url, etc.)

The module supports template rendering with variable substitution using either
mustache ({{variable}}) or f-string ({variable}) syntax.
"""

import json
import numbers
import re
import warnings
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, time
from decimal import Decimal
from enum import Enum
from string import Formatter
from textwrap import dedent
from types import (
    AsyncGeneratorType,
    CodeType,
    CoroutineType,
    FrameType,
    GeneratorType,
    ModuleType,
    TracebackType,
)
from typing import (
    Any,
    Dict,
    List,
    Literal,
    NamedTuple,
    Optional,
    Protocol,
    TypedDict,
    Union,
    cast,
)
from uuid import UUID

import pystache  # type: ignore
from opentelemetry.trace import Tracer
from pystache.parser import (  # type: ignore[import-untyped]
    _EscapeNode,
    _InvertedNode,
    _LiteralNode,
    _SectionNode,
)

from phoenix.evals.exceptions import PhoenixTemplateMappingError, PhoenixTemplateRenderError

__all__ = [
    "ContentPart",
    "Message",
    "MessageRole",
    "MessageTemplate",
    "PromptLike",
    "PromptTemplate",
    "PromptVersionDumpable",
    "PromptVersionInput",
    "Template",
    "TemplateFormat",
    "TextContentPart",
    "phoenix_prompt_to_prompt_template",
]


class TemplateFormat(str, Enum):
    MUSTACHE = "mustache"
    F_STRING = "f-string"


class MessageRole(str, Enum):
    USER = "user"
    AI = "assistant"
    SYSTEM = "system"
    # Kept distinct from SYSTEM (rather than folded into it) so that adapters
    # which route it differently on the wire — LiteLLM passes "developer"
    # through verbatim for reasoning models — can still tell the two apart
    # after a message list has gone through ``MessageTemplate``/``render()``.
    # Adapters that don't care about the distinction (Anthropic, Google,
    # LangChain) treat SYSTEM and DEVELOPER identically.
    DEVELOPER = "developer"


# Canonical aliases accepted on every adapter's dict path.  Keeping a single
# source of truth here means the OpenAI, Anthropic, Google, LiteLLM, and
# LangChain adapters all share the same mapping.
_ROLE_ALIASES: Dict[str, "MessageRole"] = {
    "user": MessageRole.USER,
    "human": MessageRole.USER,
    "assistant": MessageRole.AI,
    "ai": MessageRole.AI,
    "model": MessageRole.AI,
    "system": MessageRole.SYSTEM,
    # ``developer`` is the OpenAI reasoning-model spelling of ``system``. It
    # keeps its own MessageRole (rather than canonicalizing to SYSTEM) so the
    # distinction survives round-tripping through a typed message list; each
    # adapter then decides how — or whether — to serialize it on the wire
    # (see ``OpenAIAdapter._system_role`` and ``LiteLLMAdapter._build_messages``).
    "developer": MessageRole.DEVELOPER,
}


_OPENAI_NATIVE_MESSAGE_ROLES = {"tool", "function"}
# Keys that are unambiguously provider-native — they only appear on tool/
# function transcript messages and never on plain user/system prompts.
_OPENAI_NATIVE_UNAMBIGUOUS_KEYS = {"function_call", "tool_call_id", "tool_calls"}
# ``name`` is provider-native on tool/function/assistant messages but is also
# a legitimate label on user/system messages, so it only triggers pass-through
# in combination with one of these roles.
_OPENAI_NAME_NATIVE_ROLES = {"assistant", "function", "tool"}


def is_openai_native_message_dict(msg: Mapping[str, Any]) -> bool:
    """Return whether a dict uses provider-native OpenAI transcript fields.

    Prompt-shaped message dicts are normalized by the adapters. OpenAI-style
    transcript dicts need to keep provider-native roles and correlation fields
    intact for legacy callers replaying tool-call conversations.

    The heuristic is intentionally conservative: ``user`` / ``system`` dicts
    are *not* treated as native even when they carry a ``name`` field, so they
    still flow through the shared ``validate_message_dict`` and
    ``normalize_role`` helpers.  The validating dict path preserves any
    caller-supplied keys other than ``role`` / ``content`` (including ``name``)
    on the resulting message, so this routing choice does not strip extras —
    it just runs them through prompt-shape validation first.
    """
    role = msg.get("role")
    role_lower = role.strip().lower() if isinstance(role, str) else None

    # Roles that only appear on provider-native transcript messages.
    if role_lower in _OPENAI_NATIVE_MESSAGE_ROLES:
        return True
    # Legacy OpenAI tool-call shape: assistant with no textual content.
    if role_lower == "assistant" and msg.get("content") is None:
        return True
    # Unambiguous correlation/structure fields imply a native transcript dict.
    if any(key in msg for key in _OPENAI_NATIVE_UNAMBIGUOUS_KEYS):
        return True
    # ``name`` is native only when paired with a role that legitimately uses
    # it as a provider-native field. On user/system messages it's just a
    # label, so we leave those for the validating dict path.
    if "name" in msg and role_lower in _OPENAI_NAME_NATIVE_ROLES:
        return True
    return False


def classify_message_list_kind(prompt: Sequence[Any]) -> str:
    """Classify a non-empty message list as ``"typed"`` or ``"dict"``.

    A ``"typed"`` list has a :class:`MessageRole` enum on every element's
    ``role`` field; a ``"dict"`` list has plain (string or otherwise non-enum)
    role values. Lists that mix the two shapes raise :class:`ValueError` so
    adapters reject ambiguous inputs up front rather than silently mis-routing
    based on the first element alone.

    Args:
        prompt: A non-empty sequence of message-shaped values.

    Raises:
        ValueError: If ``prompt`` mixes typed ``Message`` entries with raw
            dict entries.
    """
    typed_flags = [
        isinstance(msg.get("role"), MessageRole) if isinstance(msg, Mapping) else False
        for msg in prompt
    ]
    if all(typed_flags):
        return "typed"
    if not any(typed_flags):
        return "dict"
    raise ValueError(
        "Prompt message list mixes typed Message entries (role is a MessageRole "
        "enum) with raw dict entries (role is a string). Use one shape "
        "consistently for the whole list."
    )


def normalize_role(role: Any) -> "MessageRole":
    """Normalize a role value to a :class:`MessageRole`.

    Accepts:
    - A :class:`MessageRole` (returned unchanged).
    - A string matching one of the canonical aliases in :data:`_ROLE_ALIASES`
      (case-insensitive, whitespace-trimmed).

    Raises:
        ValueError: If ``role`` is not a string or ``MessageRole``, or is a
            string that does not match any known alias.  The error message
            lists the valid aliases so adapter callers can show users a
            useful hint.
    """
    if isinstance(role, MessageRole):
        return role
    if not isinstance(role, str):
        raise ValueError(
            f"Role must be a string or MessageRole, got {type(role).__name__}. "
            f"Valid role aliases: {sorted(_ROLE_ALIASES)}."
        )
    normalized = _ROLE_ALIASES.get(role.strip().lower())
    if normalized is None:
        raise ValueError(
            f"Unknown message role: {role!r}. Valid role aliases: {sorted(_ROLE_ALIASES)}."
        )
    return normalized


def validate_message_dict(msg: Any, *, index: int) -> None:
    """Validate an OpenAI-style message dict before adapter consumption.

    Checks:
    - ``msg`` is a mapping.
    - ``role`` is present.
    - ``content`` is present, is not ``None``, and is not an empty string or
      empty list.

    These checks are deliberately shared across adapters so that callers get
    the same error shape regardless of which provider they are targeting.

    Args:
        msg: The message to validate.
        index: Position of the message in the caller's list — included in the
            error message so users can locate the offending entry.

    Raises:
        ValueError: If any of the checks fail.
    """
    if not isinstance(msg, Mapping):
        raise ValueError(f"Message at index {index} must be a mapping, got {type(msg).__name__}.")
    if "role" not in msg:
        raise ValueError(f"Message at index {index} is missing required 'role' field.")
    if "content" not in msg:
        raise ValueError(f"Message at index {index} is missing required 'content' field.")

    content = msg["content"]
    if content is None:
        raise ValueError(f"Message at index {index} has None content.")
    if isinstance(content, str) and content == "":
        raise ValueError(f"Message at index {index} has empty string content.")
    if isinstance(content, list) and len(content) == 0:
        raise ValueError(f"Message at index {index} has empty list content.")


class TextContentPart(TypedDict):
    """Text content part for messages (OpenAI format)."""

    type: Literal["text"]
    text: str


# alias for the content part types
# add more content part types here as we expand to multimodal prompts
ContentPart = TextContentPart


class Message(TypedDict):
    role: MessageRole
    content: Union[str, List[ContentPart]]


# Type alias for prompt formats
PromptLike = Union[str, List[Dict[str, Any]], List[Message]]


def serialize_variable_value(value: Any) -> str:
    """Returns the text that a template variable's value renders as.

    A string renders as is. Any other value renders as JSON, so a dict reaches
    the prompt as `{"key": "value"}` rather than as a Python repr. A value that
    JSON can't represent renders with `str()`.
    """
    if isinstance(value, str):
        # A str subclass would still expose its attributes and methods to
        # pystache, so it becomes a plain string.
        return str.__str__(value)
    try:
        return json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value)


class TemplateFormatter(ABC):
    """Abstract base class for template formatters."""

    @abstractmethod
    def render(self, template: str, variables: Dict[str, Any]) -> str:
        """Render a template with variables.

        Args:
            template (str): The template string to render.
            variables (Dict[str, Any]): The variables to substitute.

        Returns:
            str: The rendered template.
        """
        pass

    @abstractmethod
    def extract_variables(self, template: str) -> List[str]:
        """Extract variable names from a template.

        Args:
            template (str): The template string to analyze.

        Returns:
            List[str]: A list of variable names found in the template.
        """
        pass

    def extract_variables_with_types(
        self, template: str
    ) -> Dict[str, Literal["string", "section"]]:
        """Extract variable names with type info from a template.

        A "string" variable renders as text, and a non-string value is
        JSON-serialized. A "section" variable keeps its value as is, because the
        template reads into it or formats it. The default implementation treats
        all variables as "string".

        Args:
            template (str): The template string to analyze.

        Returns:
            Dict mapping variable names to "string" or "section".
        """
        return {var: "string" for var in self.extract_variables(template)}


def _list_parse_tree_nodes(parsed: Any) -> List[Any]:
    """Returns the top-level nodes of a template that pystache parsed."""
    if isinstance(parsed, list):
        return parsed
    return list(getattr(parsed, "_parse_tree", []))


def _to_mustache_data(value: Any) -> Any:
    """Copies a variable as plain data, so a template only ever sees data.

    pystache reads attributes with `getattr`, calls what it finds, and renders a
    callable's result as a template. Prompt templates can come from a shared
    Phoenix server, so a template must not reach the caller's objects. This
    mirrors `_to_mustache_data` in the phoenix-client template formatters.

    Dicts, namedtuples, lists, tuples, sets, ranges, generators and other
    finite iterables are copied item by item, built-in and numpy scalars keep
    their value and truthiness, and dates, times and UUIDs render as their
    `str()`. Any other object raises `PhoenixTemplateRenderError` rather than
    silently rendering a different prompt than the caller passed in.
    """
    if value is None or type(value) in (str, int, float, bool):
        return value
    # Subclasses such as `StrEnum` would still expose their attributes and
    # methods, so they become their base type.
    if isinstance(value, str):
        return str.__str__(value)
    if isinstance(value, Mapping):
        mapping: Mapping[Any, Any] = value
        return {
            str.__str__(key) if isinstance(key, str) else key: _to_mustache_data(item)
            for key, item in mapping.items()
        }
    if isinstance(value, tuple) and hasattr(value, "_fields") and hasattr(value, "_asdict"):
        return {key: _to_mustache_data(item) for key, item in value._asdict().items()}
    # numpy is only a transitive dependency (through pandas), so its scalars
    # and arrays are recognised by module rather than imported. ``item()``
    # gives the Python scalar, which keeps falsy values falsy.
    if type(value).__module__.split(".")[0] == "numpy":
        if getattr(value, "ndim", 0) > 0:
            return [_to_mustache_data(item) for item in value]
        item = getattr(value, "item", None)
        if callable(item):
            return _to_mustache_data(item())
    if isinstance(value, bool):
        return bool(value)
    if isinstance(value, numbers.Integral):
        return int(value)
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, numbers.Real):
        return float(value)
    if isinstance(value, numbers.Complex):
        return 0 if value == 0 else str(value)
    if isinstance(value, (date, time, UUID)):
        return str(value)
    if isinstance(value, Iterable):
        return [_to_mustache_data(item) for item in value]
    raise PhoenixTemplateRenderError(
        f"Mustache section variables must be plain data (dicts, lists, "
        f"scalars, or iterables of those); got {type(value).__name__!r}. "
        f"Convert it before rendering, for example with a dict or str()."
    )


class MustacheFormatter(TemplateFormatter):
    """Formatter for mustache-style templates using pystache.

    HTML escaping is disabled so that values are rendered as-is.  This is the
    correct behaviour for LLM evaluation prompts, where ``{{var}}`` should
    produce the raw value (e.g. a JSON string) rather than an HTML-escaped
    version (e.g. ``&quot;`` instead of ``"``).
    """

    def __init__(self) -> None:
        # Renderer with HTML escaping disabled — matches the server-side formatter.
        self._renderer = pystache.Renderer(escape=lambda x: x, partials={})

    def render(self, template: str, variables: Dict[str, Any]) -> str:
        """Render a mustache template with variables.

        Args:
            template (str): The mustache template string.
            variables (Dict[str, Any]): The variables to substitute.

        Returns:
            str: The rendered template. Values are **not** HTML-escaped, and a
            non-string value of a "string" variable is JSON-serialized.
            Section values are copied to plain data first, so a template
            cannot read attributes of, or call methods on, the caller's
            objects; an object that is not plain data raises
            ``PhoenixTemplateRenderError``.
        """
        variable_types = self.extract_variables_with_types(template)
        serialized_variables = {
            name: (
                serialize_variable_value(value)
                if variable_types.get(name) == "string"
                else _to_mustache_data(value)
            )
            for name, value in variables.items()
        }
        return self._renderer.render(template, serialized_variables)  # type: ignore

    def extract_variables(self, template: str) -> List[str]:
        """Extract variable names from a mustache template.

        Args:
            template (str): The mustache template string.

        Returns:
            List[str]: A list of unique variable names found in the template.
        """
        # Keep variable extraction aligned with type extraction so dotted paths
        # like {{user.name}} are represented by their root ("user"), which is
        # what callers can provide as an input key.
        return list(self.extract_variables_with_types(template).keys())

    def extract_variables_with_types(
        self, template: str
    ) -> Dict[str, Literal["string", "section"]]:
        """Extract variable names with type info from a mustache template.

        Section variables (``{{#var}}`` / ``{{^var}}``) are typed as ``"section"``
        and accept plain data (list, dict, scalars, iterables of those), which
        is copied before pystache iterates or conditionally renders it; any
        other object raises ``PhoenixTemplateRenderError`` at render time. All
        other variables (``{{var}}``, ``{{{var}}}``) are typed as ``"string"``
        and will be JSON-serialized if they are not already strings. Variables
        inside an inverted section are top-level variables, but variables
        inside a section are read from each item and aren't included.

        When the same variable name appears as both a section and a string node
        (uncommon but valid), ``"section"`` takes precedence.

        Args:
            template: The mustache template string.

        Returns:
            Dict mapping each top-level variable name to ``"string"`` or
            ``"section"``.
        """
        variables: Dict[str, Literal["string", "section"]] = {}
        # An inverted section renders only when its key is empty, against the
        # same context as the rest of the template, so its variables are
        # top-level variables. A section's variables are read from each item.
        pending_parse_trees = [_list_parse_tree_nodes(pystache.parse(template))]
        while pending_parse_trees:
            for node in pending_parse_trees.pop():
                if isinstance(node, (_SectionNode, _InvertedNode)):
                    key = getattr(node, "key", None)
                    if key and isinstance(key, str):
                        root = key if key == "." else key.split(".")[0]
                        variables[root] = "section"
                    if isinstance(node, _InvertedNode):
                        pending_parse_trees.append(_list_parse_tree_nodes(node.parsed_section))
                elif isinstance(node, (_EscapeNode, _LiteralNode)):
                    key = getattr(node, "key", None)
                    if key and isinstance(key, str):
                        root = key if key == "." else key.split(".")[0]
                        # Dotted lookups (e.g. {{user.name}}) require the root
                        # object to remain structured so Mustache can traverse it.
                        if "." in key and key != ".":
                            variables[root] = "section"
                        else:
                            variables.setdefault(root, "string")
        return variables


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


class _FieldStep(NamedTuple):
    is_attribute: bool
    key: Union[str, int]


def _list_field_steps(*, field_name: str, root_name: str) -> List[_FieldStep]:
    """Splits the lookups after a field's variable name the way `str.format` does.

    `.name` is an attribute lookup, and `[key]` is an index lookup whose key is
    an int when it's all digits.
    """
    steps: List[_FieldStep] = []
    position = len(root_name)
    while position < len(field_name):
        match = _FIELD_STEP_PATTERN.match(field_name, position)
        if match is None:
            raise PhoenixTemplateRenderError(
                f"Template field '{field_name}' isn't a valid field name"
            )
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
        KeyError: If the variable the field starts from doesn't exist.
        PhoenixTemplateRenderError: If the field is positional, takes a step
            that isn't allowed, or names a path that doesn't exist.
    """
    if field_name in variables:
        # Variable names can contain dots, so the full name is looked up first.
        return variables[field_name]
    root_name = cast(re.Match[str], _FIELD_ROOT_PATTERN.match(field_name)).group(0)
    if root_name not in variables:
        if not root_name or root_name.isdecimal():
            raise PhoenixTemplateRenderError(
                f"Positional field '{{{field_name}}}' isn't supported in templates. "
                "Use a variable name instead."
            )
        raise KeyError(root_name)
    steps = _list_field_steps(field_name=field_name, root_name=root_name)
    value = variables[root_name]
    if steps and _is_code_or_interpreter_state(value):
        raise PhoenixTemplateRenderError(
            f"Template field '{field_name}' can only read into data values"
        )
    for is_attribute, key in steps:
        if isinstance(key, str) and key.startswith("_"):
            raise PhoenixTemplateRenderError(
                f"Template field '{field_name}' can't read '{key}': names that start "
                "with '_' aren't allowed in templates"
            )
        try:
            if is_attribute and not isinstance(value, Mapping):
                value = getattr(value, str(key))
            else:
                value = value[key]
        except (AttributeError, IndexError, KeyError, TypeError):
            raise PhoenixTemplateRenderError(
                f"Template field '{field_name}' could not be resolved"
            ) from None
        if _is_code_or_interpreter_state(value):
            raise PhoenixTemplateRenderError(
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
            raise PhoenixTemplateRenderError(
                f"Format spec ':{format_spec}' on template field '{field_name}' sets a width "
                f"or precision larger than {_MAX_FORMAT_SPEC_WIDTH}"
            )


def _render_f_string(*, template: str, variables: Mapping[str, Any], nesting_depth: int) -> str:
    """Renders an f-string template the way `str.format` does, with field limits.

    `nesting_depth` is 0 for a template and 1 for a format spec inside it. Errors
    quote fields and specs as written in the template, never a substituted value.
    """
    formatter = Formatter()
    rendered_parts: List[str] = []
    for literal_text, field_name, format_spec, conversion in formatter.parse(template):
        rendered_parts.append(literal_text)
        if field_name is None:
            continue
        if nesting_depth > 1:
            # Same limit as str.format: a format spec can hold fields, but theirs can't.
            raise PhoenixTemplateRenderError(
                f"Template field '{field_name}' is nested too deeply in a format spec"
            )
        value = _resolve_f_string_field(field_name=field_name, variables=variables)
        if conversion is None and not format_spec:
            rendered_parts.append(serialize_variable_value(value))
            continue
        try:
            value = formatter.convert_field(value, conversion)
        except ValueError:
            raise PhoenixTemplateRenderError(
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
        if getattr(type(value), "__format__", None) is object.__format__:
            # Values such as dicts, lists, and None accept no format spec, so the
            # spec applies to the JSON text they render as without one.
            value = serialize_variable_value(value)
        try:
            rendered_parts.append(format(value, rendered_spec))
        except (TypeError, ValueError):
            # The built-in message quotes the rendered spec, which can hold a value.
            raise PhoenixTemplateRenderError(
                f"Format spec ':{format_spec}' isn't supported for the value of template "
                f"field '{field_name}'"
            ) from None
    return "".join(rendered_parts)


class FStringFormatter(TemplateFormatter):
    """Formatter for f-string style templates.

    Fields support attribute and index lookups, such as `{user.name}` and
    `{items[0]}`. Positional fields, names that start with `_`, and lookups
    that reach code or interpreter state raise `PhoenixTemplateRenderError`.

    A field without a format spec or conversion renders a non-string value as
    JSON. A field with one, such as `{score:.2f}`, formats the value as
    `str.format` does, except that a value with no format spec support, such
    as a dict or `None`, is formatted as its JSON text.
    """

    def render(self, template: str, variables: Dict[str, Any]) -> str:
        """Render an f-string template with variables.

        Args:
            template (str): The f-string template.
            variables (Dict[str, Any]): The variables to substitute.

        Returns:
            str: The rendered template.

        Raises:
            KeyError: If a field names a variable that doesn't exist.
            PhoenixTemplateRenderError: If a field, conversion, or format spec
                isn't allowed, or a format spec sets a width or precision above
                1,000.
        """
        return _render_f_string(template=template, variables=variables, nesting_depth=0)

    def extract_variables(self, template: str) -> List[str]:
        """Extract variable names from template using Python's string formatter.

        Args:
            template (str): The f-string template to analyze.

        Returns:
            List[str]: A list of unique variable names found in the template.
        """
        formatter = Formatter()
        field_names = []

        for _, field_name, _, _ in formatter.parse(template):
            if field_name is not None and field_name not in field_names:
                field_names.append(field_name)

        return field_names

    def extract_variables_with_types(
        self, template: str
    ) -> Dict[str, Literal["string", "section"]]:
        """Extract variable names with type info from an f-string template.

        A variable with a format spec or a conversion, such as `{score:.2f}` or
        `{doc!r}`, is typed as "section" so that it keeps its value for the spec
        or conversion to format. All other variables are typed as "string".

        Args:
            template (str): The f-string template to analyze.

        Returns:
            Dict mapping each variable name to "string" or "section".
        """
        variable_types: Dict[str, Literal["string", "section"]] = {}
        for _, field_name, format_spec, conversion in Formatter().parse(template):
            if field_name is None:
                continue
            if format_spec or conversion:
                variable_types[field_name] = "section"
            else:
                variable_types.setdefault(field_name, "string")
        return variable_types


# Matches a `str.format` replacement field: a name, `.attr` and `[index]`
# lookups, a conversion, and a standard format spec. Names accept anything
# `str.format` accepts, such as `{user-name}`, except quotes and commas, which
# keep JSON such as `{"key": "value"}` from matching.
_DETECTABLE_F_STRING_FIELD_PATTERN = re.compile(
    r"(?P<name>[^.\[\]!:'\",{}]+)"
    r"(?:\.[^.\[\]!:'\",{}]+|\[[^\[\]{}]+\])*"
    r"(?:![rsa])?"
    r"(?::(?:.?[<>=^])?[-+ ]?z?#?0?\d*[,_]?(?:\.\d+)?[bcdeEfFgGnosxX%]?)?"
)


def _is_literal_field_name(name: str) -> bool:
    """Checks whether a field name reads as a number or a Python constant."""
    if name in ("True", "False", "None"):
        return True
    try:
        float(name)
    except ValueError:
        return False
    return True


def detect_template_format(template: str) -> TemplateFormat:
    """Detect whether a template uses mustache ({{variable}}) or f-string ({variable}) format.

    A single-brace field counts as an f-string variable when it's a valid
    replacement field, such as `{user.name}`, `{items[0]}`, or `{score:.2f}`.
    JSON objects such as `{"key": "value"}` don't count.

    **Note**: Escaped JSON in f-strings ({{...}}) looks identical to mustache variables.
    Use explicit template_format parameter for ambiguous cases.

    Args:
        template (str): The template string to analyze.

    Returns:
        TemplateFormat: The detected template format (MUSTACHE or F_STRING).
    """
    mustache_pattern = r"\{\{\s*([^}]+)\s*\}\}"
    fstring_pattern = r"\{([^}]+)\}"

    mustache_matches = re.findall(mustache_pattern, template)
    fstring_matches = re.findall(fstring_pattern, template)

    clear_mustache_vars = []
    potential_escaped_json = []

    for match in mustache_matches:
        content = match.strip()
        if any(char in content for char in ['"', "'", ":", ",", "[", "]"]):
            potential_escaped_json.append(content)
        else:
            clear_mustache_vars.append(content)

    clear_fstring_vars = []
    for match in fstring_matches:
        content = match.strip()

        field_match = _DETECTABLE_F_STRING_FIELD_PATTERN.fullmatch(content)
        if field_match is None or _is_literal_field_name(field_match.group("name")):
            continue

        clear_fstring_vars.append(content)

    if clear_mustache_vars and not clear_fstring_vars:
        return TemplateFormat.MUSTACHE

    if clear_fstring_vars and not clear_mustache_vars:
        return TemplateFormat.F_STRING

    if clear_mustache_vars and clear_fstring_vars:
        return TemplateFormat.MUSTACHE

    if potential_escaped_json and clear_fstring_vars:
        return TemplateFormat.F_STRING

    if clear_mustache_vars and potential_escaped_json:
        return TemplateFormat.MUSTACHE

    if potential_escaped_json:
        return TemplateFormat.MUSTACHE

    return TemplateFormat.MUSTACHE


class FormatterFactory:
    _formatters = {
        TemplateFormat.MUSTACHE: MustacheFormatter,
        TemplateFormat.F_STRING: FStringFormatter,
    }

    @classmethod
    def create(cls, format_type: TemplateFormat) -> TemplateFormatter:
        formatter_class = cls._formatters.get(format_type)
        if not formatter_class:
            raise ValueError(f"Unsupported template format: {format_type}")
        return formatter_class()

    @classmethod
    def auto_detect_and_create(cls, template: str) -> TemplateFormatter:
        format_type = detect_template_format(template)
        return cls.create(format_type)


class ContentPartTemplate(ABC):
    """Abstract base class for content part templates.

    Each content type (text, image, etc.) has its own template subclass
    that knows how to extract variables and render to the appropriate ContentPart format.
    """

    type: str
    format: TemplateFormat
    _formatter: TemplateFormatter

    @abstractmethod
    def variables(self) -> List[str]:
        """Extract variable names from this content part template.

        Returns:
            List[str]: A list of variable names found in the template.
        """
        pass

    @abstractmethod
    def variable_types(self) -> Dict[str, Literal["string", "section"]]:
        """Extract variable names with type info from this content part template.

        Returns:
            Dict mapping variable names to ``"string"`` or ``"section"``.
        """
        pass

    @abstractmethod
    def render(self, variables: Dict[str, Any]) -> ContentPart:
        """Render this template to a concrete ContentPart.

        Args:
            variables: The variables to substitute into the template.

        Returns:
            ContentPart: The rendered content part (e.g., TextContentPart).
        """
        pass


class TextContentPartTemplate(ContentPartTemplate):
    """Template for text content parts."""

    def __init__(
        self,
        text: str,
        format: Optional[TemplateFormat] = None,
    ):
        """Initialize a text content part template.

        Args:
            text: The template text string.
            format: Optional format specification. If None, will be auto-detected.
        """
        self.type = "text"
        self.text = text

        if format is None:
            self.format = detect_template_format(text)
            self._formatter = FormatterFactory.auto_detect_and_create(text)
        else:
            self.format = format
            self._formatter = FormatterFactory.create(format)

    def variables(self) -> List[str]:
        """Extract variables from the text template."""
        return self._formatter.extract_variables(self.text)

    def variable_types(self) -> Dict[str, Literal["string", "section"]]:
        """Extract variables with type info from the text template.

        Returns:
            Dict mapping variable names to ``"string"`` or ``"section"``.
        """
        return self._formatter.extract_variables_with_types(self.text)

    def render(self, variables: Dict[str, Any]) -> TextContentPart:
        """Render the text template to a TextContentPart."""
        rendered_text = self._formatter.render(self.text, variables)
        return TextContentPart(type="text", text=rendered_text)


# class ImageUrlContentPartTemplate(ContentPartTemplate):
#     """Template for image URL content parts.

#     Note: Currently treats image_url as static (no variable substitution).
#     Future enhancement could support templating in URL strings.
#     """

#     def __init__(
#         self,
#         image_url: Dict[str, Any],
#         format: Optional[TemplateFormat] = None,
#     ):
#         """Initialize an image URL content part template.

#         Args:
#             image_url: The image URL data (e.g., {"url": "..."}).
#             format: Optional format specification.
#         """
#         self.type = "image_url"
#         self.image_url = image_url
#         self.format = format or TemplateFormat.MUSTACHE

#     def variables(self) -> List[str]:
#         """Extract variables from the image URL.

#         Returns:
#             Empty list (no variable substitution in images yet).
#         """
#         raise NotImplementedError("Image URL content parts are not supported yet.")

#     def render(self, variables: Dict[str, Any]) -> ImageUrlContentPart:
#         """Render the image URL template to an ImageUrlContentPart."""
#         raise NotImplementedError("Image URL content parts are not supported yet.")


def create_content_part_template(
    content_part: Dict[str, Any],
    format: Optional[TemplateFormat] = None,
) -> ContentPartTemplate:
    """Factory function to create appropriate ContentPartTemplate from a dict.

    Args:
        content_part: Dictionary with 'type' key and type-specific content.
        format: Optional format specification for templating.

    Returns:
        ContentPartTemplate: Appropriate subclass instance.

    Raises:
        ValueError: If content type is unsupported or required fields are missing.

    Examples:
        >>> create_content_part_template({"type": "text", "text": "Hello {{name}}"})
        TextContentPartTemplate(...)

        >>> create_content_part_template({"type": "image_url", "image_url": {"url": "..."}})
        ImageUrlContentPartTemplate(...)
    """
    if "type" not in content_part:
        raise ValueError("Content part must have a 'type' field")

    content_type = content_part["type"]

    if content_type == "text":
        # Support both 'text' and 'content' keys for flexibility
        text = content_part.get("text") or content_part.get("content")
        if not text:
            raise ValueError("Text content part must have 'text' or 'content' field")
        return TextContentPartTemplate(text=text, format=format)

    # elif content_type == "image_url":
    #     image_url = content_part.get("image_url")
    #     if not image_url:
    #         raise ValueError("Image content part must have 'image_url' field")
    #     return ImageUrlContentPartTemplate(image_url=image_url, format=format)

    else:
        raise ValueError(f"Unsupported content type: {content_type}")


class MessageTemplate:
    """Template for a single message with role and content.

    Handles both simple string content and structured content parts (text, image, etc.).
    Supports variable extraction and rendering across all content parts.
    """

    def __init__(
        self,
        role: Union[MessageRole, str],
        content: Union[str, List[Dict[str, Any]]],
        format: Optional[TemplateFormat] = None,
    ):
        """Initialize a message template.

        Args:
            role: The role of the message. Accepts a ``MessageRole`` or any of
                the canonical string aliases (``user``/``human``,
                ``assistant``/``ai``/``model``, ``system``/``developer``).
            content: Either a string or a list of content part dictionaries.
            format: Optional format specification for templating.

        Raises:
            ValueError: If role is invalid or content is empty.
            TypeError: If content is not str or list.
        """
        # Normalize the role through the shared alias table so a message list
        # accepts the same spellings the adapters do ("human", "ai", "model",
        # "developer") rather than only the three enum values.
        self.role = normalize_role(role)

        self._format = format
        self._original_content = content  # Store original for content property

        # Handle string content
        if isinstance(content, str):
            if not content:
                raise ValueError("Content cannot be empty")
            # gets converted back to string in render step
            self._content_templates: List[ContentPartTemplate] = [
                TextContentPartTemplate(text=content, format=format)
            ]
            self._is_string_content = True

        # Handle list of content parts
        elif isinstance(content, list):
            if not content:
                raise ValueError("Content list cannot be empty")

            self._content_templates = [
                create_content_part_template(part, format) for part in content
            ]
            self._is_string_content = False

        else:
            raise TypeError(f"Content must be str or list, got {type(content).__name__}")

    @property
    def content(self) -> Union[str, List[Dict[str, Any]]]:
        """Get the original content in its input format.

        Returns:
            The content as originally provided (str or List[Dict]).
        """
        return self._original_content

    def variables(self) -> List[str]:
        """Extract all variables from the message content.

        Returns:
            List[str]: Unique list of variable names found across all content parts.
        """
        variables_set: set[str] = set()
        for template in self._content_templates:
            variables_set.update(template.variables())
        return list(variables_set)

    def variable_types(self) -> Dict[str, Literal["string", "section"]]:
        """Extract variable types across all content parts in this message.

        Merges types from every content part, with ``"section"`` taking
        precedence over ``"string"`` when the same variable name appears in
        multiple parts.

        Returns:
            Dict mapping variable names to ``"string"`` or ``"section"``.
        """
        merged: Dict[str, Literal["string", "section"]] = {}
        for template in self._content_templates:
            for var, var_type in template.variable_types().items():
                if var_type == "section" or var not in merged:
                    merged[var] = var_type
        return merged

    def render(self, variables: Dict[str, Any]) -> Message:
        """Render the message template with the given variables.

        Args:
            variables: The variables to substitute into the template.

        Returns:
            Message: A rendered message TypedDict with role and content.
            Content will be a string if the original input was a string,
            or a list of ContentPart if the original input was a list.
        """
        # For simple string content, return as string
        if self._is_string_content:
            rendered_part = self._content_templates[0].render(variables)
            return Message(role=self.role, content=rendered_part["text"])

        # For multiple content parts, return as list
        rendered_parts: List[ContentPart] = [
            template.render(variables) for template in self._content_templates
        ]
        return Message(role=self.role, content=rendered_parts)


class Template:
    """
    Template for rendering prompts with mustache ({{variable}}) or f-string ({variable}) formats.

    Supports auto-detection of template format and handles JSON content correctly.

    .. deprecated::
        Template is deprecated. Use PromptTemplate instead, which supports both string
        templates and message lists (OpenAI-style format).
    """

    def __init__(
        self,
        *,
        template: str,
        template_format: Optional[TemplateFormat] = None,
    ):
        """Initialize a Template instance.

        Args:
            template (str): The template string to use.
            template_format (Optional[TemplateFormat]): The format of the template. If None,
                the format will be auto-detected.

        Raises:
            ValueError: If the template is empty.
        """
        warnings.warn(
            "Template is deprecated and will be removed in a future version. "
            "Use PromptTemplate instead, which supports both string templates and "
            "message lists (OpenAI-style format).",
            DeprecationWarning,
            stacklevel=2,
        )
        if not template:
            raise ValueError("Template cannot be empty")
        self.template = template

        if template_format is None:
            self.template_format = detect_template_format(template)
            self._formatter = FormatterFactory.auto_detect_and_create(template)
        else:
            self.template_format = template_format
            self._formatter = FormatterFactory.create(self.template_format)

        self._variables = self._formatter.extract_variables(self.template)

    @property
    def variables(self) -> List[str]:
        """Get the list of variables used in the template.

        Returns:
            List[str]: A list of variable names found in the template.
        """
        return self._variables

    def render(self, variables: Dict[str, Any], tracer: Optional[Tracer] = None) -> str:
        """Render the template with the given variables.

        Args:
            variables (Dict[str, Any]): The variables to substitute into the template.
            tracer (Optional[Tracer]): Optional tracer for tracing operations.

        Returns:
            str: The rendered template.

        Raises:
            TypeError: If variables is not a dictionary.
        """
        if not isinstance(variables, dict):  # pyright: ignore
            raise TypeError(f"Variables must be a dictionary, got {type(variables)}")
        return dedent(self._formatter.render(self.template, variables))


class PromptTemplate:
    """
    Unified template class for rendering prompts with either string or message list format.

    Supports:
    - String templates with mustache ({{variable}}) or f-string ({variable}) formats
    - OpenAI-style message lists with role and content fields
    - Structured content parts (text, image_url, etc.) within messages

    Format detection is delegated to individual content parts, allowing mixed formats
    within a single template (e.g., one message with mustache, another with f-string).
    """

    _template: PromptLike
    _messages: List[MessageTemplate]
    _is_string: bool
    _variables: List[str]
    _variable_types: Dict[str, Literal["string", "section"]]
    template_format: Optional[TemplateFormat]

    def __init__(
        self,
        *,
        template: Union[PromptLike, "PromptTemplate", Template],
        template_format: Optional[TemplateFormat] = None,
    ):
        """Initialize a PromptTemplate instance.

        Args:
            template: Either a string template, a list of message dicts with role and content,
                a Template instance, or another PromptTemplate instance (which will be copied).
            template_format: Optional format specification (F_STRING or MUSTACHE).
                If None, format will be auto-detected by each content part independently.
                If specified, forces all content parts to use the same format.
                When copying from another PromptTemplate, this overrides the original format.

        Raises:
            ValueError: If the template is empty or messages are invalid.
            TypeError: If template is not a valid type.
        """
        # Handle PromptTemplate instances by copying their internal state, or by
        # rebuilding from the raw template when a format override is provided
        if isinstance(template, PromptTemplate):
            if template_format is None:
                self._template = template._template
                self._messages = template._messages
                self._is_string = template._is_string
                self._variables = template._variables
                self._variable_types = template._variable_types
                self.template_format = template.template_format
                return
            template = template._template

        self.template_format = template_format

        if isinstance(template, Template):
            self._template = template.template
            self._variables = template.variables
            self._messages = [
                MessageTemplate(
                    role=MessageRole.USER,
                    content=template.template,
                    format=template.template_format,
                )
            ]
            self._is_string = True
        elif isinstance(template, str):
            if not template:
                raise ValueError("Template cannot be empty")
            self._is_string = True
            self._template = template

            # Create a single user message template - it will handle format detection
            self._messages = [
                MessageTemplate(role=MessageRole.USER, content=template, format=template_format)
            ]

            # Extract variables from the MessageTemplate
            self._variables = self._messages[0].variables()

        elif isinstance(template, list):
            if not template:
                raise ValueError("Template list cannot be empty")

            self._is_string = False
            self._template = template

            # Validate and create MessageTemplate instances
            self._messages = []
            for i, msg in enumerate(template):
                if not isinstance(msg, dict):
                    raise TypeError(f"Message {i} must be a dict, got {type(msg)}")
                if "role" not in msg:
                    raise ValueError(f"Message {i} must have a 'role' field")
                if "content" not in msg:
                    raise ValueError(f"Message {i} must have a 'content' field")

                self._messages.append(
                    MessageTemplate(
                        role=msg["role"], content=msg["content"], format=template_format
                    )
                )

            # Extract variables from all messages
            variables_set: set[str] = set()
            for msg_template in self._messages:
                variables_set.update(msg_template.variables())
            self._variables = list(variables_set)

        else:
            raise TypeError(f"Template must be str or list, got {type(template)}")

        # Cache variable type info (section vs string) from the message templates.
        merged: Dict[str, Literal["string", "section"]] = {}
        for msg_template in self._messages:
            for var, var_type in msg_template.variable_types().items():
                if var_type == "section" or var not in merged:
                    merged[var] = var_type
        self._variable_types = merged

    @property
    def template(self) -> PromptLike:
        """Get the raw template.

        Returns:
            The template in its original format (str or List[Dict]).
        """
        return self._template

    @property
    def variables(self) -> List[str]:
        """Get the list of variables used in the template.

        Returns:
            List[str]: A list of variable names found in the template.
        """
        return self._variables

    @property
    def variable_types(self) -> Dict[str, Literal["string", "section"]]:
        """Get the type classification for each template variable.

        Section variables (``{{#var}}``, ``{{^var}}``) are classified as
        ``"section"`` and accept any Python value (list, dict, bool, etc.) so
        pystache can iterate or conditionally render them. The roots of dotted
        Mustache lookups (``{{user.name}}``) and f-string variables with a format
        spec (``{score:.2f}``) are also ``"section"``, so they keep their value.
        All other variables are classified as ``"string"`` and will be
        JSON-serialised when a non-string value is supplied.

        When the same variable appears in multiple messages or content parts,
        ``"section"`` takes precedence over ``"string"``.

        Returns:
            Dict mapping each variable name to ``"string"`` or ``"section"``.
        """
        return self._variable_types

    def render(self, variables: Dict[str, Any], tracer: Optional[Tracer] = None) -> List[Message]:
        """Render the template with the given variables.

        Args:
            variables: The variables to substitute into the template.
            tracer: Optional tracer for tracing operations.

        Returns:
            List of rendered Message TypedDicts. String templates are converted
            to a single user message.

        Raises:
            TypeError: If variables is not a dictionary.
        """
        if not isinstance(variables, dict):  # pyright: ignore
            raise TypeError(f"Variables must be a dictionary, got {type(variables)}")

        # Render all messages using MessageTemplate instances
        rendered_messages: List[Message] = []
        for msg_template in self._messages:
            rendered_msg = msg_template.render(variables)
            # Apply dedent to string content
            if isinstance(rendered_msg["content"], str):
                rendered_msg = Message(
                    role=rendered_msg["role"], content=dedent(rendered_msg["content"])
                )
            rendered_messages.append(rendered_msg)
        return rendered_messages


class PromptVersionDumpable(Protocol):
    def _dumps(self) -> Mapping[str, Any]: ...


PromptVersionInput = Union[Mapping[str, Any], PromptVersionDumpable]

# Kept for backward compatibility with callers that import this symbol.
# The canonical alias table now lives in ``_ROLE_ALIASES`` above and is used
# by both adapter dict paths and the prompt-version converter below.
_PROMPT_VERSION_ROLE_MAP = {alias: role.value for alias, role in _ROLE_ALIASES.items()}


def phoenix_prompt_to_prompt_template(prompt_version: PromptVersionInput) -> PromptTemplate:
    """
    Convert a Phoenix prompt version payload (or `PromptVersion` object) into a PromptTemplate.

    Supported input formats:
    - Mapping with PromptVersionData-like shape
    - Objects that implement `_dumps()` and return PromptVersionData-like mappings

    Raises:
        TypeError: If the prompt_version input cannot be coerced to a mapping.
        PhoenixTemplateMappingError: If template content cannot be represented by PromptTemplate.
    """
    data = _coerce_prompt_version_data(prompt_version)
    template_format = _to_template_format(data.get("template_format"))

    template = data.get("template")
    if not isinstance(template, Mapping):
        raise PhoenixTemplateMappingError("Prompt version template must be a mapping.")

    template_type = template.get("type")
    declared_template_type = data.get("template_type")

    if template_type == "string":
        if declared_template_type not in (None, "STR"):
            raise PhoenixTemplateMappingError(
                "Template type mismatch: template.type='string' but "
                f"template_type={declared_template_type!r}."
            )
        raw_template = template.get("template")
        if not isinstance(raw_template, str):
            raise PhoenixTemplateMappingError(
                "String template payload must include a string 'template' field."
            )
        return PromptTemplate(template=raw_template, template_format=template_format)

    if template_type == "chat":
        if declared_template_type not in (None, "CHAT"):
            raise PhoenixTemplateMappingError(
                "Template type mismatch: template.type='chat' but "
                f"template_type={declared_template_type!r}."
            )
        raw_messages = template.get("messages")
        if not (
            isinstance(raw_messages, Sequence)
            and not isinstance(raw_messages, (str, bytes, bytearray))
        ):
            raise PhoenixTemplateMappingError(
                "Chat template payload must include a sequence 'messages' field."
            )
        converted_messages = [
            _convert_prompt_version_message(message, i) for i, message in enumerate(raw_messages)
        ]
        return PromptTemplate(template=converted_messages, template_format=template_format)

    raise PhoenixTemplateMappingError(f"Unsupported prompt template type: {template_type!r}.")


def _coerce_prompt_version_data(prompt_version: PromptVersionInput) -> Mapping[str, Any]:
    if isinstance(prompt_version, Mapping):
        return prompt_version

    dumps = getattr(prompt_version, "_dumps", None)
    if callable(dumps):
        data = dumps()
        if isinstance(data, Mapping):
            return data
        raise TypeError(f"Expected _dumps() to return a mapping, got {type(data).__name__}.")

    raise TypeError("prompt_version must be a mapping or an object implementing _dumps().")


def _to_template_format(template_format: Any) -> Optional[TemplateFormat]:
    if template_format is None or template_format == "NONE":
        return None
    if template_format == "MUSTACHE":
        return TemplateFormat.MUSTACHE
    if template_format == "F_STRING":
        return TemplateFormat.F_STRING
    raise PhoenixTemplateMappingError(f"Unsupported prompt template format: {template_format!r}.")


def _convert_prompt_version_message(message: Any, index: int) -> dict[str, Any]:
    if not isinstance(message, Mapping):
        raise PhoenixTemplateMappingError(
            f"Message at index {index} must be a mapping, got {type(message).__name__}."
        )
    role = _normalize_prompt_version_role(message.get("role"), index=index)
    content = _convert_prompt_version_content(message.get("content"), index=index)
    return {"role": role, "content": content}


def _normalize_prompt_version_role(role: Any, *, index: int) -> str:
    # Delegate to the shared ``normalize_role`` helper so Phoenix prompt
    # versions and adapter dict paths stay in sync, but preserve the existing
    # ``PhoenixTemplateMappingError`` wrapping that downstream callers rely on.
    if not isinstance(role, str):
        raise PhoenixTemplateMappingError(
            f"Message role at index {index} must be a string, got {type(role).__name__}."
        )
    try:
        normalized = normalize_role(role)
    except ValueError as exc:
        raise PhoenixTemplateMappingError(
            f"Unsupported message role at index {index}: {role!r}."
        ) from exc
    return normalized.value


def _convert_prompt_version_content(content: Any, *, index: int) -> Any:
    if isinstance(content, str):
        return content
    if not isinstance(content, Sequence):
        raise PhoenixTemplateMappingError(
            f"Message content at index {index} must be a string or sequence."
        )

    parts: list[dict[str, str]] = []
    for part_index, part in enumerate(content):
        if not isinstance(part, Mapping):
            raise PhoenixTemplateMappingError(
                f"Message content part at message index {index}, part index {part_index} "
                "must be a mapping."
            )
        part_type = part.get("type")
        if part_type != "text":
            raise PhoenixTemplateMappingError(
                f"Unsupported content part type at message index {index}, part index {part_index}: "
                f"{part_type!r}. Only 'text' is supported."
            )
        text = part.get("text")
        if not isinstance(text, str):
            raise PhoenixTemplateMappingError(
                f"Text content part at message index {index}, part index {part_index} must "
                "include a string 'text' field."
            )
        parts.append({"type": "text", "text": text})
    return parts
