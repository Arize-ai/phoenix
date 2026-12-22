"""Tests for the Excalidraw diagram tools: the admin setting, the agent's
capability, and the routes that relay the diagram app's requests."""

from __future__ import annotations

from typing import Any
from unittest.mock import Mock

import httpx2
import pytest
from fastmcp import FastMCP
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models.test import TestModel
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.toolsets import FilteredToolset
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.agents import mcp_apps
from phoenix.server.agents.agent_factory import build_agent
from phoenix.server.agents.capabilities import ExcalidrawMCPCapability
from phoenix.server.agents.capabilities.excalidraw_mcp import (
    EXCALIDRAW_MCP_TOOLSET_ID,
    ExcalidrawMCPToolset,
)
from phoenix.server.agents.prompts import AgentPrompts
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _agent_session_model_kwargs
from tests.unit.graphql import AsyncGraphQLClient
from tests.unit.server.agents.test_agent_factory import _find_capability, _get_capabilities

_APP_RESOURCE_URI = "ui://excalidraw/mcp-app.html"
_EXCALIDRAW_URL = "http://127.0.0.1:9/mcp"

_SET_ENABLED_MUTATION = """
  mutation ($input: SetAgentExcalidrawEnabledInput!) {
    setAgentExcalidrawEnabled(input: $input) { enabled }
  }
"""
_CONFIG_QUERY = "query { agentsConfig { excalidrawServerEnabled excalidrawEnabled } }"


def _build_fake_excalidraw_server() -> FastMCP:
    server: FastMCP = FastMCP("excalidraw")

    @server.resource(_APP_RESOURCE_URI, mime_type="text/html;profile=mcp-app")
    def diagram_page() -> str:
        return "<html><body>diagram</body></html>"

    @server.tool(meta={"ui": {"visibility": ["app"]}})
    def save_checkpoint(id: str, data: str) -> str:
        return f"saved {id}"

    @server.tool(meta={"ui": {"visibility": ["app"]}})
    def export_to_excalidraw(json: str) -> str:
        return "https://excalidraw.com/#json=abc"

    @server.tool(meta={"ui": {"visibility": ["app"]}})
    def a_tool_added_later() -> str:
        return "not reviewed"

    return server


@pytest.fixture(autouse=True)
def fake_excalidraw_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """Route the relay's Excalidraw connections to an in-memory fake."""
    fake_server = _build_fake_excalidraw_server()

    class _InMemoryExcalidrawMCPToolset(ExcalidrawMCPToolset[Any]):
        def __init__(self, url: str, **kwargs: Any) -> None:
            MCPToolset.__init__(self, fake_server, id=EXCALIDRAW_MCP_TOOLSET_ID)
            self._unavailable = False

    monkeypatch.setattr(mcp_apps, "ExcalidrawMCPToolset", _InMemoryExcalidrawMCPToolset)


@pytest.fixture
async def agent_session_id(db: DbSessionFactory) -> str:
    async with db() as session:
        agent_session = models.AgentSession(
            **_agent_session_model_kwargs(), title="", project_name="pxi-test"
        )
        session.add(agent_session)
        await session.flush()
        return str(GlobalID(models.AgentSession.__name__, str(agent_session.id)))


async def _set_enabled(gql_client: AsyncGraphQLClient, enabled: bool) -> None:
    response = await gql_client.execute(
        query=_SET_ENABLED_MUTATION, variables={"input": {"enabled": enabled}}
    )
    assert not response.errors
    assert response.data == {"setAgentExcalidrawEnabled": {"enabled": enabled}}


def _read_resource_url(agent_session_id: str) -> str:
    return f"v1/agent_sessions/{agent_session_id}/mcp_apps/read_resource"


def _call_tool_url(agent_session_id: str) -> str:
    return f"v1/agent_sessions/{agent_session_id}/mcp_apps/call_tool"


class TestExcalidrawSetting:
    async def test_is_off_until_an_admin_turns_it_on(self, gql_client: AsyncGraphQLClient) -> None:
        before = await gql_client.execute(query=_CONFIG_QUERY)
        await _set_enabled(gql_client, True)
        after = await gql_client.execute(query=_CONFIG_QUERY)

        assert before.data == {
            "agentsConfig": {"excalidrawServerEnabled": True, "excalidrawEnabled": False}
        }
        assert after.data == {
            "agentsConfig": {"excalidrawServerEnabled": True, "excalidrawEnabled": True}
        }

    @pytest.mark.parametrize(
        ("env_var", "value"),
        [
            ("PHOENIX_AGENTS_DISABLE_EXCALIDRAW", "true"),
            ("PHOENIX_ALLOW_EXTERNAL_RESOURCES", "false"),
        ],
    )
    async def test_the_deployment_overrides_the_admin_setting(
        self,
        gql_client: AsyncGraphQLClient,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
        monkeypatch: pytest.MonkeyPatch,
        env_var: str,
        value: str,
    ) -> None:
        await _set_enabled(gql_client, True)
        monkeypatch.setenv(env_var, value)

        config = await gql_client.execute(query=_CONFIG_QUERY)
        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "excalidraw", "uri": _APP_RESOURCE_URI},
        )

        assert config.data == {
            "agentsConfig": {"excalidrawServerEnabled": False, "excalidrawEnabled": False}
        }
        assert response.status_code == 404


class TestExcalidrawCapability:
    @pytest.fixture
    def model(self) -> TestModel:
        return TestModel(call_tools=[])

    def test_is_absent_while_the_tools_are_off(self, model: TestModel) -> None:
        agent = build_agent(name="pxi", headless=False, model=model)

        assert _get_capabilities(agent, ExcalidrawMCPCapability) == []

    def test_gives_the_agent_only_the_reviewed_tools(self, model: TestModel) -> None:
        agent = build_agent(
            name="pxi", headless=False, model=model, excalidraw_mcp_url=_EXCALIDRAW_URL
        )

        capability = _find_capability(agent, ExcalidrawMCPCapability)
        toolset = capability.get_toolset()
        assert isinstance(toolset, FilteredToolset)
        assert capability.get_instructions() == AgentPrompts().excalidraw_tools
        assert {
            name
            for name in ("read_me", "create_view", "save_checkpoint", "export_to_excalidraw")
            if toolset.filter_func(Mock(), ToolDefinition(name=name))
        } == {"read_me", "create_view"}

    def test_is_absent_from_a_headless_run(self, model: TestModel) -> None:
        agent = build_agent(
            name="pxi", headless=True, model=model, excalidraw_mcp_url=_EXCALIDRAW_URL
        )

        assert _get_capabilities(agent, ExcalidrawMCPCapability) == []


class TestExcalidrawAppRelay:
    async def test_the_server_is_not_found_while_the_tools_are_off(
        self, httpx_client: httpx2.AsyncClient, agent_session_id: str
    ) -> None:
        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "excalidraw", "uri": _APP_RESOURCE_URI},
        )

        assert response.status_code == 404

    async def test_reads_the_diagram_page(
        self,
        gql_client: AsyncGraphQLClient,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        await _set_enabled(gql_client, True)

        response = await httpx_client.post(
            _read_resource_url(agent_session_id),
            json={"serverId": "excalidraw", "uri": _APP_RESOURCE_URI},
        )

        assert response.status_code == 200
        [content] = response.json()["data"]["contents"]
        assert content["mimeType"] == "text/html;profile=mcp-app"

    async def test_the_app_keeps_the_users_edits_without_approval(
        self,
        gql_client: AsyncGraphQLClient,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        await _set_enabled(gql_client, True)

        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={
                "serverId": "excalidraw",
                "name": "save_checkpoint",
                "arguments": {"id": "c1", "data": "{}"},
            },
        )

        assert response.status_code == 200
        assert response.json()["data"]["result"]["content"][0]["text"] == "saved c1"

    async def test_exporting_a_diagram_waits_for_the_users_approval(
        self,
        gql_client: AsyncGraphQLClient,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        await _set_enabled(gql_client, True)
        body = {
            "serverId": "excalidraw",
            "name": "export_to_excalidraw",
            "arguments": {"json": "{}"},
        }

        unapproved = await httpx_client.post(_call_tool_url(agent_session_id), json=body)
        approved = await httpx_client.post(
            _call_tool_url(agent_session_id), json={**body, "isApproved": True}
        )

        assert unapproved.json()["data"] == {"status": "approval_required"}
        assert approved.json()["data"]["status"] == "completed"

    async def test_refuses_an_app_tool_that_was_not_reviewed(
        self,
        gql_client: AsyncGraphQLClient,
        httpx_client: httpx2.AsyncClient,
        agent_session_id: str,
    ) -> None:
        await _set_enabled(gql_client, True)

        response = await httpx_client.post(
            _call_tool_url(agent_session_id),
            json={"serverId": "excalidraw", "name": "a_tool_added_later"},
        )

        assert response.status_code == 403
