import inspect
import os
from collections.abc import Iterator
from enum import Enum
from types import CoroutineType, GeneratorType
from typing import Any, Mapping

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
            id="mustache-backslash-before-tag-is-literal-text",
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
            MustacheBaseTemplateFormatter,
            "{{ input.query }}",
            {"input": {"query": "hello"}},
            "hello",
            id="mustache-dotted-name-reads-nested-value",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ question }}",
            {"question": "What does {{ answer }} mean?", "answer": "42"},
            "What does {{ answer }} mean?",
            id="mustache-value-with-tag-syntax-is-not-rendered",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{#items}}- {{name}}\n{{/items}}",
            {"items": [{"name": "a"}, {"name": "b"}]},
            "- a\n- b\n",
            id="mustache-section-iterates-list",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{^items}}none{{/items}}",
            {"items": []},
            "none",
            id="mustache-inverted-section-renders-for-empty-list",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "[{{ input.missing }}]",
            {"input": {"query": "hello"}},
            "[]",
            id="mustache-missing-nested-key-renders-empty",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "{{ html }}",
            {"html": "<b>&</b>"},
            "<b>&</b>",
            id="mustache-values-are-not-html-escaped",
        ),
        pytest.param(
            MustacheBaseTemplateFormatter,
            "a{{> partial }}b",
            {},
            "ab",
            id="mustache-partial-renders-empty",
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


class TestMustacheTemplateFormatter:
    def test_partial_doesnt_read_files(
        self, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / "secret.mustache").write_text("file-contents")
        monkeypatch.chdir(tmp_path)
        output = MustacheBaseTemplateFormatter().format("[{{> secret}}]", variables={})
        assert output == "[]"

    def test_parse_returns_root_names_of_top_level_tags(self) -> None:
        template = "{{ input.query }} {{#items}}{{ name }}{{/items}} {{{ raw }}} {{! note }}"
        assert MustacheBaseTemplateFormatter().parse(template) == {"input", "items", "raw"}

    def test_missing_root_variable_raises(self) -> None:
        with pytest.raises(TemplateFormatterError, match="input"):
            MustacheBaseTemplateFormatter().format("{{ input.query }}", variables={})

    def test_flat_dotted_key_doesnt_fill_dotted_tag(self) -> None:
        with pytest.raises(TemplateFormatterError, match="input"):
            MustacheBaseTemplateFormatter().format(
                "{{ input.query }}", variables={"input.query": "hello"}
            )

    def test_object_methods_and_attributes_are_not_reachable(self) -> None:
        class _Record:
            def __init__(self) -> None:
                self.num_calls = 0
                self.label = "public"
                self._secret = "private-value"

            def delete(self) -> str:
                self.num_calls += 1
                return "deleted"

            def __str__(self) -> str:
                return "record"

        record = _Record()
        output = MustacheBaseTemplateFormatter().format(
            "[{{ a.delete }}][{{ a._secret }}][{{ a.label }}][{{ a }}]",
            variables={"a": record},
        )
        assert output == "[][][][record]"
        assert record.num_calls == 0

    def test_str_subclass_methods_and_attributes_are_not_reachable(self) -> None:
        num_calls: list[str] = []

        class _Color(str, Enum):
            RED = "red"

            def describe(self) -> str:
                num_calls.append("describe")
                return "described"

        output = MustacheBaseTemplateFormatter().format(
            "[{{ c }}][{{ c.describe }}][{{ c.name }}]", variables={"c": _Color.RED}
        )
        assert output == "[red][][]"
        assert num_calls == []

    def test_callable_value_is_not_called(self) -> None:
        def _build_template_text() -> str:
            raise AssertionError("A template called a variable")

        output = MustacheBaseTemplateFormatter().format(
            "{{#f}}x{{/f}}", variables={"f": _build_template_text}
        )
        assert output == "x"

    def test_unclosed_section_raises(self) -> None:
        with pytest.raises(TemplateFormatterError):
            MustacheBaseTemplateFormatter().format("{{#items}}", variables={"items": []})

    @pytest.mark.timeout(30)
    @pytest.mark.parametrize(
        "body",
        [
            pytest.param("some text", id="text"),
            pytest.param("", id="renders-nothing"),
            pytest.param("{{missing}}", id="missing-lookup"),
            pytest.param("{{^items}}{{/items}}", id="inverted-section"),
        ],
    )
    def test_nested_sections_stop_at_the_render_limit(self, body: str) -> None:
        template = "{{#items}}" * 12 + body + "{{/items}}" * 12
        with pytest.raises(TemplateFormatterError, match="exceeds the maximum length"):
            MustacheBaseTemplateFormatter().format(template, variables={"items": list(range(10))})

    def test_long_value_stops_at_the_render_limit(self) -> None:
        with pytest.raises(TemplateFormatterError, match="exceeds the maximum length"):
            MustacheBaseTemplateFormatter().format(
                "{{text}}" * 11, variables={"text": "a" * 1_000_000}
            )

    def test_section_text_counts_on_every_pass(self) -> None:
        template = "{{#items}}" + "a" * 1_000 + "{{/items}}"
        with pytest.raises(TemplateFormatterError, match="exceeds the maximum length"):
            MustacheBaseTemplateFormatter().format(template, variables={"items": [1] * 20_000})

    def test_template_text_counts_toward_the_render_limit(self) -> None:
        with pytest.raises(TemplateFormatterError, match="exceeds the maximum length"):
            MustacheBaseTemplateFormatter().format("a" * 10_000_001, variables={})

    def test_render_limit_applies_to_each_render(self) -> None:
        formatter = MustacheBaseTemplateFormatter()
        for _ in range(3):
            assert len(formatter.format("{{text}}", variables={"text": "a" * 6_000_000})) == (
                6_000_000
            )

    @pytest.mark.parametrize("opening", ["{{#items}}", "{{^empty}}"])
    def test_sections_nested_past_the_limit_raise(self, opening: str) -> None:
        closing = opening.replace("#", "/").replace("^", "/")
        variables: dict[str, Any] = {"items": [1], "empty": [], "text": "ok"}
        at_limit = opening * 100 + "{{text}}" + closing * 100
        assert MustacheBaseTemplateFormatter().format(at_limit, variables=variables) == "ok"
        with pytest.raises(TemplateFormatterError, match="nested too deeply"):
            MustacheBaseTemplateFormatter().format(
                opening + at_limit + closing, variables=variables
            )

    def test_prompt_version_formats_nested_variables(self) -> None:
        prompt_version = PromptVersion(
            [{"role": "user", "content": "Answer {{ input.query }}"}],
            model_name="gpt-4o-mini",
        )
        formatted = prompt_version.format(variables={"input": {"query": "hello"}}, sdk="openai")
        assert formatted.messages == [{"role": "user", "content": "Answer hello"}]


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
