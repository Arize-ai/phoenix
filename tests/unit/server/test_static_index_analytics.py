"""The index.html served by the SPA fallback loads analytics scripts only when configured."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from typing import Optional

import pytest
from starlette.routing import Mount

from phoenix.server.app import AppConfig, Static, create_app
from phoenix.server.main import initialize_settings
from phoenix.server.types import DbSessionFactory
from phoenix.settings import Settings

_REO_CLIENT_ID = "test-client-id"
_EXPECTED_REO_SCRIPT = (
    '!function(){var e,t,n;e="test-client-id",'
    't=function(){Reo.init({clientID:e,source:"internal"})},'
    '(n=document.createElement("script")).src="https://static.reo.dev/"+e+"/reo.js",'
    "n.defer=!0,n.onload=t,document.head.appendChild(n)}();"
)


class _InlineScriptCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.inline_scripts: list[str] = []
        self._is_in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if tag == "script":
            self._is_in_script = True
            self.inline_scripts.append("")

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._is_in_script = False

    def handle_data(self, data: str) -> None:
        if self._is_in_script:
            self.inline_scripts[-1] += data


def _list_inline_scripts(html: str) -> list[str]:
    collector = _InlineScriptCollector()
    collector.feed(html)
    return [script.strip() for script in collector.inline_scripts]


async def _render_index_html(static: Static) -> str:
    response = await static.get_response(
        "projects",
        {
            "type": "http",
            "method": "GET",
            "path": "/projects",
            "root_path": "",
            "headers": [],
            "query_string": b"",
        },
    )
    assert response.status_code == 200
    return bytes(response.body).decode()


def _build_static(*, directory: Path, reo_client_id: Optional[str]) -> Static:
    return Static(
        directory=directory,
        app_config=AppConfig(
            is_development=True,
            web_manifest_path=directory / "does-not-exist.json",
            authentication_enabled=False,
            auth_error_messages={},
            oauth2_idps=[],
            reo_client_id=reo_client_id,
        ),
    )


async def test_reo_script_is_rendered_when_client_id_is_set(tmp_path: Path) -> None:
    html = await _render_index_html(_build_static(directory=tmp_path, reo_client_id=_REO_CLIENT_ID))
    assert _EXPECTED_REO_SCRIPT in _list_inline_scripts(html)


async def test_reo_script_is_omitted_when_client_id_is_unset(tmp_path: Path) -> None:
    html = await _render_index_html(_build_static(directory=tmp_path, reo_client_id=None))
    assert not any("Reo.init" in script for script in _list_inline_scripts(html))


async def test_reo_client_id_flows_from_environment_to_served_index_html(
    db: DbSessionFactory,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PHOENIX_TELEMETRY_ENABLED", raising=False)
    monkeypatch.delenv("PHOENIX_ALLOW_EXTERNAL_RESOURCES", raising=False)
    monkeypatch.setattr("phoenix.server.main.get_env_reo_client_id", lambda: _REO_CLIENT_ID)
    for setting_name, setting_value in vars(Settings).items():
        monkeypatch.setattr(Settings, setting_name, setting_value)
    monkeypatch.setattr("phoenix.server.app.SERVER_DIR", tmp_path)

    initialize_settings()
    assert Settings.reo_client_id == _REO_CLIENT_ID

    app = create_app(db=db, authentication_enabled=False, dev=True)
    static = next(
        route.app
        for route in app.routes
        if isinstance(route, Mount) and isinstance(route.app, Static)
    )
    html = await _render_index_html(static)
    assert _EXPECTED_REO_SCRIPT in _list_inline_scripts(html)
