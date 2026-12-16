"""A remote MCP server PXI can do without.

PXI connects to third-party MCP servers (GitHub, Excalidraw) over the network.
None of them is needed to answer a turn, so a server that can't be reached is
dropped from the run instead of failing it.
"""

from __future__ import annotations

import logging
from typing import Any

from fastmcp.client.transports import StreamableHttpTransport
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.tools import AgentDepsT, RunContext
from typing_extensions import Self, override

logger = logging.getLogger(__name__)


class OptionalRemoteMCPToolset(MCPToolset[AgentDepsT]):
    """An MCP toolset that reports no tools when its server can't be reached,
    so the turn proceeds without it."""

    def __init__(
        self,
        url: str,
        *,
        server_label: str,
        max_sse_event_size: int | None = None,
        **kwargs: Any,
    ) -> None:
        """
        Args:
            url: The server's URL.
            server_label: The server's name in log messages, such as ``"GitHub"``.
            max_sse_event_size: The largest response, in bytes, to accept from
                the server, when the default of the MCP client (1 MiB) is too
                small. MCP App pages are larger than that.
            **kwargs: Passed to ``MCPToolset``.
        """
        super().__init__(url, **kwargs)
        if max_sse_event_size is not None:
            transport = self.client.transport
            if isinstance(transport, StreamableHttpTransport):
                transport.max_sse_event_size = max_sse_event_size
        self._server_label = server_label
        self._unavailable = False

    @property
    def is_available(self) -> bool:
        """Whether entering the toolset connected to the server."""
        return not self._unavailable

    @override
    async def __aenter__(self) -> Self:
        if self._unavailable:
            return self
        try:
            await super().__aenter__()
        except Exception as exc:
            # The message names only the failure class: transport errors can
            # echo request headers, including the auth header.
            logger.warning(
                "%s MCP server connection failed (%s); continuing the turn without %s tools",
                self._server_label,
                type(exc).__name__,
                self._server_label,
            )
            self._unavailable = True
        return self

    @override
    async def __aexit__(self, *args: Any) -> bool | None:
        if self._unavailable:
            return None
        return await super().__aexit__(*args)

    @override
    async def get_tools(self, ctx: RunContext[AgentDepsT]) -> dict[str, Any]:
        if self._unavailable:
            return {}
        try:
            return await super().get_tools(ctx)
        except Exception as exc:
            # Same degrade-and-sanitize policy as __aenter__: a tools/list
            # failure after a successful init must not fail the turn, and the
            # raw exception text can echo request headers, including the auth
            # header, so only the failure class is logged.
            logger.warning(
                "%s MCP tool listing failed (%s); continuing the turn without %s tools",
                self._server_label,
                type(exc).__name__,
                self._server_label,
            )
            self._unavailable = True
            return {}
