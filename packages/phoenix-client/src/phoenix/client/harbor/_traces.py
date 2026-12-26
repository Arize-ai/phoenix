# pyright: reportMissingImports=false, reportMissingTypeStubs=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportUnknownArgumentType=false, reportUnknownParameterType=false
# pyright: reportPrivateUsage=false
"""Build one deterministic Phoenix trace from a terminal Harbor trial."""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Iterator, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import chain
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlparse

from harbor.models.trajectories.trajectory import Trajectory
from harbor.models.trial.paths import TrialPaths
from harbor.models.trial.result import TrialResult

from phoenix.client.__generated__ import v1
from phoenix.client.harbor._model import JobPlan, TaskRecord, TrialSlot
from phoenix.client.harbor._scores import format_exception, infrastructure_failures
from phoenix.client.helpers.atif import _convert_atif_trajectories_to_spans
from phoenix.client.helpers.atif._convert import (
    _CONTINUATION_INDEX_KEY,
    _CONTINUATION_OF_KEY,
    _FALLBACK_TIMESTAMP_KEY,
    _IS_CONTINUATION_KEY,
    _LLM_LATENCY_MS_KEY,
    _LLM_LATENCY_SOURCE_KEY,
)
from phoenix.client.helpers.atif._reparent import _reparent_spans_under_common_parent
from phoenix.client.helpers.atif._validate import _validate_span_graph

logger = logging.getLogger(__name__)

__all__ = [
    "HarborTrace",
    "build_harbor_trace",
    "extract_harbor_run_output",
    "harbor_trace_id",
]

_NAMESPACE = "phoenix.harbor.atif.v1"
_CANONICAL_FILENAME = "trajectory.json"
_V2_FILENAME = "trajectory.atif.jsonl"
_PRODUCER_TRAJECTORY_ID_KEY = "phoenix.harbor.producer_trajectory_id"
_PRODUCER_SESSION_ID_KEY = "phoenix.harbor.producer_session_id"

_Role = Literal["agent", "user-agent"]


@dataclass(frozen=True)
class HarborTrace:
    trace_id: str
    spans: tuple[v1.Span, ...]
    source_paths: tuple[str, ...]


@dataclass(frozen=True)
class _RootLocation:
    directory: Path
    role: _Role
    step_name: str | None


@dataclass
class _Loader:
    """Loaded ATIF documents for one trial, in discovery order."""

    trial_root: Path
    trial_key: str
    trace_id: str
    warning_prefix: str
    documents: dict[Path, MutableMapping[str, Any]] = field(default_factory=dict)
    unresolved_references: list[str] = field(default_factory=list)
    active: set[Path] = field(default_factory=set)

    @property
    def source_paths(self) -> list[str]:
        return [_display_path(path, self.trial_root) for path in self.documents]

    def warn(self, message: str) -> None:
        logger.warning("%s: %s", self.warning_prefix, message)


def extract_harbor_run_output(trial_result: TrialResult) -> dict[str, Any] | None:
    """Return the terminal user-facing agent message as a Phoenix chat output.

    ``None`` means the terminal trajectory was unavailable or invalid. An empty
    mapping means the trajectory was valid but ended without a textual agent
    response, as is common for tasks whose result lives only in the environment.
    """
    location = _terminal_agent_location(trial_result)
    if _find_root_path(location.directory) is None:
        return None

    trial_name = str(trial_result.trial_name)
    loader = _Loader(
        trial_root=Path(trial_result.config.trials_dir) / trial_name,
        trial_key=f"output:{trial_result.id}",
        trace_id="0" * 32,
        warning_prefix=(f"Harbor output trial_id={trial_result.id} trial={trial_name}"),
    )
    documents = _load_root(loader, location, trial_result)
    if not documents:
        return None

    root = documents[0]
    root_id = root.get("trajectory_id")
    chain = [root]
    chain.extend(
        document for document in documents[1:] if document.get(_CONTINUATION_OF_KEY) == root_id
    )
    terminal = max(
        chain,
        key=lambda document: int(document.get(_CONTINUATION_INDEX_KEY, 0)),
    )
    if terminal.get("continued_trajectory_ref"):
        return None

    steps = terminal.get("steps")
    if not isinstance(steps, Sequence) or isinstance(steps, (str, bytes)) or not steps:
        return None
    final_step = steps[-1]
    if not isinstance(final_step, Mapping):
        return None
    if final_step.get("source") != "agent" or final_step.get("is_copied_context", False):
        return {}
    if final_step.get("tool_calls"):
        return {}

    text = _textual_message(final_step.get("message"))
    if text is None:
        return {}
    return {"messages": [{"role": "assistant", "content": text}]}


def _textual_message(message: Any) -> str | None:
    if isinstance(message, str):
        return message if message.strip() else None
    if not isinstance(message, Sequence) or isinstance(message, (str, bytes)):
        return None
    text_parts = [
        text
        for part in message
        if isinstance(part, Mapping)
        and part.get("type") == "text"
        and isinstance((text := part.get("text")), str)
        and text
    ]
    text = "\n".join(text_parts)
    return text if text.strip() else None


def build_harbor_trace(
    *,
    plan: JobPlan,
    slot: TrialSlot,
    task: TaskRecord,
    trial_result: TrialResult,
    run_output: Mapping[str, Any],
) -> HarborTrace | None:
    """Discover and convert the valid ATIF graph for one terminal trial.

    The function reads only Harbor-owned role directories and performs no
    network calls. Invalid roots and references are reported and skipped.
    """
    trial_name = str(trial_result.trial_name)
    trial_key = _trial_key(plan, trial_result)
    loader = _Loader(
        trial_root=Path(trial_result.config.trials_dir) / trial_name,
        trial_key=trial_key,
        trace_id=harbor_trace_id(plan, trial_result),
        warning_prefix=(
            f"Harbor ATIF job={plan.job_id} trial_id={trial_result.id} "
            f"trial={trial_name} task={slot.task_id} repetition={slot.repetition}"
        ),
    )

    missing: list[str] = []
    documents_by_step: dict[str | None, list[MutableMapping[str, Any]]] = {}
    for location in _root_locations(trial_result):
        if _find_root_path(location.directory) is not None:
            documents = documents_by_step.setdefault(location.step_name, [])
            documents.extend(_load_root(loader, location, trial_result))
        else:
            missing.append(
                _display_path(location.directory / _CANONICAL_FILENAME, loader.trial_root)
            )

    if missing:
        loader.warn(
            f"Harbor ATIF trace has no canonical root at {', '.join(missing)} "
            f"for trial {trial_name!r}; valid role roots, if any, will still be recorded."
        )
    if not loader.documents:
        return None

    root_span_id = _hex_id(f"{_NAMESPACE}:{trial_key}:root", length=16)
    try:
        converted = _trial_children(
            task=task,
            trial_result=trial_result,
            loader=loader,
            documents_by_step=documents_by_step,
            root_span_id=root_span_id,
        )
        root = _trial_root_span(
            plan=plan,
            slot=slot,
            task=task,
            trial_result=trial_result,
            run_output=run_output,
            trace_id=loader.trace_id,
            span_id=root_span_id,
            converted=converted,
            source_paths=loader.source_paths,
            unresolved_references=loader.unresolved_references,
        )
        _validate_span_graph([root, *converted])
    except Exception as error:
        loader.warn(f"Could not convert Harbor ATIF for trial {trial_name!r}: {error}")
        return None
    return HarborTrace(
        trace_id=loader.trace_id,
        spans=(root, *converted),
        source_paths=tuple(loader.source_paths),
    )


def harbor_trace_id(plan: JobPlan, trial_result: TrialResult) -> str:
    """Return the deterministic Phoenix trace ID for a Harbor trial."""
    return _hex_id(f"{_NAMESPACE}:{_trial_key(plan, trial_result)}:trace", length=32)


def _load_root(
    loader: _Loader,
    location: _RootLocation,
    trial_result: TrialResult,
) -> list[MutableMapping[str, Any]]:
    """Load one role root with everything it references and time its LLM steps.

    Returns the documents this root added to the loader.
    """
    root_path = _find_root_path(location.directory)
    if root_path is None:
        return []
    loaded_before = set(loader.documents)
    load = _load_v2_file if root_path.name == _V2_FILENAME else _load_file
    document = load(
        loader,
        path=root_path,
        allowed_directory=location.directory.resolve(),
        role=location.role,
        step_name=location.step_name,
        fallback_timestamp=_agent_execution_finished_at(trial_result, location.step_name),
    )
    if document is None:
        return []
    documents = [
        loaded for path, loaded in loader.documents.items() if path not in loaded_before
    ] or [document]
    if location.role == "agent":
        _apply_request_times(documents, _agent_context(trial_result, location.step_name))
    return documents


def _trial_children(
    *,
    task: TaskRecord,
    trial_result: TrialResult,
    loader: _Loader,
    documents_by_step: Mapping[str | None, Sequence[MutableMapping[str, Any]]],
    root_span_id: str,
) -> list[v1.Span]:
    """Convert the loaded documents into the spans beneath the trial root.

    A single-step trial hangs its trajectories directly beneath the root. A
    multi-step trial gets one ``harbor.step`` span per attempted step, with
    that step's trajectories beneath it. A step whose trajectory was not
    found (an earlier step under native resume, for example) still gets its
    span so its reward and status are visible.
    """
    step_results = trial_result.step_results
    if not step_results:
        return _reparent_spans_under_common_parent(
            _convert_atif_trajectories_to_spans(list(loader.documents.values())),
            parent_id=root_span_id,
            trace_id=loader.trace_id,
        )
    instructions = {step.name: step.instruction for step in task.steps}
    spans: list[v1.Span] = []
    for index, step_result in enumerate(step_results, start=1):
        step_name = str(step_result.step_name)
        step_span_id = _hex_id(f"{_NAMESPACE}:{loader.trial_key}:step:{index}", length=16)
        children = _reparent_spans_under_common_parent(
            _convert_atif_trajectories_to_spans(list(documents_by_step.get(step_name, []))),
            parent_id=step_span_id,
            trace_id=loader.trace_id,
        )
        step_metadata = {"harbor.step_index": index, "harbor.step_name": step_name}
        for child in children:
            _update_metadata(child, step_metadata)
        spans.append(
            _step_span(
                step_result,
                index=index,
                instruction=instructions.get(step_name),
                trial_result=trial_result,
                trace_id=loader.trace_id,
                span_id=step_span_id,
                parent_id=root_span_id,
                children=children,
            )
        )
        spans.extend(children)
    return spans


def _step_span(
    step_result: Any,
    *,
    index: int,
    instruction: str | None,
    trial_result: TrialResult,
    trace_id: str,
    span_id: str,
    parent_id: str,
    children: Sequence[v1.Span],
) -> v1.Span:
    """Build the CHAIN span for one attempted step of a multi-step trial.

    The span runs from the step's agent start to its verifier finish, widened
    to cover its trajectories. Its status reflects the step's own exception;
    the trial root reflects every step.
    """
    step_name = str(step_result.step_name)
    trial_start, trial_end = _trial_interval(trial_result)
    starts = [
        *_timing_bounds(step_result, "started_at"),
        *(_parse_timestamp(span["start_time"]) for span in children),
    ]
    ends = [
        *_timing_bounds(step_result, "finished_at"),
        *(_parse_timestamp(span["end_time"]) for span in children),
    ]
    attributes: dict[str, Any] = {
        "openinference.span.kind": "CHAIN",
        "session.id": _session_id(trace_id),
        "metadata": {"harbor.step_index": index, "harbor.step_name": step_name},
    }
    if instruction:
        attributes["input.value"] = instruction
        attributes["input.mime_type"] = "text/plain"
    verifier_result = getattr(step_result, "verifier_result", None)
    rewards = getattr(verifier_result, "rewards", None)
    if rewards is not None:
        attributes["output.value"] = json.dumps(dict(rewards))
        attributes["output.mime_type"] = "application/json"
    span: v1.Span = {
        "name": f"harbor.step {index} {step_name}",
        "context": {"trace_id": trace_id, "span_id": span_id},
        "parent_id": parent_id,
        "span_kind": "CHAIN",
        "start_time": min(starts, default=trial_start).isoformat(),
        "end_time": max(ends, default=trial_end).isoformat(),
        "status_code": "OK",
        "attributes": attributes,
    }
    exception = getattr(step_result, "exception_info", None)
    if exception is not None:
        span["status_code"] = "ERROR"
        span["status_message"] = format_exception(step_name, exception)
    return span


def _timing_bounds(step_result: Any, field_name: str) -> list[datetime]:
    """Return the agent and verifier ``started_at``/``finished_at`` values a step recorded."""
    values = [
        getattr(getattr(step_result, phase, None), field_name, None)
        for phase in ("agent_execution", "verifier")
    ]
    return [value for value in values if isinstance(value, datetime)]


def _trial_interval(trial_result: TrialResult) -> tuple[datetime, datetime]:
    started_at = trial_result.started_at
    finished_at = trial_result.finished_at
    if started_at is None or finished_at is None:
        raise ValueError("Harbor trial has no complete start and end timestamps")
    return started_at, finished_at


def _update_metadata(span: v1.Span, values: Mapping[str, Any]) -> None:
    attributes = cast(dict[str, Any], span.get("attributes") or {})
    span["attributes"] = attributes
    metadata = attributes.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
        attributes["metadata"] = metadata
    metadata.update(values)


def _root_locations(trial_result: TrialResult) -> tuple[_RootLocation, ...]:
    """Return the role directories whose trajectory file is a trial root.

    A single-step trial has an agent root and, for simulated-user trials, a
    user-agent root. A multi-step trial has one agent root per attempted step;
    with native resume, only the last cumulative snapshot is a root.
    """
    config = trial_result.config
    paths = TrialPaths(Path(config.trials_dir) / str(trial_result.trial_name))
    step_results = trial_result.step_results
    if not step_results:
        locations = [_RootLocation(paths.agent_dir, "agent", None)]
        if getattr(config, "user_agent", None) is not None and hasattr(paths, "user_agent_dir"):
            locations.append(_RootLocation(paths.user_agent_dir, "user-agent", None))
        return tuple(locations)

    step_names = [str(step_result.step_name) for step_result in step_results]
    if config.agent.resume_trajectory:
        step_names = [
            next(
                (
                    name
                    for name in reversed(step_names)
                    if _find_root_path(paths.step_agent_dir(name)) is not None
                ),
                step_names[-1],
            )
        ]
    return tuple(_RootLocation(paths.step_agent_dir(name), "agent", name) for name in step_names)


def _find_root_path(directory: Path) -> Path | None:
    """Return the root trajectory file of a role directory, or None.

    ``trajectory.json`` wins when both exist: Harbor keeps it beside any v2 file
    it converted from it, and reading it keeps traces of dual-version runs
    unchanged.
    """
    for filename in (_CANONICAL_FILENAME, _V2_FILENAME):
        path = directory / filename
        if path.is_file():
            return path
    return None


def _terminal_agent_location(trial_result: TrialResult) -> _RootLocation:
    config = trial_result.config
    paths = TrialPaths(Path(config.trials_dir) / str(trial_result.trial_name))
    step_results = trial_result.step_results
    if not step_results:
        return _RootLocation(paths.agent_dir, "agent", None)
    step_name = str(step_results[-1].step_name)
    return _RootLocation(paths.step_agent_dir(step_name), "agent", step_name)


def _step_result(trial_result: TrialResult, step_name: str | None) -> Any:
    if step_name is None:
        return None
    for step_result in trial_result.step_results or ():
        if str(step_result.step_name) == step_name:
            return step_result
    return None


def _agent_context(trial_result: TrialResult, step_name: str | None) -> Any:
    step_result = _step_result(trial_result, step_name)
    if step_result is not None:
        return getattr(step_result, "agent_result", None)
    return getattr(trial_result, "agent_result", None)


def _agent_execution_finished_at(
    trial_result: TrialResult,
    step_name: str | None,
) -> datetime | None:
    step_result = _step_result(trial_result, step_name)
    execution = (
        getattr(step_result, "agent_execution", None)
        if step_result is not None
        else getattr(trial_result, "agent_execution", None)
    )
    finished_at = getattr(execution, "finished_at", None)
    if isinstance(finished_at, datetime):
        return finished_at
    trial_finished_at = getattr(trial_result, "finished_at", None)
    return trial_finished_at if isinstance(trial_finished_at, datetime) else None


def _documents_with_embedded_subagents(
    documents: Sequence[MutableMapping[str, Any]],
) -> list[MutableMapping[str, Any]]:
    expanded: list[MutableMapping[str, Any]] = []

    def visit(document: MutableMapping[str, Any]) -> None:
        expanded.append(document)
        for child in _embedded_subagents(document):
            visit(child)

    for document in documents:
        visit(document)
    return expanded


def _request_timed_llm_steps(
    documents: Sequence[MutableMapping[str, Any]],
) -> list[MutableMapping[str, Any]] | None:
    """Return fresh LLM steps in document order, or timestamp order across documents.

    Step order is authoritative within one document. Across continuation or
    subagent documents, timestamps are required so their events can be merged
    chronologically without guessing how the producer interleaved them.
    """
    expanded = _documents_with_embedded_subagents(documents)
    candidates: list[tuple[int, int, MutableMapping[str, Any]]] = []
    for document_index, document in enumerate(expanded):
        for step_index, step in enumerate(document.get("steps", [])):
            if (
                isinstance(step, MutableMapping)
                and step.get("source") == "agent"
                and not step.get("is_copied_context", False)
                and step.get("llm_call_count") != 0
            ):
                candidates.append((document_index, step_index, step))

    if len(expanded) == 1:
        return [step for _, _, step in candidates]

    timed_candidates: list[tuple[datetime, int, int, MutableMapping[str, Any]]] = []
    for document_index, step_index, step in candidates:
        raw_timestamp = step.get("timestamp")
        if not isinstance(raw_timestamp, str):
            return None
        try:
            timestamp = _parse_timestamp(raw_timestamp)
        except ValueError:
            return None
        timed_candidates.append((timestamp, document_index, step_index, step))
    timed_candidates.sort(key=lambda item: item[:3])
    return [step for _, _, _, step in timed_candidates]


def _apply_request_times(documents: Sequence[MutableMapping[str, Any]], agent_context: Any) -> None:
    """Copy Harbor's per-request measurements into matching ATIF LLM steps.

    Some Harbor agents record request latency on ``AgentContext`` but omit it
    from ATIF. Apply durations only when the counts match and the steps can
    be ordered. Phoenix-private fields keep this Harbor convention out of
    the general ATIF schema.
    """
    context_metadata = getattr(agent_context, "metadata", None)
    if not isinstance(context_metadata, Mapping):
        return
    request_times = context_metadata.get("api_request_times_msec")
    if not isinstance(request_times, Sequence) or isinstance(request_times, (str, bytes)):
        return
    if not all(
        isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0
        for value in request_times
    ):
        return

    llm_steps = _request_timed_llm_steps(documents)
    if llm_steps is None or len(llm_steps) != len(request_times):
        return
    for step, latency_ms in zip(llm_steps, request_times):
        step[_LLM_LATENCY_MS_KEY] = latency_ms
        step[_LLM_LATENCY_SOURCE_KEY] = "harbor.api_request_times_msec"


def _load_file(
    loader: _Loader,
    *,
    path: Path,
    allowed_directory: Path,
    role: _Role,
    step_name: str | None,
    fallback_timestamp: datetime | None,
    reference: str | None = None,
    continuation_index: int = 0,
    continuation_of: str | None = None,
) -> MutableMapping[str, Any] | None:
    """Load, validate, and normalize one ATIF file and everything it references.

    Args:
        allowed_directory: Canonical role directory. Files outside it are rejected.
        reference: The raw reference string when this file was reached through
            one. Rejected references are reported on the trial root span.
        continuation_index: Position in the ``continued_trajectory_ref`` chain;
            zero for the chain's first document.
    """
    canonical_path = _accepted_path(loader, path, allowed_directory, reference)
    if canonical_path is None:
        return None
    if canonical_path in loader.active:
        loader.warn(
            f"Stopped cyclic Harbor ATIF reference at "
            f"{_display_path(canonical_path, loader.trial_root)!r}."
        )
        return None
    if canonical_path in loader.documents:
        return loader.documents[canonical_path]
    document = _read_document(loader, canonical_path, reference)
    if document is None:
        return None

    loader.documents[canonical_path] = document
    loader.active.add(canonical_path)
    try:
        _normalize_document(
            loader,
            document,
            role=role,
            step_name=step_name,
            relative_path=_display_path(canonical_path, loader.trial_root),
            index_path="root",
            fallback_timestamp=fallback_timestamp,
        )
        if continuation_index > 0:
            document[_IS_CONTINUATION_KEY] = True
            document[_CONTINUATION_INDEX_KEY] = continuation_index
            document[_CONTINUATION_OF_KEY] = continuation_of
        _resolve_document_references(
            loader,
            document,
            physical_path=canonical_path,
            allowed_directory=allowed_directory,
            role=role,
            step_name=step_name,
            fallback_timestamp=fallback_timestamp,
        )
    finally:
        loader.active.discard(canonical_path)
    return document


def _load_v2_file(
    loader: _Loader,
    *,
    path: Path,
    allowed_directory: Path,
    role: _Role,
    step_name: str | None,
    fallback_timestamp: datetime | None,
) -> MutableMapping[str, Any] | None:
    """Load an ATIF v2 root as the v1 documents it downgrades to.

    A v2 file holds every trajectory of the run, so references are not read
    from disk. Within one downgrade result, consecutive documents linked by
    ``continued_trajectory_ref`` are the segments of one continuation chain.
    Subagent refs are rewritten to the loaded subagents' trial-scoped IDs.
    """
    canonical_path = _accepted_path(loader, path, allowed_directory, None, suffix=".jsonl")
    if canonical_path is None:
        return None
    roots, subagent_groups = _read_v2_documents(loader, canonical_path)
    if not roots:
        return None
    documents = [*roots, *chain.from_iterable(subagent_groups)]
    producer_ids = [document.get("trajectory_id") for document in documents]
    relative_path = _display_path(canonical_path, loader.trial_root)
    for index, document in enumerate(documents):
        # Every document comes from the one file, so all but the first get a
        # "#<index>" suffix to keep their loader keys and source paths unique.
        suffix = f"#{index}" if index else ""
        loader.documents[canonical_path.with_name(canonical_path.name + suffix)] = document
        _normalize_document(
            loader,
            document,
            role=role,
            step_name=step_name,
            relative_path=relative_path + suffix,
            index_path="root",
            fallback_timestamp=fallback_timestamp,
        )

    for group in [roots, *subagent_groups]:
        _mark_continuation_chain(group)

    loaded_ids = {
        producer_id: cast(str, document["trajectory_id"])
        for producer_id, document in zip(producer_ids, documents)
        if isinstance(producer_id, str)
    }
    for document in _documents_with_embedded_subagents(documents):
        for ref in _subagent_references(document):
            producer_ref_id = ref.get("trajectory_id")
            if isinstance(producer_ref_id, str) and producer_ref_id in loaded_ids:
                ref["trajectory_id"] = loaded_ids[producer_ref_id]
    for document in documents:
        _resolve_document_references(
            loader,
            document,
            physical_path=None,
            allowed_directory=allowed_directory,
            role=role,
            step_name=step_name,
            fallback_timestamp=fallback_timestamp,
        )
    return documents[0]


def _mark_continuation_chain(documents: Sequence[MutableMapping[str, Any]]) -> None:
    """Mark each document that continues the one before it as a continuation segment."""
    chain_root_id = ""
    chain_index = 0
    for index, document in enumerate(documents):
        if index > 0 and documents[index - 1].get("continued_trajectory_ref"):
            chain_index += 1
            document[_IS_CONTINUATION_KEY] = True
            document[_CONTINUATION_INDEX_KEY] = chain_index
            document[_CONTINUATION_OF_KEY] = chain_root_id
        else:
            chain_root_id = cast(str, document["trajectory_id"])
            chain_index = 0


def _read_v2_documents(
    loader: _Loader,
    canonical_path: Path,
) -> tuple[list[MutableMapping[str, Any]], list[list[MutableMapping[str, Any]]]]:
    """Downgrade an ATIF v2 file with the ``atif`` SDK into root and subagent documents.

    The SDK downgrades only top-level trajectories and embeds the subagents it
    can. A subagent that a v1 source kept in its own file comes back as a ref
    alone, so each referenced subagent left out is downgraded separately. Each
    such downgrade is returned as its own group, since it can hold the segments
    of a continuation chain. Returns two empty lists, with a warning, when the
    file cannot be read.
    """
    display_path = _display_path(canonical_path, loader.trial_root)
    try:
        import atif
        from atif.errors import AtifError
    except ImportError:
        loader.warn(
            f"Skipped Harbor ATIF v2 root {display_path!r}: install the 'atif' package "
            "(pip install 'arize-phoenix-client[harbor]') to record ATIF v2 trajectories."
        )
        return [], []

    def to_documents(trajectories: Sequence[Any]) -> list[MutableMapping[str, Any]]:
        return [
            cast(
                MutableMapping[str, Any],
                Trajectory.model_validate(trajectory.model_dump(mode="json")).model_dump(
                    mode="json", exclude_none=True
                ),
            )
            for trajectory in trajectories
        ]

    try:
        consolidated = atif.load_trajectories(canonical_path)
        roots = to_documents(atif.downgrade_to_v1(consolidated))
        if not roots:
            loader.warn(
                f"Skipped Harbor ATIF v2 root {display_path!r}: it holds no top-level trajectory."
            )
            return [], []
        subagent_ids = {
            entry.trajectory_id
            for entry in consolidated.trajectories
            if entry.trajectory.parent_reason == "subagent"
        }
        subagent_groups: list[list[MutableMapping[str, Any]]] = []
        seen_ids = _trajectory_ids(roots)
        pending = roots
        while pending:
            missing_ids = sorted((_referenced_trajectory_ids(pending) & subagent_ids) - seen_ids)
            new_groups = [
                to_documents(atif.downgrade_to_v1(consolidated, trajectory_id=trajectory_id))
                for trajectory_id in missing_ids
            ]
            pending = list(chain.from_iterable(new_groups))
            seen_ids |= set(missing_ids) | _trajectory_ids(pending)
            subagent_groups.extend(new_groups)
        return roots, subagent_groups
    except (OSError, ValueError, AtifError) as error:
        loader.warn(f"Skipped invalid Harbor ATIF v2 root {display_path!r}: {error}")
        return [], []


def _trajectory_ids(documents: Sequence[MutableMapping[str, Any]]) -> set[str]:
    """Return the IDs of these documents and of the subagents embedded in them."""
    return {
        trajectory_id
        for document in _documents_with_embedded_subagents(documents)
        if isinstance(trajectory_id := document.get("trajectory_id"), str)
    }


def _referenced_trajectory_ids(documents: Sequence[MutableMapping[str, Any]]) -> set[str]:
    """Return the trajectory IDs that subagent refs in these documents point to."""
    return {
        trajectory_id
        for document in _documents_with_embedded_subagents(documents)
        for ref in _subagent_references(document)
        if isinstance(trajectory_id := ref.get("trajectory_id"), str)
    }


def _accepted_path(
    loader: _Loader,
    path: Path,
    allowed_directory: Path,
    reference: str | None,
    *,
    suffix: Literal[".json", ".jsonl"] = ".json",
) -> Path | None:
    """Return the canonical path of a JSON file inside the role directory, or None."""
    try:
        allowed_directory.relative_to(loader.trial_root.resolve(strict=True))
        canonical_path = path.resolve(strict=True)
        canonical_path.relative_to(allowed_directory)
        if not canonical_path.is_file() or canonical_path.suffix.lower() != suffix:
            raise ValueError("reference is not a regular JSON file")
    except (OSError, ValueError) as error:
        if reference is not None:
            loader.unresolved_references.append(reference)
        loader.warn(
            f"Rejected Harbor ATIF path {_display_path(path, loader.trial_root)!r}: {error}"
        )
        return None
    return canonical_path


def _read_document(
    loader: _Loader,
    canonical_path: Path,
    reference: str | None,
) -> MutableMapping[str, Any] | None:
    """Parse a file with Harbor's ATIF model, or warn and return None."""
    try:
        validated = Trajectory.model_validate_json(canonical_path.read_text(encoding="utf-8"))
        return cast(
            MutableMapping[str, Any],
            validated.model_dump(mode="json", exclude_none=True),
        )
    except Exception as error:
        kind = "referenced trajectory" if reference is not None else "root"
        loader.warn(
            f"Skipped invalid Harbor ATIF {kind} "
            f"{_display_path(canonical_path, loader.trial_root)!r}: {error}"
        )
        return None


def _normalize_document(
    loader: _Loader,
    document: MutableMapping[str, Any],
    *,
    role: _Role,
    step_name: str | None,
    relative_path: str,
    index_path: str,
    fallback_timestamp: datetime | None,
) -> None:
    """Give a document and its embedded subagents trial-scoped identities.

    Producer IDs move into agent metadata, which the converter writes onto the
    trajectory's root span. Embedded references are rewritten to the new IDs.
    """
    producer_trajectory_id = document.get("trajectory_id")
    producer_session_id = document.get("session_id")
    document["trajectory_id"] = _trajectory_id(
        loader.trial_key,
        role=role,
        step_name=step_name,
        relative_path=relative_path,
        index_path=index_path,
    )
    document["session_id"] = _session_id(loader.trace_id)
    if fallback_timestamp is not None:
        document[_FALLBACK_TIMESTAMP_KEY] = fallback_timestamp.isoformat()
    agent = document.get("agent")
    if isinstance(agent, MutableMapping):
        extra = agent.setdefault("extra", {})
        if isinstance(extra, MutableMapping):
            if producer_trajectory_id:
                extra[_PRODUCER_TRAJECTORY_ID_KEY] = producer_trajectory_id
            if producer_session_id:
                extra[_PRODUCER_SESSION_ID_KEY] = producer_session_id

    embedded_ids: dict[str, str] = {}
    for index, child in enumerate(_embedded_subagents(document)):
        producer_child_id = child.get("trajectory_id")
        _normalize_document(
            loader,
            child,
            role=role,
            step_name=step_name,
            relative_path=relative_path,
            index_path=f"{index_path}.{index}",
            fallback_timestamp=fallback_timestamp,
        )
        if isinstance(producer_child_id, str):
            embedded_ids[producer_child_id] = cast(str, child["trajectory_id"])

    for ref in _subagent_references(document):
        producer_ref_id = ref.get("trajectory_id")
        if isinstance(producer_ref_id, str) and producer_ref_id in embedded_ids:
            ref["trajectory_id"] = embedded_ids[producer_ref_id]
        ref.pop("session_id", None)


def _resolve_document_references(
    loader: _Loader,
    document: MutableMapping[str, Any],
    *,
    physical_path: Path | None,
    allowed_directory: Path,
    role: _Role,
    step_name: str | None,
    fallback_timestamp: datetime | None,
) -> None:
    """Resolve subagents and continuations for file and embedded documents.

    Prefer an embedded child when a ref supplies both an ID and a path. Each
    continuation carries its first document's identity so the converter can
    keep it beneath the same caller. Without a ``physical_path`` no file is read.
    """
    embedded_ids = {child["trajectory_id"] for child in _embedded_subagents(document)}
    for child in _embedded_subagents(document):
        _resolve_document_references(
            loader,
            child,
            physical_path=physical_path,
            allowed_directory=allowed_directory,
            role=role,
            step_name=step_name,
            fallback_timestamp=fallback_timestamp,
        )

    def resolve(ref: Any) -> bool:
        """Rewrite one ref to its loaded child; return whether to keep the ref."""
        if isinstance(ref, MutableMapping) and ref.get("trajectory_id") in embedded_ids:
            return True
        reference = ref.get("trajectory_path") if isinstance(ref, MutableMapping) else None
        if not isinstance(reference, str) or not reference:
            return True
        if physical_path is None:
            return bool(ref.get("trajectory_id"))
        target = _local_reference(loader, reference=reference, referring_path=physical_path)
        child = (
            _load_file(
                loader,
                path=target,
                allowed_directory=allowed_directory,
                role=role,
                step_name=step_name,
                fallback_timestamp=fallback_timestamp,
                reference=reference,
            )
            if target is not None
            else None
        )
        if child is not None:
            ref["trajectory_id"] = child["trajectory_id"]
            return True
        return bool(ref.get("trajectory_id"))

    for refs in _subagent_reference_lists(document):
        refs[:] = [ref for ref in refs if resolve(ref)]

    continuation = document.get("continued_trajectory_ref")
    if physical_path is not None and isinstance(continuation, str) and continuation:
        target = _local_reference(loader, reference=continuation, referring_path=physical_path)
        if target is not None:
            _load_file(
                loader,
                path=target,
                allowed_directory=allowed_directory,
                role=role,
                step_name=step_name,
                fallback_timestamp=fallback_timestamp,
                reference=continuation,
                continuation_index=document.get(_CONTINUATION_INDEX_KEY, 0) + 1,
                continuation_of=document.get(_CONTINUATION_OF_KEY) or document["trajectory_id"],
            )


def _embedded_subagents(document: Mapping[str, Any]) -> Iterator[MutableMapping[str, Any]]:
    embedded = document.get("subagent_trajectories")
    if not isinstance(embedded, list):
        return
    for child in embedded:
        if isinstance(child, MutableMapping):
            yield child


def _subagent_reference_lists(document: Mapping[str, Any]) -> Iterator[list[Any]]:
    steps = document.get("steps")
    if not isinstance(steps, Sequence):
        return
    for step in steps:
        if not isinstance(step, Mapping):
            continue
        observation = step.get("observation")
        if not isinstance(observation, Mapping):
            continue
        results = observation.get("results")
        if not isinstance(results, Sequence):
            continue
        for result in results:
            if not isinstance(result, Mapping):
                continue
            refs = result.get("subagent_trajectory_ref")
            if isinstance(refs, list):
                yield refs


def _subagent_references(document: Mapping[str, Any]) -> Iterator[MutableMapping[str, Any]]:
    for refs in _subagent_reference_lists(document):
        for ref in refs:
            if isinstance(ref, MutableMapping):
                yield ref


def _local_reference(loader: _Loader, *, reference: str, referring_path: Path) -> Path | None:
    """Return the on-disk target of a relative reference, or None for non-local ones.

    Containment inside the role directory is enforced when the target loads.
    """
    parsed = urlparse(reference)
    if parsed.scheme or parsed.netloc or Path(reference).is_absolute():
        sanitized = _sanitized_reference(reference)
        loader.unresolved_references.append(sanitized)
        loader.warn(f"Rejected non-local Harbor ATIF reference {sanitized!r}.")
        return None
    return referring_path.parent / reference


def _trial_root_span(
    *,
    plan: JobPlan,
    slot: TrialSlot,
    task: TaskRecord,
    trial_result: TrialResult,
    run_output: Mapping[str, Any],
    trace_id: str,
    span_id: str,
    converted: Sequence[v1.Span],
    source_paths: Sequence[str],
    unresolved_references: Sequence[str],
) -> v1.Span:
    started_at, finished_at = _trial_interval(trial_result)
    starts = [started_at, *(_parse_timestamp(span["start_time"]) for span in converted)]
    ends = [finished_at, *(_parse_timestamp(span["end_time"]) for span in converted)]
    failures = infrastructure_failures(trial_result)
    metadata: dict[str, Any] = {
        "integration": "harbor",
        "harbor_job_id": plan.job_id,
        "harbor_trial_id": str(trial_result.id),
        "harbor_trial_name": str(trial_result.trial_name),
        "harbor_task_id": slot.task_id,
        "harbor_repetition": slot.repetition,
        "atif_source_paths": list(source_paths),
    }
    if unresolved_references:
        metadata["atif_unresolved_references"] = list(unresolved_references)
    span: v1.Span = {
        "name": f"harbor.trial {slot.task_id}",
        "context": {"trace_id": trace_id, "span_id": span_id},
        "span_kind": "CHAIN",
        "start_time": min(starts).isoformat(),
        "end_time": max(ends).isoformat(),
        "status_code": "ERROR" if failures else "OK",
        "attributes": {
            "openinference.span.kind": "CHAIN",
            "input.value": json.dumps(task.to_example()["input"]),
            "input.mime_type": "application/json",
            "output.value": json.dumps(dict(run_output)),
            "output.mime_type": "application/json",
            "session.id": _session_id(trace_id),
            "metadata": metadata,
        },
    }
    if failures:
        span["status_message"] = "; ".join(failures)
    return span


def _trajectory_id(
    trial_key: str,
    *,
    role: str,
    step_name: str | None,
    relative_path: str,
    index_path: str,
) -> str:
    seed = ":".join((_NAMESPACE, trial_key, role, step_name or "single", relative_path, index_path))
    return f"harbor-{hashlib.sha256(seed.encode()).hexdigest()}"


def _trial_key(plan: JobPlan, trial_result: TrialResult) -> str:
    return f"{plan.job_id}:{trial_result.id}"


def _session_id(trace_id: str) -> str:
    """One Phoenix session per trial; producer sessions are kept in agent metadata."""
    return f"harbor:{trace_id}"


def _hex_id(seed: str, *, length: int) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()[:length]


def _display_path(path: Path, trial_root: Path) -> str:
    try:
        return path.resolve(strict=False).relative_to(trial_root.resolve(strict=False)).as_posix()
    except ValueError:
        return path.name


def _sanitized_reference(reference: str) -> str:
    parsed = urlparse(reference)
    if parsed.scheme:
        host = parsed.hostname or "external"
        return f"{parsed.scheme}://{host}"
    return reference


def _parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
