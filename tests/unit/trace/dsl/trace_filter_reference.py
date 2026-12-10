"""Independent executable semantics for the trace filter DSL."""

import ast
import operator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from itertools import product
from typing import Any, Callable, Iterator, Mapping, Optional, Sequence, Union


class _Missing:
    def __repr__(self) -> str:
        return "MISSING"


MISSING = _Missing()


@dataclass(frozen=True)
class ReferenceAnnotation:
    name: str
    label: Optional[str] = None
    score: Optional[float] = None
    identifier: str = ""


@dataclass(frozen=True)
class ReferenceCostDetail:
    token_type: str
    is_prompt: bool
    cost: Optional[float] = None
    tokens: Optional[float] = None
    cost_per_token: Optional[float] = None


@dataclass(frozen=True)
class ReferenceSpanCost:
    prompt_cost: Optional[float] = None
    completion_cost: Optional[float] = None
    details: tuple[ReferenceCostDetail, ...] = ()

    @property
    def total_cost(self) -> Optional[float]:
        if self.prompt_cost is None and self.completion_cost is None:
            return None
        return (self.prompt_cost or 0.0) + (self.completion_cost or 0.0)

    # The `span_costs` token columns, as `SpanCost.append_detail` leaves them at ingestion: each
    # side is the sum of its details' tokens, and stays null when no detail on that side carries
    # any (a detail with null or zero tokens adds nothing). The seeder writes these values.
    @property
    def prompt_tokens(self) -> Optional[float]:
        return self._side_tokens(is_prompt=True)

    @property
    def completion_tokens(self) -> Optional[float]:
        return self._side_tokens(is_prompt=False)

    @property
    def total_tokens(self) -> Optional[float]:
        if self.prompt_tokens is None and self.completion_tokens is None:
            return None
        return (self.prompt_tokens or 0.0) + (self.completion_tokens or 0.0)

    def _side_tokens(self, is_prompt: bool) -> Optional[float]:
        tokens = [
            detail.tokens
            for detail in self.details
            if detail.is_prompt is is_prompt and detail.tokens
        ]
        return sum(tokens) if tokens else None


def token_cost(prompt: Optional[int] = None, completion: Optional[int] = None) -> ReferenceSpanCost:
    """The unpriced `span_costs` row ingestion writes for a span with token counts: the tokens,
    and no cost."""
    details = []
    if prompt is not None:
        details.append(ReferenceCostDetail("input", True, tokens=float(prompt)))
    if completion is not None:
        details.append(ReferenceCostDetail("output", False, tokens=float(completion)))
    return ReferenceSpanCost(details=tuple(details))


@dataclass(frozen=True)
class ReferenceSpan:
    name: str
    span_kind: str = "LLM"
    status_code: str = "OK"
    latency_ms: float = 100.0
    # The `spans` token columns. Only the per-span element fields read them; the trace's token
    # aggregates read the span's cost.
    llm_token_count_prompt: Optional[int] = None
    llm_token_count_completion: Optional[int] = None
    annotations: tuple[ReferenceAnnotation, ...] = ()
    cost: Optional[ReferenceSpanCost] = None
    attributes: Optional[Mapping[str, Any]] = None
    # None for a root, "root" for a child of the trace's root, "missing-parent" for an orphan,
    # or the name of an earlier span in the trace.
    parent: Optional[str] = None

    @property
    def parent_id(self) -> Optional[str]:
        return self.parent

    @property
    def llm_token_count_total(self) -> int:
        return (self.llm_token_count_prompt or 0) + (self.llm_token_count_completion or 0)


@dataclass(frozen=True)
class ReferenceTrace:
    trace_id: str
    start_time: datetime
    end_time: datetime
    spans: tuple[ReferenceSpan, ...] = ()
    annotations: tuple[ReferenceAnnotation, ...] = ()

    @property
    def latency_ms(self) -> float:
        return (self.end_time - self.start_time).total_seconds() * 1000

    @property
    def root_span(self) -> Optional[ReferenceSpan]:
        span_names = {span.name for span in self.spans}
        return next(
            (
                span
                for span in self.spans
                if span.parent is None or (span.parent != "root" and span.parent not in span_names)
            ),
            None,
        )

    @property
    def root_span_attributes(self) -> Mapping[str, Any]:
        root = self.root_span
        return (root.attributes or {}) if root is not None else {}

    @property
    def input(self) -> Any:
        return self._root_span_value(("input", "value"))

    @property
    def output(self) -> Any:
        return self._root_span_value(("output", "value"))

    def _root_span_value(self, path: tuple[str, ...]) -> Any:
        for candidate_path in _wire_key_candidate_paths(path):
            value = _traverse(self.root_span_attributes, candidate_path)
            if value is not MISSING:
                return value
        return MISSING

    @property
    def num_spans(self) -> int:
        return len(self.spans)

    @property
    def error_count(self) -> int:
        return sum(1 for span in self.spans if span.status_code.upper() == "ERROR")

    # The token and cost aggregates sum the trace's counted span costs. The `spans` token
    # columns play no part: a span with token columns and no cost adds nothing.
    @property
    def token_count_prompt(self) -> int:
        return int(sum(cost.prompt_tokens or 0.0 for cost in self.counted_span_costs))

    @property
    def token_count_completion(self) -> int:
        return int(sum(cost.completion_tokens or 0.0 for cost in self.counted_span_costs))

    @property
    def token_count_total(self) -> int:
        return int(sum(cost.total_tokens or 0.0 for cost in self.counted_span_costs))

    @property
    def prompt_cost(self) -> float:
        return sum(cost.prompt_cost or 0.0 for cost in self.counted_span_costs)

    @property
    def completion_cost(self) -> float:
        return sum(cost.completion_cost or 0.0 for cost in self.counted_span_costs)

    @property
    def total_cost(self) -> float:
        return sum(cost.total_cost or 0.0 for cost in self.counted_span_costs)

    @property
    def tool_span_count(self) -> int:
        return self._span_kind_count("TOOL")

    @property
    def llm_span_count(self) -> int:
        return self._span_kind_count("LLM")

    @property
    def span_costs(self) -> tuple[ReferenceSpanCost, ...]:
        return tuple(span.cost for span in self.spans if span.cost is not None)

    @property
    def counted_span_costs(self) -> tuple[ReferenceSpanCost, ...]:
        """The costs the aggregates sum: every span's cost, whatever the span's kind, except a
        wrapper's. `span_costs` (every cost) is what the detail iterables read."""
        return tuple(
            span.cost
            for span in self.spans
            if span.cost is not None and not self._wraps_same_kind_cost(span)
        )

    def _wraps_same_kind_cost(self, span: ReferenceSpan) -> bool:
        """Whether a direct child has a cost and exactly the span's kind, as stored (`llm` is
        not `LLM`). A deeper descendant, or a child with no cost, doesn't make a wrapper."""
        return any(
            child.cost is not None and child.span_kind == span.span_kind
            for child in self.children(span)
        )

    def _span_kind_count(self, span_kind: str) -> int:
        return sum(1 for span in self.spans if span.span_kind.upper() == span_kind)

    def annotations_named(self, name: str) -> tuple[ReferenceAnnotation, ...]:
        return tuple(annotation for annotation in self.annotations if annotation.name == name)

    def parent_span(self, span: ReferenceSpan) -> Optional[ReferenceSpan]:
        if span.parent is None or span.parent == "missing-parent":
            return None
        if span.parent == "root":
            return self.root_span
        return next((candidate for candidate in self.spans if candidate.name == span.parent), None)

    def children(self, span: ReferenceSpan) -> tuple[ReferenceSpan, ...]:
        return tuple(candidate for candidate in self.spans if self.parent_span(candidate) is span)

    def siblings(self, span: ReferenceSpan) -> tuple[ReferenceSpan, ...]:
        parent = self.parent_span(span)
        if parent is None:
            return ()
        return tuple(candidate for candidate in self.children(parent) if candidate is not span)

    def start_time_for(self, span: ReferenceSpan) -> datetime:
        return self.start_time + timedelta(milliseconds=self.spans.index(span))

    def end_time_for(self, span: ReferenceSpan) -> datetime:
        return self.start_time_for(span) + timedelta(milliseconds=span.latency_ms)

    def cumulative_error_count(self, span: ReferenceSpan) -> int:
        return int(span.status_code.upper() == "ERROR") + sum(
            self.cumulative_error_count(child) for child in self.children(span)
        )

    def cumulative_token_count(self, span: ReferenceSpan, side: str) -> int:
        own = (
            getattr(span, f"llm_token_count_{side}") or 0 if span.span_kind.upper() == "LLM" else 0
        )
        return own + sum(self.cumulative_token_count(child, side) for child in self.children(span))


_FLAT_NAMES = frozenset(
    {
        "trace_id",
        "start_time",
        "end_time",
        "latency_ms",
        "num_spans",
        "error_count",
        "token_count_prompt",
        "token_count_completion",
        "token_count_total",
        "prompt_cost",
        "completion_cost",
        "total_cost",
        "tool_span_count",
        "llm_span_count",
        "input",
        "output",
    }
)

_ITERABLES: Mapping[str, Callable[[ReferenceTrace], tuple[Any, ...]]] = {
    "spans": lambda trace: trace.spans,
    "trace_annotations": lambda trace: trace.annotations,
    "span_annotations": lambda trace: tuple(
        annotation for span in trace.spans for annotation in span.annotations
    ),
    "span_cost_details": lambda trace: tuple(
        detail for cost in trace.span_costs for detail in cost.details
    ),
}

_ELEMENT_FIELDS: Mapping[str, frozenset[str]] = {
    "spans": frozenset(
        {
            "name",
            "parent_id",
            "span_kind",
            "status_code",
            "start_time",
            "end_time",
            "latency_ms",
            "llm_token_count_prompt",
            "llm_token_count_completion",
            "llm_token_count_total",
        }
    ),
    "trace_annotations": frozenset({"name", "label", "score", "identifier"}),
    "span_annotations": frozenset({"name", "label", "score", "identifier"}),
    "span_cost_details": frozenset({"token_type", "is_prompt", "cost", "tokens", "cost_per_token"}),
}

_UPPERCASE_FIELDS = frozenset({"span_kind", "status_code"})
_DATETIME_FIELDS = frozenset({"start_time", "end_time"})
_QUANTIFIERS = frozenset({"any", "all"})
_REDUCERS = frozenset({"len", "max", "min", "sum"})
_CASTS = frozenset({"str", "float"})

_COMPARATORS: Mapping[type, Callable[[Any, Any], bool]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Is: operator.eq,
    ast.IsNot: operator.ne,
}

_ARITHMETIC: Mapping[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}

_Scope = Mapping[str, tuple[str, Any]]


def matches(condition: str, trace: ReferenceTrace) -> bool:
    tree = ast.parse(condition, mode="eval").body
    _validate_grammar(tree)
    names = sorted(_annotation_names(tree))
    candidates = [trace.annotations_named(name) or (None,) for name in names]
    return any(
        _Evaluator(trace, dict(zip(names, rows))).evaluate(tree, {}) is True
        for rows in product(*candidates)
    )


def matching_trace_ids(condition: str, traces: Sequence[ReferenceTrace]) -> set[str]:
    return {trace.trace_id for trace in traces if matches(condition, trace)}


def _annotation_names(tree: ast.expr) -> set[str]:
    names = (_annotation_key(node) for node in ast.walk(tree) if isinstance(node, ast.expr))
    return {name for name in names if name is not None}


def _annotation_key(node: ast.expr) -> Optional[str]:
    if (
        isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Name)
        and node.value.id == "trace_annotations"
        and isinstance(node.slice, ast.Constant)
        and isinstance(node.slice.value, str)
    ):
        return node.slice.value
    return None


class _Evaluator:
    def __init__(
        self,
        trace: ReferenceTrace,
        annotations: Optional[Mapping[str, Optional[ReferenceAnnotation]]] = None,
    ) -> None:
        self._trace = trace
        self._annotations = annotations or {}

    def evaluate(self, node: ast.expr, scope: _Scope) -> Any:
        if isinstance(node, ast.BoolOp):
            values = [self.evaluate(value, scope) for value in node.values]
            return _kleene_and(values) if isinstance(node.op, ast.And) else _kleene_or(values)
        if isinstance(node, ast.UnaryOp):
            operand = self.evaluate(node.operand, scope)
            if isinstance(node.op, ast.Not):
                return _kleene_not(operand)
            if operand is MISSING:
                return MISSING
            return -operand if isinstance(node.op, ast.USub) else +operand
        if isinstance(node, ast.Compare):
            return _kleene_and(list(self._compare_links(node, scope)))
        if isinstance(node, ast.BinOp):
            return self._arithmetic(node, scope)
        if isinstance(node, ast.Call):
            return self._call(node, scope)
        if isinstance(node, ast.Constant):
            return MISSING if node.value is None else node.value
        if isinstance(node, (ast.List, ast.Tuple)):
            return tuple(self.evaluate(element, scope) for element in node.elts)
        if isinstance(node, ast.Name):
            return self._name(node, scope)
        if isinstance(node, ast.Attribute):
            if _annotation_key(node.value) is not None:
                return self._annotation_attribute(node)
            if isinstance(node.value, ast.Name) and node.value.id == "user" and node.attr == "id":
                return self._root_value(("user", "id"))
            return self._element_field(node, scope)
        if isinstance(node, ast.Subscript):
            if (key := _annotation_key(node)) is not None:
                return self._annotations.get(key) is not None
            return self._root_span_attribute(node)
        raise SyntaxError(f"unsupported expression: {ast.unparse(node)}")

    def _annotation_attribute(self, node: ast.Attribute) -> Any:
        key = _annotation_key(node.value)
        annotation = self._annotations.get(str(key))
        if annotation is None or node.attr not in ("score", "label", "identifier"):
            return MISSING
        value = getattr(annotation, node.attr)
        return MISSING if value is None else value

    def _name(self, node: ast.Name, scope: _Scope) -> Any:
        if node.id in scope:
            return scope[node.id][1]
        if node.id in _FLAT_NAMES:
            return getattr(self._trace, node.id)
        raise SyntaxError(f"unknown name `{node.id}`")

    def _element_field(self, node: ast.Attribute, scope: _Scope) -> Any:
        root, path = _element_path(node)
        if root is None or root not in scope:
            raise SyntaxError(f"unsupported attribute access: {ast.unparse(node)}")
        iterable, element = scope[root]
        if path == ("parent_span",) and iterable == "spans":
            parent_span = self._trace.parent_span(element)
            return MISSING if parent_span is None else parent_span
        if len(path) == 2 and path[0] == "parent_span" and iterable == "spans":
            element = self._trace.parent_span(element)
            if element is None:
                return MISSING
            path = path[1:]
        if len(path) != 1 or path[0] not in _ELEMENT_FIELDS[iterable]:
            raise SyntaxError(f"`{iterable}` elements have no field `{'.'.join(path)}`")
        field = path[0]
        value: Any
        if iterable == "spans" and field == "start_time":
            value = self._trace.start_time_for(element)
        elif iterable == "spans" and field == "end_time":
            value = self._trace.end_time_for(element)
        else:
            value = getattr(element, field)
        return MISSING if value is None else value

    def _root_span_attribute(self, node: ast.Subscript) -> Any:
        keys = _attribute_path_keys(node)
        if keys is None:
            raise SyntaxError(f"unsupported subscript: {ast.unparse(node)}")
        if not all(isinstance(key, str) for key in keys):
            return _traverse(self._trace.root_span_attributes, keys)
        for path in _wire_key_candidate_paths([str(key) for key in keys]):
            value = self._root_value(path)
            if value is not MISSING:
                return value
        return MISSING

    def _root_value(self, path: Sequence[Union[str, int]]) -> Any:
        return _traverse(self._trace.root_span_attributes, path)

    def _compare_links(self, node: ast.Compare, scope: _Scope) -> Iterator[Any]:
        left = node.left
        for op, right in zip(node.ops, node.comparators):
            yield self._compare(left, op, right, scope)
            left = right

    def _compare(
        self, left_node: ast.expr, op: ast.cmpop, right_node: ast.expr, scope: _Scope
    ) -> Any:
        if isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
            if _is_none_literal(right_node):
                value_node: Optional[ast.expr] = left_node
            elif _is_none_literal(left_node):
                value_node = right_node
            else:
                value_node = None
            if value_node is not None:
                absent = self.evaluate(value_node, scope) is MISSING
                return absent if isinstance(op, (ast.Is, ast.Eq)) else not absent
        left = self.evaluate(left_node, scope)
        right = self.evaluate(right_node, scope)
        left, right = self._coerce(left_node, right_node, left, right, scope)
        if left is MISSING or right is MISSING:
            return MISSING
        if isinstance(op, (ast.In, ast.NotIn)):
            contained = _contains(right, left)
            return contained if isinstance(op, ast.In) else not contained
        comparator = _COMPARATORS.get(type(op))
        if comparator is None:
            raise SyntaxError(f"unsupported comparison: {ast.unparse(op)}")
        return comparator(left, right)

    def _coerce(
        self,
        left_node: ast.expr,
        right_node: ast.expr,
        left: Any,
        right: Any,
        scope: _Scope,
    ) -> tuple[Any, Any]:
        left_kind = self._name_kind(left_node, scope)
        right_kind = self._name_kind(right_node, scope)
        if "uppercase" in (left_kind, right_kind):
            left, right = _uppercase(left), _uppercase(right)
        if left_kind == "datetime" and isinstance(right, str):
            right = _parse_datetime_literal(right)
        elif right_kind == "datetime" and isinstance(left, str):
            left = _parse_datetime_literal(left)
        return left, right

    def _name_kind(self, node: ast.expr, scope: _Scope) -> Optional[str]:
        name: Optional[str] = None
        if isinstance(node, ast.Attribute):
            root, path = _element_path(node)
            if root in scope and len(path) in (1, 2):
                name = path[-1]
        elif isinstance(node, ast.Name) and node.id not in scope:
            name = node.id
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("max", "min")
            and len(node.args) == 1
            and isinstance(node.args[0], (ast.GeneratorExp, ast.ListComp))
            and isinstance(node.args[0].elt, ast.Attribute)
            and node.args[0].elt.attr in _DATETIME_FIELDS
        ):
            return "datetime"
        if name in _UPPERCASE_FIELDS:
            return "uppercase"
        if name in _DATETIME_FIELDS:
            return "datetime"
        return None

    def _arithmetic(self, node: ast.BinOp, scope: _Scope) -> Any:
        left = self.evaluate(node.left, scope)
        right = self.evaluate(node.right, scope)
        if left is MISSING or right is MISSING:
            return MISSING
        if isinstance(node.op, (ast.Div, ast.Mod)) and right == 0:
            return MISSING
        arithmetic = _ARITHMETIC.get(type(node.op))
        if arithmetic is None:
            raise SyntaxError(f"unsupported operator: {ast.unparse(node.op)}")
        return arithmetic(left, right)

    def _call(self, node: ast.Call, scope: _Scope) -> Any:
        if not isinstance(node.func, ast.Name) or len(node.args) != 1 or node.keywords:
            raise SyntaxError(f"unsupported call: {ast.unparse(node)}")
        name = node.func.id
        argument = node.args[0]
        if name in _CASTS:
            value = self.evaluate(argument, scope)
            if value is MISSING:
                return MISSING
            return str(value) if name == "str" else float(value)
        if name not in _QUANTIFIERS and name not in _REDUCERS:
            raise SyntaxError(f"unsupported call: `{name}`")
        if name == "len" and not isinstance(argument, ast.ListComp):
            raise SyntaxError("`len` takes a list comprehension")
        if not isinstance(argument, (ast.GeneratorExp, ast.ListComp)):
            raise SyntaxError(f"`{name}` takes a comprehension")
        values = [
            self.evaluate(argument.elt, inner) for inner in self._selected_elements(argument, scope)
        ]
        if name == "any":
            return any(value is True for value in values)
        if name == "all":
            return all(value is True for value in values)
        if name == "len":
            return len(values)
        present = [value for value in values if value is not MISSING]
        if name == "sum":
            return sum(present)
        if not present:
            return MISSING
        return max(present) if name == "max" else min(present)

    def _selected_elements(
        self,
        node: Union[ast.GeneratorExp, ast.ListComp],
        scope: _Scope,
    ) -> Iterator[_Scope]:
        if len(node.generators) != 1:
            raise SyntaxError("a comprehension takes exactly one `for` clause")
        generator = node.generators[0]
        if not isinstance(generator.target, ast.Name):
            raise SyntaxError("a comprehension loop variable must be a plain name")
        iterable, elements = self._iterable(generator.iter, scope)
        for element in elements:
            inner = {**scope, generator.target.id: (iterable, element)}
            if all(self.evaluate(condition, inner) is True for condition in generator.ifs):
                yield inner

    def _iterable(self, node: ast.expr, scope: _Scope) -> tuple[str, tuple[Any, ...]]:
        if isinstance(node, ast.Name) and node.id in _ITERABLES:
            return node.id, _ITERABLES[node.id](self._trace)
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in scope
        ):
            iterable, element = scope[node.value.id]
            if iterable != "spans":
                raise SyntaxError(f"unknown iterable: {ast.unparse(node)}")
            if node.attr == "children":
                return "spans", self._trace.children(element)
            if node.attr == "siblings":
                return "spans", self._trace.siblings(element)
            if node.attr == "annotations":
                return "span_annotations", element.annotations
            if node.attr == "cost_details":
                cost = element.cost
                return "span_cost_details", () if cost is None else cost.details
        raise SyntaxError(f"unknown iterable: {ast.unparse(node)}")


def _element_path(node: ast.Attribute) -> tuple[Optional[str], tuple[str, ...]]:
    path: list[str] = []
    current: ast.expr = node
    while isinstance(current, ast.Attribute):
        path.append(current.attr)
        current = current.value
    if not isinstance(current, ast.Name):
        return None, ()
    return current.id, tuple(reversed(path))


def _attribute_path_keys(node: ast.Subscript) -> Optional[tuple[Union[str, int], ...]]:
    keys: list[Union[str, int]] = []
    current: ast.expr = node
    while isinstance(current, ast.Subscript):
        if not (
            isinstance(current.slice, ast.Constant)
            and isinstance(current.slice.value, (str, int))
            and not isinstance(current.slice.value, bool)
        ):
            return None
        keys.append(current.slice.value)
        current = current.value
    if not isinstance(current, ast.Name) or current.id not in ("attributes", "metadata"):
        return None
    if current.id == "metadata":
        keys.append("metadata")
    return tuple(reversed(keys))


def _wire_key_candidate_paths(keys: Sequence[str]) -> tuple[tuple[str, ...], ...]:
    segments = ".".join(keys).split(".")
    paths = [tuple(segments)]
    for index in range(len(segments) - 1, -1, -1):
        candidate = (*segments[:index], ".".join(segments[index:]))
        if candidate != paths[0]:
            paths.append(candidate)
    return tuple(paths)


def _traverse(value: Any, path: Sequence[Union[str, int]]) -> Any:
    for key in path:
        if isinstance(value, Mapping) and key in value:
            value = value[key]
        elif isinstance(value, (list, tuple)) and isinstance(key, int) and 0 <= key < len(value):
            value = value[key]
        else:
            return MISSING
    return MISSING if value is None else value


def _kleene_and(values: Sequence[Any]) -> Any:
    result: Any = True
    for value in values:
        if value is False:
            return False
        if value is not True:
            result = MISSING
    return result


def _kleene_or(values: Sequence[Any]) -> Any:
    result: Any = False
    for value in values:
        if value is True:
            return True
        if value is not False:
            result = MISSING
    return result


def _kleene_not(value: Any) -> Any:
    return MISSING if value is MISSING else not value


def _is_none_literal(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def _validate_grammar(tree: ast.expr) -> None:
    if isinstance(tree, ast.Constant) and isinstance(tree.value, bool):
        raise SyntaxError("a bare boolean is not a condition")
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv):
            raise SyntaxError("floor division is not supported")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "int":
            raise SyntaxError("int() is not supported")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if (
                node.func.id in _QUANTIFIERS
                and len(node.args) == 1
                and isinstance(node.args[0], (ast.GeneratorExp, ast.ListComp))
                and isinstance(node.args[0].elt, ast.Constant)
                and isinstance(node.args[0].elt.value, bool)
            ):
                raise SyntaxError("a quantifier requires a condition")
        if not isinstance(node, ast.Compare):
            continue
        left = node.left
        for op, right in zip(node.ops, node.comparators):
            if isinstance(op, (ast.Is, ast.IsNot)) and not (
                _is_none_literal(left) or _is_none_literal(right)
            ):
                raise SyntaxError("identity comparison is only supported with None")
            if _is_datetime_expression(left):
                _validate_datetime_literals(right)
            if _is_datetime_expression(right):
                _validate_datetime_literals(left)
            left = right


def _is_datetime_expression(node: ast.expr) -> bool:
    if isinstance(node, ast.Name):
        return node.id in _DATETIME_FIELDS
    if isinstance(node, ast.Attribute):
        return node.attr in _DATETIME_FIELDS
    return bool(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in ("max", "min")
        and len(node.args) == 1
        and isinstance(node.args[0], (ast.GeneratorExp, ast.ListComp))
        and _is_datetime_expression(node.args[0].elt)
    )


def _validate_datetime_literals(node: ast.expr) -> None:
    values = node.elts if isinstance(node, (ast.List, ast.Tuple)) else (node,)
    for value in values:
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            _parse_datetime_literal(value.value)


def _contains(haystack: Any, needle: Any) -> bool:
    if isinstance(haystack, (list, tuple)):
        return needle in haystack
    if isinstance(haystack, str) and isinstance(needle, str):
        return needle.lower() in haystack.lower()
    raise SyntaxError(f"`in` expects a list or a string, got {haystack!r}")


def _uppercase(value: Any) -> Any:
    if isinstance(value, str):
        return value.upper()
    if isinstance(value, (list, tuple)):
        return tuple(_uppercase(element) for element in value)
    return value


def _parse_datetime_literal(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise SyntaxError(f"invalid datetime literal: {value!r}") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise SyntaxError(f"datetime literal {value!r} has no timezone")
    return parsed.astimezone(timezone.utc)


_BASE_TIME = datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc)

FIXTURE_TRACES: tuple[ReferenceTrace, ...] = (
    ReferenceTrace("empty", _BASE_TIME, _BASE_TIME),
    ReferenceTrace(
        "lone-tool-root",
        _BASE_TIME + timedelta(seconds=30),
        _BASE_TIME + timedelta(seconds=31),
        spans=(
            ReferenceSpan(
                "standalone-tool",
                span_kind="TOOL",
                annotations=(ReferenceAnnotation("NeedsReview", score=0.1),),
                cost=ReferenceSpanCost(
                    prompt_cost=0.1,
                    details=(ReferenceCostDetail("cache_read", True, 0.1, 10.0, 0.01),),
                ),
            ),
        ),
    ),
    ReferenceTrace(
        "clean-chat",
        _BASE_TIME,
        _BASE_TIME + timedelta(milliseconds=1000.04),
        spans=(
            ReferenceSpan(
                "Chat",
                span_kind="llm",
                llm_token_count_prompt=10,
                llm_token_count_completion=5,
                cost=token_cost(10, 5),
                attributes={
                    "input": {"value": "Hello there"},
                    "output": {"value": "Goodbye"},
                    "user": {"id": "u1"},
                    "metadata": {"tier": "gold"},
                    "llm": {"model_name": "gpt-4o"},
                },
            ),
            ReferenceSpan(
                "lookup",
                span_kind="tool",
                parent="root",
                llm_token_count_prompt=999,
                annotations=(ReferenceAnnotation("Correctness", label="correct", score=0.9),),
            ),
            ReferenceSpan("lookup-peer", span_kind="tool", parent="root"),
        ),
    ),
    ReferenceTrace(
        "errored",
        _BASE_TIME + timedelta(minutes=1),
        _BASE_TIME + timedelta(minutes=1, seconds=2),
        spans=(
            ReferenceSpan(
                "finalize",
                llm_token_count_prompt=2,
                llm_token_count_completion=3,
                cost=token_cost(2, 3),
                attributes={"input": {"value": "Please refund"}},
            ),
            ReferenceSpan("search", span_kind="TOOL", status_code="error", parent="root"),
            ReferenceSpan("search", span_kind="TOOL", parent="root"),
        ),
    ),
    ReferenceTrace(
        "annotated",
        _BASE_TIME + timedelta(minutes=2),
        _BASE_TIME + timedelta(minutes=2, seconds=1),
        spans=(ReferenceSpan("chat", llm_token_count_prompt=None),),
        annotations=(
            ReferenceAnnotation("Quality", label="good", score=0.95),
            ReferenceAnnotation("Quality", label="bad", score=0.4, identifier="second"),
            ReferenceAnnotation("Quality", identifier="third"),
            ReferenceAnnotation("Coverage"),
        ),
    ),
    # The span's token columns (8 + 8) disagree with its cost's tokens (100 + 200); the trace's
    # token aggregates follow the cost.
    ReferenceTrace(
        "costed",
        _BASE_TIME + timedelta(minutes=3),
        _BASE_TIME + timedelta(minutes=3, milliseconds=1001),
        spans=(
            ReferenceSpan(
                "chat",
                llm_token_count_prompt=8,
                llm_token_count_completion=8,
                cost=ReferenceSpanCost(
                    prompt_cost=0.25,
                    completion_cost=0.5,
                    details=(
                        ReferenceCostDetail("input", True, 0.25, 100.0, 0.0025),
                        ReferenceCostDetail("output", False, 0.5, 200.0, 0.0025),
                        ReferenceCostDetail("audio", False),
                    ),
                ),
            ),
        ),
    ),
    ReferenceTrace(
        "orphan-only",
        _BASE_TIME + timedelta(minutes=4),
        _BASE_TIME + timedelta(minutes=4, seconds=1),
        spans=(
            ReferenceSpan(
                "orphan",
                attributes={"input": {"value": "orphan input"}, "user": {"id": "orphan"}},
                parent="missing-parent",
            ),
        ),
    ),
    # The fixtures below pin which `span_costs` rows the token and cost aggregates sum. Their
    # costs are binary fractions, so the sums are exact on both sides.
    #
    # An LLM span with token columns and no cost: the aggregates read 0.
    ReferenceTrace(
        "tokens-no-cost",
        _BASE_TIME + timedelta(seconds=45),
        _BASE_TIME + timedelta(seconds=46),
        spans=(ReferenceSpan("chat", llm_token_count_prompt=40, llm_token_count_completion=2),),
    ),
    # An LLM span wrapping an LLM span, each with a cost: the wrapper's is skipped, in tokens
    # and in cost. The detail iterables still read both.
    ReferenceTrace(
        "llm-wrapper",
        _BASE_TIME + timedelta(seconds=50),
        _BASE_TIME + timedelta(seconds=51),
        spans=(
            ReferenceSpan(
                "wrapper",
                llm_token_count_prompt=20,
                llm_token_count_completion=10,
                cost=ReferenceSpanCost(
                    prompt_cost=0.25,
                    completion_cost=0.125,
                    details=(
                        ReferenceCostDetail("input", True, 0.25, 20.0, 0.0125),
                        ReferenceCostDetail("output", False, 0.125, 10.0, 0.0125),
                    ),
                ),
            ),
            ReferenceSpan(
                "call",
                parent="root",
                llm_token_count_prompt=20,
                llm_token_count_completion=10,
                cost=ReferenceSpanCost(
                    prompt_cost=0.25,
                    completion_cost=0.125,
                    details=(
                        ReferenceCostDetail("input", True, 0.25, 20.0, 0.0125),
                        ReferenceCostDetail("output", False, 0.125, 10.0, 0.0125),
                    ),
                ),
            ),
        ),
    ),
    # DECISION and EMBEDDING spans with costs count, under a root with neither tokens nor cost.
    # The embedding has prompt tokens only, so its completion side is null.
    ReferenceTrace(
        "priced-kinds",
        _BASE_TIME + timedelta(minutes=5),
        _BASE_TIME + timedelta(minutes=5, seconds=1),
        spans=(
            ReferenceSpan("pipeline", span_kind="CHAIN"),
            ReferenceSpan(
                "route",
                span_kind="DECISION",
                parent="root",
                llm_token_count_prompt=30,
                llm_token_count_completion=4,
                cost=ReferenceSpanCost(
                    prompt_cost=0.5,
                    completion_cost=0.0625,
                    details=(
                        ReferenceCostDetail("input", True, 0.5, 30.0),
                        ReferenceCostDetail("output", False, 0.0625, 4.0),
                    ),
                ),
            ),
            ReferenceSpan(
                "embed",
                span_kind="EMBEDDING",
                parent="root",
                llm_token_count_prompt=60,
                cost=ReferenceSpanCost(
                    prompt_cost=0.03125,
                    details=(ReferenceCostDetail("input", True, 0.03125, 60.0),),
                ),
            ),
        ),
    ),
    # An LLM span over a DECISION span, each with a cost: the kinds differ, so both count.
    ReferenceTrace(
        "llm-over-decision",
        _BASE_TIME + timedelta(minutes=6),
        _BASE_TIME + timedelta(minutes=6, seconds=1),
        spans=(
            ReferenceSpan(
                "chat",
                llm_token_count_prompt=11,
                llm_token_count_completion=1,
                cost=ReferenceSpanCost(
                    prompt_cost=0.125,
                    details=(
                        ReferenceCostDetail("input", True, 0.125, 11.0),
                        ReferenceCostDetail("output", False, None, 1.0),
                    ),
                ),
            ),
            ReferenceSpan(
                "route",
                span_kind="DECISION",
                parent="root",
                llm_token_count_prompt=5,
                llm_token_count_completion=2,
                cost=ReferenceSpanCost(
                    completion_cost=0.5,
                    details=(
                        ReferenceCostDetail("input", True, None, 5.0),
                        ReferenceCostDetail("output", False, 0.5, 2.0),
                    ),
                ),
            ),
        ),
    ),
    # An LLM span with a cost over an LLM span without one: the parent is no wrapper, and counts.
    ReferenceTrace(
        "llm-over-uncosted-llm",
        _BASE_TIME + timedelta(minutes=7),
        _BASE_TIME + timedelta(minutes=7, seconds=1),
        spans=(
            ReferenceSpan(
                "chat",
                llm_token_count_prompt=13,
                llm_token_count_completion=3,
                cost=ReferenceSpanCost(
                    prompt_cost=0.0625,
                    details=(
                        ReferenceCostDetail("input", True, 0.0625, 13.0),
                        ReferenceCostDetail("output", False, None, 3.0),
                    ),
                ),
            ),
            ReferenceSpan(
                "inner",
                parent="root",
                llm_token_count_prompt=13,
                llm_token_count_completion=3,
            ),
        ),
    ),
    # A chain of three LLM spans, each with a cost: the top two wrap a same-kind child and are
    # skipped; only the leaf counts.
    ReferenceTrace(
        "llm-wrapper-chain",
        _BASE_TIME + timedelta(minutes=8),
        _BASE_TIME + timedelta(minutes=8, seconds=1),
        spans=(
            ReferenceSpan("outer", cost=token_cost(400, 40)),
            ReferenceSpan("middle", parent="outer", cost=token_cost(400, 40)),
            ReferenceSpan("leaf", parent="middle", cost=token_cost(400, 40)),
        ),
    ),
    # Where the wrapper rule stops: only a direct child makes a wrapper, so `outer` counts
    # though its grandchild `inner` is an LLM span with a cost; and the kinds are compared as
    # stored, so `inner` counts though its child `lower` (kind `llm`) has a cost too.
    ReferenceTrace(
        "indirect-and-case",
        _BASE_TIME + timedelta(minutes=9),
        _BASE_TIME + timedelta(minutes=9, seconds=1),
        spans=(
            ReferenceSpan("outer", cost=token_cost(64, 1)),
            ReferenceSpan("step", span_kind="CHAIN", parent="outer"),
            ReferenceSpan("inner", parent="step", cost=token_cost(32, 2)),
            ReferenceSpan("lower", span_kind="llm", parent="inner", cost=token_cost(16, 4)),
        ),
    ),
)

DIFFERENTIAL_CONDITIONS: tuple[str, ...] = (
    "error_count > 0",
    'any(s.status_code == "error" for s in spans)',
    'all(s.status_code == "OK" for s in spans)',
    "not any(s.llm_token_count_prompt > 100 for s in spans)",
    "all(s.llm_token_count_prompt < 100 for s in spans)",
    'input == "missing" and error_count == 0',
    'input == "missing" or error_count > 0',
    'not (input == "missing")',
    'any(s.span_kind == "tool" for s in spans)',
    "len([s for s in spans]) == num_spans",
    'len([s for s in spans if s.span_kind == "TOOL"]) == tool_span_count',
    'sum(s.llm_token_count_total for s in spans if s.span_kind == "LLM") == token_count_total',
    "sum(s.llm_token_count_prompt for s in spans) == 0",
    "max(s.llm_token_count_prompt for s in spans) is None",
    "not (max(s.llm_token_count_prompt for s in spans) < 100)",
    'min(s.latency_ms for s in spans if s.span_kind == "TOOL") is None',
    "token_count_total > 10 and total_cost == 0",
    "total_cost > 0.5 and prompt_cost == 0.25",
    'any(a.name == "Quality" and a.score > 0.5 for a in trace_annotations)',
    "all(a.score is not None for a in trace_annotations)",
    'any(a.label == "correct" for a in span_annotations)',
    'any(d.token_type == "output" and d.cost > 0 for d in span_cost_details)',
    "sum(d.tokens for d in span_cost_details) > 100",
    'trace_annotations["Quality"]',
    'trace_annotations["Quality"].score > 0.9',
    'trace_annotations["Quality"].score > 0.5 and trace_annotations["Quality"].label == "good"',
    'trace_annotations["Quality"].score is None',
    'trace_annotations["Missing"].score > 0',
    'trace_annotations["Quality"].identifier == "second"',
    'trace_annotations["Quality"].identifier == "missing-run"',
    'trace_annotations["Quality"].identifier == ""',
    'trace_annotations["Quality"].identifier == "second" and '
    'trace_annotations["Quality"].label == "bad"',
    'trace_annotations["Quality"].identifier == "second" and '
    'trace_annotations["Quality"].label == "good"',
    'trace_annotations["Quality"].identifier == "third" and '
    'trace_annotations["Quality"].score is None',
    'trace_annotations["Missing"].identifier == ""',
    'any(a.name == "Quality" and a.identifier == "third" for a in trace_annotations)',
    'any(a.identifier == "" for a in trace_annotations)',
    'any(a.identifier == "second" for a in span_annotations)',
    '"hello" in input',
    'input == "Hello there"',
    'output == "Goodbye"',
    'user.id == "u1"',
    'metadata["tier"] == "gold"',
    '"GPT" in attributes["llm.model_name"]',
    'attributes["llm"]["model_name"] == "gpt-4o"',
    "input is None",
    '"orphan" in input',
    'start_time >= "2026-07-01T12:02:00Z"',
    'end_time < "2026-07-01T12:03:02Z"',
    "latency_ms == 1000.0",
    "latency_ms >= 1000.1",
    '"CHAT" in trace_id',
    'trace_id == "CLEAN"',
    'any("CHAT" in s.name for s in spans)',
    'any(s.name == "Chat" for s in spans)',
    'max(s.start_time for s in spans if s.status_code == "ERROR") > '
    'max(s.start_time for s in spans if "finalize" in s.name)',
    'min(s.end_time for s in spans if s.name == "absent") is None',
    'any(s.name == "search" and s.parent_span.name == "finalize" for s in spans)',
    "any(s.parent_id is None for s in spans)",
    "any(s.parent_span is None for s in spans)",
    "any(s.parent_span is not None and s.parent_span.parent_id is None for s in spans)",
    'any(s.span_kind == "TOOL" and s.parent_span.parent_id is None for s in spans)',
    'any(s.parent_span.span_kind == "llm" for s in spans)',
    'any(s.parent_span.status_code == "ok" for s in spans)',
    'any(s.parent_span.start_time >= "2026-07-01T12:00:00Z" for s in spans)',
    'any(s.parent_span.end_time < "2026-07-01T12:01:03+00:00" for s in spans)',
    'any(any(c.status_code == "ERROR" for c in s.children) for s in spans)',
    "any(any(c.parent_id is not None for c in s.children) for s in spans)",
    'any(any(x.name == "lookup-peer" for x in s.siblings) for s in spans)',
    "any(any(x.parent_id == s.parent_id for x in s.siblings) for s in spans)",
    'any(any(a.label == "correct" for a in s.annotations) for s in spans)',
    'any(any(d.token_type == "output" for d in s.cost_details) for s in spans)',
    'any(s.name == "search" and any(x.name == s.name and x.start_time > s.start_time '
    "for x in spans) for s in spans)",
    'any(a.name == "NeedsReview" and any(b.score > 0.8 for b in span_annotations) '
    "for a in span_annotations)",
    'any(d.token_type == "cache_read" and sum(e.cost for e in span_cost_details) > 0.5 '
    "for d in span_cost_details)",
    # Promoted audit probes: keep the accepted operator and nesting surface in the
    # executing differential corpus rather than in one-off verification scripts.
    "num_spans + 1 > 1",
    "error_count - 1 >= -1",
    "token_count_total * 2 >= token_count_total",
    "latency_ms / 2 <= latency_ms",
    "token_count_total % 2 == 0",
    "-latency_ms <= 0",
    "+error_count >= 0",
    'trace_id != "missing"',
    "latency_ms <= 1000.1",
    "0 <= error_count <= num_spans",
    'trace_id in ["clean-chat", "errored"]',
    'trace_id not in ["empty", "costed"]',
    'any(s.span_kind in ["LLM", "TOOL"] for s in spans)',
    'all(s.span_kind not in ["CHAIN"] for s in spans)',
    "any(a.score != 0.5 for a in trace_annotations)",
    "all(a.score <= 1 for a in trace_annotations)",
    "not any(a.score <= 0.5 for a in trace_annotations)",
    "any(d.is_prompt == True for d in span_cost_details)",
    'float(attributes["retry_count"]) > 1',
    'len([s for s in spans if s.span_kind == "TOOL" if s.status_code == "OK"]) > 0',
    "any(any(a.score > 0.5 for a in s.annotations) for s in spans)",
    "any(any(d.is_prompt == False for d in s.cost_details) for s in spans)",
    "any(any(x.span_kind == s.span_kind for x in s.siblings) for s in spans)",
    "any(s.parent_span is not None and s.parent_span.name != s.name for s in spans)",
    "max(a.score for a in trace_annotations) <= 1",
    "min(a.score for a in span_annotations) != 0",
    "not (max(d.cost for d in span_cost_details) is not None)",
    'str(attributes["llm.model_name"]) == "gpt-4o"',
    # The token aggregates sum `span_costs`, not the `spans` token columns: a cost whose tokens
    # differ from the columns wins, and token columns with no cost count for nothing.
    "token_count_total == 300",
    "token_count_prompt == 100 and token_count_completion == 200",
    "token_count_total == 0",
    "token_count_total == 0 and any(s.llm_token_count_total > 0 for s in spans)",
    "token_count_total > 0",
    "token_count_prompt > 20",
    "token_count_completion >= 5",
    "token_count_completion == 0 and token_count_prompt > 0",
    "token_count_prompt + token_count_completion == token_count_total",
    'sum(s.llm_token_count_prompt for s in spans if s.span_kind == "LLM") > token_count_prompt',
    'sum(s.llm_token_count_prompt for s in spans if s.span_kind == "LLM") < token_count_prompt',
    # Every span with a cost counts, whatever its kind.
    "token_count_total > 0 and llm_span_count == 0",
    "token_count_total == 94",
    'token_count_total == 19 and any(s.span_kind == "DECISION" for s in spans)',
    "token_count_total == 16",
    # A span wrapping a same-kind span with a cost is skipped, in tokens and in cost; the
    # detail iterables still read its details. Only a direct child of exactly the same kind
    # makes a wrapper.
    "token_count_total == 30",
    "token_count_total == 440",
    "token_count_total == 119",
    "total_cost == 0.375",
    "total_cost == 0.75",
    "prompt_cost == 0.25 and completion_cost == 0.125",
    "prompt_cost == 0.53125",
    "total_cost == 0.625",
    "completion_cost > 0.4",
    "completion_cost == 0 and prompt_cost > 0",
    "total_cost == 0",
    "prompt_cost + completion_cost == total_cost",
    "sum(d.tokens for d in span_cost_details) > token_count_total",
    "sum(d.tokens for d in span_cost_details) == token_count_total",
    "sum(d.cost for d in span_cost_details) > total_cost",
    "sum(d.cost for d in span_cost_details) == total_cost",
    "len([s for s in spans if len([d for d in s.cost_details]) > 0]) > 1 "
    "and token_count_total < 100",
)
