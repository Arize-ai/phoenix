"""Runs one unattended PXI turn on a persisted agent session.

This is the headless path of the chat route without a client: the prompt is
appended to the session as a user message, the agent runs to completion, and
the turn is persisted to the session transcript so a person can open it in
chat afterwards and continue the conversation.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import aclosing
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Optional
from uuid import uuid4

import anyio
import strawberry
from opentelemetry.trace import format_span_id, format_trace_id
from pydantic_ai import AgentRunResult
from pydantic_ai.agent.abstract import AbstractAgent
from pydantic_ai.settings import ModelSettings
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from pydantic_ai.ui.vercel_ai.request_types import SubmitMessage
from pydantic_ai.ui.vercel_ai.response_types import (
    BaseChunk,
    DataChunk,
    ErrorChunk,
    ToolInputAvailableChunk,
)
from strawberry.relay import GlobalID

from phoenix.config import get_env_phoenix_agents_disable_bash
from phoenix.db import models
from phoenix.db.types.data_stream_protocol import (
    EditPermission,
    MessageMetadata,
    PhoenixUIMessage,
    PhoenixUserMessageMetadata,
    TextUIPart,
    TurnTraceContext,
)
from phoenix.server.agents.agent_factory import build_agent, build_agent_tracer
from phoenix.server.agents.context import ResolvedContexts
from phoenix.server.agents.model_factory import build_model
from phoenix.server.agents.prompts import AgentPrompts
from phoenix.server.agents.pydantic_ai import OpenInferenceAgentWrapper
from phoenix.server.agents.types import AgentDependencies, AgentOutput
from phoenix.server.agents.ui_message_stream import (
    finalize_interrupted_ui_message_state,
    iter_chunks_with_error_parts,
)
from phoenix.server.agents.vercel_ui_message_stream import (
    StreamingUIMessageState,
    create_streaming_ui_message_state,
    process_ui_message_stream,
)
from phoenix.server.api.context import Context
from phoenix.server.api.helpers.agent_sessions import get_agent_session_model, get_otel_session_id

# The chat route owns the turn machinery (locking, transcript merge and
# persistence, turn tracing). Sharing its helpers keeps an automation's
# session indistinguishable from one a person started.
from phoenix.server.api.routers.agents import (
    _MCP_APPS_DATA_PART_TYPE,
    _adapt_messages_for_pydantic_ai,
    _build_message_metadata_chunk,
    _claim_agent_session_turn_lock,
    _emit_turn_root_span,
    _ensure_project_exists,
    _get_assistant_text,
    _get_current_context_usage,
    _get_updated_provider_metadata,
    _heartbeat_agent_session_turn_lock,
    _load_agent_session_history,
    _load_bash_snapshot,
    _merge_messages,
    _persist_agent_session_turn,
    _persist_db_traces_and_emit_event,
    _PydanticAIUIMessageListAdapter,
    _release_agent_session_turn_lock,
    _resolve_trace_recording,
    _resolve_turn_trace_ids,
    _turn_parent_context,
)
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.cost_tracking.span_cost_calculator import SpanCostCalculator
from phoenix.server.daemons.system_settings import SystemSettings
from phoenix.server.dml_event import DmlEvent
from phoenix.server.types import CanPutItem, DbSessionFactory
from phoenix.tracers import Tracer, detached_otel_context

if TYPE_CHECKING:
    from fastmcp import FastMCP
    from pydantic_ai.mcp import MCPToolset

logger = logging.getLogger(__name__)

_EFFORT_LEVEL_TO_THINKING: dict[models.AgentEffortLevel, Any] = {
    "LOW": "low",
    "MEDIUM": "medium",
    "HIGH": "high",
}


class TurnError(Exception):
    """An unattended turn could not start. The message is safe to show to users."""


@dataclass(frozen=True)
class AgentRuntime:
    """The server components an unattended PXI turn runs on."""

    db: DbSessionFactory
    decrypt: Callable[[bytes], bytes]
    span_cost_calculator: SpanCostCalculator
    event_queue: CanPutItem[DmlEvent]
    system_settings: SystemSettings
    graphql_schema: strawberry.Schema
    build_graphql_context: Callable[[Optional[PhoenixUser]], Context]
    docs_mcp_server: Optional["MCPToolset[AgentDependencies]"]
    phoenix_mcp_server: Optional["FastMCP"]
    read_only: bool
    authentication_enabled: bool


@dataclass(frozen=True)
class TurnResult:
    output_text: Optional[str]
    """The agent's final answer, or None when the turn ended without one."""
    error: Optional[str]
    trace_id: Optional[str]
    """The turn's trace in the assistant project, when trace recording is on."""


async def run_unattended_turn(
    runtime: AgentRuntime,
    *,
    agent_session_rowid: int,
    principal: Optional[PhoenixUser],
    prompt: str,
    time_zone: str,
    read_only: bool,
    effort_level: Optional[models.AgentEffortLevel],
    on_trace_started: Optional[Callable[[str], None]] = None,
) -> TurnResult:
    """Append ``prompt`` to an agent session and run the agent on it to completion.

    The turn runs with the permissions of ``principal`` (None when
    authentication is disabled) and on the session's model. Cancelling the
    call persists whatever the agent produced so far as an interrupted turn.

    Args:
        on_trace_started: Called with the turn's trace ID before the agent
            runs, when trace recording is on. A caller that may cancel the
            turn learns the trace ID this way, since a cancelled call returns
            nothing.

    Raises:
        TurnError: If the turn cannot start, for example because another turn
            is streaming on the session.
        AgentError: If the session's model or provider cannot be resolved.
    """
    if get_env_phoenix_agents_disable_bash():
        raise TurnError("Unattended agent runs are disabled on this server.")
    db = runtime.db
    started_at = datetime.now(timezone.utc)
    user_id = int(principal.identity) if principal is not None else None
    edit_permission: EditPermission = "manual" if read_only else "bypass"
    user_message = PhoenixUIMessage(
        id=str(uuid4()),
        role="user",
        parts=[TextUIPart(text=prompt)],
        metadata=MessageMetadata(
            phoenix=PhoenixUserMessageMetadata(
                type="user",
                current_date_time=started_at.isoformat(),
                time_zone=time_zone,
                edit_permission=edit_permission,
            )
        ),
    )
    async with db() as session:
        agent_session = await session.get(models.AgentSession, agent_session_rowid)
        if agent_session is None:
            raise TurnError("The agent session for this run no longer exists.")
        if not await _claim_agent_session_turn_lock(
            session,
            agent_session_rowid=agent_session_rowid,
        ):
            raise TurnError("Another turn is in progress on this run's agent session.")
        session_history = await _load_agent_session_history(
            session,
            agent_session_rowid=agent_session_rowid,
        )
        merged_transcript = _merge_messages(
            old_messages=[row.message for row in session_history],
            new_message=user_message,
        )
        for message_row in session_history:
            updated_message = merged_transcript.updated_messages.get(message_row.message_id)
            if updated_message is not None:
                message_row.message = updated_message
        session_model = get_agent_session_model(agent_session)
        project_name = agent_session.project_name
        otel_session_id = get_otel_session_id(
            project_name=project_name,
            agent_session_rowid=agent_session_rowid,
            agent_session_created_at=agent_session.created_at,
        )
        initial_bash_snapshot = await _load_bash_snapshot(
            session,
            agent_session_rowid=agent_session_rowid,
        )

    recording = runtime.system_settings.agent_trace_recording
    record_local_traces, _ = _resolve_trace_recording(
        record_local_traces=True,
        export_remote_traces=False,
        allow_local_traces=recording.allow_local_traces,
        allow_remote_export=False,
    )
    tracer = (
        Tracer(span_cost_calculator=runtime.span_cost_calculator, project_name=project_name)
        if record_local_traces
        else None
    )
    tracer_provider = tracer.tracer_provider if tracer is not None else None
    turn_ids = _resolve_turn_trace_ids(None, now=started_at)
    turn_trace_context = (
        TurnTraceContext(
            trace_id=format_trace_id(turn_ids.trace_id),
            root_span_id=format_span_id(turn_ids.root_span_id),
            started_at=turn_ids.started_at,
        )
        if tracer is not None
        else None
    )
    if turn_trace_context is not None and on_trace_started is not None:
        on_trace_started(turn_trace_context.trace_id)
    heartbeat_task = asyncio.create_task(
        _heartbeat_agent_session_turn_lock(db, agent_session_rowid=agent_session_rowid)
    )
    server_message_id = str(uuid4())
    message_state = create_streaming_ui_message_state(
        message_id=server_message_id,
        last_message=None,
    )
    bash_snapshot_to_persist: Optional[bytes] = None
    output_text: Optional[str] = None
    turn_is_terminal = False
    error_text: Optional[str] = None
    turn_persisted = False

    def _capture_bash_snapshot(snapshot: bytes) -> None:
        nonlocal bash_snapshot_to_persist
        bash_snapshot_to_persist = snapshot

    async def _on_complete(result: AgentRunResult[Any]) -> AsyncIterator[BaseChunk]:
        nonlocal output_text, turn_is_terminal
        if isinstance(result.output, str):
            turn_is_terminal = True
            output_text = result.output.strip() or None
        yield _build_message_metadata_chunk(
            turn_trace_context=turn_trace_context,
            session_id=otel_session_id,
            usage=_get_current_context_usage(result),
        )

    async def _persist_turn(*, interrupted: bool) -> None:
        if interrupted:
            finalize_interrupted_ui_message_state(message_state)
        await _persist_agent_session_turn(
            db,
            agent_session_rowid=agent_session_rowid,
            user_id=user_id,
            new_messages=[user_message, _to_assistant_message(message_state)],
            bashkit_snapshot=bash_snapshot_to_persist,
        )

    try:
        model = await build_model(
            session_model,
            db=db,
            decrypt=runtime.decrypt,
            tracer_provider=tracer_provider,
        )
        agent: AbstractAgent[AgentDependencies, AgentOutput] = OpenInferenceAgentWrapper(
            build_agent(
                name="PXIAgent",
                headless=True,
                model=model,
                prompts=AgentPrompts(),
                principal=principal,
                schema=runtime.graphql_schema,
                build_graphql_context=lambda: runtime.build_graphql_context(principal),
                docs_mcp_server=runtime.docs_mcp_server,
                phoenix_mcp_server=runtime.phoenix_mcp_server,
                tracer_provider=tracer_provider,
                read_only=runtime.read_only or read_only,
                auth_enabled=runtime.authentication_enabled,
                edit_permission=edit_permission,
                graphql_mutations_enabled=True,
                initial_bash_snapshot=initial_bash_snapshot,
                on_bash_snapshot=_capture_bash_snapshot,
            ),
            tracer=build_agent_tracer(tracer_provider),
        )
        adapter: VercelAIAdapter[AgentDependencies, AgentOutput] = VercelAIAdapter(
            agent=agent,
            run_input=SubmitMessage(
                id=str(GlobalID(models.AgentSession.__name__, str(agent_session_rowid))),
                messages=_PydanticAIUIMessageListAdapter.validate_python(
                    _adapt_messages_for_pydantic_ai(merged_transcript.messages)
                ),
            ),
            sdk_version=7,
            server_message_id=server_message_id,
        )
        deps = AgentDependencies(
            contexts=ResolvedContexts(),
            edit_permission=edit_permission,
            is_viewer=principal.is_viewer if principal is not None else False,
        )
        model_settings = (
            ModelSettings(thinking=_EFFORT_LEVEL_TO_THINKING[effort_level])
            if effort_level is not None
            else None
        )

        async def _agent_message_chunks() -> AsyncIterator[BaseChunk]:
            nonlocal error_text
            async with aclosing(
                adapter.run_stream(
                    deps=deps,
                    on_complete=_on_complete,
                    model_settings=model_settings,
                )
            ) as stream:  # type: ignore[type-var]
                async for chunk in stream:
                    if isinstance(chunk, DataChunk) and chunk.type == _MCP_APPS_DATA_PART_TYPE:
                        continue
                    if isinstance(chunk, ErrorChunk):
                        error_text = chunk.error_text.strip() or "The agent run failed."
                    if isinstance(chunk, ToolInputAvailableChunk):
                        chunk.provider_metadata = _get_updated_provider_metadata(
                            provider_metadata=chunk.provider_metadata or {},
                            tool_name=chunk.tool_name,
                            emitted_at=datetime.now(timezone.utc),
                        )
                    yield chunk

        with detached_otel_context(_turn_parent_context(turn_ids)):
            async for _ in process_ui_message_stream(
                stream=iter_chunks_with_error_parts(_agent_message_chunks()),
                state=message_state,
            ):
                pass
        await _persist_turn(interrupted=False)
        turn_persisted = True
    except asyncio.CancelledError:
        error_text = error_text or "The run was stopped before the agent finished."
        raise
    except Exception as exc:
        error_text = error_text or type(exc).__name__
        raise
    finally:
        heartbeat_task.cancel()
        # Cancellation (a run timeout or server shutdown) can interrupt any
        # await below; shield so the transcript and lock are left consistent.
        with anyio.CancelScope(shield=True):
            if not turn_persisted:
                try:
                    await _persist_turn(interrupted=True)
                except Exception:
                    logger.exception(
                        "Failed to persist the interrupted turn for agent session %s",
                        agent_session_rowid,
                    )
            await _release_agent_session_turn_lock(db, agent_session_rowid=agent_session_rowid)
            if tracer is not None:
                _emit_turn_root_span(
                    tracer=tracer,
                    turn_ids=turn_ids,
                    session_id=otel_session_id,
                    input_text=prompt,
                    output_text=(
                        output_text
                        if turn_is_terminal
                        else _get_assistant_text(message_state.message)
                    ),
                    error_message=error_text,
                    end_time=datetime.now(timezone.utc),
                    user_email=None,
                )
                tracer.tracer_provider.force_flush()
                project_id = await _ensure_project_exists(db, project_name)
                await _persist_db_traces_and_emit_event(
                    db=db,
                    event_queue=runtime.event_queue,
                    db_traces=tracer.get_db_traces(project_id=project_id),
                )
                tracer.tracer_provider.shutdown()
    return TurnResult(
        output_text=output_text,
        error=error_text,
        trace_id=turn_trace_context.trace_id if turn_trace_context is not None else None,
    )


def _to_assistant_message(message_state: StreamingUIMessageState) -> PhoenixUIMessage:
    return PhoenixUIMessage.model_validate(
        message_state.message.model_dump(mode="json", by_alias=True, exclude_unset=True)
    )
