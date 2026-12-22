"""Host side of MCP Apps (SEP-1865) for PXI.

An MCP App is an HTML page an MCP server ships as a ``ui://`` resource for one
of its tools. The browser renders the page in a sandboxed iframe, but the page
can't reach the MCP server: Phoenix holds the server's credentials, so it relays
the page's resource reads and tool calls. This module decides which server a
request reaches and which of its tools a page may call.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from phoenix.server.agents.capabilities.excalidraw_mcp import (
    EXCALIDRAW_AGENT_TOOLS,
    EXCALIDRAW_APP_TOOLS,
    EXCALIDRAW_APPROVAL_REQUIRED_TOOLS,
    EXCALIDRAW_MCP_TOOLSET_ID,
    ExcalidrawMCPToolset,
)
from phoenix.server.agents.capabilities.github_mcp import (
    GITHUB_MCP_TOOLSET_ID,
    GITHUB_TOOL_ALLOWLIST,
    GITHUB_WRITE_TOOLS,
    GitHubMCPToolset,
)
from phoenix.server.agents.capabilities.remote_mcp import OptionalRemoteMCPToolset
from phoenix.server.agents.github import GitHubMCPConfig

MAX_MCP_APP_RESPONSE_BYTES = 8 * 1024 * 1024
"""Largest response Phoenix accepts from an MCP server for an app's request.

An app's page arrives as one response, and a bundled page passes the MCP
client's default limit of 1 MiB: GitHub's issue form is about 1.2 MiB.
"""


@dataclass(frozen=True)
class McpAppServer:
    """An MCP server an app's requests are relayed to, scoped to one request."""

    toolset: OptionalRemoteMCPToolset[Any]
    agent_tool_names: frozenset[str]
    """Tools the agent may call on this server."""
    app_tool_names: frozenset[str]
    """Tools only an app may call on this server: ones the server offers to
    its pages and hides from the model."""
    approval_required_tool_names: frozenset[str]
    """Tools that run only once the user approves the call."""

    def can_app_call_tool(self, tool_name: str) -> bool:
        """Whether a page may call ``tool_name``.

        Only the tools the agent may call and those in ``app_tool_names``.
        Phoenix goes by its own list, not by the server's marking of a tool as
        only for apps (``_meta.ui.visibility``), because the page is untrusted
        and such a tool can write. The user's approval and the server's own
        visibility rules still apply when the call is made.
        """
        return tool_name in self.agent_tool_names or tool_name in self.app_tool_names


def build_mcp_app_server(
    server_id: str,
    *,
    github_mcp_config: GitHubMCPConfig | None,
    excalidraw_mcp_url: str | None,
) -> McpAppServer | None:
    """Return the server an app's ``serverId`` names, or ``None`` when it names
    none the requester can reach.

    Args:
        server_id: The ``serverId`` of the app's ``data-mcp-apps`` part.
        github_mcp_config: The requester's GitHub connection, or ``None`` when
            the GitHub tools are off or no token is configured.
        excalidraw_mcp_url: The Excalidraw MCP server's URL, or ``None`` when
            the Excalidraw tools are off.
    """
    if server_id == GITHUB_MCP_TOOLSET_ID and github_mcp_config is not None:
        return McpAppServer(
            toolset=GitHubMCPToolset(
                github_mcp_config, max_sse_event_size=MAX_MCP_APP_RESPONSE_BYTES
            ),
            agent_tool_names=GITHUB_TOOL_ALLOWLIST,
            # GitHub's `issues` toolset has no tool that is only for apps.
            app_tool_names=frozenset(),
            approval_required_tool_names=GITHUB_WRITE_TOOLS,
        )
    if server_id == EXCALIDRAW_MCP_TOOLSET_ID and excalidraw_mcp_url is not None:
        return McpAppServer(
            toolset=ExcalidrawMCPToolset(
                excalidraw_mcp_url, max_sse_event_size=MAX_MCP_APP_RESPONSE_BYTES
            ),
            agent_tool_names=EXCALIDRAW_AGENT_TOOLS,
            app_tool_names=EXCALIDRAW_APP_TOOLS,
            approval_required_tool_names=EXCALIDRAW_APPROVAL_REQUIRED_TOOLS,
        )
    return None
