"""The index.html served by the SPA fallback loads analytics scripts only when configured."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from phoenix.server.app import AppConfig, Static


async def _render_index_html(*, directory: Path, reo_client_id: Optional[str]) -> str:
    static = Static(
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


async def test_reo_script_is_rendered_when_client_id_is_set(tmp_path: Path) -> None:
    html = await _render_index_html(directory=tmp_path, reo_client_id="test-client-id")
    assert 'e="test-client-id"' in html
    assert "https://static.reo.dev/" in html
    assert 'Reo.init({clientID:e,source:"internal"})' in html


async def test_reo_script_is_omitted_when_client_id_is_unset(tmp_path: Path) -> None:
    html = await _render_index_html(directory=tmp_path, reo_client_id=None)
    assert "static.reo.dev" not in html
