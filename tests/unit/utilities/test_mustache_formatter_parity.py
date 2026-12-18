"""Parity tests for the Mustache formatters in the server and the Python client.

Both packages render Mustache templates with pystache. These tests run one corpus
through both and check that they render the same output and reject the same templates.
"""

from typing import Any, Callable, Mapping

import pytest
from phoenix.client.utils.template_formatters import MustacheBaseTemplateFormatter
from phoenix.client.utils.template_formatters import (
    TemplateFormatterError as ClientTemplateFormatterError,
)

from phoenix.utilities.template_formatters import MustacheTemplateFormatter
from phoenix.utilities.template_formatters import (
    TemplateFormatterError as ServerTemplateFormatterError,
)


def _render_with_server(template: str, variables: Mapping[str, Any]) -> str:
    return MustacheTemplateFormatter().format(template, **variables)


def _render_with_client(template: str, variables: Mapping[str, Any]) -> str:
    return MustacheBaseTemplateFormatter().format(template, variables=variables)


_FORMATTERS = [
    pytest.param(_render_with_server, ServerTemplateFormatterError, id="server"),
    pytest.param(_render_with_client, ClientTemplateFormatterError, id="client"),
]

_RENDERERS = [
    pytest.param(_render_with_server, id="server"),
    pytest.param(_render_with_client, id="client"),
]

_RENDER = Callable[[str, Mapping[str, Any]], str]


@pytest.mark.parametrize("render", _RENDERERS)
@pytest.mark.parametrize(
    "template, variables, expected_output",
    [
        pytest.param("{{ name }}", {"name": "world"}, "world", id="simple-variable"),
        pytest.param(
            "{{ input.query }}",
            {"input": {"query": "hello"}},
            "hello",
            id="dotted-name-reads-nested-value",
        ),
        pytest.param(
            "{{ question }}",
            {"question": "What does {{ answer }} mean?", "answer": "42"},
            "What does {{ answer }} mean?",
            id="value-with-tag-syntax-is-not-rendered",
        ),
        pytest.param("{{ html }}", {"html": "<b>&</b>"}, "<b>&</b>", id="no-html-escaping"),
        pytest.param("{{{ html }}}", {"html": "<b>"}, "<b>", id="triple-mustache"),
        pytest.param(
            "{{#items}}[{{ name }}]{{/items}}",
            {"items": [{"name": "a"}, {"name": "b"}]},
            "[a][b]",
            id="section-iterates-list",
        ),
        pytest.param(
            "{{#flag}}yes{{/flag}}{{^flag}}no{{/flag}}",
            {"flag": False},
            "no",
            id="inverted-section",
        ),
        pytest.param(
            "[{{ input.missing }}]",
            {"input": {"query": "hello"}},
            "[]",
            id="missing-nested-key-renders-empty",
        ),
        pytest.param("a{{> partial }}b", {}, "ab", id="partial-renders-empty"),
        pytest.param("a{{! comment }}b", {}, "ab", id="comment"),
        pytest.param(r"\{{ name }}", {"name": "world"}, r"\world", id="backslash-is-literal"),
    ],
)
def test_render_parity(
    render: _RENDER,
    template: str,
    variables: Mapping[str, Any],
    expected_output: str,
) -> None:
    assert render(template, variables) == expected_output


@pytest.mark.parametrize("render, error_type", _FORMATTERS)
@pytest.mark.parametrize(
    "template, variables",
    [
        pytest.param("{{ input.query }}", {}, id="missing-root-variable"),
        pytest.param(
            "{{ input.query }}", {"input.query": "hello"}, id="flat-dotted-key-is-not-a-root"
        ),
        pytest.param("{{#items}}", {"items": []}, id="unclosed-section"),
    ],
)
def test_error_parity(
    render: _RENDER,
    error_type: type[Exception],
    template: str,
    variables: Mapping[str, Any],
) -> None:
    with pytest.raises(error_type):
        render(template, variables)
