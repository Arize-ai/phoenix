# pyright: reportMissingImports=false, reportMissingTypeStubs=false
# pyright: reportUnknownVariableType=false, reportUnknownMemberType=false
# pyright: reportUnknownArgumentType=false, reportUnknownParameterType=false
# pyright: reportPrivateUsage=false
"""Tests for deterministic Harbor ATIF trace construction."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

pytest.importorskip("harbor", reason="Harbor requires Python >=3.12 and <3.15")

import atif
from atif import v1 as atif_v1
from harbor.models.job.config import JobConfig
from harbor.models.job.lock import TaskLock
from harbor.models.trial.config import AgentConfig, TaskConfig, TrialConfig
from harbor.models.trial.result import TrialResult

from phoenix.client.harbor._model import (
    DatasetIdentity,
    ExperimentSlice,
    JobPlan,
    StepRecord,
    TaskRecord,
    TrialSlot,
)
from phoenix.client.harbor._traces import build_harbor_trace, extract_harbor_run_output

NOW = "2026-08-26T12:00:00+00:00"
AGENT = AgentConfig(name="terminus-2", model_name="gpt-5-mini")
TASK_CONFIG = TaskConfig(path=Path("task-a"))


def trajectory(*, session_id: str = "producer-session") -> dict[str, Any]:
    return {
        "schema_version": "ATIF-v1.7",
        "session_id": session_id,
        "trajectory_id": "producer-trajectory",
        "agent": {"name": "terminus-2", "version": "0.22.0"},
        "steps": [
            {"step_id": 1, "timestamp": NOW, "source": "user", "message": "Fix it"},
            {
                "step_id": 2,
                "timestamp": NOW,
                "source": "agent",
                "message": "Done",
                "llm_call_count": 1,
            },
        ],
    }


def context(
    tmp_path: Path,
    *,
    step_names: tuple[str, ...] = (),
    resume_trajectory: bool = False,
    simulated_user: bool = False,
    legacy_config: bool = False,
    started_at: datetime | None | str = "default",
) -> tuple[JobPlan, TrialSlot, TaskRecord, TrialResult]:
    trial_config = TrialConfig(
        task=TASK_CONFIG,
        agent=AgentConfig(
            name=AGENT.name,
            model_name=AGENT.model_name,
            resume_trajectory=resume_trajectory,
        ),
        trial_name="task-a__1",
        trials_dir=tmp_path,
    )
    task = TaskRecord(
        lock=TaskLock(
            name="task-a",
            type="local",
            source=None,
            digest="sha256:" + "a" * 64,
        ),
        name="Task A",
        instruction="Fix it",
    )
    experiment_slice = ExperimentSlice(identity_digest="sha256:" + "1" * 64, agent=AGENT)
    slot = TrialSlot(
        config=trial_config, identity_digest=experiment_slice.identity_digest, repetition=1
    )
    plan = JobPlan(
        job_id="job-1",
        harbor_version="0.22.0",
        config=JobConfig(tasks=[TASK_CONFIG], agents=[AGENT]),
        dataset=DatasetIdentity(name="tasks", kind="local"),
        tasks=(task,),
        slices=(experiment_slice,),
        trials=(slot,),
    )
    now = datetime.fromisoformat(NOW).astimezone(timezone.utc)
    steps = [SimpleNamespace(step_name=name, exception_info=None) for name in step_names] or None
    config: Any = trial_config
    if simulated_user:
        config = SimpleNamespace(
            trials_dir=trial_config.trials_dir,
            agent=trial_config.agent,
            user_agent=object(),
        )
    elif legacy_config:
        config = SimpleNamespace(trials_dir=trial_config.trials_dir, agent=trial_config.agent)
    result = cast(
        TrialResult,
        SimpleNamespace(
            id="trial-id",
            config=config,
            trial_name="task-a__1",
            task_name="task-a",
            started_at=now if started_at == "default" else started_at,
            finished_at=now,
            exception_info=None,
            step_results=steps,
        ),
    )
    return plan, slot, task, result


def write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def delegating_trajectory(subagent_ref: dict[str, Any]) -> dict[str, Any]:
    """Return a trajectory whose agent step calls ``delegate`` and links ``subagent_ref``."""
    document = trajectory()
    document["steps"][1]["tool_calls"] = [
        {"tool_call_id": "call-1", "function_name": "delegate", "arguments": {}}
    ]
    document["steps"][1]["observation"] = {
        "results": [
            {
                "source_call_id": "call-1",
                "content": "delegated",
                "subagent_trajectory_ref": [subagent_ref],
            }
        ]
    }
    return document


def write_v2(
    path: Path,
    document: dict[str, Any],
    *,
    linked: dict[str, dict[str, Any]] | None = None,
) -> None:
    """Write a v1 document, and the files it references, as one ATIF v2 file."""
    files = linked or {}

    def resolve_linked(reference: str) -> "atif_v1.Trajectory | None":
        if reference not in files:
            return None
        return atif_v1.Trajectory.model_validate(files[reference])

    upgraded = atif.upgrade_v1(
        atif_v1.Trajectory.model_validate(document),
        resolver=resolve_linked,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    atif.dump(upgraded, path)


def write_records(path: Path, *, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(record) + "\n" for record in records))


V2_META = {"type": "meta", "meta": {"schema_version": "ATIF-v2.0", "document_type": "trajectories"}}


def write_v2_roots(path: Path, *documents: dict[str, Any]) -> None:
    """Write v1 documents, each upgraded on its own, as the top-level trajectories of one v2 file."""
    records = [V2_META]
    for document in documents:
        upgraded = atif.upgrade_v1(atif_v1.Trajectory.model_validate(document))
        records.extend(
            record
            for record in map(json.loads, atif.dumps(upgraded).splitlines())
            if record["type"] != "meta"
        )
    write_records(path, records=records)


def write_native_v2(path: Path, steps: list[dict[str, Any]]) -> None:
    """Write one native v2 trajectory with these steps."""
    agent = {"name": "codex", "version": "0.46.0", "model": {"name": "gpt-5-codex"}}
    write_records(
        path,
        records=[
            V2_META,
            {"type": "trajectory", "trajectory_id": "traj-1", "trajectory": {"agent": agent}},
            *({"type": "step", "trajectory_id": "traj-1", "step": step} for step in steps),
        ],
    )


def native_step(
    step_id: int, source: str, *content: dict[str, Any], **fields: Any
) -> dict[str, Any]:
    return {
        "step_id": step_id,
        "source": source,
        "start_time": NOW,
        "content": list(content),
        **fields,
    }


def text(value: str) -> dict[str, Any]:
    return {"type": "text", "text": value}


def search_action(**fields: Any) -> dict[str, Any]:
    return {
        "action_id": "call-1",
        "type": "tool",
        "name": "web_search",
        "arguments": {"query": "phoenix"},
        "output": [text("3 results")],
        **fields,
    }


def summarize_span_tree(trace: Any) -> list[tuple[str, str, str | None, Any]]:
    """Return each span's name, kind, parent name, and token count."""
    names = {span["context"]["span_id"]: span["name"] for span in trace.spans}
    return sorted(
        (
            (
                span["name"],
                span["span_kind"],
                names.get(span.get("parent_id")),
                span["attributes"].get("llm.token_count.total"),
            )
            for span in trace.spans
        ),
        key=str,
    )


def build(tmp_path: Path, **kwargs: Any) -> Any:
    plan, slot, task, result = context(tmp_path, **kwargs)
    return build_from(plan, slot, task, result)


def build_from(plan: JobPlan, slot: TrialSlot, task: TaskRecord, result: TrialResult) -> Any:
    return build_harbor_trace(
        plan=plan,
        slot=slot,
        task=task,
        trial_result=result,
        run_output={"harbor_trial_id": str(result.id)},
    )


def build_with_request_times(tmp_path: Path, request_times: list[float], **kwargs: Any) -> Any:
    plan, slot, task, result = context(tmp_path, **kwargs)
    cast(Any, result).agent_result = SimpleNamespace(
        metadata={"api_request_times_msec": request_times}
    )
    return build_from(plan, slot, task, result)


def llm_metadata(trace: Any, key: str) -> list[Any]:
    return [
        span.get("attributes", {}).get("metadata", {}).get(key)
        for span in trace.spans
        if span["span_kind"] == "LLM"
    ]


def agent_roots(trace: Any) -> list[Any]:
    return [span for span in trace.spans if span["span_kind"] == "AGENT"]


class TestExtractHarborRunOutput:
    def test_extracts_the_terminal_agent_message(self, tmp_path: Path) -> None:
        write(tmp_path / "task-a__1/agent/trajectory.json", trajectory())
        *_, result = context(tmp_path)

        assert extract_harbor_run_output(result) == {
            "messages": [{"role": "assistant", "content": "Done"}]
        }

    def test_uses_the_last_attempted_step_for_a_multi_step_task(self, tmp_path: Path) -> None:
        first = trajectory()
        first["steps"][-1]["message"] = "Prepared"
        final = trajectory()
        final["steps"][-1]["message"] = "Solved"
        write(tmp_path / "task-a__1/steps/prepare/agent/trajectory.json", first)
        write(tmp_path / "task-a__1/steps/solve/agent/trajectory.json", final)
        *_, result = context(tmp_path, step_names=("prepare", "solve"))

        assert extract_harbor_run_output(result) == {
            "messages": [{"role": "assistant", "content": "Solved"}]
        }

    def test_does_not_fall_back_to_an_earlier_resumed_step(self, tmp_path: Path) -> None:
        write(tmp_path / "task-a__1/steps/prepare/agent/trajectory.json", trajectory())
        *_, result = context(
            tmp_path,
            step_names=("prepare", "solve"),
            resume_trajectory=True,
        )

        assert extract_harbor_run_output(result) is None

    def test_uses_the_terminal_continuation(self, tmp_path: Path) -> None:
        initial = trajectory()
        initial["continued_trajectory_ref"] = "trajectory.cont-1.json"
        continuation = trajectory(session_id="producer-session-cont-1")
        continuation["steps"][-1]["message"] = "Final answer"
        write(tmp_path / "task-a__1/agent/trajectory.json", initial)
        write(tmp_path / "task-a__1/agent/trajectory.cont-1.json", continuation)
        *_, result = context(tmp_path)

        assert extract_harbor_run_output(result) == {
            "messages": [{"role": "assistant", "content": "Final answer"}]
        }

    def test_flattens_structured_text_and_omits_media(self, tmp_path: Path) -> None:
        source = trajectory()
        source["steps"][-1]["message"] = [
            {"type": "text", "text": "First paragraph."},
            {
                "type": "image",
                "source": {"media_type": "image/png", "path": "result.png"},
            },
            {"type": "text", "text": "Second paragraph."},
        ]
        write(tmp_path / "task-a__1/agent/trajectory.json", source)
        *_, result = context(tmp_path)

        assert extract_harbor_run_output(result) == {
            "messages": [
                {
                    "role": "assistant",
                    "content": "First paragraph.\nSecond paragraph.",
                }
            ]
        }

    def test_reads_utf8_trajectory_when_host_locale_is_not(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Harbor writes trajectory.json as UTF-8, while Windows hosts default to
        # a non-UTF-8 locale encoding such as cp1252.
        source = trajectory()
        source["steps"][-1]["message"] = "Fixed the “café” test"
        path = tmp_path / "task-a__1/agent/trajectory.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")
        real_read_text = Path.read_text

        def read_text_with_cp1252_default(self: Path, *args: Any, **kwargs: Any) -> str:
            kwargs.setdefault("encoding", "cp1252")
            return real_read_text(self, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", read_text_with_cp1252_default)
        *_, result = context(tmp_path)

        assert extract_harbor_run_output(result) == {
            "messages": [{"role": "assistant", "content": "Fixed the “café” test"}]
        }

    def test_state_only_terminal_tool_call_has_empty_output(self, tmp_path: Path) -> None:
        source = trajectory()
        source["steps"][-1]["tool_calls"] = [
            {
                "tool_call_id": "call-1",
                "function_name": "write_file",
                "arguments": {"path": "answer.txt"},
            }
        ]
        write(tmp_path / "task-a__1/agent/trajectory.json", source)
        *_, result = context(tmp_path)

        assert extract_harbor_run_output(result) == {}

    def test_missing_or_invalid_trajectory_is_unavailable(self, tmp_path: Path) -> None:
        *_, result = context(tmp_path)
        assert extract_harbor_run_output(result) is None

        source = trajectory()
        source["steps"][-1]["message"] = 42
        write(tmp_path / "task-a__1/agent/trajectory.json", source)
        assert extract_harbor_run_output(result) is None


def test_single_step_builds_one_stable_chain_root(tmp_path: Path) -> None:
    source = trajectory()
    write(tmp_path / "task-a__1/agent/trajectory.json", source)
    write(tmp_path / "task-a__1/agent/trajectory.stale.json", trajectory(session_id="stale"))

    first = build(tmp_path)
    second = build(tmp_path)

    assert first is not None and second is not None
    assert first == second
    assert first.source_paths == ("agent/trajectory.json",)
    assert first.spans[0]["name"] == "harbor.trial task-a"
    assert first.spans[0]["span_kind"] == "CHAIN"
    assert first.spans[0]["status_code"] == "OK"
    assert all(span["context"]["trace_id"] == first.trace_id for span in first.spans)
    assert all(
        span.get("parent_id") in {item["context"]["span_id"] for item in first.spans}
        for span in first.spans[1:]
    )
    assert json.loads((tmp_path / "task-a__1/agent/trajectory.json").read_text()) == source


def test_missing_atif_timestamps_use_stable_harbor_completion_time(tmp_path: Path) -> None:
    source = trajectory()
    for step in source["steps"]:
        step.pop("timestamp")
    write(tmp_path / "task-a__1/agent/trajectory.json", source)

    first = build(tmp_path)
    second = build(tmp_path)

    assert first is not None and second is not None
    assert first == second
    llm_span = next(span for span in first.spans if span["span_kind"] == "LLM")
    assert llm_span["start_time"] == NOW
    assert llm_span["end_time"] == NOW


def test_harbor_request_measurements_time_matching_llm_steps(tmp_path: Path) -> None:
    source = trajectory()
    source["steps"][1]["timestamp"] = "2026-08-26T12:00:05+00:00"
    write(tmp_path / "task-a__1/agent/trajectory.json", source)

    trace = build_with_request_times(tmp_path, [2500.0])

    assert trace is not None
    llm_span = next(span for span in trace.spans if span["span_kind"] == "LLM")
    assert llm_span["start_time"] == NOW
    assert llm_span["end_time"] == "2026-08-26T12:00:02.500000+00:00"
    assert llm_metadata(trace, "atif.timing") == ["harbor.api_request_times_msec"]
    assert llm_metadata(trace, "atif.measured_latency_ms") == [2500.0]


def test_every_span_shares_one_trial_session(tmp_path: Path) -> None:
    write(tmp_path / "task-a__1/agent/trajectory.json", trajectory())

    result = build(tmp_path)

    assert result is not None
    session = f"harbor:{result.trace_id}"
    assert all(span["attributes"].get("session.id") == session for span in result.spans)
    metadata = cast(dict[str, Any], agent_roots(result)[0]["attributes"]["metadata"])
    assert metadata["phoenix.harbor.producer_session_id"] == "producer-session"
    assert metadata["phoenix.harbor.producer_trajectory_id"] == "producer-trajectory"


def test_legacy_trial_config_without_user_agent_field(tmp_path: Path) -> None:
    write(tmp_path / "task-a__1/agent/trajectory.json", trajectory())

    result = build(tmp_path, legacy_config=True)

    assert result is not None
    assert result.source_paths == ("agent/trajectory.json",)


def test_multi_step_uses_only_attempted_steps_in_result_order(tmp_path: Path) -> None:
    write(tmp_path / "task-a__1/steps/prepare/agent/trajectory.json", trajectory())
    write(
        tmp_path / "task-a__1/steps/solve/agent/trajectory.json",
        trajectory(session_id="same-producer-session"),
    )
    write(tmp_path / "task-a__1/steps/unattempted/agent/trajectory.json", trajectory())

    result = build(tmp_path, step_names=("prepare", "solve"))

    assert result is not None
    assert result.source_paths == (
        "steps/prepare/agent/trajectory.json",
        "steps/solve/agent/trajectory.json",
    )
    ids = [span["context"]["span_id"] for span in result.spans]
    assert len(ids) == len(set(ids))
    trial_root_id = result.spans[0]["context"]["span_id"]
    steps = [span for span in result.spans if span["name"].startswith("harbor.step ")]
    assert [span["name"] for span in steps] == ["harbor.step 1 prepare", "harbor.step 2 solve"]
    assert all(span["span_kind"] == "CHAIN" for span in steps)
    assert [span["parent_id"] for span in steps] == [trial_root_id] * 2
    assert [span["parent_id"] for span in agent_roots(result)] == [
        span["context"]["span_id"] for span in steps
    ]
    assert [span["name"] for span in agent_roots(result)] == ["terminus-2"] * 2
    assert all(
        span["attributes"]["metadata"]["harbor.step_name"] == "solve"
        for span in result.spans
        if span.get("parent_id") == steps[1]["context"]["span_id"]
    )


def test_step_span_records_instruction_reward_timing_and_status(tmp_path: Path) -> None:
    write(tmp_path / "task-a__1/steps/solve/agent/trajectory.json", trajectory())
    plan, slot, task, result = context(tmp_path, step_names=("solve",))
    task = TaskRecord(
        lock=task.lock,
        name=task.name,
        instruction=task.instruction,
        steps=(StepRecord(name="solve", instruction="Solve it"),),
    )
    started = datetime.fromisoformat("2026-08-26T11:59:00+00:00")
    finished = datetime.fromisoformat("2026-08-26T12:00:30+00:00")
    cast(Any, result).step_results = [
        SimpleNamespace(
            step_name="solve",
            exception_info=SimpleNamespace(exception_type="RuntimeError", exception_message="boom"),
            verifier_result=SimpleNamespace(rewards={"reward": 0.5}),
            agent_execution=SimpleNamespace(started_at=started, finished_at=None),
            verifier=SimpleNamespace(started_at=None, finished_at=finished),
        )
    ]

    trace = build_from(plan, slot, task, result)

    assert trace is not None
    step = next(span for span in trace.spans if span["name"] == "harbor.step 1 solve")
    assert step["attributes"]["input.value"] == "Solve it"
    assert json.loads(str(step["attributes"]["output.value"])) == {"reward": 0.5}
    assert step["attributes"]["metadata"] == {"harbor.step_index": 1, "harbor.step_name": "solve"}
    assert (step["start_time"], step["end_time"]) == (started.isoformat(), finished.isoformat())
    assert (step["status_code"], step.get("status_message")) == (
        "ERROR",
        "solve: RuntimeError: boom",
    )
    assert trace.spans[0]["status_code"] == "ERROR"


def test_native_resume_uses_last_cumulative_snapshot(tmp_path: Path) -> None:
    write(tmp_path / "task-a__1/steps/prepare/agent/trajectory.json", trajectory())
    write(tmp_path / "task-a__1/steps/solve/agent/trajectory.json", trajectory())

    result = build(
        tmp_path,
        step_names=("prepare", "solve"),
        resume_trajectory=True,
    )

    assert result is not None
    assert result.source_paths == ("steps/solve/agent/trajectory.json",)


def test_simulated_user_and_primary_agent_share_one_trace(tmp_path: Path) -> None:
    from harbor.models.trial.paths import TrialPaths

    if not hasattr(TrialPaths, "user_agent_dir"):
        pytest.skip("Simulated-user trials require Harbor >=0.22")
    write(tmp_path / "task-a__1/agent/trajectory.json", trajectory())
    write(
        tmp_path / "task-a__1/user-agent/trajectory.json",
        trajectory(session_id="user-agent-session"),
    )

    result = build(tmp_path, simulated_user=True)

    assert result is not None
    assert result.source_paths == (
        "agent/trajectory.json",
        "user-agent/trajectory.json",
    )
    assert len(agent_roots(result)) == 2


def test_agent_request_measurements_do_not_leak_to_simulated_user(tmp_path: Path) -> None:
    from harbor.models.trial.paths import TrialPaths

    if not hasattr(TrialPaths, "user_agent_dir"):
        pytest.skip("Simulated-user trials require Harbor >=0.22")
    write(tmp_path / "task-a__1/agent/trajectory.json", trajectory())
    user_trajectory = trajectory(session_id="user-agent-session")
    user_trajectory["agent"]["name"] = "user-simulator"
    write(tmp_path / "task-a__1/user-agent/trajectory.json", user_trajectory)

    trace = build_with_request_times(tmp_path, [100.0], simulated_user=True)

    assert trace is not None
    assert sorted(llm_metadata(trace, "atif.measured_latency_ms"), key=str) == [100.0, None]


def test_continuation_chain_is_discovered(tmp_path: Path) -> None:
    root = trajectory()
    root["continued_trajectory_ref"] = "trajectory.cont-1.json"
    continuation = trajectory(session_id="producer-session-cont-1")
    write(tmp_path / "task-a__1/agent/trajectory.json", root)
    write(tmp_path / "task-a__1/agent/trajectory.cont-1.json", continuation)

    result = build(tmp_path)

    assert result is not None
    assert result.source_paths == (
        "agent/trajectory.json",
        "agent/trajectory.cont-1.json",
    )
    assert len(agent_roots(result)) == 2
    assert [
        root["attributes"]["metadata"].get("is_continuation") for root in agent_roots(result)
    ] == [None, True]
    assert [span["name"] for span in agent_roots(result)] == [
        "terminus-2",
        "terminus-2 (continuation 1)",
    ]


def test_request_measurements_cover_continuation_documents(tmp_path: Path) -> None:
    root = trajectory()
    root["steps"][1]["timestamp"] = "2026-08-26T12:00:01+00:00"
    root["continued_trajectory_ref"] = "trajectory.cont-1.json"
    continuation = trajectory(session_id="producer-session-cont-1")
    continuation["steps"][0]["timestamp"] = "2026-08-26T12:00:02+00:00"
    continuation["steps"][1]["timestamp"] = "2026-08-26T12:00:03+00:00"
    write(tmp_path / "task-a__1/agent/trajectory.json", root)
    write(tmp_path / "task-a__1/agent/trajectory.cont-1.json", continuation)

    trace = build_with_request_times(tmp_path, [100.0, 200.0])

    assert trace is not None
    assert llm_metadata(trace, "atif.measured_latency_ms") == [100.0, 200.0]


def test_cross_document_request_measurements_require_complete_clocks(tmp_path: Path) -> None:
    root = trajectory()
    root["continued_trajectory_ref"] = "trajectory.cont-1.json"
    continuation = trajectory(session_id="producer-session-cont-1")
    continuation["steps"][1].pop("timestamp")
    write(tmp_path / "task-a__1/agent/trajectory.json", root)
    write(tmp_path / "task-a__1/agent/trajectory.cont-1.json", continuation)

    trace = build_with_request_times(tmp_path, [100.0, 200.0])

    assert trace is not None
    assert llm_metadata(trace, "atif.timing") == ["event", "event"]


def test_embedded_subagent_remains_linked_after_id_rewrite(tmp_path: Path) -> None:
    parent = trajectory()
    child = trajectory(session_id="embedded-session")
    child["trajectory_id"] = "embedded-original"
    parent["subagent_trajectories"] = [child]
    parent["steps"][1]["tool_calls"] = [
        {"tool_call_id": "call-1", "function_name": "delegate", "arguments": {}}
    ]
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "source_call_id": "call-1",
                "subagent_trajectory_ref": [
                    {"trajectory_id": "embedded-original", "session_id": "embedded-session"}
                ],
            }
        ]
    }
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)

    result = build(tmp_path)

    assert result is not None
    roots = agent_roots(result)
    assert len(roots) == 2
    trial_root_id = result.spans[0]["context"]["span_id"]
    tool_ids = {span["context"]["span_id"] for span in result.spans if span["span_kind"] == "TOOL"}
    assert {span["parent_id"] for span in roots} == {trial_root_id, *tool_ids}


def test_external_subagent_is_followed_and_rewritten(tmp_path: Path) -> None:
    parent = trajectory()
    parent["steps"][1]["tool_calls"] = [
        {"tool_call_id": "call-1", "function_name": "delegate", "arguments": {}}
    ]
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "source_call_id": "call-1",
                "content": "delegated",
                "subagent_trajectory_ref": [
                    {
                        "trajectory_id": "child-original",
                        "session_id": "child-session",
                        "trajectory_path": "child.json",
                    }
                ],
            }
        ]
    }
    child = trajectory(session_id="child-session")
    child["trajectory_id"] = "child-original"
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    write(tmp_path / "task-a__1/agent/child.json", child)

    result = build(tmp_path)

    assert result is not None
    assert result.source_paths == ("agent/trajectory.json", "agent/child.json")
    roots = agent_roots(result)
    assert len(roots) == 2
    trial_root_id = result.spans[0]["context"]["span_id"]
    tool_ids = {span["context"]["span_id"] for span in result.spans if span["span_kind"] == "TOOL"}
    assert {span["parent_id"] for span in roots} == {trial_root_id, *tool_ids}
    session = f"harbor:{result.trace_id}"
    assert all(span["attributes"].get("session.id") == session for span in roots)


def test_pre_v17_session_keyed_ref_links_child_without_cycles(tmp_path: Path) -> None:
    """A v1.6 ref keyed by session_id resolves to the loaded child, not to the trial session."""
    parent = trajectory()
    parent["schema_version"] = "ATIF-v1.6"
    del parent["trajectory_id"]
    parent["steps"][1]["tool_calls"] = [
        {"tool_call_id": "call-1", "function_name": "delegate", "arguments": {}}
    ]
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "source_call_id": "call-1",
                "subagent_trajectory_ref": [
                    {"session_id": "child-session", "trajectory_path": "child.json"}
                ],
            }
        ]
    }
    child = trajectory(session_id="child-session")
    child["schema_version"] = "ATIF-v1.6"
    del child["trajectory_id"]
    child["agent"]["name"] = "delegate"
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    write(tmp_path / "task-a__1/agent/child.json", child)

    result = build(tmp_path)

    assert result is not None
    assert result.source_paths == ("agent/trajectory.json", "agent/child.json")
    span_ids = {span["context"]["span_id"] for span in result.spans}
    assert all(span.get("parent_id") in span_ids for span in result.spans[1:])
    parent_root = next(span for span in agent_roots(result) if span["name"] == "terminus-2")
    child_root = next(span for span in agent_roots(result) if span["name"] == "delegate")
    tool = next(span for span in result.spans if span["span_kind"] == "TOOL")
    assert parent_root["parent_id"] == result.spans[0]["context"]["span_id"]
    assert child_root["parent_id"] == tool["context"]["span_id"]
    assert tool["parent_id"] != child_root["context"]["span_id"]


def test_pre_v17_unresolved_ref_does_not_capture_a_continuation(tmp_path: Path) -> None:
    parent = trajectory()
    parent["schema_version"] = "ATIF-v1.6"
    parent["continued_trajectory_ref"] = "trajectory.cont-1.json"
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "subagent_trajectory_ref": [
                    {
                        "trajectory_id": "missing-child",
                        "session_id": "missing-session",
                        "trajectory_path": "../missing.json",
                    }
                ]
            }
        ]
    }
    continuation = trajectory(session_id="producer-session-cont-1")
    continuation["schema_version"] = "ATIF-v1.6"
    continuation["trajectory_id"] = "continuation"
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    write(tmp_path / "task-a__1/agent/trajectory.cont-1.json", continuation)

    result = build(tmp_path)

    assert result is not None
    roots = agent_roots(result)
    trial_root_id = result.spans[0]["context"]["span_id"]
    assert len(roots) == 2
    assert {root["parent_id"] for root in roots} == {trial_root_id}


def test_system_handoff_without_tool_stays_at_its_causal_step(tmp_path: Path) -> None:
    parent = trajectory()
    parent["steps"] = [
        parent["steps"][0],
        {
            "step_id": 2,
            "timestamp": NOW,
            "source": "system",
            "message": "Performed context summarization",
            "observation": {
                "results": [{"subagent_trajectory_ref": [{"trajectory_path": "summary.json"}]}]
            },
        },
        {**parent["steps"][1], "step_id": 3},
    ]
    child = trajectory(session_id="summary-session")
    child["trajectory_id"] = "summary-document"
    child["agent"]["name"] = "summarizer"
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    write(tmp_path / "task-a__1/agent/summary.json", child)

    result = build(tmp_path)

    assert result is not None
    system_step = next(span for span in result.spans if span["name"] == "system event 1")
    child_root = next(span for span in agent_roots(result) if span["name"] == "summarizer")
    assert child_root["parent_id"] == system_step["context"]["span_id"]


def test_shared_child_file_is_loaded_once(tmp_path: Path) -> None:
    parent = trajectory()
    parent["steps"][1]["tool_calls"] = [
        {"tool_call_id": "call-1", "function_name": "delegate", "arguments": {}},
        {"tool_call_id": "call-2", "function_name": "delegate", "arguments": {}},
    ]
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "source_call_id": call_id,
                "subagent_trajectory_ref": [{"trajectory_path": "child.json"}],
            }
            for call_id in ("call-1", "call-2")
        ]
    }
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    write(tmp_path / "task-a__1/agent/child.json", trajectory(session_id="child-session"))

    result = build(tmp_path)

    assert result is not None
    assert result.source_paths == ("agent/trajectory.json", "agent/child.json")
    assert len(agent_roots(result)) == 2
    child_root = next(
        span
        for span in agent_roots(result)
        if (span.get("attributes", {}).get("metadata", {}) or {}).get(
            "phoenix.harbor.producer_session_id"
        )
        == "child-session"
    )
    first_tool = next(
        span
        for span in result.spans
        if span["span_kind"] == "TOOL"
        and (span.get("attributes", {}).get("metadata", {}) or {}).get("atif.tool_call_index") == 0
    )
    assert child_root["parent_id"] == first_tool["context"]["span_id"]


def test_escaping_reference_is_not_read(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    parent = trajectory()
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "subagent_trajectory_ref": [
                    {"trajectory_id": "secret", "trajectory_path": "../secret.json"}
                ]
            }
        ]
    }
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    write(tmp_path / "task-a__1/secret.json", trajectory(session_id="do-not-read"))

    result = build(tmp_path)

    assert result is not None
    assert result.source_paths == ("agent/trajectory.json",)
    assert "Rejected Harbor ATIF path" in caplog.text
    metadata = cast(dict[str, Any], result.spans[0]["attributes"]["metadata"])
    assert metadata["atif_unresolved_references"] == ["../secret.json"]


def test_remote_reference_is_reported_without_its_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    parent = trajectory()
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "subagent_trajectory_ref": [
                    {"trajectory_path": "s3://bucket/private/child.json?token=x"}
                ]
            }
        ]
    }
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)

    result = build(tmp_path)

    assert result is not None
    assert "Rejected non-local Harbor ATIF reference 's3://bucket'" in caplog.text
    metadata = cast(dict[str, Any], result.spans[0]["attributes"]["metadata"])
    assert metadata["atif_unresolved_references"] == ["s3://bucket"]


def test_cyclic_continuation_stops(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    first = trajectory()
    first["continued_trajectory_ref"] = "trajectory.cont-1.json"
    second = trajectory(session_id="producer-session-cont-1")
    second["continued_trajectory_ref"] = "trajectory.json"
    write(tmp_path / "task-a__1/agent/trajectory.json", first)
    write(tmp_path / "task-a__1/agent/trajectory.cont-1.json", second)

    result = build(tmp_path)

    assert result is not None
    assert result.source_paths == ("agent/trajectory.json", "agent/trajectory.cont-1.json")
    assert "Stopped cyclic Harbor ATIF reference" in caplog.text


def test_invalid_or_missing_root_returns_no_trace(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    assert build(tmp_path) is None
    write(tmp_path / "task-a__1/agent/trajectory.json", {"not": "atif"})
    assert build(tmp_path) is None
    assert "no canonical root" in caplog.text
    assert "invalid Harbor ATIF root" in caplog.text


def test_missing_trial_timestamps_return_no_trace(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    write(tmp_path / "task-a__1/agent/trajectory.json", trajectory())

    assert build(tmp_path, started_at=None) is None
    assert "no complete start and end timestamps" in caplog.text


def test_scored_step_failure_marks_root_error(tmp_path: Path) -> None:
    write(tmp_path / "task-a__1/steps/solve/agent/trajectory.json", trajectory())
    plan, slot, task, result = context(tmp_path, step_names=("solve",))
    error = SimpleNamespace(exception_type="RuntimeError", exception_message="boom")
    cast(Any, result).step_results = [
        SimpleNamespace(
            step_name="solve",
            exception_info=error,
            verifier_result=SimpleNamespace(rewards={"reward": 0.0}),
        )
    ]

    trace = build_from(plan, slot, task, result)

    assert trace is not None
    assert trace.spans[0]["status_code"] == "ERROR"
    assert trace.spans[0].get("status_message") == "solve: RuntimeError: boom"


def test_different_trials_namespace_reused_producer_ids(tmp_path: Path) -> None:
    source = trajectory()
    write(tmp_path / "task-a__1/agent/trajectory.json", source)
    first = build(tmp_path)
    plan, slot, task, result = context(tmp_path)
    cast(Any, result).id = "other-trial-id"
    second = build_from(plan, slot, task, result)

    assert first is not None and second is not None
    assert first.trace_id != second.trace_id
    assert {span["context"]["span_id"] for span in first.spans}.isdisjoint(
        span["context"]["span_id"] for span in second.spans
    )


@pytest.mark.parametrize("external_file_exists", [False, True])
def test_embedded_reference_takes_precedence_over_file(
    tmp_path: Path, external_file_exists: bool, caplog: pytest.LogCaptureFixture
) -> None:
    parent, child = trajectory(), trajectory(session_id="child-session")
    child["trajectory_id"] = "child"
    parent["subagent_trajectories"] = [child]
    parent["steps"][1]["observation"] = {
        "results": [
            {
                "subagent_trajectory_ref": [
                    {"trajectory_id": "child", "trajectory_path": "child.json"}
                ]
            }
        ]
    }
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    if external_file_exists:
        write(tmp_path / "task-a__1/agent/child.json", child)

    trace = build(tmp_path)

    assert trace is not None
    assert trace.source_paths == ("agent/trajectory.json",)
    assert len(agent_roots(trace)) == 2
    assert "Rejected" not in caplog.text


@pytest.mark.parametrize("embedded", [False, True])
def test_subagent_continuations_keep_the_original_caller(tmp_path: Path, embedded: bool) -> None:
    parent, child = trajectory(), trajectory(session_id="child-session")
    child["trajectory_id"] = "child"
    child["continued_trajectory_ref"] = "child-cont1.json"
    parent["steps"][1]["tool_calls"] = [
        {"tool_call_id": "delegate", "function_name": "delegate", "arguments": {}}
    ]
    ref = {"trajectory_id": "child"} if embedded else {"trajectory_path": "child.json"}
    parent["steps"][1]["observation"] = {
        "results": [{"source_call_id": "delegate", "subagent_trajectory_ref": [ref]}]
    }
    if embedded:
        parent["subagent_trajectories"] = [child]
    else:
        write(tmp_path / "task-a__1/agent/child.json", child)
    write(tmp_path / "task-a__1/agent/trajectory.json", parent)
    first_continuation = trajectory(session_id="child-session-cont-1")
    first_continuation["continued_trajectory_ref"] = "child-cont2.json"
    write(tmp_path / "task-a__1/agent/child-cont1.json", first_continuation)
    write(
        tmp_path / "task-a__1/agent/child-cont2.json", trajectory(session_id="child-session-cont-2")
    )

    trace = build(tmp_path)

    assert trace is not None
    assert {"agent/child-cont1.json", "agent/child-cont2.json"} <= set(trace.source_paths)
    roots = agent_roots(trace)
    assert len(roots) == 4
    caller = next(span for span in trace.spans if span["span_kind"] == "TOOL")
    assert all(root["parent_id"] == caller["context"]["span_id"] for root in roots[1:])
    assert [root["attributes"]["metadata"].get("continuation_index") for root in roots] == [
        None,
        None,
        1,
        2,
    ]
    assert build(tmp_path) == trace


def test_role_directory_cannot_resolve_outside_trial(tmp_path: Path) -> None:
    outside = tmp_path / "another-trial"
    write(outside / "trajectory.json", trajectory())
    trial_root = tmp_path / "task-a__1"
    trial_root.mkdir()
    (trial_root / "agent").symlink_to(outside, target_is_directory=True)

    assert build(tmp_path) is None


def test_measured_agent_first_turn_contains_its_iteration(tmp_path: Path) -> None:
    source = trajectory()
    source["steps"] = [
        {
            "step_id": 1,
            "source": "agent",
            "message": "started",
            "timestamp": "2026-08-26T12:00:10Z",
        },
        {"step_id": 2, "source": "user", "message": "next", "timestamp": "2026-08-26T12:00:20Z"},
        {"step_id": 3, "source": "agent", "message": "done", "timestamp": "2026-08-26T12:00:30Z"},
    ]
    write(tmp_path / "task-a__1/agent/trajectory.json", source)

    trace = build_with_request_times(tmp_path, [2000, 2000])

    assert trace is not None
    turn = next(span for span in trace.spans if span["name"] == "turn 1")
    iteration = next(span for span in trace.spans if span["name"] == "iteration 1")
    assert turn["start_time"] == iteration["start_time"] == "2026-08-26T12:00:08+00:00"


def test_zero_llm_control_step_keeps_trace_without_inventing_work(tmp_path: Path) -> None:
    source = trajectory()
    source["steps"][1]["llm_call_count"] = 0
    write(tmp_path / "task-a__1/agent/trajectory.json", source)

    trace = build(tmp_path)

    assert trace is not None
    assert [span["span_kind"] for span in trace.spans] == ["CHAIN", "AGENT", "CHAIN"]


class TestAtifV2Roots:
    def test_v2_root_builds_the_same_tree_as_its_v1_source(self, tmp_path: Path) -> None:
        parent = delegating_trajectory({"trajectory_id": "embedded-original"})
        child = trajectory(session_id="embedded-session")
        child["trajectory_id"] = "embedded-original"
        parent["subagent_trajectories"] = [child]
        parent["steps"][1]["metrics"] = {"prompt_tokens": 12, "completion_tokens": 3}
        write(tmp_path / "v1/task-a__1/agent/trajectory.json", parent)
        write_v2(tmp_path / "v2/task-a__1/agent/trajectory.atif.jsonl", parent)

        from_v1 = build(tmp_path / "v1")
        from_v2 = build(tmp_path / "v2")

        assert from_v1 is not None and from_v2 is not None
        assert from_v2.source_paths == ("agent/trajectory.atif.jsonl",)
        assert summarize_span_tree(from_v2) == summarize_span_tree(from_v1)
        assert len(agent_roots(from_v2)) == 2

    @pytest.mark.parametrize(
        ("subagent_ref", "child_has_id"),
        [
            ({"trajectory_id": "child-original", "trajectory_path": "child.json"}, True),
            ({"trajectory_id": "child-original", "trajectory_path": "child.json"}, False),
            ({"trajectory_path": "child.json"}, False),
        ],
        ids=["ref-and-child-ids", "child-without-id", "path-only-ref"],
    )
    def test_v2_subagent_from_a_separate_v1_file_stays_linked(
        self, tmp_path: Path, subagent_ref: dict[str, Any], child_has_id: bool
    ) -> None:
        parent = delegating_trajectory(subagent_ref)
        child = trajectory(session_id="child-session")
        if child_has_id:
            child["trajectory_id"] = "child-original"
        else:
            del child["trajectory_id"]
        child["steps"][-1]["message"] = "Child done"
        write(tmp_path / "v1/task-a__1/agent/trajectory.json", parent)
        write(tmp_path / "v1/task-a__1/agent/child.json", child)
        write_v2(
            tmp_path / "v2/task-a__1/agent/trajectory.atif.jsonl",
            parent,
            linked={"child.json": child},
        )

        from_v1 = build(tmp_path / "v1")
        from_v2 = build(tmp_path / "v2")

        assert from_v1 is not None and from_v2 is not None
        assert from_v2.source_paths == ("agent/trajectory.atif.jsonl",)
        assert summarize_span_tree(from_v2) == summarize_span_tree(from_v1)
        tool_ids = {
            span["context"]["span_id"] for span in from_v2.spans if span["span_kind"] == "TOOL"
        }
        assert sum(span.get("parent_id") in tool_ids for span in agent_roots(from_v2)) == 1

    def test_v2_subagent_continuation_stays_beneath_its_caller(self, tmp_path: Path) -> None:
        parent = delegating_trajectory(
            {"trajectory_id": "child-original", "trajectory_path": "child.json"}
        )
        child = trajectory(session_id="child-session")
        child["trajectory_id"] = "child-original"
        child["continued_trajectory_ref"] = "child.cont-1.json"
        child_continuation = trajectory(session_id="child-session-cont-1")
        child_continuation["trajectory_id"] = "child-original-cont-1"
        child_continuation["steps"][-1]["message"] = "Child finished"
        linked = {"child.json": child, "child.cont-1.json": child_continuation}
        write(tmp_path / "v1/task-a__1/agent/trajectory.json", parent)
        for name, document in linked.items():
            write(tmp_path / f"v1/task-a__1/agent/{name}", document)
        write_v2(tmp_path / "v2/task-a__1/agent/trajectory.atif.jsonl", parent, linked=linked)

        from_v1 = build(tmp_path / "v1")
        from_v2 = build(tmp_path / "v2")

        assert from_v1 is not None and from_v2 is not None
        assert summarize_span_tree(from_v2) == summarize_span_tree(from_v1)
        names = {span["context"]["span_id"]: span["name"] for span in from_v2.spans}
        assert sorted(
            (span["name"], names.get(span.get("parent_id"))) for span in agent_roots(from_v2)
        ) == [
            ("terminus-2", "delegate"),
            ("terminus-2", "harbor.trial task-a"),
            ("terminus-2 (continuation 1)", "delegate"),
        ]

    def test_v2_embedded_subagent_continuation_matches_v1(self, tmp_path: Path) -> None:
        parent = delegating_trajectory({"trajectory_id": "child-original"})
        child = trajectory(session_id="child-session")
        child["trajectory_id"] = "child-original"
        child["continued_trajectory_ref"] = "child.cont-1.json"
        parent["subagent_trajectories"] = [child]
        child_continuation = trajectory(session_id="child-session-cont-1")
        child_continuation["trajectory_id"] = "child-original-cont-1"
        child_continuation["steps"][-1]["message"] = "Child finished"
        write(tmp_path / "v1/task-a__1/agent/trajectory.json", parent)
        write(tmp_path / "v1/task-a__1/agent/child.cont-1.json", child_continuation)
        write_v2(
            tmp_path / "v2/task-a__1/agent/trajectory.atif.jsonl",
            parent,
            linked={"child.cont-1.json": child_continuation},
        )

        from_v1 = build(tmp_path / "v1")
        from_v2 = build(tmp_path / "v2")

        assert from_v1 is not None and from_v2 is not None
        assert summarize_span_tree(from_v2) == summarize_span_tree(from_v1)
        names = {span["context"]["span_id"]: span["name"] for span in from_v2.spans}
        assert sorted(
            (span["name"], names.get(span.get("parent_id"))) for span in agent_roots(from_v2)
        ) == [
            ("terminus-2", "delegate"),
            ("terminus-2", "harbor.trial task-a"),
            ("terminus-2 (continuation 1)", "delegate"),
        ]

    def test_v2_independent_roots_do_not_continue_each_other(self, tmp_path: Path) -> None:
        unfinished = trajectory()
        unfinished["trajectory_id"] = "root-a"
        unfinished["continued_trajectory_ref"] = "trajectory.cont-1.json"
        other = trajectory(session_id="other-session")
        other["trajectory_id"] = "root-b"
        other["steps"][-1]["message"] = "Another agent's answer"
        write_v2_roots(tmp_path / "task-a__1/agent/trajectory.atif.jsonl", unfinished, other)
        *_, result = context(tmp_path)

        trace = build(tmp_path)

        assert trace is not None
        assert [span["name"] for span in agent_roots(trace)] == ["terminus-2", "terminus-2"]
        assert extract_harbor_run_output(result) is None

    def test_v1_root_is_read_when_both_versions_exist(self, tmp_path: Path) -> None:
        newer = trajectory()
        newer["steps"][-1]["message"] = "From v2"
        write(tmp_path / "task-a__1/agent/trajectory.json", trajectory())
        write_v2(tmp_path / "task-a__1/agent/trajectory.atif.jsonl", newer)
        *_, result = context(tmp_path)

        trace = build(tmp_path)

        assert trace is not None
        assert trace.source_paths == ("agent/trajectory.json",)
        assert len(agent_roots(trace)) == 1
        assert extract_harbor_run_output(result) == {
            "messages": [{"role": "assistant", "content": "Done"}]
        }

    def test_v2_continuation_segments_keep_their_chain(self, tmp_path: Path) -> None:
        root = trajectory()
        root["continued_trajectory_ref"] = "trajectory.cont-1.json"
        continuation = trajectory(session_id="producer-session-cont-1")
        continuation["trajectory_id"] = "producer-trajectory-cont-1"
        continuation["steps"][-1]["message"] = "Finished"
        write_v2(
            tmp_path / "task-a__1/agent/trajectory.atif.jsonl",
            root,
            linked={"trajectory.cont-1.json": continuation},
        )
        *_, result = context(tmp_path)

        trace = build(tmp_path)

        assert trace is not None
        assert trace.source_paths == (
            "agent/trajectory.atif.jsonl",
            "agent/trajectory.atif.jsonl#1",
        )
        assert [span["name"] for span in agent_roots(trace)] == [
            "terminus-2",
            "terminus-2 (continuation 1)",
        ]
        assert extract_harbor_run_output(result) == {
            "messages": [{"role": "assistant", "content": "Finished"}]
        }

    def test_native_v2_actions_become_tool_spans(self, tmp_path: Path) -> None:
        agent = {"name": "claude-code", "version": "2.0.15", "model": {"name": "claude-sonnet-4-5"}}
        write_records(
            tmp_path / "task-a__1/agent/trajectory.atif.jsonl",
            records=[
                {
                    "type": "meta",
                    "meta": {"schema_version": "ATIF-v2.0", "document_type": "trajectories"},
                },
                {"type": "trajectory", "trajectory_id": "traj-1", "trajectory": {"agent": agent}},
                {
                    "type": "step",
                    "trajectory_id": "traj-1",
                    "step": {
                        "step_id": 1,
                        "source": "user",
                        "start_time": NOW,
                        "content": [{"type": "text", "text": "Run the tests."}],
                    },
                },
                {
                    "type": "step",
                    "trajectory_id": "traj-1",
                    "step": {
                        "step_id": 2,
                        "source": "agent",
                        "start_time": NOW,
                        "content": [
                            {"type": "text", "text": "Running them."},
                            {"type": "action", "action_id": "toolu_01"},
                        ],
                        "actions": [
                            {
                                "action_id": "toolu_01",
                                "type": "tool",
                                "name": "Bash",
                                "arguments": {"command": "pytest"},
                                "output": [{"type": "text", "text": "1 passed"}],
                            }
                        ],
                        "metrics": {"input_tokens": 100, "output_tokens": 10},
                    },
                },
                {
                    "type": "step",
                    "trajectory_id": "traj-1",
                    "step": {
                        "step_id": 3,
                        "source": "agent",
                        "start_time": NOW,
                        "content": [{"type": "text", "text": "All tests pass."}],
                    },
                },
                {
                    "type": "trajectory",
                    "trajectory_id": "traj-1#retry-1",
                    "trajectory": {
                        "agent": agent,
                        "parent_trajectory_id": "traj-1",
                        "parent_reason": "retry",
                        "parent_steps_excluded": True,
                        "first_step_id": 3,
                    },
                },
                {
                    "type": "step",
                    "trajectory_id": "traj-1#retry-1",
                    "step": {
                        "step_id": 3,
                        "source": "agent",
                        "start_time": NOW,
                        "content": [{"type": "text", "text": "Discarded retry."}],
                    },
                },
            ],
        )
        *_, result = context(tmp_path)

        trace = build(tmp_path)

        assert trace is not None
        assert [span["name"] for span in agent_roots(trace)] == ["claude-code"]
        tools = [span for span in trace.spans if span["span_kind"] == "TOOL"]
        assert [span["name"] for span in tools] == ["Bash"]
        assert extract_harbor_run_output(result) == {
            "messages": [{"role": "assistant", "content": "All tests pass."}]
        }

    @pytest.mark.parametrize(
        ("content", "expected_output"),
        [
            (
                [text("Searching."), {"type": "action", "action_id": "call-1"}, text("Finished.")],
                {"messages": [{"role": "assistant", "content": "Finished."}]},
            ),
            ([text("Searching."), {"type": "action", "action_id": "call-1"}], {}),
        ],
        ids=["text-after-action", "action-last"],
    )
    def test_native_v2_answer_is_the_text_after_the_last_action(
        self, tmp_path: Path, content: list[dict[str, Any]], expected_output: dict[str, Any]
    ) -> None:
        write_native_v2(
            tmp_path / "task-a__1/agent/trajectory.atif.jsonl",
            [
                native_step(1, "user", text("Find Phoenix.")),
                native_step(2, "agent", *content, actions=[search_action()]),
            ],
        )
        *_, result = context(tmp_path)

        assert extract_harbor_run_output(result) == expected_output

    def test_native_v2_failed_action_marks_its_tool_span_error(self, tmp_path: Path) -> None:
        failed = search_action(errored=True, error={"code": "exit_1", "message": "Search failed"})
        write_native_v2(
            tmp_path / "task-a__1/agent/trajectory.atif.jsonl",
            [
                native_step(1, "user", text("Find Phoenix.")),
                native_step(
                    2, "agent", {"type": "action", "action_id": "call-1"}, actions=[failed]
                ),
                native_step(3, "agent", text("The search failed.")),
            ],
        )

        trace = build(tmp_path)

        assert trace is not None
        [tool] = [span for span in trace.spans if span["span_kind"] == "TOOL"]
        assert (tool["status_code"], tool.get("status_message")) == ("ERROR", "Search failed")

    def test_native_v2_compaction_replaces_the_history_it_covers(self, tmp_path: Path) -> None:
        compaction = {
            "trigger": "limit",
            "boundary": "replace",
            "step_id_start": 1,
            "step_id_end": 2,
            "summary": "The user asked for a fix; the agent found the bug.",
        }
        write_native_v2(
            tmp_path / "task-a__1/agent/trajectory.atif.jsonl",
            [
                native_step(1, "user", text("Fix it.")),
                native_step(2, "agent", text("The bug is in parse().")),
                native_step(3, "system", compaction=compaction),
                native_step(4, "agent", text("Fixed.")),
            ],
        )

        trace = build(tmp_path)

        assert trace is not None
        assert "compaction 1" in [span["name"] for span in trace.spans]
        final_llm = [span for span in trace.spans if span["span_kind"] == "LLM"][-1]
        assert json.loads(final_llm["attributes"]["input.value"]) == [
            {"role": "system", "content": compaction["summary"]}
        ]

    def test_native_v2_metrics_keep_token_details_and_latency(self, tmp_path: Path) -> None:
        metrics = {
            "input_tokens": 100,
            "output_tokens": 20,
            "cache_read_tokens": 40,
            "cache_write_tokens": 10,
            "reasoning_tokens": 5,
            "duration_ms": 1500,
        }
        write_native_v2(
            tmp_path / "task-a__1/agent/trajectory.atif.jsonl",
            [
                native_step(1, "user", text("Fix it."), start_time="2026-08-26T11:59:50+00:00"),
                native_step(2, "agent", text("Fixed."), metrics=metrics),
            ],
        )

        trace = build(tmp_path)

        assert trace is not None
        [llm] = [span for span in trace.spans if span["span_kind"] == "LLM"]
        attributes = llm["attributes"]
        assert attributes["llm.token_count.prompt_details.cache_read"] == 40
        assert attributes["llm.token_count.prompt_details.cache_write"] == 10
        assert attributes["llm.token_count.completion_details.reasoning"] == 5
        assert attributes["metadata"]["atif.measured_latency_ms"] == 1500

    @pytest.mark.parametrize(
        "steps",
        [
            [native_step(1, "user", text("Fix it.")), native_step(3, "agent", text("Done"))],
            [
                native_step(
                    1,
                    "agent",
                    actions=[{"name": "Bash", "arguments": {"token": "sk-test-secret"}}],
                )
            ],
        ],
        ids=["non-contiguous-steps", "action-without-id"],
    )
    def test_v2_root_that_fails_validation_is_skipped_without_its_content(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture, steps: list[dict[str, Any]]
    ) -> None:
        write_native_v2(tmp_path / "task-a__1/agent/trajectory.atif.jsonl", steps)
        *_, result = context(tmp_path)

        assert build(tmp_path) is None
        assert extract_harbor_run_output(result) is None
        assert "invalid Harbor ATIF v2 root 'agent/trajectory.atif.jsonl'" in caplog.text
        assert " at line " in caplog.text
        assert "sk-test-secret" not in caplog.text

    def test_invalid_v2_root_is_skipped(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        path = tmp_path / "task-a__1/agent/trajectory.atif.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text('{"type": "meta", "meta": {"schema_version": "ATIF-v2.0"}}\n')

        assert build(tmp_path) is None
        assert "invalid Harbor ATIF v2 root 'agent/trajectory.atif.jsonl'" in caplog.text

    def test_v2_root_without_a_top_level_trajectory_is_skipped(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        write_records(
            tmp_path / "task-a__1/agent/trajectory.atif.jsonl",
            records=[
                {
                    "type": "meta",
                    "meta": {"schema_version": "ATIF-v2.0", "document_type": "trajectories"},
                }
            ],
        )

        assert build(tmp_path) is None
        assert "'agent/trajectory.atif.jsonl': it holds no top-level trajectory" in caplog.text

    def test_native_resume_uses_the_last_step_with_a_v2_snapshot(self, tmp_path: Path) -> None:
        write_v2(tmp_path / "task-a__1/steps/prepare/agent/trajectory.atif.jsonl", trajectory())
        (tmp_path / "task-a__1/steps/solve/agent").mkdir(parents=True)

        result = build(tmp_path, step_names=("prepare", "solve"), resume_trajectory=True)

        assert result is not None
        assert result.source_paths == ("steps/prepare/agent/trajectory.atif.jsonl",)
