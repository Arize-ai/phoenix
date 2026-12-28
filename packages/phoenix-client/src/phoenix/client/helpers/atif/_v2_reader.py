# pyright: reportMissingImports=false, reportMissingTypeStubs=false, reportPrivateUsage=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportUnknownArgumentType=false
"""Read ATIF v2 files as the ATIF v1 trajectories that the converter accepts.

A native v2 trajectory maps field by field, so action errors, compaction,
token details, and model latency carry over. A trajectory that the ``atif`` SDK
upgraded from ATIF v1 keeps its original v1 form in the
``com.harborframework.v1`` extension, which only the SDK's downgrade restores,
so it is downgraded on its own. Subagent and continuation links come from v2
lineage in both cases.
"""

from __future__ import annotations

import importlib
import io
import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._convert import (
    _CONTINUATION_INDEX_KEY,
    _CONTINUATION_OF_KEY,
    _IS_CONTINUATION_KEY,
    _LLM_LATENCY_MS_KEY,
    _LLM_LATENCY_SOURCE_KEY,
    _TOOL_ERROR_KEY,
)

_TEXT_AFTER_TOOL_CALLS_KEY = "_phoenix_text_after_tool_calls"
"""Text that a v2 step wrote after its last action, such as a closing answer."""

_V2_STEP_ID_KEY = "_phoenix_v2_step_id"
"""The v2 ``step_id`` of a native step, which a subagent's ``parent_step_id`` names."""

_V1_EXTENSION_NAMESPACE = "com.harborframework.v1"
_SCHEMA_VERSION = "ATIF-v1.7"

_Document = dict[str, Any]


class AtifV2ReadError(ValueError):
    """An ATIF v2 file is invalid or cannot be read.

    The message names the problem and its line, never the file's content,
    because ATIF fields can hold credentials and other secrets.
    """


def read_atif_v2_trajectories(path: str | os.PathLike[str]) -> list[dict[str, Any]]:
    """Read an ATIF v2 file as ATIF v1 trajectory dicts, parents before children.

    Pass the result to ``upload_atif_trajectories_as_spans``. Each trajectory
    keeps its v2 ``trajectory_id``. Subagents link to the action that started
    them, by ``canonical.subagent`` or ``parent_action_id``, and continuations
    stay in one chain. Child trajectories that are neither subagents nor
    continuations, such as retry, fork, and rewind branches, are left out.

    Requires the ``atif`` package (``pip install 'atif[pydantic]'``), which
    needs Python 3.12 or later.

    Raises:
        ImportError: If the ``atif`` package is not installed.
        AtifV2ReadError: If the file fails ATIF validation or cannot be read.
    """
    try:
        # Imported by name: inside this package, a plain ``import atif`` makes
        # type checkers without the SDK installed resolve this package instead.
        atif: Any = importlib.import_module("atif")
        atif_errors: Any = importlib.import_module("atif.errors")
    except ImportError as error:
        raise ImportError(
            "Reading ATIF v2 files requires the 'atif' package: pip install 'atif[pydantic]'"
        ) from error

    try:
        data = Path(path).read_bytes()
    except OSError as error:
        raise AtifV2ReadError(f"cannot read the file ({type(error).__name__})") from None
    errors = [
        finding for finding in atif.validate_bytes(data) if finding.severity == atif.Severity.ERROR
    ]
    if errors:
        first = errors[0]
        location = f" at line {first.line}" if first.line is not None else ""
        more = f" and {len(errors) - 1} more" if len(errors) > 1 else ""
        raise AtifV2ReadError(f"{first.rule_id}{location}{more}")
    try:
        document = atif.load_trajectories(io.BytesIO(data))
        return _V2Reader(atif=atif, document=document).read()
    except (atif_errors.AtifError, ValueError) as error:
        line = (
            getattr(error, "line", None) if isinstance(error, atif_errors.AtifDecodeError) else None
        )
        location = f" at line {line}" if line is not None else ""
        raise AtifV2ReadError(f"{type(error).__name__}{location}") from None


@dataclass
class _V2Reader:
    atif: Any
    document: Any
    documents_by_trajectory_id: dict[str, list[_Document]] = field(default_factory=dict)
    used_ids: set[str] = field(default_factory=set)

    def read(self) -> list[_Document]:
        entries = {entry.trajectory_id: entry for entry in self.document.trajectories}
        children: dict[str, list[Any]] = {}
        roots: list[Any] = []
        for entry in self.document.trajectories:
            parent_id = entry.trajectory.parent_trajectory_id
            if parent_id in entries:
                children.setdefault(parent_id, []).append(entry)
            else:
                roots.append(entry)

        def chain_entries(entry: Any) -> list[Any]:
            chain = [entry]
            for child in children.get(entry.trajectory_id, []):
                if child.trajectory.parent_reason == "continuation":
                    chain.extend(chain_entries(child))
            return chain

        output: list[_Document] = []
        pending: list[list[Any]] = []
        for root in roots:
            chain = chain_entries(root)
            output.extend(self._chain_documents(chain))
            pending.append(chain)
        while pending:
            for member in pending.pop(0):
                for subagent in children.get(member.trajectory_id, []):
                    if subagent.trajectory.parent_reason != "subagent":
                        continue
                    chain = chain_entries(subagent)
                    holder = self._link_subagent(parent=member, subagent=subagent)
                    # ATIF v1.7 resolves an ID-only ref to an embedded subagent.
                    holder.setdefault("subagent_trajectories", []).extend(
                        self._chain_documents(chain)
                    )
                    pending.append(chain)
        return output

    def _chain_documents(self, chain: Sequence[Any]) -> list[_Document]:
        """Convert one continuation chain and mark every segment after the first."""
        segments = [segment for entry in chain for segment in self._entry_documents(entry)]
        first_id = segments[0]["trajectory_id"]
        for index, segment in enumerate(segments):
            if index > 0:
                segment[_IS_CONTINUATION_KEY] = True
                segment[_CONTINUATION_INDEX_KEY] = index
                segment[_CONTINUATION_OF_KEY] = first_id
            if index + 1 < len(segments):
                segment.setdefault("continued_trajectory_ref", segments[index + 1]["trajectory_id"])
        return segments

    def _entry_documents(self, entry: Any) -> list[_Document]:
        """Return the v1 documents of one v2 trajectory: several for an upgraded v1 chain."""
        if _V1_EXTENSION_NAMESPACE in (entry.trajectory.extensions or {}):
            documents = [
                trajectory.model_dump(mode="json", exclude_none=True)
                for trajectory in self.atif.downgrade_to_v1(
                    self.document, trajectory_id=entry.trajectory_id
                )
            ]
        else:
            documents = [_native_document(entry)]
        for index, document in enumerate(documents):
            # Every v2 trajectory is read on its own, so embedded copies would duplicate them.
            document.pop("subagent_trajectories", None)
            own_id = document.get("trajectory_id")
            if index == 0:
                document["trajectory_id"] = entry.trajectory_id
            elif not isinstance(own_id, str) or own_id in self.used_ids:
                document["trajectory_id"] = f"{entry.trajectory_id}#continuation-{index}"
            self.used_ids.add(document["trajectory_id"])
        self.documents_by_trajectory_id[entry.trajectory_id] = documents
        return documents

    def _link_subagent(self, *, parent: Any, subagent: Any) -> _Document:
        """Point the parent's action, or step, at the subagent.

        Returns the parent document that holds the link, or the parent's first
        document when the subagent names neither an action nor a step.
        """
        action_id = subagent.trajectory.parent_action_id or next(
            (
                action.action_id
                for step in parent.steps
                for action in step.actions
                if action.canonical is not None
                and action.canonical.subagent is not None
                and action.canonical.subagent.trajectory_id == subagent.trajectory_id
            ),
            None,
        )
        ref = {"trajectory_id": subagent.trajectory_id}
        documents = self.documents_by_trajectory_id[parent.trajectory_id]
        for document in documents:
            for step in document["steps"]:
                if action_id is not None and any(
                    tool_call.get("tool_call_id") == action_id
                    for tool_call in step.get("tool_calls", [])
                ):
                    result = _observation_result(step, source_call_id=action_id)
                    refs = result.setdefault("subagent_trajectory_ref", [])
                    # Lineage is authoritative, so a downgraded ref to this
                    # subagent, or one that names no ID, is replaced.
                    refs[:] = [
                        existing
                        for existing in refs
                        if existing.get("trajectory_id") not in (None, subagent.trajectory_id)
                    ]
                    refs.append(ref)
                    return document
        parent_step_id = subagent.trajectory.parent_step_id
        for document in documents:
            for step in document["steps"]:
                if parent_step_id is not None and step.get(_V2_STEP_ID_KEY) == parent_step_id:
                    result = _observation_result(step, source_call_id=None)
                    result.setdefault("subagent_trajectory_ref", []).append(ref)
                    return document
        return documents[0]


def _observation_result(step: _Document, *, source_call_id: str | None) -> _Document:
    """Return the step's result for a call, or its first unmatched result, adding one if absent."""
    results: list[_Document] = step.setdefault("observation", {"results": []})["results"]
    for existing in results:
        if existing.get("source_call_id") == source_call_id:
            return existing
    result: _Document = {} if source_call_id is None else {"source_call_id": source_call_id}
    results.append(result)
    return result


def _native_document(entry: Any) -> _Document:
    trajectory = entry.trajectory
    document: _Document = {
        "schema_version": _SCHEMA_VERSION,
        "trajectory_id": entry.trajectory_id,
        "agent": _agent(trajectory.agent),
        # ATIF v1 numbers steps from 1, and a continuation's v2 steps can start later.
        "steps": [
            _step(step, step_number=number, trajectory_id=entry.trajectory_id)
            for number, step in enumerate(entry.steps, start=1)
        ],
    }
    if entry.session_id:
        document["session_id"] = entry.session_id
    if trajectory.final_metrics is not None:
        document["final_metrics"] = _final_metrics(trajectory.final_metrics)
    return document


def _agent(agent: Any) -> _Document:
    mapped: _Document = {"name": agent.name or "unknown", "version": agent.version or "unknown"}
    if agent.model is not None and agent.model.name:
        mapped["model_name"] = agent.model.name
    if agent.tools:
        mapped["tool_definitions"] = [_tool_definition(tool) for tool in agent.tools]
    return mapped


def _tool_definition(tool: Any) -> _Document:
    function: _Document = {"name": tool.name}
    if tool.description is not None:
        function["description"] = tool.description
    if tool.input_schema is not None:
        function["parameters"] = tool.input_schema
    return {"type": "function", "function": function}


def _step(step: Any, *, step_number: int, trajectory_id: str) -> _Document:
    mapped: _Document = {
        "step_id": step_number,
        "source": step.source,
        "message": _message(part for part in step.content if part.type != "action"),
        _V2_STEP_ID_KEY: step.step_id,
    }
    timestamp = step.end_time or step.start_time
    if timestamp:
        mapped["timestamp"] = timestamp
    if step.original_trajectory_id not in (None, trajectory_id):
        mapped["is_copied_context"] = True
    if step.source == "agent":
        _add_agent_fields(mapped, step)

    tool_calls: list[_Document] = []
    results: list[_Document] = []
    for action in step.actions:
        tool_call: _Document = {
            "tool_call_id": action.action_id,
            "function_name": action.name or action.type or "action",
            "arguments": action.arguments or {},
        }
        if action.errored or action.error is not None:
            error = action.error
            tool_call[_TOOL_ERROR_KEY] = (
                error is not None and (error.message or error.code)
            ) or "The action failed."
        tool_calls.append(tool_call)
        if action.output:
            results.append({"source_call_id": action.action_id, "content": _message(action.output)})
    if tool_calls:
        mapped["tool_calls"] = tool_calls
        text_after = _text_after_last_action(step.content)
        if text_after:
            mapped[_TEXT_AFTER_TOOL_CALLS_KEY] = text_after

    compaction = step.compaction
    if compaction is not None:
        # The converter treats a step with ``extra.context_management`` as a
        # compaction, and its observation as the summary that replaces history.
        context_management = compaction.model_dump(
            mode="json", exclude_none=True, exclude={"summary", "extensions"}
        )
        mapped["extra"] = {"context_management": {"boundary": None, **context_management}}
        if compaction.summary:
            results.append({"content": compaction.summary})
    if results:
        mapped["observation"] = {"results": results}
    return mapped


def _add_agent_fields(mapped: _Document, step: Any) -> None:
    if step.model is not None and step.model.name:
        mapped["model_name"] = step.model.name
    reasoning = [
        text
        for part in step.content
        if part.type == "reasoning"
        for text in [part.reasoning.text if part.reasoning is not None else part.text]
        if text
    ]
    if reasoning:
        mapped["reasoning_content"] = "\n".join(reasoning)
    metrics = step.metrics
    if metrics is None:
        return
    extra = _without_none(
        cache_write_tokens=metrics.cache_write_tokens,
        reasoning_tokens=metrics.reasoning_tokens,
    )
    mapped_metrics = _without_none(
        prompt_tokens=metrics.input_tokens,
        completion_tokens=metrics.output_tokens,
        cached_tokens=metrics.cache_read_tokens,
        cost_usd=metrics.cost_usd,
    )
    if extra:
        mapped_metrics["extra"] = extra
    if mapped_metrics:
        mapped["metrics"] = mapped_metrics
    if metrics.duration_ms is not None:
        mapped[_LLM_LATENCY_MS_KEY] = metrics.duration_ms
        mapped[_LLM_LATENCY_SOURCE_KEY] = "atif.metrics.duration_ms"


def _final_metrics(metrics: Any) -> _Document:
    mapped = _without_none(
        total_prompt_tokens=metrics.total_input_tokens,
        total_completion_tokens=metrics.total_output_tokens,
        total_cached_tokens=metrics.total_cache_read_tokens,
        total_cost_usd=metrics.total_cost_usd,
        total_steps=metrics.total_steps,
    )
    extra = _without_none(
        total_cache_write_tokens=metrics.total_cache_write_tokens,
        total_reasoning_tokens=metrics.total_reasoning_tokens,
        total_llm_calls=metrics.total_llm_calls,
        total_duration_ms=metrics.total_duration_ms,
    )
    if extra:
        mapped["extra"] = extra
    return mapped


def _message(parts: Any) -> str | list[_Document]:
    """Return text and image parts as a v1 message: a string for one text part."""
    mapped: list[_Document] = []
    for part in parts:
        if part.type == "text" and part.text:
            mapped.append({"type": "text", "text": part.text})
        elif part.type == "image" and part.source is not None and part.source.uri:
            mapped.append(
                {
                    "type": "image",
                    "source": {"media_type": part.source.media_type, "path": part.source.uri},
                }
            )
    if not mapped:
        return ""
    if len(mapped) == 1 and mapped[0]["type"] == "text":
        return str(mapped[0]["text"])
    return mapped


def _text_after_last_action(content: Sequence[Any]) -> str:
    last_action = max(
        (index for index, part in enumerate(content) if part.type == "action"), default=-1
    )
    return "\n".join(
        part.text for part in content[last_action + 1 :] if part.type == "text" and part.text
    )


def _without_none(**values: Any) -> _Document:
    return {key: value for key, value in values.items() if value is not None}
