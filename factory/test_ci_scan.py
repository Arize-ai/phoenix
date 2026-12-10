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


def test_post_to_slack_warns_on_a_failed_post(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    urlopen = Mock(return_value=io.BytesIO(b'{"ok": false, "error": "channel_not_found"}'))
    monkeypatch.setattr(ci_scan.urllib.request, "urlopen", urlopen)

    ts = ci_scan.post_to_slack(
        token="xoxb-test", channel="C123", run=SLACK_RUN, lines=["• passed."]
    )

    assert ts is None
    out = capsys.readouterr().out
    assert "::warning::Slack chat.postMessage failed: channel_not_found" in out
    assert "posted to Slack" not in out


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


def make_filed_issue(number: int, *labels: str) -> dict[str, Any]:
    return {
        "number": number,
        "url": f"https://github.com/Arize-ai/phoenix/issues/{number}",
        "title": f"test_{number} fails on <Windows>",
        "labels": [{"name": name} for name in ("ci-failure", "ci-deterministic", *labels)],
    }


def make_pr(number: int, state: str = "OPEN", **overrides: Any) -> dict[str, Any]:
    pr = {
        "number": number,
        "url": f"https://github.com/Arize-ai/phoenix/pull/{number}",
        "state": state,
        "isDraft": False,
        "isCrossRepository": False,
    }
    return {**pr, **overrides}


def make_saved_message(**overrides: Any) -> dict[str, Any]:
    message = {
        "channel": "C123",
        "ts": "1765300000.000100",
        "run": SLACK_RUN,
        "issues": [1, 2],
        "dispatched": [1],
        "extra_lines": ["• rerunning the failed jobs once."],
    }
    return {**message, **overrides}


SCAN_RUN = {
    "path": ".github/workflows/factory-ci-scan.yml",
    "event": "workflow_run",
    "head_repository": {"full_name": REPO},
}


class FakeGitHub:
    """Answers an update's gh calls from canned issues, factory PRs, runs and artifacts."""

    def __init__(self, **state: Any) -> None:
        self.issues: dict[int, dict[str, Any]] = state.get("issues", {})
        self.prs: dict[int, list[dict[str, Any]]] = state.get("prs", {})
        self.runs: dict[int, dict[str, Any]] = state.get("runs", {41: SCAN_RUN})
        # Run ID -> the saved file's text, or None when the download fails.
        self.saved: dict[int, str | None] = state.get(
            "saved", {41: json.dumps([make_saved_message()])}
        )
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, *args: str, **kwargs: Any) -> str:
        self.calls.append(args)
        if args[:2] == ("issue", "view"):
            return json.dumps(self.issues[int(args[2])])
        if args[:2] == ("pr", "list"):
            number = int(args[args.index("--head") + 1].removeprefix("factory/issue-"))
            return json.dumps(self.prs.get(number, []))
        if args[:2] == ("run", "download"):
            if (text := self.saved[int(args[2])]) is None:
                raise subprocess.CalledProcessError(1, "gh", stderr="no artifact matches")
            (Path(args[args.index("--dir") + 1]) / ci_scan.SLACK_MESSAGE_FILE_NAME).write_text(text)
            return ""
        path = next(arg for arg in args if arg.startswith("repos/"))
        if "/actions/artifacts?" in path:
            return json.dumps(list(self.saved))
        return json.dumps(self.runs[int(path.rsplit("/", 1)[1])])


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    github = FakeGitHub(
        issues={1: make_filed_issue(1, "factory"), 2: make_filed_issue(2)},
        prs={1: [make_pr(11, isDraft=True)]},
    )
    monkeypatch.setattr(ci_scan, "run_gh", github)
    return github


def slack_ok(*args: Any, **kwargs: Any) -> io.BytesIO:
    return io.BytesIO(b'{"ok": true, "ts": "1765300000.000100"}')


@pytest.fixture
def urlopen(monkeypatch: pytest.MonkeyPatch) -> Mock:
    urlopen = Mock(side_effect=slack_ok)
    monkeypatch.setattr(ci_scan.urllib.request, "urlopen", urlopen)
    return urlopen


def sent(urlopen: Mock) -> list[tuple[str, dict[str, Any]]]:
    return [
        (call.args[0].full_url.rsplit("/", 1)[1], json.loads(call.args[0].data))
        for call in urlopen.call_args_list
    ]


def post(path: Path | None, *, new_issues: list[dict[str, Any]], extra: list[str]) -> None:
    ci_scan.post_scan_message(
        token="xoxb-test",
        channel="C123",
        run={**SLACK_RUN, "event": "schedule"},
        new_issues=new_issues,
        dispatch_numbers={1},
        extra_lines=extra,
        save_path=path,
    )


def test_the_scan_posts_and_saves_its_issues_and_other_lines(urlopen: Mock, tmp_path: Path) -> None:
    path = tmp_path / "slack" / "slack-message.json"

    post(
        path,
        new_issues=[make_filed_issue(1), make_filed_issue(2)],
        extra=["• rerunning the failed jobs once."],
    )

    [(method, payload)] = sent(urlopen)
    assert method == "chat.postMessage"
    assert payload["text"].splitlines()[1:] == [
        "• filed <https://github.com/Arize-ai/phoenix/issues/1|#1> "
        "test_1 fails on &lt;Windows&gt; (deterministic) → session running",
        "• filed <https://github.com/Arize-ai/phoenix/issues/2|#2> "
        "test_2 fails on &lt;Windows&gt; (deterministic) → not dispatched",
        "• rerunning the failed jobs once.",
    ]
    assert json.loads(path.read_text()) == [make_saved_message()]


def test_a_rerun_of_the_scan_adds_its_message_to_the_earlier_ones(
    urlopen: Mock, tmp_path: Path
) -> None:
    path = tmp_path / "slack-message.json"
    path.write_text(json.dumps([make_saved_message(ts="1.1")]))

    post(path, new_issues=[make_filed_issue(1)], extra=[])

    assert [message["ts"] for message in json.loads(path.read_text())] == [
        "1.1",
        "1765300000.000100",
    ]


def test_the_scan_saves_nothing_without_issues_a_ts_or_a_path(
    monkeypatch: pytest.MonkeyPatch, urlopen: Mock, tmp_path: Path
) -> None:
    path = tmp_path / "slack-message.json"
    post(path, new_issues=[], extra=["• infrastructure, no issue: a job."])
    post(None, new_issues=[make_filed_issue(1)], extra=[])
    urlopen.side_effect = lambda *args, **kwargs: io.BytesIO(b'{"ok": false}')
    post(path, new_issues=[make_filed_issue(1)], extra=[])

    assert urlopen.call_count == 3
    assert not path.exists()


@pytest.mark.parametrize(
    ("pr", "session_running", "dispatched", "state"),
    [
        (None, True, True, "session running"),
        (None, False, True, "no PR"),
        (None, False, False, "not dispatched"),
        (make_pr(11, isDraft=True), True, True, "PR #11>, session running"),
        (make_pr(11, isDraft=True), False, True, "PR #11>, draft, needs a human"),
        (make_pr(11), False, True, "PR #11>, ready for review"),
        (make_pr(11, "MERGED"), True, True, "PR #11>, merged"),
        (make_pr(11, "CLOSED"), False, True, "PR #11>, closed without merging"),
    ],
)
def test_format_pr_state(
    pr: dict[str, Any] | None, session_running: bool, dispatched: bool, state: str
) -> None:
    text = ci_scan.format_pr_state(pr=pr, session_running=session_running, dispatched=dispatched)
    assert text.endswith(state)


@pytest.mark.parametrize(
    ("prs", "number"),
    [
        ([make_pr(10, "CLOSED"), make_pr(11, "MERGED"), make_pr(12)], 12),
        ([make_pr(10, "CLOSED"), make_pr(11, "MERGED")], 11),
        ([make_pr(10, "CLOSED")], 10),
        ([make_pr(12, isCrossRepository=True)], None),
    ],
)
def test_find_issue_pr_prefers_open_then_merged_and_ignores_forks(
    monkeypatch: pytest.MonkeyPatch, prs: list[dict[str, Any]], number: int | None
) -> None:
    monkeypatch.setattr(ci_scan, "run_gh", FakeGitHub(prs={1: prs}))
    pr = ci_scan.find_issue_pr(repo=REPO, issue_number=1)
    assert (pr and pr["number"]) == number


def test_render_reads_each_issue_from_github_and_keeps_the_other_lines(
    github: FakeGitHub,
) -> None:
    github.issues[2]["title"] = "retitled"

    lines = ci_scan.render_slack_message(repo=REPO, message=make_saved_message()).splitlines()

    assert lines[1:] == [
        "• filed <https://github.com/Arize-ai/phoenix/issues/1|#1> test_1 fails on &lt;Windows&gt; "
        "(deterministic) → <https://github.com/Arize-ai/phoenix/pull/11|PR #11>, session running",
        "• filed <https://github.com/Arize-ai/phoenix/issues/2|#2> retitled (deterministic) "
        "→ not dispatched",
        "• rerunning the failed jobs once.",
    ]


def update(issue_number: int | None = 1, **overrides: Any) -> None:
    arguments: dict[str, Any] = {
        "repo": REPO,
        "token": "xoxb-test",
        "channel": "C123",
        "issue_number": issue_number,
        "dry_run": False,
    }
    ci_scan.run_slack_update(**{**arguments, **overrides})


def test_update_edits_the_saved_message_with_chat_update(github: FakeGitHub, urlopen: Mock) -> None:
    update()

    [(method, payload)] = sent(urlopen)
    assert method == "chat.update"
    assert (payload["channel"], payload["ts"]) == ("C123", "1765300000.000100")
    assert "PR #11>, session running" in payload["text"]


def test_update_redraws_only_messages_that_list_the_issue(
    github: FakeGitHub, urlopen: Mock
) -> None:
    github.saved[42] = json.dumps([make_saved_message(ts="2.2", issues=[3])])
    github.runs[42] = SCAN_RUN

    update(issue_number=2)
    update(issue_number=99)

    assert [payload["ts"] for _, payload in sent(urlopen)] == ["1765300000.000100"]


def test_update_edits_again_when_the_state_changes_while_it_edits(
    github: FakeGitHub, urlopen: Mock
) -> None:
    def merge_after_first_edit(*args: Any, **kwargs: Any) -> io.BytesIO:
        github.prs[1] = [make_pr(11, "MERGED")]
        return slack_ok()

    urlopen.side_effect = merge_after_first_edit

    update()

    texts = [payload["text"] for _, payload in sent(urlopen)]
    assert len(texts) == 2
    assert "PR #11>, session running" in texts[0]
    assert "PR #11>, merged" in texts[1]


def test_update_dry_run_prints_and_needs_no_slack(
    github: FakeGitHub, urlopen: Mock, capsys: pytest.CaptureFixture[str]
) -> None:
    update(token=None, channel=None, dry_run=True)

    urlopen.assert_not_called()
    assert "PR #11>, session running" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("change", "warning"),
    [
        (lambda github: github.saved.update({41: None}), "Could not read the Slack messages"),
        (lambda github: github.saved.update({41: "not json"}), "Could not read the Slack messages"),
        (
            lambda github: github.runs.update({41: {**SCAN_RUN, "event": "pull_request"}}),
            "it is not a scan run",
        ),
        (
            lambda github: github.runs.update(
                {41: {**SCAN_RUN, "head_repository": {"full_name": "someone/phoenix"}}}
            ),
            "it is not a scan run",
        ),
        (
            lambda github: github.saved.update(
                {41: json.dumps([make_saved_message(channel="C9")])}
            ),
            "is in another channel",
        ),
        (lambda github: github.issues.pop(2), "Could not redraw the Slack message for run 7"),
    ],
)
def test_update_warns_and_passes_on_a_problem_with_one_message(
    github: FakeGitHub,
    urlopen: Mock,
    capsys: pytest.CaptureFixture[str],
    change: Any,
    warning: str,
) -> None:
    change(github)

    update()

    urlopen.assert_not_called()
    assert warning in capsys.readouterr().out


def test_update_fails_without_slack_settings_before_reading_github(
    github: FakeGitHub, urlopen: Mock
) -> None:
    with pytest.raises(SystemExit, match="SLACK_BOT_TOKEN and SLACK_CHANNEL_ID"):
        update(channel=None)
    assert github.calls == []


def test_update_fails_when_the_artifacts_cannot_be_listed(
    monkeypatch: pytest.MonkeyPatch, urlopen: Mock
) -> None:
    error = subprocess.CalledProcessError(1, "gh", stderr="HTTP 403")
    monkeypatch.setattr(ci_scan, "run_gh", Mock(side_effect=error))
    with pytest.raises(SystemExit, match="Could not list the saved Slack messages"):
        update()


@pytest.mark.parametrize(
    "slack_error",
    [
        lambda *args, **kwargs: io.BytesIO(b'{"ok": false, "error": "missing_scope"}'),
        ci_scan.urllib.error.URLError("timed out"),
    ],
)
def test_update_fails_when_slack_refuses_every_edit_and_never_posts(
    github: FakeGitHub, urlopen: Mock, slack_error: Any
) -> None:
    urlopen.side_effect = slack_error
    with pytest.raises(SystemExit, match="refused every chat.update"):
        update()
    assert [method for method, _ in sent(urlopen)] == ["chat.update"]
