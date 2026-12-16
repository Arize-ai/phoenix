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

import mcp_types

from phoenix.server.agents.capabilities.github_mcp import (
    GITHUB_MCP_TOOLSET_ID,
    GITHUB_TOOL_ALLOWLIST,
    GITHUB_WRITE_TOOLS,
    GitHubMCPToolset,
)
from phoenix.server.agents.github import GitHubMCPConfig

MAX_MCP_APP_RESPONSE_BYTES = 8 * 1024 * 1024
"""Largest response Phoenix accepts from an MCP server for an app's request.

An app's page arrives as one response, and a bundled page passes the MCP
client's default limit of 1 MiB: GitHub's issue form is about 1.2 MiB.
"""


def _is_visible_to(tool: mcp_types.Tool, audience: Literal["model", "app"]) -> bool:
    """Whether ``audience`` can see ``tool``, per MCP Apps (SEP-1865).

    A server lists who can see a tool in ``_meta.ui.visibility``, such as
    ``["app"]`` for a tool only its page calls. A tool without that list is
    visible to both the model and the app.
    """
    match tool.meta:
        case {"ui": {"visibility": visibility}} if isinstance(visibility, list):
            return audience in visibility
        case _:
            return True


@dataclass(frozen=True)
class McpAppServer:
    """An MCP server an app's requests are relayed to, scoped to one request."""

    toolset: GitHubMCPToolset[Any]
    agent_tool_names: frozenset[str]
    """Tools the agent may call on this server."""
    approval_required_tool_names: frozenset[str]
    """Tools that run only once the user approves the call."""

    async def can_app_call_tool(self, tool_name: str) -> bool:
        """Whether a page may call ``tool_name``.

        A page may call the tools the agent may call, and the tools the server
        offers only to apps (``_meta.ui.visibility`` is ``["app"]``), which the
        model never sees. Tools in ``approval_required_tool_names`` still need
        the user's approval, and the server's own visibility rules still apply
        when the call is made.
        """
        if tool_name in self.agent_tool_names:
            return True
        tool = next(
            (tool for tool in await self.toolset.list_tools() if tool.name == tool_name),
            None,
        )
        return (
            tool is not None and _is_visible_to(tool, "app") and not _is_visible_to(tool, "model")
        )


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
            toolset=GitHubMCPToolset(
                github_mcp_config, max_sse_event_size=MAX_MCP_APP_RESPONSE_BYTES
            ),
            agent_tool_names=GITHUB_TOOL_ALLOWLIST,
            approval_required_tool_names=GITHUB_WRITE_TOOLS,
        )
    return None
