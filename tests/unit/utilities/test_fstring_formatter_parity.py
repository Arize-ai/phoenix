"""Parity tests for the f-string formatters in the server, the client, and evals.

Each package renders f-string templates with its own implementation. These
tests run one corpus through all three and check that they reject the same
fields and render the same output for ordinary templates.
"""

from typing import Any, Callable, Mapping

import pytest
from phoenix.client.utils.template_formatters import FStringBaseTemplateFormatter
from phoenix.client.utils.template_formatters import (
    TemplateFormatterError as ClientTemplateFormatterError,
)
from phoenix.evals.exceptions import PhoenixTemplateRenderError
from phoenix.evals.llm.prompts import FStringFormatter
from pydantic import BaseModel

from phoenix.utilities.template_formatters import FStringTemplateFormatter
from phoenix.utilities.template_formatters import (
    TemplateFormatterError as ServerTemplateFormatterError,
)

_CANARY_ENV_VAR = "PHOENIX_PARITY_TEMPLATE_TEST_CANARY"
_CANARY_VALUE = "canary-51a0c3"
_MODEL_TO_ENVIRON = f"model_dump.__globals__[sys].modules[os].environ[{_CANARY_ENV_VAR}]"
_SECRET_VALUE = "sk-not-a-format-spec"
_PRIVATE_VALUE = "private-note-value"


class _Answer(BaseModel):
    label: str = "correct"


class _Context:
    _private_note = _PRIVATE_VALUE


def _render_with_server(template: str, variables: Mapping[str, Any]) -> str:
    return FStringTemplateFormatter().format(template, **variables)


def _render_with_client(template: str, variables: Mapping[str, Any]) -> str:
    return FStringBaseTemplateFormatter().format(template, variables=variables)


def _render_with_evals(template: str, variables: Mapping[str, Any]) -> str:
    return FStringFormatter().render(template, dict(variables))


_FORMATTERS = [
    pytest.param(_render_with_server, ServerTemplateFormatterError, id="server"),
    pytest.param(_render_with_client, ClientTemplateFormatterError, id="client"),
    pytest.param(_render_with_evals, PhoenixTemplateRenderError, id="evals"),
]

_RENDER = Callable[[str, Mapping[str, Any]], str]


def _build_variables() -> dict[str, Any]:
    return {
        "label": "ok",
        "answer": _Answer(),
        "ctx": _Context(),
        "secret": _SECRET_VALUE,
        "data": {"_private": _PRIVATE_VALUE, "name": "Ada"},
        "items": ["first"],
    }


@pytest.fixture(autouse=True)
def _set_canary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(_CANARY_ENV_VAR, _CANARY_VALUE)


@pytest.mark.parametrize("render, error_type", _FORMATTERS)
@pytest.mark.parametrize(
    "template",
    [
        pytest.param("{answer." + _MODEL_TO_ENVIRON + "}", id="model-to-environ"),
        pytest.param("{label:{answer." + _MODEL_TO_ENVIRON + "}}", id="model-to-environ-in-spec"),
        pytest.param("{}", id="auto-number"),
        pytest.param("{0}", id="index"),
        pytest.param("{0[answer]}", id="index-then-key"),
        pytest.param("{ctx._private_note}", id="private-attribute"),
        pytest.param("{label:{ctx._private_note}}", id="private-attribute-in-spec"),
        pytest.param("{data[_private]}", id="private-key"),
        pytest.param("{data[__class__]}", id="dunder-key"),
        pytest.param("{answer.__class__}", id="dunder-attribute"),
        pytest.param("{label.__class__.__base__.__subclasses__}", id="dunder-on-str"),
        pytest.param("{label:{secret}}", id="value-as-spec"),
        pytest.param("{label:>{secret}}", id="value-in-spec"),
        pytest.param("{data.}", id="trailing-dot"),
        pytest.param("{data..name}", id="double-dot"),
        pytest.param("{data[]}", id="empty-brackets"),
        pytest.param("{items[--1]}", id="double-minus-index"),
        pytest.param("{items[\u00b2]}", id="unicode-superscript-index"),
        pytest.param("{items[" + "9" * 5000 + "]}", id="index-past-int-limit"),
        pytest.param("{label:>" + "9" * 5000 + "}", id="width-past-int-limit"),
    ],
)
def test_formatters_reject_the_same_fields(
    render: _RENDER, error_type: type[Exception], template: str
) -> None:
    with pytest.raises(error_type) as exc_info:
        render(template, _build_variables())
    message = str(exc_info.value)
    assert _CANARY_VALUE not in message
    assert _SECRET_VALUE not in message
    assert _PRIVATE_VALUE not in message


@pytest.mark.parametrize("render, error_type", _FORMATTERS)
@pytest.mark.parametrize(
    "template, variables, expected",
    [
        pytest.param("{name}", {"name": "Ada"}, "Ada", id="name"),
        pytest.param("{score:.2f}", {"score": 0.123}, "0.12", id="precision"),
        pytest.param(
            "{label:>6}|{label:<6}|{label:^6}", {"label": "ok"}, "    ok|ok    |  ok  ", id="align"
        ),
        pytest.param("{label:*^{width}}", {"label": "ok", "width": 6}, "**ok**", id="nested-spec"),
        pytest.param("{count:05d} {count:x}", {"count": 42}, "00042 2a", id="int-spec"),
        pytest.param("{label!r} {label!s}", {"label": "ok"}, "'ok' ok", id="conversion"),
        pytest.param("{answer.label}", {"answer": _Answer()}, "correct", id="model-field"),
        pytest.param("{user.name}", {"user": {"name": "Ada"}}, "Ada", id="dict-dotted"),
        pytest.param(
            "{user.name}",
            {"user": {"name": "Ada", "_data": "ignored", "__class__": "x", "__dict__": "y"}},
            "Ada",
            id="dict-with-internal-keys",
        ),
        pytest.param("{user[name]}", {"user": {"name": "Ada"}}, "Ada", id="dict-key"),
        pytest.param("{data[-1]}", {"data": {"-1": "neg"}}, "neg", id="negative-string-key"),
        pytest.param(
            "{user.address.city}",
            {"user": {"address": {"city": "Paris"}}},
            "Paris",
            id="nested-dict",
        ),
        pytest.param("{items[1][0]}", {"items": ["a", ["b"]]}, "b", id="list-index"),
        pytest.param(
            "{items[0].name}", {"items": [{"name": "first"}]}, "first", id="list-of-dicts"
        ),
        pytest.param("{pair[1]}", {"pair": ("a", "b")}, "b", id="tuple-index"),
        pytest.param('{{"debug": true}} {env}', {"env": "prod"}, '{"debug": true} prod', id="json"),
    ],
)
def test_formatters_render_data_fields_the_same(
    render: _RENDER,
    error_type: type[Exception],
    template: str,
    variables: dict[str, Any],
    expected: str,
) -> None:
    assert render(template, variables) == expected


@pytest.mark.parametrize(
    "render, expected",
    [
        pytest.param(_render_with_server, "True 3 None", id="server"),
        pytest.param(_render_with_client, "True 3 None", id="client"),
        # Evaluators read non-string values as JSON, so evals renders them as JSON.
        pytest.param(_render_with_evals, "true 3 null", id="evals"),
    ],
)
def test_formatters_render_scalars(render: _RENDER, expected: str) -> None:
    variables = {"flag": True, "count": 3, "empty": None}
    assert render("{flag} {count} {empty}", variables) == expected
