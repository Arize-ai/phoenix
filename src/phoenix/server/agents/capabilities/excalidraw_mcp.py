"""PXI capability for drawing diagrams with the Excalidraw MCP server.

The server needs no credentials. Its ``create_view`` tool declares an MCP App
(SEP-1865), which PXI shows in the chat below the tool call.

The remote server's tool surface is filtered through a local allowlist, so a
tool the server adds later is not exposed until it is added here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic_ai.capabilities import AbstractCapability
from pydantic_ai.tools import AgentDepsT
from pydantic_ai.toolsets import AgentToolset, FilteredToolset

from phoenix.server.agents.capabilities.remote_mcp import OptionalRemoteMCPToolset

EXCALIDRAW_MCP_TOOLSET_ID = "excalidraw"
"""The toolset's ``id``, which pydantic-ai sends as an MCP App's ``serverId``."""

EXCALIDRAW_AGENT_TOOLS = frozenset({"read_me", "create_view"})
"""Tools the agent may call: the element format reference, and the diagram."""

EXCALIDRAW_APP_TOOLS = frozenset({"read_checkpoint", "save_checkpoint", "export_to_excalidraw"})
"""Tools only the diagram's app may call, to keep and restore the user's edits
and to export the diagram."""

EXCALIDRAW_APPROVAL_REQUIRED_TOOLS = frozenset({"export_to_excalidraw"})
"""Tools the app may call only once the user approves: exporting uploads the
diagram to excalidraw.com and returns a link anyone can open."""

_INIT_TIMEOUT_SECONDS = 10.0
_READ_TIMEOUT_SECONDS = 60.0


class ExcalidrawMCPToolset(OptionalRemoteMCPToolset[AgentDepsT]):
    """Per-run MCP transport to an Excalidraw MCP server."""

    def __init__(self, url: str, **kwargs: Any) -> None:
        super().__init__(
            url,
            server_label="Excalidraw",
            id=EXCALIDRAW_MCP_TOOLSET_ID,
            init_timeout=_INIT_TIMEOUT_SECONDS,
            read_timeout=_READ_TIMEOUT_SECONDS,
            **kwargs,
        )


@dataclass
class ExcalidrawMCPCapability(AbstractCapability[AgentDepsT]):
    """Pairs the Excalidraw MCP toolset with its guidance text."""

    toolset: AgentToolset[AgentDepsT]
    instructions: str

    def get_toolset(self) -> AgentToolset[AgentDepsT] | None:
        return self.toolset

    def get_instructions(self) -> str:
        return self.instructions


def build_excalidraw_mcp_capability(
    url: str,
    *,
    instructions: str,
) -> ExcalidrawMCPCapability[AgentDepsT]:
    """Assemble the Excalidraw capability for one agent run.

    Args:
        url: The Excalidraw MCP server's URL.
        instructions: Guidance text paired with the toolset.
    """
    return ExcalidrawMCPCapability(
        toolset=FilteredToolset(
            wrapped=ExcalidrawMCPToolset[AgentDepsT](url),
            filter_func=lambda _ctx, tool_def: tool_def.name in EXCALIDRAW_AGENT_TOOLS,
        ),
        instructions=instructions,
    )
