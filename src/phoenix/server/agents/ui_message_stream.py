"""Phoenix-specific adapters for Vercel UI-message streams.

This module exists to keep Phoenix's protocol extensions out of
``vercel_ui_message_stream``, which is a faithful port of the AI SDK reducer
pinned by conformance fixtures and must not accumulate Phoenix behavior.
Extensions to the standard chunk stream live here instead.
"""

import json
import logging
from collections.abc import AsyncIterator
from typing import Any, Literal

from pydantic import ValidationError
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


MAX_MCP_APP_DATA_BYTES = 512 * 1024
"""Largest ``data-mcp-apps`` payload Phoenix streams and stores, as JSON.

The payload repeats the tool result, which the tool output part already holds.
"""

_MCP_APP_DATA_KEYS = frozenset(
    field.alias or name for name, field in McpAppData.model_fields.items()
)


def _redact_mcp_app_content_block(block: Any) -> Any:
    """Drop the base64 data of an image, audio or blob content block in MCP wire format."""
    match block:
        case {"type": "image" | "audio"}:
            return {key: value for key, value in block.items() if key != "data"}
        case {"type": "resource", "resource": {"blob": _} as resource}:
            return {
                **block,
                "resource": {key: value for key, value in resource.items() if key != "blob"},
            }
        case _:
            return block


def _get_storable_mcp_app_data(data: Any) -> dict[str, Any] | None:
    """Return a ``data-mcp-apps`` payload in the form Phoenix stores, or ``None``
    when it can't be stored.

    Keys Phoenix doesn't know are left out, so a pydantic-ai release that adds
    one doesn't cost the turn its app. Base64 binary content is dropped from the
    result, because the tool output part already carries it.
    """
    if not isinstance(data, dict):
        return None
    storable_data = {key: value for key, value in data.items() if key in _MCP_APP_DATA_KEYS}
    result = storable_data.get("result")
    if isinstance(result, dict) and isinstance(content := result.get("content"), list):
        storable_data["result"] = {
            **result,
            "content": [_redact_mcp_app_content_block(block) for block in content],
        }
    try:
        McpAppData.model_validate(storable_data)
    except ValidationError:
        logger.warning("Dropping an MCP App record that Phoenix can't store")
        return None
    size = len(json.dumps(storable_data, separators=(",", ":")).encode())
    if size > MAX_MCP_APP_DATA_BYTES:
        logger.warning(
            "Dropping an MCP App record of %d bytes, over the %d byte limit",
            size,
            MAX_MCP_APP_DATA_BYTES,
        )
        return None
    return storable_data


async def apply_phoenix_chunk_extensions(
    chunks: AsyncIterator[BaseChunk],
) -> AsyncIterator[BaseChunk]:
    """Pair standard error chunks with durable Phoenix ``data-error`` parts, and
    put ``data-mcp-apps`` parts in the form Phoenix stores.

    A ``data-mcp-apps`` part that can't be stored, such as one whose resource is
    not a ``ui://`` URI or whose payload is over ``MAX_MCP_APP_DATA_BYTES``, is
    dropped, so the turn is still saved, without its app.
    """
    async for chunk in chunks:
        if isinstance(chunk, ErrorChunk):
            yield AgentErrorChunk(data=AgentErrorData(error_text=chunk.error_text))
        if isinstance(chunk, DataChunk) and chunk.type == MCP_APPS_DATA_PART_TYPE:
            data = _get_storable_mcp_app_data(chunk.data)
            if data is None:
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
