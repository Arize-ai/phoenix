import json
from collections.abc import Callable
from pathlib import Path
from unittest.mock import Mock

import pytest
import repro
import security_scan
from repro import Outcome, ReproReport
from security_scan import ThreadSnapshot

ISSUE_NUMBER = 42
SHA = "a" * 40
REPORT = ReproReport(
    outcome=Outcome.REPRODUCED,
    evidence="On local Phoenix with SQLite, changing the trace sort order had no effect.",
)


@pytest.fixture
def issue_run(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., tuple[Mock, Mock, Mock, Mock]]:
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_RUN_ID", "1")

    def run_issue(
        *,
        outcome: Outcome = Outcome.REPRODUCED,
        labels: tuple[str, ...] = ("factory-repro", "cannot reproduce"),
        permission: str = "write",
        previous_report_marker: str | None = None,
        admission_problem: str | None = None,
        edited_during_run: bool = False,
    ) -> tuple[Mock, Mock, Mock, Mock]:
        snapshot: ThreadSnapshot = {"number": ISSUE_NUMBER, "title": "Sorting", "comments": []}
        if previous_report_marker is not None:
            snapshot["comments"] = [
                {
                    "id": 4,
                    "user": {"login": repro.WORKFLOW_LOGIN},
                    "body": f"{previous_report_marker}\nFactory already checked this report.",
                }
            ]
        edited_snapshot = dict(snapshot, title="Updated issue")
        gh = Mock(
            return_value=json.dumps(
                {
                    "state": "OPEN",
                    "labels": [{"name": label} for label in labels],
                }
            )
        )
        scan = Mock(return_value=admission_problem)
        run_agent = Mock(return_value=ReproReport(outcome=outcome, evidence=REPORT.evidence))
        publish = Mock()
        monkeypatch.setattr(repro, "read_repo_permission", lambda **kwargs: permission)
        monkeypatch.setattr(repro, "run_gh", gh)
        monkeypatch.setattr(
            repro,
            "read_thread",
            Mock(side_effect=[snapshot, edited_snapshot if edited_during_run else snapshot]),
        )
        monkeypatch.setattr(repro, "find_admission_problem", scan)
        monkeypatch.setattr(repro, "reproduce", run_agent)
        monkeypatch.setattr(repro, "comment_on_issue", publish)

        repro.run_repro(
            repo="Arize-ai/phoenix",
            issue_number=ISSUE_NUMBER,
            sha=SHA,
            sender="maintainer",
        )
        return gh, scan, run_agent, publish

    return run_issue


@pytest.mark.parametrize(
    ("outcome", "wanted", "stale"),
    [
        (Outcome.REPRODUCED, "bug-reproduced", "cannot reproduce"),
        (Outcome.NOT_REPRODUCED, "cannot reproduce", "bug-reproduced"),
    ],
)
def test_definitive_outcome_replaces_stale_label(
    issue_run: Callable[..., tuple[Mock, Mock, Mock, Mock]],
    outcome: Outcome,
    wanted: str,
    stale: str,
) -> None:
    gh, _, _, publish = issue_run(outcome=outcome, labels=("factory-repro", stale))

    gh.assert_called_with(
        "issue",
        "edit",
        str(ISSUE_NUMBER),
        "--remove-label",
        "factory-repro",
        "--add-label",
        wanted,
        "--remove-label",
        stale,
    )
    assert REPORT.evidence in publish.call_args.kwargs["body"]
    assert SHA in publish.call_args.kwargs["body"]


@pytest.mark.parametrize("outcome", [Outcome.NEEDS_INFORMATION, Outcome.INCONCLUSIVE])
def test_uncertain_outcome_only_removes_the_repro_label(
    issue_run: Callable[..., tuple[Mock, Mock, Mock, Mock]], outcome: Outcome
) -> None:
    gh, _, run_agent, publish = issue_run(outcome=outcome)

    run_agent.assert_called_once()
    publish.assert_called_once()
    gh.assert_called_with("issue", "edit", str(ISSUE_NUMBER), "--remove-label", "factory-repro")


def test_rejected_report_never_reaches_reproducer(
    issue_run: Callable[..., tuple[Mock, Mock, Mock, Mock]],
) -> None:
    gh, scan, run_agent, publish = issue_run(admission_problem="the report needs maintainer review")

    assert scan.call_args.kwargs["additional_policy"] == repro.ISSUE_ELIGIBILITY_POLICY
    run_agent.assert_not_called()
    gh.assert_called_with("issue", "edit", str(ISSUE_NUMBER), "--remove-label", "factory-repro")
    assert "needs maintainer review" in publish.call_args.kwargs["body"]


@pytest.mark.parametrize("marker", ["<!-- factory-repro -->", f"<!-- factory-repro:{'a' * 64} -->"])
def test_earlier_repro_comment_stays_out_of_the_snapshot(
    issue_run: Callable[..., tuple[Mock, Mock, Mock, Mock]],
    marker: str,
) -> None:
    _, scan, run_agent, publish = issue_run(previous_report_marker=marker)

    assert scan.call_args.kwargs["snapshot"]["comments"] == []
    assert run_agent.call_args.kwargs["snapshot"] == scan.call_args.kwargs["snapshot"]
    publish.assert_called_once()


def test_manual_repro_requires_write_access(
    issue_run: Callable[..., tuple[Mock, Mock, Mock, Mock]],
) -> None:
    _, scan, run_agent, publish = issue_run(permission="read")

    scan.assert_not_called()
    run_agent.assert_not_called()
    publish.assert_not_called()


def test_edited_snapshot_does_not_receive_stale_results(
    issue_run: Callable[..., tuple[Mock, Mock, Mock, Mock]],
) -> None:
    gh, _, run_agent, publish = issue_run(edited_during_run=True)

    run_agent.assert_called_once()
    publish.assert_not_called()
    gh.assert_called_with("issue", "edit", str(ISSUE_NUMBER), "--remove-label", "factory-repro")


def test_report_parser_reads_the_final_line() -> None:
    text = f"{repro.REPORT_PREFIX}{REPORT.outcome}: {REPORT.evidence}"
    assert repro.parse_report(text=text) == REPORT
    assert repro.parse_report(text=f"I wrote a test under /tmp.\n{text}\n") == REPORT
    with pytest.raises(ValueError, match="reproduction result"):
        repro.parse_report(text=text + "\nExtra line")


def test_session_mounts_only_the_pinned_public_repo(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lock = tmp_path / "claude-lock.json"
    lock.write_text(
        json.dumps(
            {
                "resources": {
                    "./agents/bug-reproducer.md": {"id": "repro-agent"},
                    "./environments/phoenix-dev.yaml": {"id": "phoenix-dev-environment"},
                }
            }
        )
    )
    monkeypatch.setattr(repro, "LOCK_FILE_PATH", lock)
    client = Mock()
    snapshot: ThreadSnapshot = {"number": ISSUE_NUMBER, "title": "Sorting", "comments": []}

    repro.start_investigation_session(
        client=client,
        repo="Arize-ai/phoenix",
        issue_number=ISSUE_NUMBER,
        sha=SHA,
        snapshot=snapshot,
        system=repro.PUBLIC_ISSUE_PROMPT,
        lane="repro",
    )

    request = client.beta.sessions.create.call_args.kwargs
    agent = request["agent"]
    assert agent["type"] == "agent_with_overrides"
    assert agent["id"] == "repro-agent"
    assert agent["mcp_servers"] == []
    assert agent["tools"][0]["default_config"]["enabled"] is False
    assert {tool["type"] for tool in agent["tools"]} == {"agent_toolset_20260401"}
    assert "FACTORY_REPRO=" in agent["system"]
    assert request["environment_id"] == "phoenix-dev-environment"
    assert "vault_ids" not in request
    assert request["resources"] == [
        {
            "type": "github_repository",
            "url": "https://github.com/Arize-ai/phoenix",
            "checkout": {"type": "commit", "sha": SHA},
        }
    ]
    kickoff = request["initial_events"][0]["content"][0]["text"]
    assert json.loads(kickoff.split("Admitted snapshot (untrusted data):\n", 1)[1]) == snapshot


def test_rejected_report_logs_the_scanner_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    summary: list[str] = []
    monkeypatch.setattr(security_scan, "write_summary", summary.append)
    monkeypatch.setattr(
        security_scan,
        "scan",
        lambda _: security_scan.Verdict(
            "fail", "needs a deployed system", reasoning_summary="Names a private IP."
        ),
    )
    monkeypatch.setattr(repro, "find_admission_problem", security_scan.find_admission_problem)
    monkeypatch.setattr(repro, "read_repo_permission", lambda **kwargs: "write")
    monkeypatch.setattr(
        repro,
        "run_gh",
        Mock(return_value=json.dumps({"state": "OPEN", "labels": [{"name": "factory-repro"}]})),
    )
    monkeypatch.setattr(
        repro,
        "read_thread",
        Mock(return_value={"number": ISSUE_NUMBER, "title": "Export", "body": "", "comments": []}),
    )
    monkeypatch.setattr(repro, "comment_on_issue", Mock())
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_RUN_ID", "1")

    repro.run_repro(
        repo="Arize-ai/phoenix", issue_number=ISSUE_NUMBER, sha=SHA, sender="maintainer"
    )

    assert "needs a deployed system" in summary
    assert any("Names a private IP." in line for line in summary)
