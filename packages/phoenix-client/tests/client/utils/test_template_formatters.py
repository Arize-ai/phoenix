import inspect
import os
from collections.abc import Iterator, Mapping
from types import CoroutineType, GeneratorType, MappingProxyType
from typing import Any

import pytest
from pydantic import BaseModel

from phoenix.client.types.prompts import PromptVersion
from phoenix.client.utils.template_formatters import (
    FStringBaseTemplateFormatter,
    MustacheBaseTemplateFormatter,
    NoOpFormatterBase,
    TemplateFormatter,
    TemplateFormatterError,
    TemplateRenderError,
)


@pytest.mark.parametrize(
    "formatter_cls, template, variables, expected_output",
    [
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ user_id }}",
            {"user_id": r"2025\l6300"},
            r"2025\l6300",
            id="mustache-escaped-sequence",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ hello }}",
            {"hello": "world"},
            "world",
            id="mustache-whitespace-both-sides",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{hello}}",
            {"hello": "world"},
            "world",
            id="mustache-no-whitespace",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{  hello}}",
            {"hello": "world"},
            "world",
            id="mustache-whitespace-left",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{hello }}",
            {"hello": "world"},
            "world",
            id="mustache-whitespace-right",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            r"\{{ hello }}",
            {"hello": "world"},
            r"\world",
            id="mustache-backslash-prefixed-tag-is-rendered",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{=<% %>=}}Hello <% name %>, use {{ literal }}",
            {"name": "world"},
            "Hello world, use {{ literal }}",
            id="mustache-set-delimiter-preserves-literal-braces",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ hello }}, {{ world }}",
            {"hello": "1", "world": "2"},
            "1, 2",
            id="mustache-multiple-variables",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ hello }} + {{hello}} = {{ world }}",
            {"hello": "1", "world": "2"},
            "1 + 1 = 2",
            id="mustache-duplicate-variables",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ hello }}, {{ world }}",
            {"hello": "{{ world }}", "world": "{{ hello }}"},
            "{{ world }}, {{ hello }}",
            id="mustache-value-contains-variable-placeholder",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ hello }}{{ world }}{{ hello }}",
            {"hello": "1\\", "world": "2\\"},
            "1\\2\\1\\",
            id="mustache-value-ending-in-backslash",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ hello }}, {{ world }}",
            {"hello": "world", "world": "hello"},
            "world, hello",
            id="mustache-value-is-variable-name",
        ),
        pytest.param(
            FStringBaseTemplateFormatter,
            "{hello}",
            {"hello": "world"},
            "world",
            id="fstring-single-variable",
        ),
        pytest.param(
            FStringBaseTemplateFormatter,
            "{hello}, {world}",
            {"hello": "1", "world": "2"},
            "1, 2",
            id="fstring-multiple-variables",
        ),
        pytest.param(
            FStringBaseTemplateFormatter,
            "{hello} + {hello} = {world}",
            {"hello": "1", "world": "2"},
            "1 + 1 = 2",
            id="fstring-duplicate-variables",
        ),
        pytest.param(
            FStringBaseTemplateFormatter,
            "{hello}, {world}",
            {"hello": "world", "world": "hello"},
            "world, hello",
            id="fstring-value-is-variable-name",
        ),
        pytest.param(
            NoOpFormatterBase,
            "Hello, world!",
            {},
            "Hello, world!",
            id="noop-formatter-no-change",
        ),
    ],
)
def test_formatters_produce_expected_output(
    formatter_cls: type[TemplateFormatter],
    template: str,
    variables: dict[str, Any],
    expected_output: str,
) -> None:
    formatter = formatter_cls()
    output = formatter.format(template, variables=variables)
    assert output == expected_output


_CANARY_ENV_VAR = "PHOENIX_CLIENT_TEMPLATE_TEST_CANARY"
_CANARY_VALUE = "canary-8e2b7f"
_MODEL_TO_ENVIRON = f"model_dump.__globals__[sys].modules[os].environ[{_CANARY_ENV_VAR}]"
_SECRET_VALUE = "sk-not-a-format-spec"


class _ModuleHolder:
    def __init__(self) -> None:
        self.module = os


def _yield_once() -> Iterator[int]:
    yield 1


async def _return_one() -> int:
    return 1


def _build_interpreter_state(kind: str) -> Any:
    if kind == "module":
        return os
    if kind == "module-behind-attribute":
        return _ModuleHolder()
    if kind == "generator":
        return _yield_once()
    if kind == "frame":
        return inspect.currentframe()
    if kind == "coroutine":
        return _return_one()
    raise ValueError(kind)


class _Answer(BaseModel):
    label: str = "correct"


class _Context:
    _private_note = "private-note-value"

    def read_note(self) -> str:
        return "method-result-value"


def _format_f_string(template: str, variables: Mapping[str, Any]) -> str:
    return FStringBaseTemplateFormatter().format(template, variables=variables)


class TestFStringFieldAccess:
    @pytest.fixture(autouse=True)
    def _set_canary(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(_CANARY_ENV_VAR, _CANARY_VALUE)

    @pytest.mark.parametrize(
        "template",
        [
            pytest.param("{answer." + _MODEL_TO_ENVIRON + "}", id="field"),
            pytest.param("{label:{answer." + _MODEL_TO_ENVIRON + "}}", id="format-spec"),
        ],
    )
    def test_model_value_cannot_reach_process_environment(self, template: str) -> None:
        with pytest.raises(TemplateRenderError) as exc_info:
            _format_f_string(template, {"label": "ok", "answer": _Answer()})
        assert _CANARY_VALUE not in str(exc_info.value)

    def test_prompt_version_rejects_format_spec_chain(self) -> None:
        prompt_version = PromptVersion(
            [{"role": "user", "content": "{label:{answer." + _MODEL_TO_ENVIRON + "}}"}],
            model_name="gpt-4o-mini",
            template_format="F_STRING",
        )
        with pytest.raises(TemplateRenderError) as exc_info:
            prompt_version.format(
                variables={"label": "ok", "answer": _Answer()},
                sdk="openai",
            )
        assert _CANARY_VALUE not in str(exc_info.value)

    @pytest.mark.parametrize(
        "template",
        [
            pytest.param("{}", id="auto-number"),
            pytest.param("{0}", id="index"),
            pytest.param("{0[answer]}", id="index-then-key"),
            pytest.param("{label:{}}", id="auto-number-in-format-spec"),
            pytest.param("{label:{0[answer]}}", id="index-in-format-spec"),
        ],
    )
    def test_positional_fields_are_rejected(self, template: str) -> None:
        variables = {"label": "ok", "answer": _Answer(), "api_key": _SECRET_VALUE}
        with pytest.raises(TemplateRenderError) as exc_info:
            _format_f_string(template, variables)
        assert _SECRET_VALUE not in str(exc_info.value)

    @pytest.mark.parametrize(
        "template, variables",
        [
            pytest.param(
                "{label:{ctx._private_note}}", {"ctx": _Context()}, id="private-attribute"
            ),
            pytest.param(
                "{label:{answer.__class__}}", {"answer": _Answer()}, id="dunder-attribute"
            ),
            pytest.param(
                "{label:{label.__class__.__base__.__subclasses__}}", {}, id="dunder-on-str"
            ),
            pytest.param("{data[_hidden]}", {"data": {"_hidden": "x"}}, id="private-key"),
            pytest.param("{data._hidden}", {"data": {"_hidden": "x"}}, id="private-dotted-key"),
        ],
    )
    def test_names_starting_with_underscore_are_rejected(
        self, template: str, variables: dict[str, Any]
    ) -> None:
        with pytest.raises(TemplateRenderError) as exc_info:
            _format_f_string(template, {"label": "ok", **variables})
        assert "private-note-value" not in str(exc_info.value)

    @pytest.mark.parametrize(
        "template, variables",
        [
            pytest.param("{label:{ctx.read_note}}", {"ctx": _Context()}, id="method"),
            pytest.param("{answer.model_dump}", {"answer": _Answer()}, id="model-method"),
            pytest.param("{label.upper}", {}, id="builtin-method"),
            pytest.param("{cls.read_note}", {"cls": _Context}, id="from-class"),
        ],
    )
    def test_steps_into_code_are_rejected(self, template: str, variables: dict[str, Any]) -> None:
        with pytest.raises(TemplateRenderError) as exc_info:
            _format_f_string(template, {"label": "ok", **variables})
        assert "method-result-value" not in str(exc_info.value)

    @pytest.mark.parametrize(
        "kind, template",
        [
            pytest.param("module", "{state.sep}", id="module"),
            pytest.param(
                "module-behind-attribute", "{state.module.sep}", id="module-behind-attribute"
            ),
            pytest.param("generator", "{state.gi_frame.f_globals}", id="generator"),
            pytest.param("frame", "{state.f_globals}", id="frame"),
            pytest.param("coroutine", "{state.cr_frame.f_globals}", id="coroutine"),
        ],
    )
    def test_steps_into_interpreter_state_are_rejected(self, kind: str, template: str) -> None:
        state = _build_interpreter_state(kind)
        try:
            with pytest.raises(TemplateRenderError, match="can only read into data values"):
                _format_f_string(template, {"state": state})
        finally:
            if isinstance(state, (GeneratorType, CoroutineType)):
                state.close()

    @pytest.mark.parametrize(
        "template",
        [
            pytest.param("{label:{secret}}", id="value-as-spec"),
            pytest.param("{label:>{secret}}", id="value-in-spec"),
            pytest.param("{label:{secret!r}}", id="repr-as-spec"),
        ],
    )
    def test_format_spec_errors_omit_the_value(self, template: str) -> None:
        with pytest.raises(TemplateRenderError) as exc_info:
            _format_f_string(template, {"label": "ok", "secret": _SECRET_VALUE})
        assert _SECRET_VALUE not in str(exc_info.value)

    @pytest.mark.parametrize(
        "template, variables",
        [
            pytest.param("{label:>1001}", {"label": "ok"}, id="width"),
            pytest.param("{label:0>2000}", {"label": "ok"}, id="width-with-fill"),
            pytest.param("{score:01001.2f}", {"score": 0.5}, id="zero-padded-width"),
            pytest.param("{score:.1001f}", {"score": 0.5}, id="precision"),
            pytest.param("{label:.5000}", {"label": "ok"}, id="string-precision"),
            pytest.param("{label:>{width}}", {"label": "ok", "width": 1001}, id="nested-width"),
            pytest.param(
                "{score:.{digits}f}", {"score": 0.5, "digits": 5000}, id="nested-precision"
            ),
        ],
    )
    def test_width_and_precision_are_capped(self, template: str, variables: dict[str, Any]) -> None:
        with pytest.raises(TemplateRenderError, match="larger than 1000"):
            _format_f_string(template, variables)

    @pytest.mark.parametrize(
        "template, variables, expected",
        [
            pytest.param("{score:.2f}", {"score": 0.123}, "0.12", id="precision"),
            pytest.param("{label:>6}", {"label": "ok"}, "    ok", id="width"),
            pytest.param("{label:*^{width}}", {"label": "ok", "width": 6}, "**ok**", id="nested"),
            pytest.param("{label:>1000}", {"label": "ok"}, " " * 998 + "ok", id="width-at-cap"),
            pytest.param(
                "{label!r} {label!s} {label!a}", {"label": "ok"}, "'ok' ok 'ok'", id="conv"
            ),
            pytest.param("{answer.label}", {"answer": _Answer()}, "correct", id="model-field"),
            pytest.param("{user.name}", {"user": {"name": "Ada"}}, "Ada", id="dict-dotted"),
            pytest.param("{user[name]}", {"user": {"name": "Ada"}}, "Ada", id="dict-key"),
            pytest.param("{items[1][0]}", {"items": ["a", ["b"]]}, "b", id="list-index"),
            pytest.param("{pair[1]}", {"pair": ("a", "b")}, "b", id="tuple-index"),
            pytest.param(
                "{flag} {count} {empty}",
                {"flag": True, "count": 3, "empty": None},
                "True 3 None",
                id="scalars",
            ),
            pytest.param(
                '{{"debug": true}} {env}', {"env": "prod"}, '{"debug": true} prod', id="json"
            ),
        ],
    )
    def test_data_fields_render(
        self, template: str, variables: dict[str, Any], expected: str
    ) -> None:
        assert _format_f_string(template, variables) == expected

    @pytest.mark.parametrize(
        "template, expected_names",
        [
            pytest.param("{user.name} {items[0]}", {"user", "items"}, id="roots"),
            pytest.param("{label:>{width}}", {"label", "width"}, id="format-spec"),
            pytest.param("{} {0} {label}", {"label"}, id="positional-skipped"),
        ],
    )
    def test_parse_returns_variable_names(self, template: str, expected_names: set[str]) -> None:
        assert FStringBaseTemplateFormatter().parse(template) == expected_names

    def test_missing_format_spec_variable_is_reported(self) -> None:
        with pytest.raises(TemplateFormatterError, match="Missing template variable"):
            _format_f_string("{label:>{width}}", {"label": "ok"})


class TestMustacheParity:
    """Parity cases shared across Python SDK, TypeScript SDK, and Phoenix server."""

    @pytest.mark.parametrize(
        "template, variables, expected_output",
        [
            pytest.param(
                "{{ input.query }}",
                {"input": {"query": "hello"}},
                "hello",
                id="dotted-name-with-spaces",
            ),
            pytest.param(
                "{{input.query}}",
                {"input": {"query": "hello"}},
                "hello",
                id="dotted-name-without-spaces",
            ),
            pytest.param(
                "{{ user.address.city }}",
                {"user": {"address": {"city": "Boston"}}},
                "Boston",
                id="deep-dotted-name",
            ),
            pytest.param(
                "{{ input.role }}: {{ input.query }}",
                {"input": {"role": "user", "query": "hello"}},
                "user: hello",
                id="multiple-dotted-names-same-root",
            ),
            pytest.param(
                "Hello {{ input.missing }}!",
                {"input": {"query": "hello"}},
                "Hello !",
                id="dotted-name-missing-leaf-renders-empty",
            ),
            pytest.param(
                "{{ input.query }}",
                {"input.query": "flat", "input": {"query": "nested"}},
                "nested",
                id="nested-lookup-takes-precedence-over-flat-dotted-key",
            ),
            pytest.param(
                "{{ first }} {{ second }}",
                {"first": "{{ second }}", "second": "world"},
                "{{ second }} world",
                id="preserves-literal-mustache-in-first-value",
            ),
            pytest.param(
                "{{ first }} {{ second }}",
                {"second": "world", "first": "{{ second }}"},
                "{{ second }} world",
                id="preserves-literal-mustache-independent-of-key-order",
            ),
            pytest.param(
                "{{ first }} and {{ second }}",
                {"first": "{{ second }}", "second": "{{ first }}"},
                "{{ second }} and {{ first }}",
                id="preserves-mutually-referencing-literal-mustache",
            ),
            pytest.param(
                "{{ input.query }} | {{ other }}",
                {"input": {"query": "literal {{ other }} here"}, "other": "replaced"},
                "literal {{ other }} here | replaced",
                id="preserves-literal-mustache-in-nested-value",
            ),
            pytest.param(
                "{{ text }}",
                {"text": "Use {{ text }} syntax"},
                "Use {{ text }} syntax",
                id="preserves-self-referencing-literal-mustache",
            ),
            pytest.param(
                "{{ code }}",
                {"code": "if (a < b && c > d) { return \"x\" + 'y'; }"},
                "if (a < b && c > d) { return \"x\" + 'y'; }",
                id="does-not-html-escape-values",
            ),
            pytest.param(
                "{{{ html }}} and {{& html }}",
                {"html": "<b>bold</b>"},
                "<b>bold</b> and <b>bold</b>",
                id="triple-brace-and-ampersand-render-unescaped",
            ),
            pytest.param(
                "{{#items}}- {{name}}\n{{/items}}",
                {"items": [{"name": "alpha"}, {"name": "beta"}]},
                "- alpha\n- beta\n",
                id="section-iterates-list",
            ),
            pytest.param(
                "{{#items}}{{name}}{{/items}}{{^items}}none{{/items}}",
                {"items": []},
                "none",
                id="inverted-section-renders-when-empty",
            ),
            pytest.param(
                "{{#output.tools}}{{name}} {{/output.tools}}",
                {"output": {"tools": [{"name": "search"}, {"name": "calc"}]}},
                "search calc ",
                id="section-with-dotted-path",
            ),
            pytest.param(
                "{{! ignore this }}{{ name }}",
                {"name": "Ada"},
                "Ada",
                id="comment-is-ignored",
            ),
        ],
    )
    def test_mustache_rendering_parity(
        self,
        template: str,
        variables: dict[str, Any],
        expected_output: str,
    ) -> None:
        formatter = MustacheBaseTemplateFormatter()
        assert formatter.format(template, variables=variables) == expected_output

    def test_flat_dotted_key_raises_missing_root_variable(self) -> None:
        formatter = MustacheBaseTemplateFormatter()
        with pytest.raises(
            TemplateFormatterError,
            match=r"Missing template variable\(s\): input",
        ):
            formatter.format("{{ input.query }}", variables={"input.query": "hello"})

    def test_missing_root_variable_raises_sorted_names(self) -> None:
        formatter = MustacheBaseTemplateFormatter()
        with pytest.raises(
            TemplateFormatterError,
            match=r"Missing template variable\(s\): alpha, zeta",
        ):
            formatter.format("{{ zeta.name }} {{ alpha }}", variables={})

    def test_missing_inverted_section_root_raises(self) -> None:
        formatter = MustacheBaseTemplateFormatter()
        with pytest.raises(
            TemplateFormatterError,
            match=r"Missing template variable\(s\): items",
        ):
            formatter.format("{{^items}}none{{/items}}", variables={})

    def test_parse_extracts_top_level_root_variables_only(self) -> None:
        formatter = MustacheBaseTemplateFormatter()
        template = (
            "{{! comment }}"
            "{{> partial_name }}"
            "{{ input.query }}"
            "{{#output.tools}}{{ name }}{{/output.tools}}"
            "{{^fallback}}empty{{/fallback}}"
            "{{{ raw_value }}}"
        )
        assert formatter.parse(template) == {"input", "output", "fallback", "raw_value"}

    @pytest.mark.parametrize(
        "malformed_template",
        [
            "{{#items}}{{name}}",
            "{{/orphan}}{{valid}}",
            "{{#items}}{{/other}}",
        ],
    )
    def test_malformed_template_raises_error(self, malformed_template: str) -> None:
        formatter = MustacheBaseTemplateFormatter()
        with pytest.raises(TemplateFormatterError):
            formatter.format(malformed_template, variables={"items": [], "valid": "x"})

    def test_mapping_proxy_nested_variables_are_resolved(self) -> None:
        formatter = MustacheBaseTemplateFormatter()
        variables = MappingProxyType(
            {
                "input": MappingProxyType({"query": "hello"}),
                "items": (MappingProxyType({"name": "first"}),),
            }
        )
        output = formatter.format(
            "{{ input.query }}: {{#items}}{{ name }}{{/items}}",
            variables=variables,
        )
        assert output == "hello: first"

    @pytest.mark.parametrize(
        "template",
        [
            "{{ target.__class__ }}",
            "{{ target.__class__.__init__.__globals__ }}",
            "{{ target.upper }}",
        ],
    )
    @pytest.mark.parametrize("value", [{"key": 1}, "hello", ["a", "b"]])
    def test_mustache_does_not_traverse_dunder_or_builtin_attributes(
        self,
        template: str,
        value: Any,
    ) -> None:
        formatter = MustacheBaseTemplateFormatter()
        assert formatter.format(template, variables={"target": value}) == ""
