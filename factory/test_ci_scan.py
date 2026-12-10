"""Tests for ci_scan.py's pure functions and its session's credentials."""

import io
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import ci_scan
import dispatch
import github_app
import pytest
from ci_scan import (
    FailedJob,
    find_run_problem,
    find_tracking_issue,
    is_passed_rerun,
    mark_tracked_tests,
    parse_failed_test_ids,
    parse_infra_report,
    read_matrix_branch,
    select_dispatches,
    select_failed_jobs,
)

REPO = "Arize-ai/phoenix"


def make_run(**overrides: Any) -> dict[str, Any]:
    run = {
        "name": "Python All Platforms",
        "event": "schedule",
        "head_branch": "main",
        "conclusion": "failure",
        "head_repository": {"full_name": REPO},
    }
    return {**run, **overrides}


@pytest.mark.parametrize(
    "run",
    [
        make_run(),
        make_run(event="workflow_dispatch"),
        make_run(name="Python CI", event="push"),
    ],
)
def test_find_run_problem_accepts_runs_that_test_main(run: dict[str, Any]) -> None:
    assert find_run_problem(run=run, repo=REPO) is None


@pytest.mark.parametrize(
    ("run", "reason"),
    [
        (make_run(name="Playwright Tests"), "not"),
        (make_run(name="Python CI", event="pull_request"), "pull_request"),
        (make_run(name="Python CI", event="schedule"), "schedule"),
        (make_run(head_branch="version-21"), "version-21"),
        (make_run(head_repository={"full_name": "someone/phoenix"}), "fork"),
        (make_run(conclusion="success"), "success"),
        (make_run(conclusion=None), "pending"),
    ],
)
def test_find_run_problem_rejects_other_runs(run: dict[str, Any], reason: str) -> None:
    problem = find_run_problem(run=run, repo=REPO)
    assert problem is not None and reason in problem


@pytest.mark.parametrize(
    ("job_name", "branch"),
    [
        ("Unit Tests (main, windows-latest, sqlite, 3.11)", "main"),
        ("Phoenix Client (version-cost-tracking, windows-latest, 3.14)", "version-cost-tracking"),
        ("Integration Tests (main, ubuntu-latest, postgresql, 3.15)", "main"),
        ("Discover Branches", None),
        ("Slack Notification", None),
    ],
)
def test_read_matrix_branch(job_name: str, branch: str | None) -> None:
    assert read_matrix_branch(job_name) == branch


def test_select_failed_jobs_keeps_the_nightlys_failed_main_cells() -> None:
    jobs = [
        {"name": "Discover Branches", "conclusion": "failure"},
        {"name": "Unit Tests (main, windows-latest, sqlite, 3.11)", "conclusion": "failure"},
        {"name": "Unit Tests (main, macos-latest, sqlite, 3.11)", "conclusion": "success"},
        {"name": "Phoenix Client (main, windows-latest, 3.14)", "conclusion": "timed_out"},
        {"name": "Phoenix Client (version-21, windows-latest, 3.14)", "conclusion": "failure"},
        {"name": "Unit Tests (main, ubuntu-latest, sqlite, 3.15)", "conclusion": "cancelled"},
        {"name": "Slack Notification", "conclusion": "failure"},
    ]
    selected = select_failed_jobs(workflow_name="Python All Platforms", jobs=jobs)
    assert [job["name"] for job in selected] == [
        "Unit Tests (main, windows-latest, sqlite, 3.11)",
        "Phoenix Client (main, windows-latest, 3.14)",
    ]


def test_select_failed_jobs_keeps_only_python_cis_integration_tests() -> None:
    jobs = [
        {
            "name": "Integration Tests (3.11, postgresql, oss-4-core-runner)",
            "conclusion": "failure",
        },
        {"name": "Integration Tests (3.11, sqlite, oss-4-core-runner)", "conclusion": "success"},
        {"name": "Python CI Required", "conclusion": "failure"},
        {"name": "Type Check", "conclusion": "failure"},
    ]
    selected = select_failed_jobs(workflow_name="Python CI", jobs=jobs)
    assert [job["name"] for job in selected] == [
        "Integration Tests (3.11, postgresql, oss-4-core-runner)"
    ]


def test_parse_failed_test_ids_reads_the_short_summary() -> None:
    log_text = "\n".join(
        [
            # `gh run view --log-failed` prefixes each line with the job, step and timestamp.
            "Unit Tests (main, windows-latest, sqlite, 3.15)\tRun SQLite tests\t"
            "2026-11-05T19:10:26.1Z FAILED unit\\server\\sandbox\\test_vercel_backend.py"
            "::test_run_command_has_no_timeout_kwarg - ModuleNotFoundError: No module named "
            "'termios'",
            "x\ty\t2026-11-05T19:10:26.2Z FAILED unit/server/test_retention.py"
            "::test_max_count_rule[postgresql-True] - assert 6 == 0",
            "x\ty\t2026-11-05T19:10:26.3Z ERROR unit/server/api/test_x.py::TestA::test_b",
            # The same test again, and lines that only look similar.
            "x\ty\t2026-11-05T19:10:26.4Z FAILED unit/server/test_retention.py"
            "::test_max_count_rule[postgresql-True] - assert 6 == 0",
            "x\ty\t2026-11-05T19:10:26.5Z RERUN server/test_flaky.py::test_flaky",
            "x\ty\t2026-11-05T19:10:26.6Z ##[error]Process completed with exit code 1.",
            "x\ty\t2026-11-05T19:10:26.7Z == 3 failed, 10263 passed in 225.97s ==",
        ]
    )
    assert parse_failed_test_ids(log_text) == [
        "unit/server/sandbox/test_vercel_backend.py::test_run_command_has_no_timeout_kwarg",
        "unit/server/test_retention.py::test_max_count_rule[postgresql-True]",
        "unit/server/api/test_x.py::TestA::test_b",
    ]


def test_parse_failed_test_ids_finds_nothing_in_an_infra_failure() -> None:
    log_text = "x\ty\t2026-10-09T00:00:00Z ##[error]Docker pull failed with exit code 1"
    assert parse_failed_test_ids(log_text) == []


ISSUES = [
    {
        "number": 101,
        "title": "[ci] test_max_count_rule fails on PostgreSQL",
        "body": "- Tests: `unit/server/test_retention.py::test_max_count_rule[postgresql-False]`",
    },
    {"number": 102, "title": "[ci] something else", "body": None},
]


def test_find_tracking_issue_ignores_parameters() -> None:
    test_id = "unit/server/test_retention.py::test_max_count_rule[postgresql-True]"
    assert find_tracking_issue(test_id=test_id, issues=ISSUES) == 101


def test_find_tracking_issue_needs_the_file_and_function() -> None:
    # The title names the function, but only the body's full ID counts as tracking it.
    assert (
        find_tracking_issue(test_id="other/test_file.py::test_max_count_rule", issues=ISSUES)
        is None
    )


def test_mark_tracked_tests_splits_tracked_and_untracked_jobs() -> None:
    tracked = FailedJob(
        job_id=1,
        name="Unit Tests (main, ubuntu-latest, postgresql, 3.15)",
        test_ids=["unit/server/test_retention.py::test_max_count_rule[postgresql-True]"],
    )
    partly = FailedJob(
        job_id=2,
        name="Unit Tests (main, macos-latest, sqlite, 3.15)",
        test_ids=["unit/server/test_retention.py::test_max_count_rule", "unit/test_new.py::test_y"],
    )
    no_tests = FailedJob(job_id=3, name="Integration Tests (main, ubuntu-latest, sqlite, 3.15)")
    mark_tracked_tests(failed_jobs=[tracked, partly, no_tests], issues=ISSUES)
    assert tracked.is_tracked
    assert not partly.is_tracked and partly.untracked_test_ids == ["unit/test_new.py::test_y"]
    # A job whose log names no test (infrastructure, a type check) is always triaged.
    assert not no_tests.is_tracked


SESSION_START = datetime(2026, 11, 18, 20, 0, tzinfo=timezone.utc)


def make_issue(number: int, created_at: str, *labels: str) -> dict[str, Any]:
    return {
        "number": number,
        "createdAt": created_at,
        "labels": [{"name": label} for label in ("ci-failure", *labels)],
    }


def test_select_dispatches_takes_new_test_failures_oldest_first_up_to_the_limit() -> None:
    issues = [
        make_issue(5, "2026-11-18T20:05:00Z", "ci-deterministic"),
        make_issue(1, "2026-11-01T00:00:00Z", "ci-deterministic"),  # filed before the session
        make_issue(2, "2026-11-18T20:01:00Z", "ci-deterministic"),
        make_issue(3, "2026-11-18T20:02:00Z", "ci-intermittent"),
        make_issue(4, "2026-11-18T20:03:00Z"),
        make_issue(6, "2026-11-18T20:04:00Z", "ci-deterministic", "factory"),
        make_issue(7, "2026-11-18T20:06:00Z", "ci-deterministic"),
        make_issue(8, "2026-11-18T20:07:00Z", "ci-deterministic"),
    ]
    selected = select_dispatches(issues=issues, session_start=SESSION_START, limit=3)
    # An unclassified issue (4) and one already labeled factory (6) are never dispatched.
    assert [issue["number"] for issue in selected] == [2, 3, 5]


def test_the_triage_session_gets_only_its_own_vault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lock_path = tmp_path / "claude-lock.json"
    lock_keys = [ci_scan.AGENT_LOCK_KEY, dispatch.ENVIRONMENT_LOCK_KEY, ci_scan.VAULT_LOCK_KEY]
    lock_path.write_text(json.dumps({"resources": {key: {"id": key} for key in lock_keys}}))
    monkeypatch.setattr(ci_scan, "LOCK_FILE_PATH", lock_path)
    client = Mock()
    client.beta.sessions.create.return_value.id = "session-test"

    session_id = ci_scan.start_triage_session(
        client=client,
        repo=REPO,
        run={"id": 7, "name": "Python All Platforms"},
        github_token="test-token",
        kickoff_text="kickoff",
        outcome_text="outcome",
        budget_cents=100,
    )

    assert session_id == "session-test"
    request = client.beta.sessions.create.call_args.kwargs
    assert request["vault_ids"] == [ci_scan.VAULT_LOCK_KEY]
    assert request["metadata"] == {
        "repo": REPO,
        "issues": "[]",
        "prs": "[]",
        "lane": "ci-triage",
        "run": "7",
    }
    assert request["initial_events"][1]["description"] == "outcome"
    assert request["initial_events"][1]["rubric"]["content"] == ci_scan.RUBRIC_PATH.read_text()


def test_the_outcome_lists_the_jobs_to_triage_and_the_tracked_ones() -> None:
    run = {"id": 7, "name": "Python All Platforms"}
    untracked = FailedJob(
        job_id=11,
        name="Unit Tests (main, windows-latest, sqlite, 3.11)",
        test_ids=["tests/unit/test_a.py::test_a"],
    )
    tracked = FailedJob(
        job_id=12,
        name="Unit Tests (main, macos-latest, sqlite, 3.11)",
        test_ids=["tests/unit/test_b.py::test_b"],
        tracked_by={"tests/unit/test_b.py::test_b": 201},
    )

    text = ci_scan.format_triage_outcome(repo=REPO, run=run, failed_jobs=[untracked, tracked])

    to_triage, _, rest = text.partition("These jobs also failed")
    assert "- 11: Unit Tests (main, windows-latest, sqlite, 3.11)\n" in to_triage
    assert "- 12:" not in to_triage
    assert "- 12: Unit Tests (main, macos-latest, sqlite, 3.11) (tracked by #201)" in rest

    text = ci_scan.format_triage_outcome(repo=REPO, run=run, failed_jobs=[untracked])
    assert "These jobs also failed" not in text
    assert "- 11: Unit Tests (main, windows-latest, sqlite, 3.11)\n" in text


@pytest.mark.parametrize(
    "failed_job",
    [
        pytest.param(
            FailedJob(
                job_id=13,
                name="Unit Tests (main, ubuntu-latest, postgresql, 3.11)",
                test_ids=["tests/unit/test_a.py::test_a", "tests/unit/test_c.py::test_c"],
                tracked_by={"tests/unit/test_a.py::test_a": 201},
            ),
            id="partly tracked",
        ),
        pytest.param(
            FailedJob(job_id=13, name="Unit Tests (main, ubuntu-latest, postgresql, 3.11)"),
            id="no test IDs",
        ),
    ],
)
def test_the_outcome_lists_a_job_not_wholly_tracked_to_triage(failed_job: FailedJob) -> None:
    text = ci_scan.format_triage_outcome(
        repo=REPO, run={"id": 7, "name": "Python All Platforms"}, failed_jobs=[failed_job]
    )
    assert "- 13: Unit Tests (main, ubuntu-latest, postgresql, 3.11)\n" in text
    assert "tracked by" not in text
    assert "These jobs also failed" not in text


@pytest.mark.parametrize(
    ("workflow", "other_workflow"),
    [("Python All Platforms", "Python CI"), ("Python CI", "Python All Platforms")],
)
def test_the_outcome_gives_the_scope_of_its_own_workflow(
    workflow: str, other_workflow: str
) -> None:
    failed_job = FailedJob(job_id=11, name="Integration Tests (3.11)", test_ids=["a.py::test_a"])
    text = ci_scan.format_triage_outcome(
        repo=REPO, run={"id": 7, "name": workflow}, failed_jobs=[failed_job]
    )
    assert f"({ci_scan.TRIAGE_SCOPE[workflow]})" in text
    assert ci_scan.TRIAGE_SCOPE[other_workflow] not in text


def test_the_triage_token_writes_issues_only_and_both_mcp_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    request = Mock(side_effect=[{"id": 42}, {"token": "triage-token", "expires_at": expires}])
    monkeypatch.setattr(github_app, "request_github", request)
    monkeypatch.setattr(github_app.jwt, "encode", Mock(return_value="signed-app-jwt"))
    client = Mock()
    client.beta.vaults.credentials.list.return_value = []
    token = github_app.GitHubAppToken(
        client=client,
        repo=REPO,
        vault_id="triage-vault",
        app_client_id="factory",
        app_private_key="placeholder",
        permissions=ci_scan.SESSION_PERMISSIONS,
        mcp_server_urls=dispatch.CI_MCP_SERVER_URLS,
    )

    assert token.refresh() == "triage-token"

    assert request.call_args_list[1].kwargs["body"]["permissions"] == {
        "actions": "read",
        "contents": "read",
        "issues": "write",
        "pull_requests": "read",
    }
    created = client.beta.vaults.credentials.create.call_args_list
    assert [call.args[0] for call in created] == ["triage-vault"] * 3
    assert [call.kwargs["display_name"] for call in created] == [
        "GitHub MCP",
        "GitHub Actions MCP",
        "gh CLI",
    ]
    assert [call.kwargs["auth"].get("mcp_server_url") for call in created[:2]] == [
        "https://api.githubcopilot.com/mcp/",
        "https://api.githubcopilot.com/mcp/x/actions/readonly",
    ]


def test_parse_infra_report_keeps_only_listed_jobs_and_one_short_line() -> None:
    text = (
        "Filed two issues.\n"
        'CI_TRIAGE_INFRA=[{"job_id": 11, "cause": "Docker pull of\\npostgres:14   failed"},'
        ' {"job_id": 99, "cause": "not a job the kickoff listed"},'
        ' {"job_id": "12", "cause": "job ID is not a number"},'
        ' {"job_id": 12, "cause": "' + "x" * 300 + '"}]\n'
        'FACTORY_ARTIFACTS={"issues":[1,2],"prs":[]}'
    )
    causes = parse_infra_report(text=text, job_ids={11, 12})
    assert causes[11] == "Docker pull of postgres:14 failed"
    assert causes[12] == "x" * 200
    assert set(causes) == {11, 12}


@pytest.mark.parametrize(
    "text",
    [
        "No report line at all.",
        "CI_TRIAGE_INFRA=[]",
        "CI_TRIAGE_INFRA=not json",
        'CI_TRIAGE_INFRA={"job_id": 11, "cause": "an object, not a list"}',
        'CI_TRIAGE_INFRA=["11"]',
    ],
)
def test_parse_infra_report_ignores_a_missing_empty_or_malformed_line(text: str) -> None:
    assert parse_infra_report(text=text, job_ids={11}) == {}


SLACK_RUN = {
    "html_url": "https://github.com/Arize-ai/phoenix/actions/runs/7",
    "name": "Python All Platforms",
    "id": 7,
}


def test_post_to_slack_prints_the_message_it_posted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    urlopen = Mock(return_value=io.BytesIO(b'{"ok": true, "ts": "1765300000.000100"}'))
    monkeypatch.setattr(ci_scan.urllib.request, "urlopen", urlopen)

    ts = ci_scan.post_to_slack(
        token="xoxb-test", channel="C123", run=SLACK_RUN, lines=["• passed."]
    )

    assert ts == "1765300000.000100"
    assert json.loads(urlopen.call_args.args[0].data)["channel"] == "C123"
    assert "posted to Slack channel C123, message ts 1765300000.000100" in capsys.readouterr().out


def test_post_to_slack_reports_a_failed_post_on_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    urlopen = Mock(return_value=io.BytesIO(b'{"ok": false, "error": "channel_not_found"}'))
    monkeypatch.setattr(ci_scan.urllib.request, "urlopen", urlopen)

    ts = ci_scan.post_to_slack(
        token="xoxb-test", channel="C123", run=SLACK_RUN, lines=["• passed."]
    )

    assert ts is None
    captured = capsys.readouterr()
    assert "Slack chat.postMessage failed: channel_not_found" in captured.err
    assert "posted to Slack" not in captured.out


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"conclusion": "success", "run_attempt": 2}, True),
        ({"conclusion": "success", "run_attempt": 1}, False),
        ({"conclusion": "success"}, False),
        ({"conclusion": "failure", "run_attempt": 2}, False),
        ({"conclusion": "success", "run_attempt": 2, "event": "pull_request"}, False),
        ({"conclusion": "success", "run_attempt": 2, "head_branch": "version-17"}, False),
    ],
)
def test_is_passed_rerun(overrides: dict[str, Any], expected: bool) -> None:
    assert is_passed_rerun(run=make_run(**overrides), repo=REPO) is expected


def test_rerun_failed_jobs_reports_a_refusal(monkeypatch: pytest.MonkeyPatch) -> None:
    github = Mock(return_value="")
    monkeypatch.setattr(ci_scan, "run_gh", github)
    assert ci_scan.rerun_failed_jobs(repo=REPO, run_id="7") is True
    assert github.call_args.args == ("run", "rerun", "7", "--repo", REPO, "--failed")
    github.side_effect = subprocess.CalledProcessError(1, "gh", stderr="run is still in progress")
    assert ci_scan.rerun_failed_jobs(repo=REPO, run_id="7") is False


@pytest.fixture
def rerun(monkeypatch: pytest.MonkeyPatch) -> Mock:
    rerun = Mock(return_value=True)
    monkeypatch.setattr(ci_scan, "rerun_failed_jobs", rerun)
    return rerun


def test_rerun_once_reruns_a_nightly_on_its_first_attempt(rerun: Mock) -> None:
    note = ci_scan.rerun_once(repo=REPO, run=make_run(id=7, run_attempt=1), enabled=True)
    rerun.assert_called_once_with(repo=REPO, run_id="7")
    assert note.startswith("rerunning the failed jobs once")
    rerun.return_value = False
    note = ci_scan.rerun_once(repo=REPO, run=make_run(id=7), enabled=True)
    assert note.startswith("the rerun could not be started")


@pytest.mark.parametrize(
    ("overrides", "enabled", "note_start"),
    [
        ({"run_attempt": 2}, True, "this was attempt 2"),
        ({"run_attempt": 3}, True, "this was attempt 3"),
        ({"name": "Python CI", "event": "push"}, True, "Python CI runs are not rerun"),
        ({}, False, "rerun the failed jobs to clear it"),
    ],
)
def test_rerun_once_never_reruns_a_later_attempt_a_push_run_or_when_disabled(
    rerun: Mock, overrides: dict[str, Any], enabled: bool, note_start: str
) -> None:
    note = ci_scan.rerun_once(repo=REPO, run=make_run(id=7, **overrides), enabled=enabled)
    rerun.assert_not_called()
    assert note.startswith(note_start)


ISSUE_URL = "https://github.com/Arize-ai/phoenix/issues/{number}"
PR_URL = "https://github.com/Arize-ai/phoenix/pull/{number}"


def make_saved_message(**overrides: Any) -> dict[str, Any]:
    message = {
        "version": 1,
        "channel": "C123",
        "ts": "1765300000.000100",
        "run": SLACK_RUN,
        "issues": [
            {
                "number": 18607,
                "url": ISSUE_URL.format(number=18607),
                "title": "test_x fails on <Windows>",
                "classification": "deterministic",
            }
        ],
        "extra_lines": ["• rerunning the failed jobs once; the result will be posted here."],
    }
    return {**message, **overrides}


def make_pr(number: int, state: str = "OPEN", **overrides: Any) -> dict[str, Any]:
    pr = {
        "number": number,
        "url": PR_URL.format(number=number),
        "state": state,
        "isDraft": False,
        "isCrossRepository": False,
    }
    return {**pr, **overrides}


class FakeGitHub:
    """Answers the gh calls an update makes from canned issues, PRs, runs and artifacts."""

    def __init__(
        self,
        *,
        issues: dict[int, dict[str, Any]] | None = None,
        factory_prs: dict[int, list[dict[str, Any]]] | None = None,
        prs: dict[str, dict[str, Any]] | None = None,
        artifacts: list[dict[str, Any]] | None = None,
        runs: dict[int, dict[str, Any]] | None = None,
        downloads: dict[int, str] | None = None,
    ) -> None:
        self.issues = issues or {}
        self.factory_prs = factory_prs or {}
        self.prs = prs or {}
        self.artifacts = artifacts or []
        self.runs = runs or {}
        self.downloads = downloads or {}
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, *args: str, **kwargs: Any) -> str:
        self.calls.append(args)
        if args[:2] == ("issue", "view"):
            return json.dumps(self.issues[int(args[2])])
        if args[:2] == ("pr", "list"):
            number = int(args[args.index("--head") + 1].removeprefix("factory/issue-"))
            return json.dumps(self.factory_prs.get(number, []))
        if args[:2] == ("pr", "view"):
            return json.dumps(self.prs[args[2]])
        path = next((arg for arg in args if arg.startswith("repos/")), "")
        if args[0] == "api" and path.endswith("/actions/artifacts"):
            return json.dumps(self.artifacts)
        if args[0] == "api" and "/actions/runs/" in path:
            return json.dumps(self.runs[int(path.rsplit("/", 1)[1])])
        if args[:2] == ("run", "download"):
            if (content := self.downloads.get(int(args[2]))) is None:
                raise subprocess.CalledProcessError(1, "gh", stderr="no artifact matches")
            directory = Path(args[args.index("--dir") + 1])
            (directory / ci_scan.SLACK_MESSAGE_FILE_NAME).write_text(content)
            return ""
        raise AssertionError(f"unexpected gh call: {args}")


def make_issue_state(
    *, labels: tuple[str, ...] = ("ci-failure",), state: str = "OPEN", closing: tuple[int, ...] = ()
) -> dict[str, Any]:
    return {
        "state": state,
        "labels": [{"name": name} for name in labels],
        "closedByPullRequestsReferences": [{"url": PR_URL.format(number=n)} for n in closing],
    }


SCAN_RUN = {
    "path": ".github/workflows/factory-ci-scan.yml",
    "event": "workflow_run",
    "head_repository": {"full_name": REPO},
}


def test_save_slack_message_writes_what_an_update_needs(tmp_path: Path) -> None:
    path = tmp_path / "slack" / "slack-message.json"
    issue = {
        "number": 18607,
        "url": ISSUE_URL.format(number=18607),
        "title": "test_x fails on <Windows>",
        "labels": [{"name": "ci-failure"}, {"name": "ci-deterministic"}],
    }
    run = {**SLACK_RUN, "head_sha": "abc", "event": "schedule"}

    ci_scan.save_slack_message(
        path=path,
        channel="C123",
        ts="1765300000.000100",
        run=run,
        issues=[ci_scan.make_slack_issue(issue)],
        extra_lines=["• rerunning the failed jobs once; the result will be posted here."],
    )

    saved = json.loads(path.read_text())
    assert saved == make_saved_message()
    assert ci_scan.parse_slack_message(saved) == saved


@pytest.mark.parametrize(
    "overrides",
    [
        {"version": 2},
        {"ts": "not a ts"},
        {"channel": None},
        {"run": {"id": "7", "name": "x", "html_url": "y"}},
        {"issues": [{"number": "18607", "url": "u", "title": "t", "classification": "c"}]},
        {"extra_lines": [1]},
    ],
)
def test_parse_slack_message_rejects_another_shape(overrides: dict[str, Any]) -> None:
    assert ci_scan.parse_slack_message(make_saved_message(**overrides)) is None
    assert ci_scan.parse_slack_message(["not", "a", "message"]) is None


@pytest.mark.parametrize(
    ("pr", "session_running", "issue_closed", "state"),
    [
        (None, True, False, "session running"),
        (None, False, False, "no PR"),
        (None, False, True, "issue closed, no PR"),
        (make_pr(18612, isDraft=True), True, False, "PR #18612>, session running"),
        (make_pr(18612), True, False, "PR #18612>, session running"),
        (make_pr(18612, isDraft=True), False, False, "PR #18612>, draft, needs a human"),
        (make_pr(18612), False, False, "PR #18612>, ready for review"),
        (make_pr(18612, "MERGED"), True, True, "PR #18612>, merged"),
        (make_pr(18612, "CLOSED"), False, False, "PR #18612>, closed without merging"),
    ],
)
def test_format_pr_state(
    pr: dict[str, Any] | None, session_running: bool, issue_closed: bool, state: str
) -> None:
    text = ci_scan.format_pr_state(
        pr=pr, session_running=session_running, issue_closed=issue_closed
    )
    assert text.endswith(state)
    if pr is not None:
        assert text.startswith(f"<{PR_URL.format(number=18612)}|")


def test_format_issue_line_escapes_the_title() -> None:
    line = ci_scan.format_issue_line(
        issue=make_saved_message()["issues"][0], state="session running"
    )
    assert line == (
        "• filed <https://github.com/Arize-ai/phoenix/issues/18607|#18607> "
        "test_x fails on &lt;Windows&gt; (deterministic) → session running"
    )


def test_find_issue_pr_looks_up_the_factory_branch_with_every_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = FakeGitHub(
        factory_prs={
            18607: [
                make_pr(18620, "CLOSED"),
                make_pr(18621, isCrossRepository=True),
                make_pr(18612, "MERGED"),
            ]
        }
    )
    monkeypatch.setattr(ci_scan, "run_gh", github)

    pr = ci_scan.find_issue_pr(repo=REPO, issue_number=18607, closing_pr_urls=[])

    assert pr is not None and pr["number"] == 18612
    assert github.calls == [
        (
            "pr",
            "list",
            "--repo",
            REPO,
            "--head",
            "factory/issue-18607",
            "--state",
            "all",
            "--json",
            "number,url,state,isDraft,isCrossRepository",
        )
    ]


def test_find_issue_pr_prefers_an_open_pr_and_falls_back_to_closing_prs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closing_url = PR_URL.format(number=18700)
    github = FakeGitHub(
        factory_prs={18607: [make_pr(18620, "CLOSED"), make_pr(18625)]},
        prs={closing_url: make_pr(18700, "MERGED")},
    )
    monkeypatch.setattr(ci_scan, "run_gh", github)

    open_pr = ci_scan.find_issue_pr(repo=REPO, issue_number=18607, closing_pr_urls=[closing_url])
    closing_pr = ci_scan.find_issue_pr(repo=REPO, issue_number=18608, closing_pr_urls=[closing_url])
    no_pr = ci_scan.find_issue_pr(repo=REPO, issue_number=18609, closing_pr_urls=[])

    assert open_pr is not None and open_pr["number"] == 18625
    assert closing_pr is not None and closing_pr["number"] == 18700
    assert no_pr is None


def test_render_slack_message_redraws_each_issue_and_keeps_the_other_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    message = make_saved_message(
        issues=[
            {**make_saved_message()["issues"][0], "number": number, "title": f"issue {number}"}
            for number in (1, 2, 3)
        ]
    )
    github = FakeGitHub(
        issues={
            1: make_issue_state(labels=("ci-failure", "factory")),
            2: make_issue_state(),
            3: make_issue_state(state="CLOSED"),
        },
        factory_prs={2: [make_pr(12, isDraft=True)], 3: [make_pr(13, "MERGED")]},
    )
    monkeypatch.setattr(ci_scan, "run_gh", github)

    text = ci_scan.render_slack_message(repo=REPO, message=message)

    assert text.splitlines() == [
        "*CI triage* of <https://github.com/Arize-ai/phoenix/actions/runs/7|"
        "Python All Platforms run 7>:",
        f"• filed <{ISSUE_URL.format(number=18607)}|#1> issue 1 (deterministic) → session running",
        f"• filed <{ISSUE_URL.format(number=18607)}|#2> issue 2 (deterministic) → "
        f"<{PR_URL.format(number=12)}|PR #12>, draft, needs a human",
        f"• filed <{ISSUE_URL.format(number=18607)}|#3> issue 3 (deterministic) → "
        f"<{PR_URL.format(number=13)}|PR #13>, merged",
        "• rerunning the failed jobs once; the result will be posted here.",
    ]


def slack_response(body: dict[str, Any]) -> io.BytesIO:
    return io.BytesIO(json.dumps(body).encode())


@pytest.fixture
def urlopen(monkeypatch: pytest.MonkeyPatch) -> Mock:
    urlopen = Mock(side_effect=lambda *args, **kwargs: slack_response({"ok": True}))
    monkeypatch.setattr(ci_scan.urllib.request, "urlopen", urlopen)
    return urlopen


def make_update_github(**overrides: Any) -> FakeGitHub:
    """A repository with one saved message, from scan run 41, for an issue with a ready PR."""
    github_args: dict[str, Any] = {
        "issues": {18607: make_issue_state()},
        "factory_prs": {18607: [make_pr(18612)]},
        "artifacts": [{"id": 900, "run_id": 41}],
        "runs": {41: SCAN_RUN},
        "downloads": {41: json.dumps(make_saved_message())},
    }
    return FakeGitHub(**{**github_args, **overrides})


def test_update_edits_the_saved_message_with_chat_update(
    monkeypatch: pytest.MonkeyPatch, urlopen: Mock, capsys: pytest.CaptureFixture[str]
) -> None:
    github = make_update_github()
    monkeypatch.setattr(ci_scan, "run_gh", github)

    ci_scan.run_slack_update(
        repo=REPO, token="xoxb-test", channel="C123", message_path=None, dry_run=False
    )

    request = urlopen.call_args.args[0]
    assert urlopen.call_count == 1
    assert request.full_url == "https://slack.com/api/chat.update"
    assert request.headers["Authorization"] == "Bearer xoxb-test"
    payload = json.loads(request.data)
    assert (payload["channel"], payload["ts"]) == ("C123", "1765300000.000100")
    assert f"<{PR_URL.format(number=18612)}|PR #18612>, ready for review" in payload["text"]
    assert payload["text"].endswith("the result will be posted here.")
    assert "updated the Slack message for run 7" in capsys.readouterr().out
    artifact_call = next(call for call in github.calls if call[0] == "api")
    assert f"name={ci_scan.SLACK_MESSAGE_ARTIFACT}" in artifact_call


def test_update_dry_run_prints_and_calls_no_slack(
    monkeypatch: pytest.MonkeyPatch,
    urlopen: Mock,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(ci_scan, "run_gh", make_update_github())
    path = tmp_path / "slack-message.json"
    path.write_text(json.dumps(make_saved_message()))

    ci_scan.run_slack_update(
        repo=REPO, token="xoxb-test", channel="C123", message_path=path, dry_run=True
    )

    urlopen.assert_not_called()
    assert "PR #18612>, ready for review" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("github_overrides", "warning"),
    [
        ({"artifacts": []}, "no saved Slack messages"),
        ({"downloads": {}}, "Could not read the Slack message saved by run 41"),
        ({"downloads": {41: "not json"}}, "Could not read the Slack message saved by run 41"),
        ({"downloads": {41: '{"version": 1}'}}, "is malformed"),
        (
            {"runs": {41: {**SCAN_RUN, "event": "pull_request"}}},
            "run 41 is not a scan",
        ),
        (
            {"runs": {41: {**SCAN_RUN, "head_repository": {"full_name": "someone/phoenix"}}}},
            "run 41 is not a scan",
        ),
        (
            {"runs": {41: {**SCAN_RUN, "path": ".github/workflows/other.yml"}}},
            "run 41 is not a scan",
        ),
    ],
)
def test_update_skips_a_missing_unreadable_or_untrusted_message_quietly(
    monkeypatch: pytest.MonkeyPatch,
    urlopen: Mock,
    capsys: pytest.CaptureFixture[str],
    github_overrides: dict[str, Any],
    warning: str,
) -> None:
    monkeypatch.setattr(ci_scan, "run_gh", make_update_github(**github_overrides))

    ci_scan.run_slack_update(
        repo=REPO, token="xoxb-test", channel="C123", message_path=None, dry_run=False
    )

    urlopen.assert_not_called()
    assert warning in capsys.readouterr().out


def test_update_skips_a_message_in_another_channel(
    monkeypatch: pytest.MonkeyPatch, urlopen: Mock, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(ci_scan, "run_gh", make_update_github())

    ci_scan.run_slack_update(
        repo=REPO, token="xoxb-test", channel="C999", message_path=None, dry_run=False
    )

    urlopen.assert_not_called()
    assert "is in another channel" in capsys.readouterr().out


def test_update_survives_a_failed_artifact_listing_and_a_failed_issue_read(
    monkeypatch: pytest.MonkeyPatch, urlopen: Mock, capsys: pytest.CaptureFixture[str]
) -> None:
    listing_fails = Mock(side_effect=subprocess.CalledProcessError(1, "gh", stderr="HTTP 403"))
    monkeypatch.setattr(ci_scan, "run_gh", listing_fails)
    ci_scan.run_slack_update(
        repo=REPO, token="xoxb-test", channel="C123", message_path=None, dry_run=False
    )
    assert "Could not list the saved Slack messages" in capsys.readouterr().out

    github = make_update_github()
    issue_view = github.__call__

    def issue_read_fails(*args: str, **kwargs: Any) -> str:
        if args[:2] == ("issue", "view"):
            raise subprocess.CalledProcessError(1, "gh", stderr="HTTP 502")
        return issue_view(*args, **kwargs)

    monkeypatch.setattr(ci_scan, "run_gh", issue_read_fails)
    ci_scan.run_slack_update(
        repo=REPO, token="xoxb-test", channel="C123", message_path=None, dry_run=False
    )
    urlopen.assert_not_called()
    assert "Could not redraw the Slack message for run 7" in capsys.readouterr().out


@pytest.mark.parametrize(
    "slack",
    [
        {
            "side_effect": lambda *args, **kwargs: slack_response(
                {"ok": False, "error": "message_not_found"}
            )
        },
        {"side_effect": ci_scan.urllib.error.URLError("timed out")},
    ],
)
def test_update_reports_a_slack_error_without_raising_or_posting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], slack: dict[str, Any]
) -> None:
    urlopen = Mock(**slack)
    monkeypatch.setattr(ci_scan.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(ci_scan, "run_gh", make_update_github())

    ci_scan.run_slack_update(
        repo=REPO, token="xoxb-test", channel="C123", message_path=None, dry_run=False
    )

    assert [call.args[0].full_url for call in urlopen.call_args_list] == [
        "https://slack.com/api/chat.update"
    ]
    assert "Slack chat.update failed" in capsys.readouterr().out


def test_update_without_slack_settings_edits_nothing(
    monkeypatch: pytest.MonkeyPatch, urlopen: Mock, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(ci_scan, "run_gh", make_update_github())

    ci_scan.run_slack_update(repo=REPO, token=None, channel=None, message_path=None, dry_run=False)

    urlopen.assert_not_called()
    assert "SLACK_BOT_TOKEN or SLACK_CHANNEL_ID is not set" in capsys.readouterr().out
