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
import yaml
from ci_scan import (
    SUITES,
    FailedJob,
    find_run_problem,
    find_tracking_issue,
    is_passed_rerun,
    mark_tracked_tests,
    parse_failed_test_ids,
    parse_infra_report,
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
        make_run(name="Playwright Tests"),
        make_run(name="Publish nightly Docker image", event="push"),
    ],
)
def test_find_run_problem_accepts_runs_that_test_main(run: dict[str, Any]) -> None:
    assert find_run_problem(run=run, repo=REPO) is None


@pytest.mark.parametrize(
    ("run", "reason"),
    [
        (make_run(name="Typescript CI", event="push"), "not"),
        (make_run(name="Playwright Tests", event="push"), "push"),
        (make_run(name="Python CI", event="pull_request"), "pull_request"),
        (make_run(name="Python CI", event="schedule"), "schedule"),
        (make_run(name="Publish nightly Docker image", event="schedule"), "schedule"),
        (
            make_run(name="Publish nightly Docker image", event="push", head_branch="version-21"),
            "version-21",
        ),
        (make_run(name="Publish Docker images", event="push"), "Publish Docker images"),
        (make_run(head_branch="version-21"), "version-21"),
        (make_run(head_repository={"full_name": "someone/phoenix"}), "fork"),
        (make_run(conclusion="success"), "success"),
        (make_run(conclusion=None), "pending"),
    ],
)
def test_find_run_problem_rejects_other_runs(run: dict[str, Any], reason: str) -> None:
    problem = find_run_problem(run=run, repo=REPO)
    assert problem is not None and reason in problem


def test_the_workflow_is_triggered_by_exactly_the_scanned_workflows() -> None:
    workflow_path = dispatch.FACTORY_DIR.parent / ".github" / "workflows" / "factory-ci-scan.yml"
    # PyYAML reads the `on` key as True.
    triggers = yaml.safe_load(workflow_path.read_text())[True]
    assert sorted(triggers["workflow_run"]["workflows"]) == sorted(SUITES)


def test_the_workflow_job_admits_exactly_each_suites_events() -> None:
    """A run of another event must not start the job: it would join the concurrency group and
    could replace a scan that is waiting its turn, only for ci_scan.py to skip it."""
    workflow_path = dispatch.FACTORY_DIR.parent / ".github" / "workflows" / "factory-ci-scan.yml"
    condition = " ".join(yaml.safe_load(workflow_path.read_text())["jobs"]["scan"]["if"].split())
    for name, suite in SUITES.items():
        events = json.dumps(list(suite.events))
        assert (
            f"(github.event.workflow_run.name == '{name}' && "
            f"contains(fromJSON('{events}'), github.event.workflow_run.event))"
        ) in condition
    assert condition.count("github.event.workflow_run.name ==") == len(SUITES)


@pytest.mark.parametrize(
    ("workflow_name", "job_name", "selected"),
    [
        ("Python All Platforms", "Unit Tests (main, windows-latest, sqlite, 3.11)", True),
        ("Python All Platforms", "Phoenix Client (main)", True),
        ("Python All Platforms", "Phoenix Client (version-cost-tracking, windows, 3.14)", False),
        ("Python All Platforms", "Unit Tests (maintenance, ubuntu-latest, sqlite, 3.15)", False),
        ("Python All Platforms", "Discover Branches", False),
        ("Python CI", "Integration Tests (3.11, sqlite, oss-4-core-runner)", True),
        ("Python CI", "Unit Tests (main, ubuntu-latest, sqlite, 3.11)", False),
        ("Playwright Tests", "e2e-test (3.15, oss-4-core-runner)", True),
        ("Playwright Tests", "Slack Notification", False),
        ("Playwright Tests", "Playwright CI Required", False),
        ("Publish nightly Docker image", "Build linux/amd64", True),
        ("Publish nightly Docker image", "Publish nonroot to Docker Hub", True),
        ("Publish nightly Docker image", "Publish debug to GHCR", True),
        ("Publish nightly Docker image", "Prepare image tags", False),
        ("Publish nightly Docker image", "Slack notification", False),
    ],
)
def test_select_failed_jobs_reads_the_suites_job_pattern(
    workflow_name: str, job_name: str, selected: bool
) -> None:
    jobs = [{"name": job_name, "conclusion": "failure"}]
    assert select_failed_jobs(workflow_name=workflow_name, jobs=jobs) == (jobs if selected else [])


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


@pytest.mark.parametrize(
    ("test_id", "body", "tracked"),
    [
        # A longer function name that starts with the failing one is another test.
        ("unit/a.py::test_x", "- Tests: `unit/a.py::test_x_y`", False),
        ("unit/a.py::test_x_y", "- Tests: `unit/a.py::test_x_y`", True),
        ("unit/a.py::test_x[sqlite]", "- Tests: `unit/a.py::test_x_y[sqlite]`", False),
        # A method is named by its class too.
        ("unit/a.py::TestA::test_b", "- Tests: `unit/a.py::TestA::test_b`", True),
        ("unit/a.py::TestA::test_b", "- Tests: `unit/a.py::TestA::test_b_c`", False),
        ("unit/a.py::TestA::test_b", "- Tests: `unit/a.py::TestA`", False),
        # The same file named from the repository root, or with Windows separators.
        ("unit/a.py::test_x", "- Tests: `tests/unit/a.py::test_x`", True),
        ("tests/unit/a.py::test_x", "- Tests: `unit/a.py::test_x`", True),
        ("unit/a.py::test_x", "- Tests: `unit\\a.py::test_x`", True),
        # A file whose name ends the same way is not the same file.
        ("unit/server/a.py::test_x", "- Tests: `unit/other_server/a.py::test_x`", False),
        ("unit/a.py::test_x", "- Tests: `unit/test_a.py::test_x`", False),
        # Several IDs in prose.
        ("unit/b.py::test_z", "Fails with unit/a.py::test_x and unit/b.py::test_z.", True),
    ],
)
def test_find_tracking_issue_matches_whole_test_ids(test_id: str, body: str, tracked: bool) -> None:
    issues = [{"number": 7, "title": "[ci] a test fails", "body": body}]
    assert (find_tracking_issue(test_id=test_id, issues=issues) == 7) is tracked


JOB_KEY = "Some Workflow / build (3.15, ubuntu-latest)"


@pytest.mark.parametrize(
    ("body", "tracked"),
    [
        (f"- Cells: `{JOB_KEY}`", True),
        ("- Cells: build (3.15, ubuntu-latest)", False),
        ("- Cells: `Some Workflow / build (3.11, ubuntu-latest)`", False),
        (None, False),
    ],
)
def test_a_job_with_a_key_is_tracked_by_an_issue_that_names_the_key(
    body: str | None, tracked: bool
) -> None:
    failed_job = FailedJob(job_id=1, name="build (3.15, ubuntu-latest)", key=JOB_KEY)
    mark_tracked_tests(
        failed_jobs=[failed_job], issues=[{"number": 7, "title": "[ci] build fails", "body": body}]
    )
    assert failed_job.is_tracked is tracked
    assert failed_job.tracked_by == ({JOB_KEY: 7} if tracked else {})


def test_the_kickoff_names_the_reference_and_the_keys_to_write() -> None:
    run = make_run(id=7, html_url="https://example.test/7", head_sha="abc")
    with_ids = FailedJob(job_id=1, name="Unit Tests (main)", test_ids=["unit/a.py::test_x"])
    arguments: dict[str, Any] = {"repo": REPO, "run": run, "open_issue_numbers": []}
    text = ci_scan.format_kickoff(failed_jobs=[with_ids], history_table="", **arguments)
    assert "reference for this workflow is `references/ci-suites.md`." in text
    assert "Job keys" not in text
    with_key = FailedJob(job_id=2, name="build", key="Python All Platforms / build")
    text = ci_scan.format_kickoff(failed_jobs=[with_key], history_table="", **arguments)
    assert "Job keys, for the Cells line of each issue" in text
    assert "- `Python All Platforms / build`" in text


def test_a_dispatched_runs_history_has_the_scheduled_runs_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Playwright Tests on main, newest first: a push run after every merge, a nightly each day,
    # and one manual dispatch.
    earlier_runs = [
        {
            "id": number,
            "event": "push" if number % 4 else "schedule",
            "conclusion": "failure",
            "head_sha": f"sha{number}",
            "created_at": (
                datetime(2026, 12, 31, 23, tzinfo=timezone.utc) - timedelta(hours=number)
            )
            .isoformat()
            .replace("+00:00", "Z"),
        }
        for number in range(40)
    ]
    earlier_runs[5]["event"] = "workflow_dispatch"

    def list_runs(*args: str, **_: Any) -> str:
        fields = dict(arg.split("=", 1) for arg in args if "=" in arg and "<" not in arg)
        runs = [
            earlier_run
            for earlier_run in earlier_runs
            if fields.get("event") in (None, earlier_run["event"])
        ]
        return json.dumps(runs[: int(fields["per_page"])])

    monkeypatch.setattr(ci_scan, "run_gh", list_runs)
    monkeypatch.setattr(
        ci_scan, "list_run_jobs", lambda run_id: [{"name": "e2e", "conclusion": "failure"}]
    )
    run = make_run(
        name="Playwright Tests",
        event="workflow_dispatch",
        workflow_id=1,
        created_at="2027-01-01T00:00:00Z",
    )

    history = ci_scan.read_job_history(repo=REPO, run=run, job_names=["e2e"])

    nightlies = [earlier_run for earlier_run in earlier_runs if earlier_run["event"] != "push"]
    assert [entry["run_id"] for entry in history] == [
        nightly["id"] for nightly in nightlies[: ci_scan.HISTORY_RUN_COUNT]
    ]
    assert [entry["event"] for entry in history][:3] == [
        "schedule",
        "schedule",
        "workflow_dispatch",
    ]
    table = ci_scan.format_history_table(history=history, job_names=["e2e"])
    assert "| 0 | schedule | 2026-12-31 | sha0 | failure |" in table


def test_a_job_without_test_ids_is_read_as_its_key_without_its_log(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    jobs = [
        {"databaseId": 11, "name": "e2e-test (3.15, oss-4-core-runner)", "conclusion": "failure"},
        {"databaseId": 12, "name": "Slack Notification", "conclusion": "failure"},
    ]
    monkeypatch.setattr(ci_scan, "list_run_jobs", lambda run_id: jobs)
    read_log = Mock(return_value="FAILED tests/unit/a.py::test_x")
    monkeypatch.setattr(ci_scan, "read_failed_job_log", read_log)

    failed_jobs = ci_scan.read_failed_jobs(run_id="7", workflow_name="Playwright Tests")

    assert failed_jobs == [
        FailedJob(
            job_id=11,
            name="e2e-test (3.15, oss-4-core-runner)",
            key="Playwright Tests / e2e-test (3.15, oss-4-core-runner)",
        )
    ]
    assert failed_jobs[0].dedup_ids == ["Playwright Tests / e2e-test (3.15, oss-4-core-runner)"]
    read_log.assert_not_called()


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


@pytest.mark.parametrize("workflow", sorted(SUITES))
def test_the_outcome_limits_the_grader_to_the_listed_jobs(workflow: str) -> None:
    failed_job = FailedJob(job_id=11, name="Integration Tests (3.11)", test_ids=["a.py::test_a"])
    text = ci_scan.format_triage_outcome(
        repo=REPO, run={"id": 7, "name": workflow}, failed_jobs=[failed_job]
    )
    assert "- 11: Integration Tests (3.11)" in text
    assert "Only the listed jobs are in scope:" in text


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

    ci_scan.post_to_slack(token="xoxb-test", channel="C123", run=SLACK_RUN, lines=["• passed."])

    assert json.loads(urlopen.call_args.args[0].data)["channel"] == "C123"
    assert "posted to Slack channel C123, message ts 1765300000.000100" in capsys.readouterr().out


def test_post_to_slack_reports_a_failed_post_on_stderr(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    urlopen = Mock(return_value=io.BytesIO(b'{"ok": false, "error": "channel_not_found"}'))
    monkeypatch.setattr(ci_scan.urllib.request, "urlopen", urlopen)

    ci_scan.post_to_slack(token="xoxb-test", channel="C123", run=SLACK_RUN, lines=["• passed."])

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


@pytest.mark.parametrize("workflow_name", ["Python All Platforms", "Playwright Tests"])
def test_rerun_once_reruns_a_nightly_on_its_first_attempt(rerun: Mock, workflow_name: str) -> None:
    run = make_run(name=workflow_name, id=7)
    note = ci_scan.rerun_once(repo=REPO, run={**run, "run_attempt": 1}, enabled=True)
    rerun.assert_called_once_with(repo=REPO, run_id="7")
    assert note.startswith("rerunning the failed jobs once")
    rerun.return_value = False
    note = ci_scan.rerun_once(repo=REPO, run=run, enabled=True)
    assert note.startswith("the rerun could not be started")


@pytest.mark.parametrize(
    ("overrides", "enabled", "note_start"),
    [
        ({"run_attempt": 2}, True, "this was attempt 2"),
        ({"run_attempt": 3}, True, "this was attempt 3"),
        ({"name": "Python CI", "event": "push"}, True, "Python CI runs are not rerun"),
        (
            {"name": "Publish nightly Docker image", "event": "push"},
            True,
            "Publish nightly Docker image runs are not rerun",
        ),
        ({}, False, "rerun the failed jobs to clear it"),
    ],
)
def test_rerun_once_never_reruns_a_later_attempt_a_push_run_or_when_disabled(
    rerun: Mock, overrides: dict[str, Any], enabled: bool, note_start: str
) -> None:
    note = ci_scan.rerun_once(repo=REPO, run=make_run(id=7, **overrides), enabled=enabled)
    rerun.assert_not_called()
    assert note.startswith(note_start)


@pytest.mark.parametrize(
    ("workflow_name", "job", "labeled"),
    [
        pytest.param(
            "Python All Platforms",
            FailedJob(job_id=11, name="Unit Tests (main)", test_ids=["unit/a.py::test_x"]),
            True,
            id="python",
        ),
        pytest.param(
            "Playwright Tests",
            FailedJob(job_id=11, name="e2e-test", key="Playwright Tests / e2e-test"),
            False,
            id="playwright",
        ),
        pytest.param(
            "Publish nightly Docker image",
            FailedJob(
                job_id=11,
                name="Build linux/amd64",
                key="Publish nightly Docker image / Build linux/amd64",
            ),
            False,
            id="docker",
        ),
    ],
)
def test_main_labels_new_issues_factory_only_for_a_suite_that_dispatches(
    monkeypatch: pytest.MonkeyPatch, workflow_name: str, job: FailedJob, labeled: bool
) -> None:
    """Playwright and Docker publish issues must not reach a lane, since none can run them."""
    run = make_run(name=workflow_name, id=7, html_url="https://example.test/7", head_sha="abc")
    # Filed during the session, which starts at the real time.
    new_issue = {
        **make_issue(301, "2999-01-01T00:00:00Z", "ci-deterministic"),
        "updatedAt": "2999-01-01T00:00:00Z",
        "title": "[ci] it fails",
        "url": "https://example.test/issues/301",
    }
    monkeypatch.setattr("sys.argv", ["ci_scan.py", "--repo", REPO, "--run-id", "7"])
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(ci_scan, "read_run", lambda **_: run)
    monkeypatch.setattr(ci_scan, "read_failed_jobs", lambda **_: [job])
    monkeypatch.setattr(ci_scan, "list_ci_failure_issues", Mock(side_effect=[[], [new_issue]]))
    monkeypatch.setattr(ci_scan, "read_job_history", lambda **_: [])
    monkeypatch.setattr(ci_scan.anthropic, "Anthropic", Mock())
    monkeypatch.setattr(ci_scan, "create_app_token", Mock())
    monkeypatch.setattr(ci_scan, "start_triage_session", Mock(return_value="session-test"))
    monkeypatch.setattr(ci_scan, "format_session_link", lambda **_: "session-test")
    session = Mock(outcome_evaluations=[])
    idle_event = Mock(processed_at="2999-01-01T01:00:00Z")
    idle_event.stop_reason.type = "end_turn"
    monkeypatch.setattr(ci_scan, "wait_for_session", Mock(return_value=(session, idle_event)))
    monkeypatch.setattr(ci_scan, "format_cost", lambda **_: "$1.00")
    monkeypatch.setattr(ci_scan, "read_completion_text", lambda **_: "")
    github = Mock(return_value="")
    monkeypatch.setattr(ci_scan, "run_gh", github)

    ci_scan.main()

    label_calls = [call.args for call in github.call_args_list if "--add-label" in call.args]
    assert label_calls == (
        [("issue", "edit", "301", "--repo", REPO, "--add-label", dispatch.FACTORY_LABEL)]
        if labeled
        else []
    )
