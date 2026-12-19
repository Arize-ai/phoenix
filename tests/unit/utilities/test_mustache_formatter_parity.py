"""Parity tests for the Mustache formatters in the server and the Python client.

The cases live in `mustache_render_cases.json`, which the TypeScript client's tests
also run, so all three renderers are checked against one set of expected results.
"""

import json
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Optional, TypedDict

import pytest
from phoenix.client.utils.template_formatters import MustacheBaseTemplateFormatter
from phoenix.client.utils.template_formatters import (
    TemplateFormatterError as ClientTemplateFormatterError,
)
from typing_extensions import NotRequired

from phoenix.utilities.template_formatters import MustacheTemplateFormatter
from phoenix.utilities.template_formatters import (
    TemplateFormatterError as ServerTemplateFormatterError,
)

_CASES_PATH = Path(__file__).parent / "mustache_render_cases.json"

_RendererName = Literal["server", "python_client", "ts_client"]


class _MustacheRenderCase(TypedDict):
    id: str
    template: str
    variables: dict[str, Any]
    expected_output: NotRequired[str]
    expected_error: NotRequired[bool]
    skip: NotRequired[dict[_RendererName, str]]


def _render_with_server(template: str, variables: Mapping[str, Any]) -> str:
    return MustacheTemplateFormatter().format(template, **variables)


def _render_with_python_client(template: str, variables: Mapping[str, Any]) -> str:
    return MustacheBaseTemplateFormatter().format(template, variables=variables)


_Render = Callable[[str, Mapping[str, Any]], str]

_RENDERERS: dict[_RendererName, tuple[_Render, type[Exception]]] = {
    "server": (_render_with_server, ServerTemplateFormatterError),
    "python_client": (_render_with_python_client, ClientTemplateFormatterError),
}


def _list_case_params() -> list[Any]:
    with _CASES_PATH.open(encoding="utf-8") as cases_file:
        cases: list[_MustacheRenderCase] = json.load(cases_file)["cases"]
    params: list[Any] = []
    for renderer_name in _RENDERERS:
        for case in cases:
            skip_reason: Optional[str] = case.get("skip", {}).get(renderer_name)
            marks = [pytest.mark.skip(reason=skip_reason)] if skip_reason else []
            params.append(
                pytest.param(renderer_name, case, id=f"{renderer_name}-{case['id']}", marks=marks)
            )
    return params


@pytest.mark.parametrize("renderer_name, case", _list_case_params())
def test_shared_mustache_case(renderer_name: _RendererName, case: _MustacheRenderCase) -> None:
    render, error_type = _RENDERERS[renderer_name]
    if case.get("expected_error"):
        with pytest.raises(error_type):
            render(case["template"], case["variables"])
    else:
        assert render(case["template"], case["variables"]) == case["expected_output"]
