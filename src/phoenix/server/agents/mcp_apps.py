"""Host side of MCP Apps (SEP-1865) for PXI.

An MCP App is an HTML page an MCP server ships as a ``ui://`` resource for one
of its tools. The browser renders the page in a sandboxed iframe, but the page
can't reach the MCP server: Phoenix holds the server's credentials, so it relays
the page's resource reads and tool calls. This module decides which server a
request reaches and which of its tools a page may call.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from pydantic_ai._mcp_apps import MCP_APP_METADATA_KEY, redact_mcp_app_binary
from typing_extensions import TypeAlias

from phoenix.db.types.data_stream_protocol import MCP_APP_RESOURCE_URI_PREFIX
from phoenix.server.agents.capabilities.github_mcp import (
    GITHUB_MCP_TOOLSET_ID,
    GITHUB_TOOL_ALLOWLIST,
    GITHUB_WRITE_TOOLS,
    GitHubMCPToolset,
)
from phoenix.server.agents.github import GitHubMCPConfig

MCP_APPS_DATA_PART_TYPE = "data-mcp-apps"
"""Data part pydantic-ai streams for calls to MCP tools that declare an MCP Apps UI resource."""


def redact_mcp_app_data(data: Any) -> Any:
    """Return a ``data-mcp-apps`` payload with the base64 binary data in its tool result dropped.

    The tool's output part already carries that content, so the transcript keeps it once.
    """
    redacted = redact_mcp_app_binary({MCP_APP_METADATA_KEY: data})
    return redacted[MCP_APP_METADATA_KEY]


def is_mcp_app_resource_uri(uri: str) -> bool:
    """Whether ``uri`` names an MCP Apps UI resource, the only resources a page may read."""
    return uri.startswith(MCP_APP_RESOURCE_URI_PREFIX)


McpAppToolAccess: TypeAlias = Literal["allowed", "approval_required", "denied"]


@dataclass(frozen=True)
class McpAppServer:
    """An MCP server an app's requests are relayed to, scoped to one request."""

    toolset: GitHubMCPToolset[Any]
    agent_tool_names: frozenset[str]
    """Tools the agent may call on this server."""
    approval_required_tool_names: frozenset[str]
    """Tools that run only once the user approves the call."""

    async def get_app_tool_access(self, tool_name: str) -> McpAppToolAccess:
        """Whether a page may call ``tool_name``.

        A page may call the tools the agent may call, under the same approval
        rules, and the tools the server offers only to apps
        (``_meta.ui.visibility`` is ``["app"]``), which the model never sees.
        The server's own visibility rules still apply when the call is made.
        """
        if tool_name in self.approval_required_tool_names:
            return "approval_required"
        if tool_name in self.agent_tool_names:
            return "allowed"
        tool = next(
            (tool for tool in await self.toolset.list_tools() if tool.name == tool_name),
            None,
        )
        if tool is not None and _is_app_only_tool(tool.meta):
            return "allowed"
        return "denied"


def _is_app_only_tool(meta: Any) -> bool:
    match meta:
        case {"ui": {"visibility": list() as visibility}}:
            return "app" in visibility and "model" not in visibility
        case _:
            return False


def build_mcp_app_server(
    server_id: str,
    *,
    github_mcp_config: GitHubMCPConfig | None,
) -> McpAppServer | None:
    """Return the server an app's ``serverId`` names, or ``None`` when it names
    none the requester can reach.

    Args:
        server_id: The ``serverId`` of the app's ``data-mcp-apps`` part.
        github_mcp_config: The requester's GitHub connection, or ``None`` when
            the GitHub tools are off or no token is configured.
    """
    if server_id == GITHUB_MCP_TOOLSET_ID and github_mcp_config is not None:
        return McpAppServer(
            toolset=GitHubMCPToolset(github_mcp_config),
            agent_tool_names=GITHUB_TOOL_ALLOWLIST,
            approval_required_tool_names=GITHUB_WRITE_TOOLS,
        )
    return None
