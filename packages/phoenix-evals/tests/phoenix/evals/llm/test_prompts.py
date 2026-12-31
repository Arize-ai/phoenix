import inspect
import os
from collections.abc import Iterator
from pathlib import Path
from types import CoroutineType, GeneratorType
from typing import Any, Dict, List, Optional

import pytest
from pydantic import BaseModel

from phoenix.evals.exceptions import PhoenixTemplateRenderError
from phoenix.evals.llm.prompts import (
    FormatterFactory,
    FStringFormatter,
    Message,
    MessageRole,
    MessageTemplate,
    MustacheFormatter,
    PromptTemplate,
    Template,
    TemplateFormat,
    classify_message_list_kind,
    detect_template_format,
    is_openai_native_message_dict,
    normalize_role,
    phoenix_prompt_to_prompt_template,
    validate_message_dict,
)

# ---------------------------------------------------------------------------
# extract_variables_with_types — MustacheFormatter
# ---------------------------------------------------------------------------


class TestMustacheFormatterExtractVariablesWithTypes:
    def test_plain_string_vars(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("Hello {{name}}, you have {{count}} msgs")
        assert result == {"name": "string", "count": "string"}

    def test_section_var(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("{{#items}}{{.}}{{/items}}")
        assert result == {"items": "section"}

    def test_inverted_section_var(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("{{^empty}}has content{{/empty}}")
        assert result == {"empty": "section"}

    def test_section_precedence_over_string(self) -> None:
        """A variable used as both a section and a plain var — section wins."""
        formatter = MustacheFormatter()
        # {{var}} appears as string, but {{#var}} as section: section takes precedence
        result = formatter.extract_variables_with_types("{{var}} and {{#var}}yes{{/var}}")
        assert result["var"] == "section"

    def test_mixed_section_and_string_vars(self) -> None:
        formatter = MustacheFormatter()
        template = "Query: {{query}}\n{{#docs}}{{.}}{{/docs}}"
        result = formatter.extract_variables_with_types(template)
        assert result["query"] == "string"
        assert result["docs"] == "section"

    def test_dotted_path_extracts_root_only(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("{{user.name}} lives in {{user.city}}")
        # Dotted path lookups need root object passthrough
        assert result == {"user": "section"}

    def test_empty_template(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("No variables here")
        assert result == {}

    def test_string_type_not_overwritten_by_another_string(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("{{x}} and {{x}} again")
        assert result == {"x": "string"}

    def test_nested_vars_inside_section_not_extracted_as_top_level(self) -> None:
        """Inner variables of a section (e.g. {{name}} inside {{#users}}) live in
        the section's child parse tree and should NOT appear as top-level variables."""
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("{{#users}}{{name}} - {{email}}{{/users}}")
        # Only the section variable 'users' is top-level
        assert result == {"users": "section"}
        assert "name" not in result
        assert "email" not in result

    def test_vars_inside_inverted_section_are_extracted(self) -> None:
        """An inverted section renders against the template's own variables."""
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types("{{^urgent}}{{customer_name}}{{/urgent}}")
        assert result == {"urgent": "section", "customer_name": "string"}

    def test_sections_inside_inverted_section_are_extracted(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types(
            "{{^done}}{{#steps}}{{name}}{{/steps}}{{/done}}"
        )
        assert result == {"done": "section", "steps": "section"}

    def test_inverted_section_inside_section_reads_item_vars(self) -> None:
        formatter = MustacheFormatter()
        result = formatter.extract_variables_with_types(
            "{{#users}}{{^admin}}{{name}}{{/admin}}{{/users}}"
        )
        assert result == {"users": "section"}

    def test_inverted_section_vars_render(self) -> None:
        template = PromptTemplate(template="{{^urgent}}Dear {{customer_name}},{{/urgent}}")
        assert set(template.variables) == {
            "urgent",
            "customer_name",
        }
        rendered = template.render({"urgent": False, "customer_name": "Ada"})
        assert rendered[0]["content"] == "Dear Ada,"


# ---------------------------------------------------------------------------
# extract_variables_with_types — FStringFormatter (all string)
# ---------------------------------------------------------------------------


class TestFStringFormatterExtractVariablesWithTypes:
    def test_all_string_types(self) -> None:
        formatter = FStringFormatter()
        result = formatter.extract_variables_with_types("Hello {name}, count={count}")
        assert result == {"name": "string", "count": "string"}

    def test_empty_template(self) -> None:
        formatter = FStringFormatter()
        result = formatter.extract_variables_with_types("No variables here")
        assert result == {}

    def test_format_spec_vars_keep_their_value(self) -> None:
        formatter = FStringFormatter()
        result = formatter.extract_variables_with_types("{score:.2f} by {name} on turn {turn:03d}")
        assert result == {"score": "section", "name": "string", "turn": "section"}

    def test_conversion_vars_keep_their_value(self) -> None:
        formatter = FStringFormatter()
        result = formatter.extract_variables_with_types("{doc!r} for {name}")
        assert result == {"doc": "section", "name": "string"}

    def test_format_spec_takes_precedence_over_plain_field(self) -> None:
        formatter = FStringFormatter()
        result = formatter.extract_variables_with_types("{score} rounds to {score:.2f}")
        assert result == {"score": "section"}


_CANARY_ENV_VAR = "PHOENIX_EVALS_TEMPLATE_TEST_CANARY"
_CANARY_VALUE = "canary-4c1d9e"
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


class TestFStringFormatterFieldAccess:
    @pytest.fixture(autouse=True)
    def _set_canary(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(_CANARY_ENV_VAR, _CANARY_VALUE)

    @pytest.mark.parametrize(
        "prompt_template",
        [
            pytest.param(
                PromptTemplate(
                    template="Judge: {answer." + _MODEL_TO_ENVIRON + "}",
                    template_format=TemplateFormat.F_STRING,
                ),
                id="prompt-template",
            ),
            pytest.param(
                phoenix_prompt_to_prompt_template(
                    {
                        "template_type": "CHAT",
                        "template_format": "F_STRING",
                        "template": {
                            "type": "chat",
                            "messages": [
                                {
                                    "role": "user",
                                    "content": "Judge: {answer." + _MODEL_TO_ENVIRON + "}",
                                }
                            ],
                        },
                    }
                ),
                id="phoenix-prompt",
            ),
        ],
    )
    def test_model_value_cannot_reach_process_environment(
        self, prompt_template: PromptTemplate
    ) -> None:
        with pytest.raises(PhoenixTemplateRenderError) as exc_info:
            prompt_template.render({"answer": _Answer()})
        assert _CANARY_VALUE not in str(exc_info.value)

    def test_formatter_rejects_model_value_chain(self) -> None:
        with pytest.raises(PhoenixTemplateRenderError) as exc_info:
            FStringFormatter().render(
                "Judge: {answer." + _MODEL_TO_ENVIRON + "}", {"answer": _Answer()}
            )
        assert _CANARY_VALUE not in str(exc_info.value)

    def test_auto_detected_template_rejects_private_attribute(self) -> None:
        assert detect_template_format("Note: {ctx._private_note}") == TemplateFormat.F_STRING
        template = PromptTemplate(template="Note: {ctx._private_note}")
        with pytest.raises(PhoenixTemplateRenderError) as exc_info:
            template.render({"ctx": _Context()})
        assert "private-note-value" not in str(exc_info.value)

    @pytest.mark.parametrize(
        "template",
        [
            pytest.param("{0}", id="index"),
            pytest.param("{}", id="auto-number"),
            pytest.param("{0[answer]}", id="index-then-key"),
            pytest.param("{0[answer]." + _MODEL_TO_ENVIRON + "}", id="index-then-chain"),
            pytest.param("{label:{0}}", id="index-in-format-spec"),
        ],
    )
    def test_positional_fields_are_rejected(self, template: str) -> None:
        variables = {"label": "ok", "answer": _Answer(), "api_key": _SECRET_VALUE}
        with pytest.raises(PhoenixTemplateRenderError) as exc_info:
            FStringFormatter().render(template, variables)
        assert _SECRET_VALUE not in str(exc_info.value)
        assert _CANARY_VALUE not in str(exc_info.value)

    @pytest.mark.parametrize(
        "template, variables",
        [
            pytest.param("{ctx._private_note}", {"ctx": _Context()}, id="private-attribute"),
            pytest.param("{answer.__class__}", {"answer": _Answer()}, id="dunder-attribute"),
            pytest.param("{label.__class__.__name__}", {"label": "ok"}, id="dunder-on-str"),
            pytest.param("{data[_hidden]}", {"data": {"_hidden": "x"}}, id="private-key"),
            pytest.param("{data._hidden}", {"data": {"_hidden": "x"}}, id="private-dotted-key"),
        ],
    )
    def test_names_starting_with_underscore_are_rejected(
        self, template: str, variables: Dict[str, Any]
    ) -> None:
        with pytest.raises(PhoenixTemplateRenderError):
            FStringFormatter().render(template, variables)

    @pytest.mark.parametrize(
        "template, variables",
        [
            pytest.param("{ctx.read_note}", {"ctx": _Context()}, id="method"),
            pytest.param("{answer.model_dump}", {"answer": _Answer()}, id="model-method"),
            pytest.param("{label.upper}", {"label": "ok"}, id="builtin-method"),
            pytest.param("{handler.label}", {"handler": _Context.read_note}, id="from-function"),
            pytest.param("{cls.read_note}", {"cls": _Context}, id="from-class"),
        ],
    )
    def test_steps_into_code_are_rejected(self, template: str, variables: Dict[str, Any]) -> None:
        with pytest.raises(PhoenixTemplateRenderError) as exc_info:
            FStringFormatter().render(template, variables)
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
            with pytest.raises(PhoenixTemplateRenderError, match="can only read into data values"):
                FStringFormatter().render(template, {"state": state})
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
        with pytest.raises(PhoenixTemplateRenderError) as exc_info:
            FStringFormatter().render(template, {"label": "ok", "secret": _SECRET_VALUE})
        assert _SECRET_VALUE not in str(exc_info.value)

    def test_format_spec_fields_follow_the_same_rules(self) -> None:
        with pytest.raises(PhoenixTemplateRenderError) as exc_info:
            FStringFormatter().render(
                "{label:{answer." + _MODEL_TO_ENVIRON + "}}",
                {"label": "ok", "answer": _Answer()},
            )
        assert _CANARY_VALUE not in str(exc_info.value)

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
    def test_width_and_precision_are_capped(self, template: str, variables: Dict[str, Any]) -> None:
        with pytest.raises(PhoenixTemplateRenderError, match="larger than 1000"):
            FStringFormatter().render(template, variables)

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
                "true 3 null",
                id="scalars",
            ),
            pytest.param("{user.name}", {"user.name": "dotted"}, "dotted", id="dotted-key"),
            pytest.param(
                '{{"debug": true}} {env}', {"env": "prod"}, '{"debug": true} prod', id="json"
            ),
        ],
    )
    def test_data_fields_render(
        self, template: str, variables: Dict[str, Any], expected: str
    ) -> None:
        assert FStringFormatter().render(template, variables) == expected

    def test_missing_variable_raises_key_error(self) -> None:
        with pytest.raises(KeyError):
            FStringFormatter().render("{missing}", {})


# ---------------------------------------------------------------------------
# Rendering non-string values
# ---------------------------------------------------------------------------


class TestNonStringValuesRenderAsJson:
    @pytest.mark.parametrize(
        "template, template_format",
        [
            pytest.param("Context: {{doc}}", TemplateFormat.MUSTACHE, id="mustache"),
            pytest.param("Context: {doc}", TemplateFormat.F_STRING, id="f-string"),
        ],
    )
    def test_dict_values_render_as_json(
        self, template: str, template_format: TemplateFormat
    ) -> None:
        prompt = PromptTemplate(template=template, template_format=template_format)
        rendered = prompt.render({"doc": {"text": "héllo", "tags": ["a", "b"], "n": 1}})
        assert rendered[0]["content"] == 'Context: {"text": "héllo", "tags": ["a", "b"], "n": 1}'

    def test_message_list_values_render_as_json(self) -> None:
        prompt = PromptTemplate(
            template=[
                {"role": "system", "content": "Labels: {{labels}}"},
                {"role": "user", "content": [{"type": "text", "text": "Flags: {{flags}}"}]},
            ]
        )
        rendered = prompt.render({"labels": ["good", "bad"], "flags": {"strict": True}})
        assert rendered[0]["content"] == 'Labels: ["good", "bad"]'
        assert rendered[1]["content"] == [{"type": "text", "text": 'Flags: {"strict": true}'}]

    def test_deprecated_template_values_render_as_json(self) -> None:
        with pytest.warns(DeprecationWarning):
            template = Template(template="Context: {{doc}}")
        assert template.render({"doc": {"text": "hello"}}) == 'Context: {"text": "hello"}'

    def test_values_json_cannot_represent_render_as_str(self) -> None:
        rendered = MustacheFormatter().render("Value: {{value}}", {"value": {1, 2}})
        assert rendered == "Value: {1, 2}"

    def test_mustache_section_values_keep_their_structure(self) -> None:
        rendered = MustacheFormatter().render(
            "{{#docs}}- {{text}}\n{{/docs}}{{^docs}}none{{/docs}}",
            {"docs": [{"text": "a"}, {"text": "b"}]},
        )
        assert rendered == "- a\n- b\n"

    def test_mustache_dotted_lookup_reads_root_object(self) -> None:
        rendered = MustacheFormatter().render("{{user.name}}", {"user": {"name": "Ada"}})
        assert rendered == "Ada"

    def test_mustache_template_cannot_reach_caller_objects(self) -> None:
        class User:
            def __init__(self) -> None:
                self.name = "alice"
                self._secret = "canary"

            def greet(self) -> str:
                return "called"

        formatter = MustacheFormatter()
        # An object that is not plain data is refused outright, so no
        # template can read its attributes or call its methods.
        for template in ("{{user._secret}}", "{{user.greet}}", "{{#user}}x{{/user}}"):
            with pytest.raises(PhoenixTemplateRenderError):
                formatter.render(template, {"user": User()})
        # The same values as plain data still render.
        assert formatter.render("{{user.name}}", {"user": {"name": "alice"}}) == "alice"

    def test_mustache_section_values_keep_truthiness_and_iteration(self) -> None:
        from collections import namedtuple
        from datetime import date
        from decimal import Decimal

        formatter = MustacheFormatter()
        conditional = "{{#b}}yes{{/b}}{{^b}}no{{/b}}"
        assert formatter.render(conditional, {"b": Decimal(0)}) == "no"
        assert formatter.render(conditional, {"b": Decimal("1.5")}) == "yes"
        assert formatter.render("{{#g}}[{{.}}]{{/g}}", {"g": range(2)}) == "[0][1]"
        assert formatter.render("{{#g}}[{{.}}]{{/g}}", {"g": (i for i in range(2))}) == "[0][1]"
        assert formatter.render("{{#g}}[{{.}}]{{/g}}", {"g": frozenset({1})}) == "[1]"
        assert formatter.render("{{#g}}[{{.}}]{{/g}}", {"g": {1, 2}}) in ("[1][2]", "[2][1]")
        point = namedtuple("Point", ["x", "y"])(3, 4)
        assert formatter.render("{{p.x}}/{{p.y}}", {"p": point}) == "3/4"
        assert formatter.render("{{#d}}{{.}}{{/d}}", {"d": date(2020, 1, 1)}) == "2020-01-01"

    def test_mustache_numpy_scalars_keep_truthiness(self) -> None:
        np = pytest.importorskip("numpy")
        formatter = MustacheFormatter()
        conditional = "{{#b}}yes{{/b}}{{^b}}no{{/b}}"
        assert formatter.render(conditional, {"b": np.bool_(False)}) == "no"
        assert formatter.render(conditional, {"b": np.bool_(True)}) == "yes"
        assert formatter.render(conditional, {"b": np.int64(0)}) == "no"
        assert formatter.render(conditional, {"b": np.float64(0.0)}) == "no"
        assert formatter.render("{{#g}}[{{.}}]{{/g}}", {"g": np.array([1, 2])}) == "[1][2]"
        assert formatter.render(conditional, {"b": np.array(0)}) == "no"

    def test_mustache_string_subclass_cannot_leak(self) -> None:
        class S(str):
            secret = "canary"

            def leak(self) -> str:
                return "called"

        formatter = MustacheFormatter()
        rendered = formatter.render(
            "{{#a}}{{x.secret}}|{{x.leak}}{{/a}}{{x}}", {"a": True, "x": S("hi")}
        )
        assert rendered == "|hi"

    def test_f_string_format_spec_formats_original_value(self) -> None:
        rendered = FStringFormatter().render(
            "{score:.2f} ({score}), turn {turn:03d}", {"score": 0.87654, "turn": 7}
        )
        assert rendered == "0.88 (0.87654), turn 007"

    @pytest.mark.parametrize(
        "value, expected",
        [
            pytest.param({"a": 1}, '|{"a": 1}  |', id="dict"),
            pytest.param([1, 2], "|[1, 2]    |", id="list"),
            pytest.param(None, "|null      |", id="none"),
            pytest.param("text", "|text      |", id="string"),
            pytest.param(7, "|7         |", id="int"),
        ],
    )
    def test_f_string_format_spec_on_json_value_formats_its_json(
        self, value: Any, expected: str
    ) -> None:
        assert FStringFormatter().render("|{value:<10}|", {"value": value}) == expected

    def test_f_string_conversion_uses_python_value(self) -> None:
        rendered = FStringFormatter().render("{doc!r}", {"doc": {"a": 1}})
        assert rendered == "{'a': 1}"


# ---------------------------------------------------------------------------
# PromptTemplate.variable_types property
# ---------------------------------------------------------------------------


class TestPromptTemplateVariableTypes:
    def test_string_template_all_string(self) -> None:
        pt = PromptTemplate(template="Rate: {{query}} vs {{reference}}")
        vt = pt.variable_types
        assert vt == {"query": "string", "reference": "string"}

    def test_string_template_section_detected(self) -> None:
        pt = PromptTemplate(template="{{#items}}{{.}}{{/items}}")
        vt = pt.variable_types
        assert vt["items"] == "section"

    def test_message_list_all_string(self) -> None:
        messages = [
            {"role": "system", "content": "You are helpful."},
            {"role": "user", "content": "Rate: {{query}} vs {{reference}}"},
        ]
        pt = PromptTemplate(template=messages)
        vt = pt.variable_types
        assert vt == {"query": "string", "reference": "string"}

    def test_message_list_with_section(self) -> None:
        messages = [
            {"role": "system", "content": "Context: {{#docs}}{{.}}{{/docs}}"},
            {"role": "user", "content": "{{query}}"},
        ]
        pt = PromptTemplate(template=messages)
        vt = pt.variable_types
        assert vt["docs"] == "section"
        assert vt["query"] == "string"

    def test_section_precedence_across_messages(self) -> None:
        """If a var is string in one message and section in another, section wins."""
        messages = [
            {"role": "system", "content": "{{items}}"},
            {"role": "user", "content": "{{#items}}{{.}}{{/items}}"},
        ]
        pt = PromptTemplate(template=messages)
        assert pt.variable_types["items"] == "section"

    def test_fstring_template_all_string(self) -> None:
        pt = PromptTemplate(
            template="Rate: {query} vs {reference}", template_format=TemplateFormat.F_STRING
        )
        vt = pt.variable_types
        assert vt == {"query": "string", "reference": "string"}

    def test_mustache_dotted_lookup_requires_root_object_passthrough(self) -> None:
        pt = PromptTemplate(template="User: {{user.name}}")
        assert pt.variable_types == {"user": "section"}

    def test_copied_prompt_template_retains_variable_types(self) -> None:
        original = PromptTemplate(template="{{#items}}{{.}}{{/items}} query: {{query}}")
        copied = PromptTemplate(template=original)
        assert copied.variable_types["items"] == "section"
        assert copied.variable_types["query"] == "string"


class TestTemplateFormatDetection:
    @pytest.mark.parametrize(
        "template,expected",
        [
            ("Hello {{name}}", TemplateFormat.MUSTACHE),
            ("{{user}} said: {{message}}", TemplateFormat.MUSTACHE),
            ("Hello {name}", TemplateFormat.F_STRING),
            ("{user} said: {message}", TemplateFormat.F_STRING),
            ('Config: {"debug": true} for {environment}', TemplateFormat.F_STRING),
            ('Data: {"items": [1, 2, 3]} processed by {processor}', TemplateFormat.F_STRING),
            ('Config: {{"debug": true}} for {environment}', TemplateFormat.F_STRING),
            ('JSON: {{"key": "value"}} and user {user_id}', TemplateFormat.F_STRING),
            ('Pure JSON: {{"key": "value"}}', TemplateFormat.MUSTACHE),
            ('{{"debug": true, "timeout": 30}}', TemplateFormat.MUSTACHE),
            ("User {{user}} and {env}", TemplateFormat.MUSTACHE),
            ("{{name}} in environment {env}", TemplateFormat.MUSTACHE),
            ("No variables here", TemplateFormat.MUSTACHE),
            ("Numbers: {123} and {true}", TemplateFormat.F_STRING),
            ("Python literals: {True} and {False}", TemplateFormat.MUSTACHE),
            ("Mixed: {None} and {null}", TemplateFormat.F_STRING),
            ("Score: {score:.2f}", TemplateFormat.F_STRING),
            ("Turn {turn:03d} of {total:,}", TemplateFormat.F_STRING),
            ("Label: {label:>10} ({ratio:.1%})", TemplateFormat.F_STRING),
            ("First item: {items[0]}", TemplateFormat.F_STRING),
            ("Answer: {answer!r}", TemplateFormat.F_STRING),
            ("{user.name} rated {scores[0]:.1f}", TemplateFormat.F_STRING),
            ('Score {score:.2f} for {"key": "value"}', TemplateFormat.F_STRING),
            ('Pure JSON: {"key": "value"}', TemplateFormat.MUSTACHE),
            ('Nested JSON: {"key": {"inner": [1, 2]}}', TemplateFormat.MUSTACHE),
            ("List JSON: {[1, 2, 3]}", TemplateFormat.MUSTACHE),
            ("Prose: {name: John Smith}", TemplateFormat.MUSTACHE),
            ("Hi {user-name}", TemplateFormat.F_STRING),
            ("Hi {first name}", TemplateFormat.F_STRING),
            ("Hi {é}", TemplateFormat.F_STRING),
            ("Pi: {3.14} and {1e5}", TemplateFormat.MUSTACHE),
        ],
    )
    def test_format_detection(self, template: str, expected: TemplateFormat) -> None:
        detected = detect_template_format(template)
        assert detected == expected, f"Failed for: {template}"

    def test_detected_format_spec_template_renders(self) -> None:
        rendered = PromptTemplate(template="Score: {score:.2f}, first: {items[0]}").render(
            {"score": 0.87654, "items": ["a", "b"]}
        )
        assert rendered[0]["content"] == "Score: 0.88, first: a"


class TestFormatters:
    def test_mustache_formatter(self) -> None:
        formatter = MustacheFormatter()
        template = "Hello {{name}}, welcome to {{place}}"
        variables = {"name": "Alice", "place": "Phoenix"}

        result = formatter.render(template, variables)
        assert result == "Hello Alice, welcome to Phoenix"

        extracted_vars = formatter.extract_variables(template)
        assert set(extracted_vars) == {"name", "place"}

    def test_fstring_formatter(self) -> None:
        formatter = FStringFormatter()
        template = "Hello {name}, welcome to {place}"
        variables = {"name": "Alice", "place": "Phoenix"}

        result = formatter.render(template, variables)
        assert result == "Hello Alice, welcome to Phoenix"

        extracted_vars = formatter.extract_variables(template)
        assert set(extracted_vars) == {"name", "place"}

    def test_fstring_formatter_with_json(self) -> None:
        formatter = FStringFormatter()
        template = 'Config: {{"debug": true, "timeout": 30}} for {environment} and {user}'
        variables = {"environment": "prod", "user": "alice"}

        result = formatter.render(template, variables)
        expected = 'Config: {"debug": true, "timeout": 30} for prod and alice'
        assert result == expected

        extracted_vars = formatter.extract_variables(template)
        assert set(extracted_vars) == {"environment", "user"}

    def test_mustache_extract_variables_uses_root_for_dotted_paths(self) -> None:
        formatter = MustacheFormatter()
        template = "Hello {{user.name}} from {{user.company}}"
        extracted_vars = formatter.extract_variables(template)
        assert set(extracted_vars) == {"user"}

    @pytest.mark.parametrize("partial_location", ["relative", "parent-relative", "absolute"])
    def test_mustache_partials_do_not_load_files(
        self, partial_location: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (tmp_path / "included.mustache").write_text("PARTIAL-FILE-CONTENTS")
        monkeypatch.chdir(tmp_path)
        partial_names = {
            "relative": "included",
            "parent-relative": f"../{tmp_path.name}/included",
            "absolute": str(tmp_path / "included"),
        }
        template = "A{{> " + partial_names[partial_location] + "}}B"
        assert MustacheFormatter().render(template, {}) == "AB"


class TestFormatterFactory:
    def test_create_formatters(self) -> None:
        mustache_formatter = FormatterFactory.create(TemplateFormat.MUSTACHE)
        assert isinstance(mustache_formatter, MustacheFormatter)

        fstring_formatter = FormatterFactory.create(TemplateFormat.F_STRING)
        assert isinstance(fstring_formatter, FStringFormatter)

    def test_auto_detect_and_create(self) -> None:
        mustache_formatter = FormatterFactory.auto_detect_and_create("Hello {{name}}")
        assert isinstance(mustache_formatter, MustacheFormatter)

        fstring_formatter = FormatterFactory.auto_detect_and_create("Hello {name}")
        assert isinstance(fstring_formatter, FStringFormatter)


class TestTemplate:
    @pytest.mark.parametrize(
        "template_str,format_type,expected_format,expected_vars",
        [
            ("Classify: {{text}}", None, TemplateFormat.MUSTACHE, ["text"]),
            ("Classify: {text}", None, TemplateFormat.F_STRING, ["text"]),
            (
                'Analyze: {{"config": true}} for {user_id}',
                None,
                TemplateFormat.F_STRING,
                ["user_id"],
            ),
            ("Classify: {{text}}", TemplateFormat.MUSTACHE, TemplateFormat.MUSTACHE, ["text"]),
            ("Classify: {text}", TemplateFormat.F_STRING, TemplateFormat.F_STRING, ["text"]),
        ],
    )
    def test_template_creation(
        self,
        template_str: str,
        format_type: Optional[TemplateFormat],
        expected_format: TemplateFormat,
        expected_vars: List[str],
    ) -> None:
        if format_type is None:
            template = Template(template=template_str)
        else:
            template = Template(template=template_str, template_format=format_type)

        assert template.template_format == expected_format
        assert template.variables == expected_vars

    @pytest.mark.parametrize(
        "template_str,format_type,variables,expected",
        [
            ("Hello {{name}}", TemplateFormat.MUSTACHE, {"name": "Alice"}, "Hello Alice"),
            (
                "{{user}}: {{message}}",
                TemplateFormat.MUSTACHE,
                {"user": "Bob", "message": "Hi"},
                "Bob: Hi",
            ),
            ("Hello {name}", TemplateFormat.F_STRING, {"name": "Alice"}, "Hello Alice"),
            (
                "{user}: {message}",
                TemplateFormat.F_STRING,
                {"user": "Bob", "message": "Hi"},
                "Bob: Hi",
            ),
            (
                'Config: {{"debug": true}} for {env}',
                TemplateFormat.F_STRING,
                {"env": "prod"},
                'Config: {"debug": true} for prod',
            ),
        ],
    )
    def test_template_rendering(
        self,
        template_str: str,
        format_type: TemplateFormat,
        variables: Dict[str, str],
        expected: str,
    ) -> None:
        template = Template(template=template_str, template_format=format_type)
        result = template.render(variables)
        assert result == expected

    def test_template_validation(self) -> None:
        with pytest.raises(ValueError, match="Template cannot be empty"):
            Template(template="")

        template = Template(template="Hello {name}", template_format=TemplateFormat.F_STRING)
        with pytest.raises(TypeError, match="Variables must be a dictionary"):
            template.render("invalid")  # type: ignore

    def test_ambiguous_template_handling(self) -> None:
        ambiguous_template = 'Config: {{"debug": true}} for analysis'

        template_fstring = Template(
            template=ambiguous_template,
            template_format=TemplateFormat.F_STRING,
        )
        result_fstring = template_fstring.render({})
        assert result_fstring == 'Config: {"debug": true} for analysis'

        template_mustache = Template(
            template=ambiguous_template,
            template_format=TemplateFormat.MUSTACHE,
        )
        result_mustache = template_mustache.render({'"debug": true': "REPLACED"})
        assert result_mustache == "Config: REPLACED for analysis"

    def test_complex_real_world_template(self) -> None:
        template = Template(
            template="""
Given this configuration:
{{
    "model_settings": {{
        "temperature": 0.3,
        "max_tokens": 150,
        "response_format": {{"type": "json_object"}}
    }},
    "evaluation_criteria": ["accuracy", "relevance", "coherence"]
}}

Analyze the following text for user {user_id} in environment {environment}:
"{text}"

Consider the previous conversation context if available.
            """.strip(),
            template_format=TemplateFormat.F_STRING,
        )

        result = template.render(
            {"user_id": "user_123", "environment": "production", "text": "This is a test message"}
        )

        assert "user_123" in result
        assert "production" in result
        assert "This is a test message" in result
        assert '"temperature": 0.3' in result
        assert '"response_format": {"type": "json_object"}' in result


def test_dot_delimited_f_string_variables() -> None:
    class Hello:
        @property
        def world(self) -> str:
            return "why hello, world"

    template = Template(template="{hello.world}")
    assert isinstance(template._formatter, FStringFormatter)
    assert template.render({"hello.world": "hello! world!"}) == "hello! world!"
    assert template.render({"hello": Hello()}) == "why hello, world"
    assert template.variables == ["hello.world"]


class TestPromptTemplate:
    """Tests for the unified PromptTemplate class."""

    def test_string_template_creation(self) -> None:
        """Test creating PromptTemplate with a string."""
        template = PromptTemplate(template="Hello {name}")
        assert template.template == "Hello {name}"
        assert template.variables == ["name"]
        # template_format is None when auto-detected (delegated to content parts)
        assert template.template_format is None

    def test_message_list_template_creation(self) -> None:
        """Test creating PromptTemplate with a message list."""
        messages = [
            {"role": "system", "content": "You are {role}"},
            {"role": "user", "content": "Analyze {text}"},
        ]
        template = PromptTemplate(template=messages)
        assert template.template == messages
        assert set(template.variables) == {"role", "text"}

    def test_message_list_accepts_role_aliases(self) -> None:
        """A message list accepts the same role aliases the adapters do."""
        messages = [
            {"role": "developer", "content": "sys"},
            {"role": "human", "content": "q"},
            {"role": "ai", "content": "a"},
            {"role": "model", "content": "b"},
        ]
        rendered = PromptTemplate(template=messages).render({})
        assert [m["role"] for m in rendered] == [
            MessageRole.DEVELOPER,
            MessageRole.USER,
            MessageRole.AI,
            MessageRole.AI,
        ]

    def test_message_list_rejects_unknown_role(self) -> None:
        with pytest.raises(ValueError, match="Unknown message role"):
            PromptTemplate(template=[{"role": "wizard", "content": "hi"}])

    def test_message_template_non_string_role_raises_value_error(self) -> None:
        """A non-string, non-enum role is a clean ValueError, not a later AttributeError."""
        with pytest.raises(ValueError):
            MessageTemplate(role=None, content="hi")  # type: ignore[arg-type]

    def test_string_template_rendering(self) -> None:
        """Test rendering a string template."""
        template = PromptTemplate(template="Hello {name}, welcome to {place}")
        result = template.render({"name": "Alice", "place": "Phoenix"})
        # String templates now return List[Message] with single user message
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["role"].value == "user"  # MessageRole enum
        assert result[0]["content"] == "Hello Alice, welcome to Phoenix"

    def test_message_list_rendering(self) -> None:
        """Test rendering a message list template."""
        messages = [
            {"role": "system", "content": "You are {role}"},
            {"role": "user", "content": "Score this: {text}"},
        ]
        template = PromptTemplate(template=messages)
        result = template.render({"role": "a helpful assistant", "text": "hello world"})

        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["role"].value == "system"
        assert result[0]["content"] == "You are a helpful assistant"
        assert result[1]["role"].value == "user"
        assert result[1]["content"] == "Score this: hello world"

    def test_mustache_string_template(self) -> None:
        """Test PromptTemplate with mustache format."""
        template = PromptTemplate(
            template="Hello {{name}}", template_format=TemplateFormat.MUSTACHE
        )
        assert template.template_format == TemplateFormat.MUSTACHE
        assert template.variables == ["name"]
        result = template.render({"name": "Bob"})
        # String templates now return List[Message]
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["content"] == "Hello Bob"

    def test_mustache_message_list(self) -> None:
        """Test PromptTemplate with mustache format in messages."""
        messages = [{"role": "user", "content": "Hello {{name}}, rate {{text}}"}]
        template = PromptTemplate(template=messages, template_format=TemplateFormat.MUSTACHE)
        result = template.render({"name": "Alice", "text": "document"})

        assert isinstance(result, list)
        assert result[0]["content"] == "Hello Alice, rate document"

    def test_message_list_preserves_extra_fields(self) -> None:
        """Test that extra fields in messages are NOT preserved (Message TypedDict has only role and content)."""
        messages = [
            {"role": "user", "content": "Hello {name}", "id": 123, "metadata": {"key": "value"}}
        ]
        template = PromptTemplate(template=messages)
        result = template.render({"name": "Alice"})

        assert isinstance(result, list)
        assert result[0]["role"].value == "user"
        assert result[0]["content"] == "Hello Alice"
        # Extra fields are not preserved - Message TypedDict only has role and content
        assert "id" not in result[0]
        assert "metadata" not in result[0]

    def test_empty_string_raises_error(self) -> None:
        """Test that empty string template raises ValueError."""
        with pytest.raises(ValueError, match="Template cannot be empty"):
            PromptTemplate(template="")

    def test_invalid_variables_type_raises_error(self) -> None:
        """Test that invalid variables type raises TypeError."""
        template = PromptTemplate(template="Hello {name}")
        with pytest.raises(TypeError, match="Variables must be a dictionary"):
            template.render("invalid")  # type: ignore

    def test_message_without_content(self) -> None:
        """Test handling messages without content field - should raise error."""
        messages = [{"role": "user"}]
        # Messages without content should raise an error
        with pytest.raises(ValueError, match="must have a 'content' field"):
            PromptTemplate(template=messages)

    def test_mixed_variables_in_multiple_messages(self) -> None:
        """Test extracting variables from multiple messages with different variables."""
        messages = [
            {"role": "system", "content": "You are {role}"},
            {"role": "user", "content": "Analyze {text} for {user_id}"},
            {"role": "assistant", "content": "I will analyze the {text}"},
        ]
        template = PromptTemplate(template=messages)

        # All unique variables should be extracted
        assert set(template.variables) == {"role", "text", "user_id"}

    def test_auto_format_detection_for_messages(self) -> None:
        """Test that format detection works for individual messages."""
        messages = [{"role": "user", "content": "Hello {{name}}"}]
        template = PromptTemplate(template=messages)  # Auto-detect format

        result = template.render({"name": "Alice"})
        assert isinstance(result, list)
        assert result[0]["content"] == "Hello Alice"

    def test_invalid_template_type(self) -> None:
        """Test that invalid template type raises TypeError."""
        with pytest.raises(TypeError, match="Template must be str or list"):
            PromptTemplate(template=123)  # type: ignore

    @pytest.mark.parametrize(
        "template_input,expected_variables,render_vars,expected_content",
        [
            (
                "Hello {name}",
                ["name"],
                {"name": "Alice"},
                "Hello Alice",
            ),
            (
                [{"role": "user", "content": "Analyze {text}"}],
                ["text"],
                {"text": "hello world"},
                "Analyze hello world",
            ),
        ],
    )
    def test_prompt_template_accepts_prompt_template_instance(
        self,
        template_input: Any,
        expected_variables: List[str],
        render_vars: Dict[str, str],
        expected_content: str,
    ) -> None:
        """Test that PromptTemplate can accept another PromptTemplate instance."""
        original = PromptTemplate(template=template_input)
        copied = PromptTemplate(template=original)  # type: ignore[arg-type]

        assert copied.template == original.template
        assert copied.variables == expected_variables

        result = copied.render(render_vars)
        assert result[0]["content"] == expected_content

    def test_prompt_template_copying_preserves_format_override(self) -> None:
        """Test that template_format can be overridden when copying."""
        original = PromptTemplate(
            template="Hello {{name}}", template_format=TemplateFormat.MUSTACHE
        )
        copied = PromptTemplate(template=original, template_format=TemplateFormat.F_STRING)  # type: ignore[arg-type]

        assert copied.template_format == TemplateFormat.F_STRING
        assert copied.template == original.template

    def test_prompt_template_copying_renders_with_format_override(self) -> None:
        """Test that an overridden template_format is used for variables and rendering."""
        original = PromptTemplate(template="Hello {name}", template_format=TemplateFormat.F_STRING)
        copied = PromptTemplate(template=original, template_format=TemplateFormat.MUSTACHE)  # type: ignore[arg-type]

        assert copied.variables == []
        assert copied.render({"name": "Alice"})[0]["content"] == "Hello {name}"

    @pytest.mark.parametrize(
        "template_str,format_type,variables,expected",
        [
            ("Hello {{name}}", TemplateFormat.MUSTACHE, {"name": "Alice"}, "Hello Alice"),
            (
                "{{user}}: {{message}}",
                TemplateFormat.MUSTACHE,
                {"user": "Bob", "message": "Hi"},
                "Bob: Hi",
            ),
            ("Hello {name}", TemplateFormat.F_STRING, {"name": "Alice"}, "Hello Alice"),
            (
                "{user}: {message}",
                TemplateFormat.F_STRING,
                {"user": "Bob", "message": "Hi"},
                "Bob: Hi",
            ),
            (
                'Config: {{"debug": true}} for {env}',
                TemplateFormat.F_STRING,
                {"env": "prod"},
                'Config: {"debug": true} for prod',
            ),
        ],
    )
    def test_string_template_rendering_with_formats(
        self,
        template_str: str,
        format_type: TemplateFormat,
        variables: Dict[str, str],
        expected: str,
    ) -> None:
        """Test rendering string templates with explicit format types."""
        template = PromptTemplate(template=template_str, template_format=format_type)
        result = template.render(variables)
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["content"] == expected

    def test_ambiguous_template_handling(self) -> None:
        """Test handling of ambiguous templates with explicit format specification."""
        ambiguous_template = 'Config: {{"debug": true}} for analysis'

        template_fstring = PromptTemplate(
            template=ambiguous_template,
            template_format=TemplateFormat.F_STRING,
        )
        result_fstring = template_fstring.render({})
        assert isinstance(result_fstring, list)
        assert result_fstring[0]["content"] == 'Config: {"debug": true} for analysis'

        template_mustache = PromptTemplate(
            template=ambiguous_template,
            template_format=TemplateFormat.MUSTACHE,
        )
        result_mustache = template_mustache.render({'"debug": true': "REPLACED"})
        assert isinstance(result_mustache, list)
        assert result_mustache[0]["content"] == "Config: REPLACED for analysis"

    def test_complex_real_world_template(self) -> None:
        """Test complex real-world template with mixed JSON and variables."""
        template = PromptTemplate(
            template="""
Given this configuration:
{{
    "model_settings": {{
        "temperature": 0.3,
        "max_tokens": 150,
        "response_format": {{"type": "json_object"}}
    }},
    "evaluation_criteria": ["accuracy", "relevance", "coherence"]
}}

Analyze the following text for user {user_id} in environment {environment}:
"{text}"

Consider the previous conversation context if available.
            """.strip(),
            template_format=TemplateFormat.F_STRING,
        )

        result = template.render(
            {"user_id": "user_123", "environment": "production", "text": "This is a test message"}
        )

        assert isinstance(result, list)
        assert len(result) == 1
        content = result[0]["content"]
        assert "user_123" in content
        assert "production" in content
        assert "This is a test message" in content
        assert '"temperature": 0.3' in content
        assert '"response_format": {"type": "json_object"}' in content

    def test_dot_delimited_f_string_variables(self) -> None:
        """Test dot-delimited variable names in f-string format."""

        class Hello:
            @property
            def world(self) -> str:
                return "why hello, world"

        template = PromptTemplate(template="{hello.world}")
        assert template.variables == ["hello.world"]

        # Test with dot-delimited key
        result = template.render({"hello.world": "hello! world!"})
        assert isinstance(result, list)
        assert result[0]["content"] == "hello! world!"

        # Test with object access
        result = template.render({"hello": Hello()})
        assert isinstance(result, list)
        assert result[0]["content"] == "why hello, world"

    def test_message_list_with_ambiguous_templates(self) -> None:
        """Test message list templates with ambiguous content."""
        # For F_STRING format, use f-string syntax
        messages_fstring = [
            {"role": "system", "content": 'Config: {{"debug": true}}'},
            {"role": "user", "content": "Analyze {text} in {env}"},
        ]

        # With F_STRING format, JSON should be preserved and f-string vars rendered
        template_fstring = PromptTemplate(
            template=messages_fstring, template_format=TemplateFormat.F_STRING
        )
        result = template_fstring.render({"text": "data", "env": "prod"})
        assert isinstance(result, list)
        assert result[0]["content"] == 'Config: {"debug": true}'
        assert result[1]["content"] == "Analyze data in prod"

        # For MUSTACHE format, use Mustache syntax
        messages_mustache = [
            {"role": "system", "content": 'Config: {{"debug": true}}'},
            {"role": "user", "content": "Analyze {{text}} in {{env}}"},
        ]

        # With MUSTACHE format, JSON becomes a variable and Mustache vars are rendered
        template_mustache = PromptTemplate(
            template=messages_mustache, template_format=TemplateFormat.MUSTACHE
        )
        result = template_mustache.render(
            {'"debug": true': "REPLACED", "text": "data", "env": "prod"}
        )
        assert isinstance(result, list)
        assert result[0]["content"] == "Config: REPLACED"
        assert result[1]["content"] == "Analyze data in prod"


# ---------------------------------------------------------------------------
# normalize_role
# ---------------------------------------------------------------------------


class TestNormalizeRole:
    @pytest.mark.parametrize(
        "alias,expected",
        [
            ("user", MessageRole.USER),
            ("human", MessageRole.USER),
            ("User", MessageRole.USER),
            ("  HUMAN ", MessageRole.USER),
            ("assistant", MessageRole.AI),
            ("ai", MessageRole.AI),
            ("AI", MessageRole.AI),
            ("model", MessageRole.AI),
            ("Model", MessageRole.AI),
            ("system", MessageRole.SYSTEM),
            ("developer", MessageRole.DEVELOPER),
            ("Developer", MessageRole.DEVELOPER),
        ],
    )
    def test_string_aliases_map_to_canonical_role(self, alias: str, expected: MessageRole) -> None:
        assert normalize_role(alias) == expected

    def test_message_role_enum_passthrough(self) -> None:
        for role in MessageRole:
            assert normalize_role(role) is role

    def test_unknown_string_raises_with_alias_list(self) -> None:
        with pytest.raises(ValueError) as exc_info:
            normalize_role("tool")
        msg = str(exc_info.value)
        assert "tool" in msg
        assert "developer" in msg  # error should list valid aliases
        assert "user" in msg

    def test_non_string_raises(self) -> None:
        with pytest.raises(ValueError, match="must be a string or MessageRole"):
            normalize_role(42)

    def test_none_raises(self) -> None:
        with pytest.raises(ValueError, match="must be a string or MessageRole"):
            normalize_role(None)


# ---------------------------------------------------------------------------
# validate_message_dict
# ---------------------------------------------------------------------------


class TestValidateMessageDict:
    def test_happy_path_noop(self) -> None:
        # A valid message should not raise.
        validate_message_dict({"role": "user", "content": "hi"}, index=0)

    def test_happy_path_content_list(self) -> None:
        validate_message_dict(
            {"role": "user", "content": [{"type": "text", "text": "hi"}]}, index=0
        )

    def test_non_mapping_raises(self) -> None:
        with pytest.raises(ValueError, match="must be a mapping"):
            validate_message_dict("not a dict", index=3)

    def test_missing_role_raises(self) -> None:
        with pytest.raises(ValueError, match="index 2.*'role'"):
            validate_message_dict({"content": "x"}, index=2)

    def test_missing_content_raises(self) -> None:
        with pytest.raises(ValueError, match="index 1.*'content'"):
            validate_message_dict({"role": "user"}, index=1)

    def test_none_content_raises(self) -> None:
        with pytest.raises(ValueError, match="index 0.*None content"):
            validate_message_dict({"role": "user", "content": None}, index=0)

    def test_empty_string_content_raises(self) -> None:
        with pytest.raises(ValueError, match="empty string content"):
            validate_message_dict({"role": "user", "content": ""}, index=0)

    def test_empty_list_content_raises(self) -> None:
        with pytest.raises(ValueError, match="empty list content"):
            validate_message_dict({"role": "user", "content": []}, index=0)


# ---------------------------------------------------------------------------
# is_openai_native_message_dict
# ---------------------------------------------------------------------------


class TestIsOpenAINativeMessageDict:
    @pytest.mark.parametrize("role", ["tool", "function", "TOOL", " function "])
    def test_native_role_triggers_pass_through(self, role: str) -> None:
        assert is_openai_native_message_dict({"role": role, "content": "x"})

    def test_assistant_with_none_content_triggers_pass_through(self) -> None:
        assert is_openai_native_message_dict({"role": "assistant", "content": None})

    def test_unambiguous_keys_trigger_pass_through(self) -> None:
        for key in ("function_call", "tool_call_id", "tool_calls"):
            assert is_openai_native_message_dict({"role": "assistant", key: "x"}), key

    @pytest.mark.parametrize("role", ["assistant", "function", "tool"])
    def test_name_triggers_pass_through_only_on_native_roles(self, role: str) -> None:
        assert is_openai_native_message_dict({"role": role, "name": "fn", "content": "x"})

    @pytest.mark.parametrize("role", ["user", "system", "developer", "human", "ai", "model"])
    def test_name_alone_does_not_trigger_for_non_native_roles(self, role: str) -> None:
        # ``name`` on user/system/etc. is a label, not a transcript marker —
        # the dict should still flow through validate_message_dict + normalize_role.
        assert not is_openai_native_message_dict({"role": role, "name": "alice", "content": "hi"})

    def test_plain_user_message_is_not_native(self) -> None:
        assert not is_openai_native_message_dict({"role": "user", "content": "hi"})

    def test_plain_system_message_is_not_native(self) -> None:
        assert not is_openai_native_message_dict({"role": "system", "content": "be concise"})

    def test_assistant_with_string_content_is_not_native(self) -> None:
        assert not is_openai_native_message_dict({"role": "assistant", "content": "ok"})

    def test_non_string_role_falls_through_to_key_check(self) -> None:
        # MessageRole enums are objects, not strings — they shouldn't match the
        # role-based native-checks; only the unambiguous key set still applies.
        assert not is_openai_native_message_dict({"role": MessageRole.USER, "content": "hi"})
        assert is_openai_native_message_dict({"role": MessageRole.AI, "tool_calls": [{"id": "x"}]})


# ---------------------------------------------------------------------------
# classify_message_list_kind
# ---------------------------------------------------------------------------


class TestClassifyMessageListKind:
    def test_all_typed_returns_typed(self) -> None:
        prompt = [
            Message(role=MessageRole.SYSTEM, content="sys"),
            Message(role=MessageRole.USER, content="q"),
            Message(role=MessageRole.AI, content="a"),
        ]
        assert classify_message_list_kind(prompt) == "typed"

    def test_all_dicts_returns_dict(self) -> None:
        prompt = [
            {"role": "user", "content": "q"},
            {"role": "assistant", "content": "a"},
        ]
        assert classify_message_list_kind(prompt) == "dict"

    def test_mixed_typed_first_raises(self) -> None:
        prompt = [
            Message(role=MessageRole.USER, content="q"),
            {"role": "assistant", "content": "a"},
        ]
        with pytest.raises(ValueError, match="mixes typed Message"):
            classify_message_list_kind(prompt)

    def test_mixed_dict_first_raises(self) -> None:
        prompt = [
            {"role": "user", "content": "q"},
            Message(role=MessageRole.AI, content="a"),
        ]
        with pytest.raises(ValueError, match="mixes typed Message"):
            classify_message_list_kind(prompt)

    def test_non_mapping_entry_classified_as_dict(self) -> None:
        # Non-Mapping entries can't carry a MessageRole — they should fall on
        # the dict side and be rejected later by validate_message_dict.
        assert classify_message_list_kind([42]) == "dict"
