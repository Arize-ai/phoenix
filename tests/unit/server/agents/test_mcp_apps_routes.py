"""Tests for the routes that relay an MCP App's resource reads and tool calls."""

from __future__ import annotations

import logging
from typing import Any

import httpx2
import pytest
from fastmcp import FastMCP
from fastmcp.client.transports import StreamableHttpTransport
from mcp_types import INTERNAL_ERROR
from pydantic import SecretStr
from pydantic_ai.mcp import MCPError, MCPToolset
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.agents import mcp_apps
from phoenix.server.agents.capabilities.github_mcp import GITHUB_MCP_TOOLSET_ID, GitHubMCPToolset
from phoenix.server.agents.github import GitHubMCPConfig
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _agent_session_model_kwargs, _user_role_id

_APP_RESOURCE_URI = "ui://github/list-issues"
_APP_CSP = {"connectDomains": ["https://api.github.com"]}
_ENV_TOKEN = "ghp_env_token"  # noqa: S105
_USER_TOKEN = "ghp_user_token"  # noqa: S105


def _build_fake_github_server() -> FastMCP:
    server: FastMCP = FastMCP("github")

    @server.resource(
        _APP_RESOURCE_URI,
        mime_type="text/html;profile=mcp-app",
        meta={"ui": {"csp": _APP_CSP}},
    )
    def list_issues_page() -> str:
        return "<html><body>issues</body></html>"

    @server.resource("repo://github/readme", mime_type="text/plain")
    def readme() -> str:
        return "not for apps"

    @server.tool(meta={"ui": {"resourceUri": _APP_RESOURCE_URI}})
    def list_issues(repo: str) -> str:
        return f"issues of {repo}"

    @server.tool(meta={"ui": {"resourceUri": _APP_RESOURCE_URI}})
    def issue_write(title: str) -> str:
        return f"created {title}"

    @server.tool(meta={"ui": {"visibility": ["model"]}})
    def search_issues(query: str) -> str:
        return f"found {query}"

    @server.tool(meta={"ui": {"visibility": ["app"]}})
    def ui_get(method: str) -> str:
        return f"options for {method}"

    @server.tool
    def get_me() -> str:
        return "me"

    return server


@pytest.fixture
def github_configs(monkeypatch: pytest.MonkeyPatch) -> list[GitHubMCPConfig]:
    """Route GitHub MCP connections to an in-memory fake, recording each
    connection's config."""
    fake_server = _build_fake_github_server()
    configs: list[GitHubMCPConfig] = []

    class _InMemoryGitHubMCPToolset(GitHubMCPToolset):
        def __init__(self, config: GitHubMCPConfig, **kwargs: Any) -> None:
            configs.append(config)
            MCPToolset.__init__(self, fake_server, id=GITHUB_MCP_TOOLSET_ID)
            self._unavailable = False

    monkeypatch.setattr(mcp_apps, "GitHubMCPToolset", _InMemoryGitHubMCPToolset)
    monkeypatch.setenv("GITHUB_PERSONAL_ACCESS_TOKEN", _ENV_TOKEN)
    return configs


pytestmark = pytest.mark.usefixtures("github_configs")


async def _create_agent_session(db: DbSessionFactory, *, user_id: int | None = None) -> str:
    async with db() as session:
        agent_session = models.AgentSession(
            **_agent_session_model_kwargs(),
            user_id=user_id,
            title="",
            project_name="pxi-test",
        )
        session.add(agent_session)
        await session.flush()
        return str(GlobalID(models.AgentSession.__name__, str(agent_session.id)))


async def _create_user(db: DbSessionFactory) -> int:
    async with db() as session:
        user = models.User(
            user_role_id=await _user_role_id(session, "MEMBER"),
            username="other-user",
            email="other-user@example.com",
            password_hash=b"hash",
            password_salt=b"salt",
            reset_password=False,
            auth_method="LOCAL",
        )
        session.add(user)
        await session.flush()
        return user.id


@pytest.fixture
async def agent_session_id(db: DbSessionFactory) -> str:
    return await _create_agent_session(db)


def _read_resource_url(agent_session_id: str) -> str:
    return f"/v1/agent_sessions/{agent_session_id}/mcp_apps/read_resource"


def _call_tool_url(agent_session_id: str) -> str:
    return f"/v1/agent_sessions/{agent_session_id}/mcp_apps/call_tool"


class TestReadMcpAppResource:
    async def test_reads_the_app_page_with_its_ui_metadata(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "github", "uri": _APP_RESOURCE_URI},
        )

        assert response.status_code == 200
        [content] = response.json()["data"]["contents"]
        assert content["uri"] == _APP_RESOURCE_URI
        assert content["mimeType"] == "text/html;profile=mcp-app"
        assert content["text"] == "<html><body>issues</body></html>"
        assert content["_meta"]["ui"]["csp"] == _APP_CSP

    async def test_refuses_resources_outside_the_ui_scheme(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        github_configs: list[GitHubMCPConfig],
    ) -> None:
        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "github", "uri": "repo://github/readme"},
        )

        assert response.status_code == 422
        assert github_configs == []

    async def test_uses_the_requesting_users_own_github_token(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        github_configs: list[GitHubMCPConfig],
    ) -> None:
        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={
                "serverId": "github",
                "uri": _APP_RESOURCE_URI,
                "credentials": [{"key": "GITHUB_PERSONAL_ACCESS_TOKEN", "value": _USER_TOKEN}],
            },
        )

        assert response.status_code == 200
        assert [config.token.get_secret_value() for config in github_configs] == [_USER_TOKEN]
        assert _USER_TOKEN not in response.text

    async def test_unknown_server_is_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "docs", "uri": _APP_RESOURCE_URI},
        )

        assert response.status_code == 404

    async def test_github_server_is_not_found_without_a_token(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        github_configs: list[GitHubMCPConfig],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.delenv("GITHUB_PERSONAL_ACCESS_TOKEN")

        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "github", "uri": _APP_RESOURCE_URI},
        )

        assert response.status_code == 404
        assert github_configs == []

    async def test_another_users_session_is_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        github_configs: list[GitHubMCPConfig],
    ) -> None:
        agent_session_id = await _create_agent_session(db, user_id=await _create_user(db))

        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "github", "uri": _APP_RESOURCE_URI},
        )

        assert response.status_code == 404
        assert github_configs == []


class TestCallMcpAppTool:
    async def test_calls_a_tool_the_agent_may_call(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "list_issues", "arguments": {"repo": "phoenix"}},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["status"] == "completed"
        assert data["result"]["isError"] is False
        assert data["result"]["content"][0]["text"] == "issues of phoenix"

    async def test_refuses_an_app_only_tool_phoenix_has_not_listed(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        # The fake server marks `ui_get` as only for apps. That marking comes
        # from the server, so it doesn't make the tool callable.
        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "ui_get", "arguments": {"method": "labels"}},
        )

        assert response.status_code == 403

    async def test_a_write_tool_waits_for_the_users_approval(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        body = {"serverId": "github", "name": "issue_write", "arguments": {"title": "Bug"}}

        unapproved = await httpx_client.post(_call_tool_url(agent_session_id), json=body)
        approved = await httpx_client.post(
            _call_tool_url(agent_session_id), json={**body, "isApproved": True}
        )

        assert unapproved.status_code == 200
        assert unapproved.json()["data"] == {"status": "approval_required"}
        assert approved.status_code == 200
        assert approved.json()["data"]["result"]["content"][0]["text"] == "created Bug"

    async def test_refuses_a_tool_the_agent_may_not_call(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "get_me"},
        )

        assert response.status_code == 403

    async def test_refuses_a_tool_the_server_hides_from_apps(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "search_issues", "arguments": {"query": "x"}},
        )

        assert response.status_code == 422
        assert "not available to apps" in response.text

    async def test_another_users_session_is_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        github_configs: list[GitHubMCPConfig],
    ) -> None:
        agent_session_id = await _create_agent_session(db, user_id=await _create_user(db))

        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "list_issues", "arguments": {"repo": "x"}},
        )

        assert response.status_code == 404
        assert github_configs == []

    async def test_a_failed_request_to_the_server_is_a_bad_gateway_without_its_details(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        async def _time_out(self: Any, name: str, arguments: dict[str, Any]) -> Any:
            raise TimeoutError("Bearer ghp_secret timed out")

        monkeypatch.setattr(MCPToolset, "call_tool_for_app", _time_out)

        with caplog.at_level(logging.WARNING):
            response = await httpx_client.post(
                _call_tool_url(agent_session_id),
                json={"serverId": "github", "name": "list_issues", "arguments": {"repo": "x"}},
            )

        assert response.status_code == 502
        assert "ghp_secret" not in response.text
        assert "TimeoutError" in caplog.text
        assert "ghp_secret" not in caplog.text

    async def test_an_error_the_server_returns_is_a_bad_gateway(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        async def _fail(self: Any, name: str, arguments: dict[str, Any]) -> Any:
            raise MCPError("the server broke", INTERNAL_ERROR)

        monkeypatch.setattr(MCPToolset, "call_tool_for_app", _fail)

        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "list_issues", "arguments": {"repo": "x"}},
        )

        assert response.status_code == 502
        assert "the server broke" in response.text

    async def test_a_server_that_cannot_be_reached_is_a_bad_gateway(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        async def _fail_to_connect(self: Any) -> Any:
            raise ConnectionError("Bearer ghp_secret refused")

        monkeypatch.setattr(MCPToolset, "__aenter__", _fail_to_connect)

        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "list_issues", "arguments": {"repo": "x"}},
        )

        assert response.status_code == 502
        assert "ghp_secret" not in response.text

    async def test_github_server_is_not_found_when_github_is_turned_off(
        self,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        github_configs: list[GitHubMCPConfig],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("PHOENIX_AGENTS_DISABLE_GITHUB", "true")

        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "github", "name": "list_issues", "arguments": {"repo": "x"}},
        )

        assert response.status_code == 404
        assert github_configs == []


def test_a_page_may_call_the_agents_tools_and_the_listed_app_tools_only() -> None:
    mcp_app_server = mcp_apps.McpAppServer(
        toolset=GitHubMCPToolset(
            GitHubMCPConfig(base_url="https://github.example/mcp/", token=SecretStr(_ENV_TOKEN))
        ),
        agent_tool_names=frozenset({"list_issues"}),
        app_tool_names=frozenset({"ui_get"}),
        approval_required_tool_names=frozenset(),
    )

    assert mcp_app_server.can_app_call_tool("list_issues")
    assert mcp_app_server.can_app_call_tool("ui_get")
    assert not mcp_app_server.can_app_call_tool("ui_submit")


def test_the_relay_accepts_app_pages_over_the_mcp_clients_default_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Undo the in-memory fake, to build the toolset the relay really uses.
    monkeypatch.setattr(mcp_apps, "GitHubMCPToolset", GitHubMCPToolset)

    mcp_app_server = mcp_apps.build_mcp_app_server(
        GITHUB_MCP_TOOLSET_ID,
        github_mcp_config=GitHubMCPConfig(
            base_url="https://github.example/mcp/", token=SecretStr(_ENV_TOKEN)
        ),
        excalidraw_mcp_url=None,
    )

    assert mcp_app_server is not None
    transport = mcp_app_server.toolset.client.transport
    assert isinstance(transport, StreamableHttpTransport)
    assert transport.max_sse_event_size == mcp_apps.MAX_MCP_APP_RESPONSE_BYTES
    assert transport.max_sse_event_size > 1024 * 1024
