"""Wiring regression tests for the Factory Dispatch workflow.

Issue #18379: an issue created with the ``factory`` label already attached is
delivered as an ``opened`` event; labels set at creation do not emit a separate
``labeled`` event. The workflow must therefore subscribe to ``opened`` and gate
that action on the issue's own labels, while keeping the existing ``labeled``
and ``workflow_dispatch`` paths.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "factory-dispatch.yml"


def _load_dispatch_workflow() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    workflow = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    assert isinstance(workflow, dict)
    # PyYAML follows YAML 1.1 and parses the bare key ``on`` as the boolean True.
    triggers = workflow.get("on")
    if triggers is None:
        triggers = workflow.get(True)
    assert isinstance(triggers, dict)
    jobs = workflow.get("jobs")
    assert isinstance(jobs, dict)
    dispatch_job = jobs.get("dispatch")
    assert isinstance(dispatch_job, dict)
    return workflow, triggers, dispatch_job


def test_issues_trigger_includes_opened_alongside_labeled() -> None:
    _, triggers, _ = _load_dispatch_workflow()
    issues_trigger = triggers["issues"]
    assert isinstance(issues_trigger, dict)
    event_types = issues_trigger["types"]
    assert "opened" in event_types
    assert "labeled" in event_types


def test_dispatch_gate_accepts_prelabeled_opened_issue() -> None:
    _, _, dispatch_job = _load_dispatch_workflow()
    condition = dispatch_job["if"]
    assert isinstance(condition, str)

    # The existing manual and label-driven paths must keep working.
    assert "github.event_name == 'workflow_dispatch'" in condition
    assert "github.event.label.name == 'factory'" in condition

    # The new opened path fires only when the issue was created with factory.
    assert "github.event.action == 'opened'" in condition
    opened_label_check = "contains(github.event.issue.labels.*.name, 'factory')"
    assert opened_label_check in condition
    # The action and label checks must be conjoined inside one parenthesised
    # branch: decoupling them with `||` would let every new issue pass the gate
    # and start a factory session, not only pre-labeled ones.
    opened_branch = (
        "(github.event.action == 'opened' && contains(github.event.issue.labels.*.name, 'factory'))"
    )
    assert opened_branch in condition


def test_opened_gate_reads_issue_labels_not_the_event_label() -> None:
    _, _, dispatch_job = _load_dispatch_workflow()
    condition = dispatch_job["if"]
    assert isinstance(condition, str)
    # An ``opened`` payload has no top-level ``github.event.label``; the opened
    # branch must project labels from the issue itself.
    opened_marker = "github.event.action == 'opened'"
    opened_branch = condition[condition.index(opened_marker) :]
    assert "github.event.issue.labels.*.name" in opened_branch
    assert "github.event.label.name" not in opened_branch


def test_concurrency_stays_per_issue_and_queues() -> None:
    _, _, dispatch_job = _load_dispatch_workflow()
    concurrency = dispatch_job["concurrency"]
    assert isinstance(concurrency, dict)
    assert concurrency["group"] == ("factory-${{ github.event.issue.number || inputs.issue }}")
    assert concurrency["cancel-in-progress"] is False
