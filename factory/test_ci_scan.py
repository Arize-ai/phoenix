# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "anthropic==1.12.1",
#     "PyJWT[crypto]==2.15.1",
#     "pytest==9.0.2",
# ]
# ///
"""Tests for ci_scan.py's pure functions. Run with `uv run --script factory/test_ci_scan.py`."""

import os
import sys
from datetime import datetime, timezone
from typing import Any

import pytest
from ci_scan import (
    FailedJob,
    find_run_problem,
    find_tracking_issue,
    mark_tracked_tests,
    parse_failed_test_ids,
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
        "labels": [{"name": label} for label in ("bug", "ci-failure", *labels)],
    }


def test_select_dispatches_takes_new_test_failures_oldest_first_up_to_the_limit() -> None:
    issues = [
        make_issue(5, "2026-11-18T20:05:00Z", "ci-deterministic"),
        make_issue(1, "2026-11-01T00:00:00Z", "ci-deterministic"),  # filed before the session
        make_issue(2, "2026-11-18T20:01:00Z", "ci-deterministic"),
        make_issue(3, "2026-11-18T20:02:00Z", "ci-intermittent"),
        make_issue(4, "2026-11-18T20:03:00Z", "ci-infra"),
        make_issue(6, "2026-11-18T20:04:00Z", "ci-deterministic", "factory"),
        make_issue(7, "2026-11-18T20:06:00Z", "ci-deterministic"),
        make_issue(8, "2026-11-18T20:07:00Z", "ci-deterministic"),
    ]
    selected = select_dispatches(issues=issues, session_start=SESSION_START, limit=3)
    # Infrastructure (4) and an issue already labeled factory (6) are never dispatched.
    assert [issue["number"] for issue in selected] == [2, 3, 5]


if __name__ == "__main__":
    # The repository's pytest settings are for its own suites; run these with none.
    sys.exit(
        pytest.main([__file__, "-q", "-c", os.devnull, "--rootdir", os.path.dirname(__file__)])
    )
