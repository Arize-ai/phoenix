"""Exercise the model catalog workflow without calling providers or publishing a PR."""

import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/cost-sync.yml"


@pytest.fixture
def workflow() -> dict[str, Any]:
    # BaseLoader keeps GitHub's "on" key and shell inputs as strings.
    return yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)


def test_catalog_runs_once_every_day(workflow: dict[str, Any]) -> None:
    [schedule] = workflow["on"]["schedule"]
    minute, hour, *days = schedule["cron"].split()
    assert minute.isdigit() and hour.isdigit()
    assert days == ["*", "*", "*"]


@pytest.mark.parametrize(
    "event_name,audit_input,expected",
    [
        ("schedule", "", "true"),
        ("workflow_dispatch", "true", "true"),
        ("workflow_dispatch", "false", "false"),
    ],
)
def test_catalog_audit_without_price_changes(
    workflow: dict[str, Any], event_name: str, audit_input: str, expected: str, tmp_path: Path
) -> None:
    steps = workflow["jobs"]["sync-model-pricing"]["steps"]
    gate = next(step for step in steps if step.get("id") == "gate")
    output = tmp_path / "output"
    subprocess.run(
        ["bash", "-e", "-c", gate["run"]],
        cwd=tmp_path,
        env={
            "EVENT_NAME": event_name,
            "AUDIT_INPUT": audit_input,
            "PRICES_CHANGED": "false",
            "GITHUB_OUTPUT": str(output),
        },
        check=True,
    )
    assert output.read_text().strip() == f"run={expected}"


def test_findings_without_a_patch_are_visible_without_opening_a_pr(
    workflow: dict[str, Any], tmp_path: Path
) -> None:
    steps = workflow["jobs"]["sync-model-pricing"]["steps"]
    body = next(step for step in steps if step.get("id") == "body")
    output = tmp_path / "output"
    summary = tmp_path / "summary"
    finding = "### Needs a human\n- Confirm model retirement."
    (tmp_path / "summary.md").write_text(finding)
    subprocess.run(
        ["bash", "-e", "-c", body["run"]],
        cwd=tmp_path,
        env={
            "AUDIT_DIR": str(tmp_path),
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(output),
            "GITHUB_STEP_SUMMARY": str(summary),
            "AUDIT_RAN": "true",
            "AUDIT_OUTCOME": "success",
            "PRICES_CHANGED": "false",
            "MODELS_CHANGED": "false",
        },
        check=True,
    )
    assert finding in summary.read_text()
    assert "publish=false" in output.read_text().splitlines()
