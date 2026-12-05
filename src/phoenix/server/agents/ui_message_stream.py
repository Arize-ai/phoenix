"""Phoenix-specific adapters for Vercel UI-message streams.

This module exists to keep Phoenix's protocol extensions out of
``vercel_ui_message_stream``, which is a faithful port of the AI SDK reducer
pinned by conformance fixtures and must not accumulate Phoenix behavior.
Extensions to the standard chunk stream live here instead.
"""

import logging
from collections.abc import AsyncIterator
from typing import Literal

from pydantic import ValidationError
from pydantic_ai._mcp_apps import MCP_APP_METADATA_KEY, redact_mcp_app_binary
from pydantic_ai.ui.vercel_ai.response_types import BaseChunk, DataChunk, ErrorChunk

from phoenix.db.types.data_stream_protocol import (
    MCP_APPS_DATA_PART_TYPE,
    AgentErrorData,
    McpAppData,
    StepStartUIPart,
    UIMessagePart,
)
from phoenix.server.agents.vercel_ui_message_stream import StreamingUIMessageState

logger = logging.getLogger(__name__)


class AgentErrorChunk(DataChunk):
    """Durable data part paired with a standard protocol ``error`` chunk.

    Standard ``error`` chunks are transient: the reducer routes them to error
    callbacks without adding a message part, so they vanish from persisted
    transcripts. Pairing each one with this ``data-error`` part records the
    error durably in the message for persistence, reload, and subagents.
    """

    type: Literal["data-error"] = "data-error"
    data: AgentErrorData


async def apply_phoenix_chunk_extensions(
    chunks: AsyncIterator[BaseChunk],
) -> AsyncIterator[BaseChunk]:
    """Pair standard error chunks with durable Phoenix ``data-error`` parts, and
    drop the base64 binary data from ``data-mcp-apps`` parts.

    The MCP App's tool output part already carries that binary content, so the
    transcript keeps it once. A ``data-mcp-apps`` part that persisted messages
    would reject, such as one whose resource is not a ``ui://`` URI, is dropped,
    so the turn is still saved, without its app.
    """
    async for chunk in chunks:
        if isinstance(chunk, ErrorChunk):
            yield AgentErrorChunk(data=AgentErrorData(error_text=chunk.error_text))
        if isinstance(chunk, DataChunk) and chunk.type == MCP_APPS_DATA_PART_TYPE:
            data = redact_mcp_app_binary({MCP_APP_METADATA_KEY: chunk.data})[MCP_APP_METADATA_KEY]
            try:
                McpAppData.model_validate(data)
            except ValidationError:
                logger.warning("Dropping an MCP App record that Phoenix can't store")
                continue
            chunk = chunk.model_copy(update={"data": data})
        yield chunk


def finalize_interrupted_ui_message_state(state: StreamingUIMessageState) -> None:
    """Close out in-flight parts after the chunk stream is interrupted mid-turn."""
    message = state.message
    dropped_parts: list[UIMessagePart] = []
    for text_part in state.active_text_parts.values():
        if text_part.text:
            text_part.state = "done"
        else:
            dropped_parts.append(text_part)
    for reasoning_part in state.active_reasoning_parts.values():
        if reasoning_part.text:
            reasoning_part.state = "done"
        else:
            dropped_parts.append(reasoning_part)
    if dropped_parts:
        dropped_ids = {id(part) for part in dropped_parts}
        message.parts = [part for part in message.parts if id(part) not in dropped_ids]
    while message.parts:
        trailing_part = message.parts[-1]
        if not isinstance(trailing_part, StepStartUIPart):
            break
        message.parts.pop()
    state.active_text_parts.clear()
    state.active_reasoning_parts.clear()
    state.partial_tool_calls.clear()
