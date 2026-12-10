# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "anthropic==1.12.1",
#     "PyJWT[crypto]==2.15.1",
# ]
# ///
"""Triage a failed Python CI run on main into `ci-failure` issues.

Factory CI Scan runs this when the Python All Platforms nightly or a push-to-main Python CI
run fails. It keeps the failed jobs that test `main` (the nightly's `version-*` cells are
left to their branch's PR), reads their failing test IDs to skip what an open `ci-failure`
issue already covers, and, if anything is left, starts one `ci-triage` session. The agent
reads the logs itself and files or updates one issue per cause with a classification
label; a job that failed on infrastructure gets none. This script then labels the new
issues `factory` as the GitHub App, which starts the bug or ci lane, and posts what was filed,
and which jobs failed on infrastructure, to Slack.

When a job failed on infrastructure, a GitHub outage or a lost runner, say, the fix is to
run it again, so on the first attempt of a nightly run this script reruns the run's failed
jobs once. When a rerun passes, Factory CI Scan runs this again and it posts that to Slack
and stops.

The Slack message is kept current as the factory works on the issues it lists: the scan saves
what it takes to find and redraw the message, and `--update-slack` (run by Factory CI Scan
Slack when a factory PR opens or closes, or a dispatch ends) redraws each issue's line from
GitHub with its PR and where it stands, and edits the message in place.

The session's token can read Actions and write issues and nothing else, and lives in its own
vault. The `factory` label is added with a separate token that no session sees.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import anthropic
from dispatch import (
    CI_MCP_SERVER_URLS,
    ENVIRONMENT_LOCK_KEY,
    FACTORY_DIR,
    FACTORY_LABEL,
    LOCK_FILE_PATH,
    create_app_token,
    format_cost,
    format_session_link,
    list_run_jobs,
    read_completion_text,
    read_failed_job_log,
    read_lock_id,
    run_gh,
    wait_for_session,
)
from log_scan import escape_slack, parse_timestamp, write_step_summary

ALL_PLATFORMS_WORKFLOW = "Python All Platforms"
PYTHON_CI_WORKFLOW = "Python CI"
# The events whose runs test main: the nightly's schedule (or a maintainer's dispatch of it),
# and a push to main for Python CI. A pull request's run never qualifies.
SCANNED_EVENTS = {
    ALL_PLATFORMS_WORKFLOW: {"schedule", "workflow_dispatch"},
    PYTHON_CI_WORKFLOW: {"push"},
}
SCANNED_BRANCH = "main"
# The only Python CI jobs the scan triages. Unit tests run on pull requests only; other jobs
# (Phoenix Client, Evals, OTel, Doctests) run on a push when their paths change, unscanned.
PYTHON_CI_JOB_PREFIX = "Integration Tests"
FAILED_CONCLUSIONS = {"failure", "timed_out"}

CI_FAILURE_LABEL = "ci-failure"
DETERMINISTIC_LABEL = "ci-deterministic"
INTERMITTENT_LABEL = "ci-intermittent"
# New issues with these labels get the `factory` label. dispatch.py sends a deterministic break
# to the bug lane, which can reproduce it, and an intermittent one to the ci lane. An
# infrastructure failure has no code to fix, so the agent files nothing for it.
CLASSIFICATION_LABELS = (DETERMINISTIC_LABEL, INTERMITTENT_LABEL)
# Each dispatch can spend up to dispatch.py's --budget-cents, so cap them per scanned run.
MAX_DISPATCHES = 3
# Earlier runs of the same workflow whose result for each failed job goes in the kickoff.
HISTORY_RUN_COUNT = 10

AGENT_LOCK_KEY = "./agents/ci-triage.md"
# The triage session's own vault. The ci lane's vault holds a token that can push, and a vault
# holds one token, so the two can't share.
VAULT_LOCK_KEY = "./vaults/ci-triage-github.yaml"
# The agent reads untrusted job logs, so its token can file and comment on issues and read the
# rest: runs and logs, the commits and pull requests behind a regression, and the mounted repo.
SESSION_PERMISSIONS = {
    "actions": "read",
    "contents": "read",
    "issues": "write",
    "pull_requests": "read",
}
# The token this script labels issues `factory` with. It is never written to a vault.
LABELING_PERMISSIONS = {"issues": "write"}
RUBRIC_PATH = FACTORY_DIR / "rubrics" / "ci-triage.md"
# The grader reads this description and the rubric, but not the kickoff, the transcript or
# the final message, so the jobs the session was given are listed here too.
TRIAGE_OUTCOME = (
    "{workflow} run {run_id} in {repo} has been triaged. The session was given these failed "
    "jobs (job ID, name):\n{jobs}{tracked}\n\n"
    "Every failing test or failed check in the listed jobs, except an infrastructure failure, "
    "is covered by exactly one open issue labeled {ci_failure_label} and one of "
    "{classification_labels}: an existing issue for the same cause, commented on only with "
    "something new, or a new issue per cause that names its tests, the listed cells they failed "
    "in, and the evidence for its classification. Infrastructure failures get no issue or "
    "comment.\n\n"
    "Only the listed jobs are in scope ({scope}): no issue's Cells names another job, and no "
    "comment is about one, even when the same test failed there."
)
TRIAGE_SCOPE = {
    ALL_PLATFORMS_WORKFLOW: f"the nightly's `version-*` cells test other branches, not "
    f"`{SCANNED_BRANCH}`",
    PYTHON_CI_WORKFLOW: f"only Python CI's `{PYTHON_CI_JOB_PREFIX}` jobs are triaged",
}

# The line of the agent's final message that lists the jobs that failed on infrastructure,
# which get no issue: `CI_TRIAGE_INFRA=[{"job_id": 123, "cause": "..."}]`.
INFRA_REPORT_PREFIX = "CI_TRIAGE_INFRA="
MAX_INFRA_CAUSE_LENGTH = 200

# The scan saves its Slack message's channel, ts, run, issues and other lines in a workflow
# artifact of this name, and an update finds the saved messages by it. The artifact's
# retention in factory-ci-scan.yml is how long a message keeps being updated.
SLACK_MESSAGE_ARTIFACT = "factory-ci-scan-slack-message"
SLACK_MESSAGE_FILE_NAME = "slack-message.json"
SLACK_MESSAGE_VERSION = 1
# An update redraws at most this many saved messages, newest first.
MAX_SLACK_MESSAGES = 20
SLACK_TS_PATTERN = re.compile(r"^\d+\.\d+$")
# Only a Factory CI Scan run of this repository's code can save a message an update trusts: a
# fork's pull request run could upload an artifact with the same name.
SCAN_WORKFLOW_PATH = ".github/workflows/factory-ci-scan.yml"
SCAN_WORKFLOW_EVENTS = {"workflow_run", "workflow_dispatch"}
# dispatch.py's sessions push to this branch, and find_factory_pr looks the PR up by it.
FACTORY_PR_BRANCH = "factory/issue-{number}"

# `Unit Tests (main, windows-latest, sqlite, 3.11)`: the nightly names every matrix job after
# its cell, with the branch under test first.
MATRIX_JOB_NAME_PATTERN = re.compile(r"^(?P<suite>[^()]+?) \((?P<cell>[^()]*)\)$")
# A pytest `-ra` summary line, such as
# `FAILED unit/server/test_retention.py::test_max_count_rule[postgresql-True] - assert ...`.
# Windows separates the path with backslashes.
FAILED_TEST_PATTERN = re.compile(
    r"(?:^|\s)(?:FAILED|ERROR) ((?:[\w.\-]+[/\\])*[\w.\-]+\.py::[\w.\-:]+(?:\[[^\]\s]*\])?)"
)


@dataclass
class FailedJob:
    """A failed job the scan considers, with the tests its log names and who tracks them."""

    job_id: int
    name: str
    test_ids: list[str] = field(default_factory=list)
    log_available: bool = True
    # Test ID -> number of the open ci-failure issue that names it.
    tracked_by: dict[str, int] = field(default_factory=dict)

    @property
    def untracked_test_ids(self) -> list[str]:
        return [test_id for test_id in self.test_ids if test_id not in self.tracked_by]

    @property
    def is_tracked(self) -> bool:
        """True when the log names failing tests and an open issue covers every one."""
        return bool(self.test_ids) and not self.untracked_test_ids


def find_run_problem(
    *, run: dict[str, Any], repo: str, conclusion: str = "failure"
) -> Optional[str]:
    """Return why the run is not one the scan handles, or None if it is.

    The scan triages failed runs; pass `conclusion="success"` to ask about a passed one.
    """
    workflow_name = run.get("name")
    if workflow_name not in SCANNED_EVENTS:
        return f"it is a {workflow_name!r} run, not {' or '.join(map(repr, SCANNED_EVENTS))}"
    if (run.get("head_repository") or {}).get("full_name") != repo:
        return "it ran on a fork's code"
    if run.get("event") not in SCANNED_EVENTS[workflow_name]:
        return f"it was triggered by {run.get('event')}"
    if run.get("head_branch") != SCANNED_BRANCH:
        return f"it ran on {run.get('head_branch')}, not {SCANNED_BRANCH}"
    if run.get("conclusion") != conclusion:
        return f"its conclusion is {run.get('conclusion') or 'pending'}, not {conclusion}"
    return None


def is_passed_rerun(*, run: dict[str, Any], repo: str) -> bool:
    """True when a run the scan handles passed on a second or later attempt."""
    return (
        run.get("run_attempt", 1) > 1
        and find_run_problem(run=run, repo=repo, conclusion="success") is None
    )


def rerun_failed_jobs(*, repo: str, run_id: str) -> bool:
    """Start a new attempt of the run with only its failed jobs; False if GitHub refused."""
    try:
        run_gh("run", "rerun", run_id, "--repo", repo, "--failed")
    except subprocess.CalledProcessError as error:
        print(f"::warning::Could not rerun the failed jobs of run {run_id}: {error.stderr}")
        return False
    return True


def read_matrix_branch(job_name: str) -> Optional[str]:
    """Return the branch a nightly matrix job tested, from the first value in its name."""
    if not (match := MATRIX_JOB_NAME_PATTERN.match(job_name)):
        return None
    return match.group("cell").split(",")[0].strip()


def select_failed_jobs(*, workflow_name: str, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the failed jobs that test main: the nightly's `main` cells, or Python CI's
    integration tests. The nightly's `version-*` cells, its branch discovery and its Slack
    job are left out, and so is every Python CI job but the integration tests."""
    failed_jobs = [job for job in jobs if job.get("conclusion") in FAILED_CONCLUSIONS]
    if workflow_name == ALL_PLATFORMS_WORKFLOW:
        return [job for job in failed_jobs if read_matrix_branch(job["name"]) == SCANNED_BRANCH]
    if workflow_name == PYTHON_CI_WORKFLOW:
        return [job for job in failed_jobs if job["name"].startswith(PYTHON_CI_JOB_PREFIX)]
    return []


def parse_failed_test_ids(log_text: str) -> list[str]:
    """Return the test IDs a pytest log reports as FAILED or ERROR, in order, without repeats.

    Paths use `/` on every platform, so a test that fails on Windows and Linux has one ID.
    """
    test_ids: dict[str, None] = {}
    for line in log_text.splitlines():
        for match in FAILED_TEST_PATTERN.finditer(line):
            path, separator, rest = match.group(1).partition("::")
            test_ids[path.replace("\\", "/") + separator + rest] = None
    return list(test_ids)


def strip_parameters(test_id: str) -> str:
    """`a.py::test_x[postgresql-True]` -> `a.py::test_x`: every parameter shares an issue."""
    return test_id.split("[", 1)[0]


def find_tracking_issue(*, test_id: str, issues: list[dict[str, Any]]) -> Optional[int]:
    """Return the oldest open issue whose title or body names the test, ignoring parameters."""
    test_function = strip_parameters(test_id)
    for issue in sorted(issues, key=lambda issue: issue["number"]):
        if test_function in issue["title"] or test_function in (issue.get("body") or ""):
            return int(issue["number"])
    return None


def mark_tracked_tests(*, failed_jobs: list[FailedJob], issues: list[dict[str, Any]]) -> None:
    for failed_job in failed_jobs:
        for test_id in failed_job.test_ids:
            if (issue_number := find_tracking_issue(test_id=test_id, issues=issues)) is not None:
                failed_job.tracked_by[test_id] = issue_number


def select_dispatches(
    *, issues: list[dict[str, Any]], session_start: datetime, limit: int = MAX_DISPATCHES
) -> list[dict[str, Any]]:
    """Pick the issues the session filed that a lane should work on, oldest first, up to limit.

    Only new issues: an issue the session commented on was already filed, and was or wasn't
    dispatched then. Only classified ones, and never one that already has the factory label.
    """
    dispatchable = []
    for issue in sorted(issues, key=lambda issue: issue["createdAt"]):
        label_names = {label["name"] for label in issue["labels"]}
        if parse_timestamp(issue["createdAt"]) < session_start:
            continue
        if FACTORY_LABEL in label_names or not label_names & set(CLASSIFICATION_LABELS):
            continue
        dispatchable.append(issue)
    return dispatchable[:limit]


def read_run(*, repo: str, run_id: str) -> dict[str, Any]:
    run: dict[str, Any] = json.loads(run_gh("api", f"repos/{repo}/actions/runs/{run_id}"))
    return run


def list_ci_failure_issues(*, repo: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = json.loads(
        run_gh(
            "issue",
            "list",
            "--repo",
            repo,
            "--label",
            CI_FAILURE_LABEL,
            "--state",
            "open",
            "--limit",
            "200",
            "--json",
            "number,title,body,url,labels,createdAt,updatedAt",
        )
    )
    return issues


def read_failed_jobs(*, run_id: str, workflow_name: str) -> list[FailedJob]:
    failed_jobs = []
    for job in select_failed_jobs(workflow_name=workflow_name, jobs=list_run_jobs(run_id=run_id)):
        job_log = read_failed_job_log(job_id=job["databaseId"])
        failed_jobs.append(
            FailedJob(
                job_id=job["databaseId"],
                name=job["name"],
                test_ids=parse_failed_test_ids(job_log) if job_log is not None else [],
                log_available=job_log is not None,
            )
        )
    return failed_jobs


def read_job_history(
    *, repo: str, run: dict[str, Any], job_names: list[str]
) -> list[dict[str, Any]]:
    """Return the conclusion of each named job in the runs of the same workflow before this one.

    Gives the agent the shape of the failure (new today, red for a week, or on and off)
    without reading a log. Newest first; a job a run didn't have is reported as absent.
    """
    earlier_runs = json.loads(
        run_gh(
            "api",
            "--method",
            "GET",
            f"repos/{repo}/actions/workflows/{run['workflow_id']}/runs",
            "-f",
            f"branch={SCANNED_BRANCH}",
            "-f",
            f"event={run['event']}",
            "-f",
            f"created=<{run['created_at']}",
            "-f",
            f"per_page={HISTORY_RUN_COUNT}",
            "--jq",
            "[.workflow_runs[] | {id, conclusion, head_sha, created_at}]",
        )
    )
    history = []
    for earlier_run in earlier_runs:
        conclusions = {
            job["name"]: job["conclusion"] for job in list_run_jobs(run_id=str(earlier_run["id"]))
        }
        history.append(
            {
                "run_id": earlier_run["id"],
                "created_at": earlier_run["created_at"],
                "head_sha": earlier_run["head_sha"],
                "conclusions": {name: conclusions.get(name, "absent") for name in job_names},
            }
        )
    return history


def format_history_table(*, history: list[dict[str, Any]], job_names: list[str]) -> str:
    if not history:
        return "(no earlier runs)"
    header = "| Run | Date | Commit | " + " | ".join(job_names) + " |"
    divider = "|---" * (len(job_names) + 3) + "|"
    rows = [
        f"| {entry['run_id']} | {entry['created_at'][:10]} | {entry['head_sha'][:10]} | "
        + " | ".join(entry["conclusions"][name] or "pending" for name in job_names)
        + " |"
        for entry in history
    ]
    return "\n".join([header, divider, *rows])


def format_kickoff(
    *,
    repo: str,
    run: dict[str, Any],
    failed_jobs: list[FailedJob],
    open_issue_numbers: list[int],
    history_table: str,
) -> str:
    """Write the session's first message from values GitHub and the workflow file set.

    No log text goes in: the agent reads the logs itself, as untrusted output.
    """
    to_triage = [failed_job for failed_job in failed_jobs if not failed_job.is_tracked]
    tracked = [failed_job for failed_job in failed_jobs if failed_job.is_tracked]
    lines = [
        f"Triage the failed jobs of {run['name']} run {run['id']} in {repo} "
        f"({run['html_url']}), attempt {run.get('run_attempt', 1)}, triggered by "
        f"{run['event']} on {run['head_branch']} at commit {run['head_sha']}.",
        "",
        "Jobs to triage (job ID, name):",
        *(f"- {failed_job.job_id}: {failed_job.name}" for failed_job in to_triage),
    ]
    if tracked:
        lines += [
            "",
            "These jobs also failed, but every failing test their logs name is already tracked "
            "by an open ci-failure issue, so leave them alone:",
            *(format_job_line(failed_job) for failed_job in tracked),
        ]
    partly_tracked = [failed_job for failed_job in to_triage if failed_job.tracked_by]
    if partly_tracked:
        lines += [
            "",
            "Some failing tests in the jobs to triage are already tracked by open issues: "
            + ", ".join(
                sorted(
                    {f"#{number}" for job in partly_tracked for number in job.tracked_by.values()}
                )
            )
            + ". Comment on those only with something new.",
        ]
    lines += [
        "",
        "Open ci-failure issues: "
        + (", ".join(f"#{number}" for number in open_issue_numbers) or "none")
        + ".",
        "",
        f"How each of these jobs ended in the {HISTORY_RUN_COUNT} earlier {run['event']} runs "
        f"of {run['name']} on {run['head_branch']}, newest first:",
        "",
        history_table,
    ]
    return "\n".join(lines)


def format_job_line(failed_job: FailedJob) -> str:
    """`- 123: Unit Tests (main, ...)`, with the issues that track it when every test is."""
    line = f"- {failed_job.job_id}: {failed_job.name}"
    if failed_job.is_tracked:
        numbers = sorted(set(failed_job.tracked_by.values()))
        line += " (tracked by " + ", ".join(f"#{number}" for number in numbers) + ")"
    return line


def format_triage_outcome(*, repo: str, run: dict[str, Any], failed_jobs: list[FailedJob]) -> str:
    """Write the outcome description: the task as the grader sees it, with the jobs to triage
    and the jobs to leave alone, since the grader doesn't see the kickoff."""
    to_triage = [failed_job for failed_job in failed_jobs if not failed_job.is_tracked]
    tracked = [failed_job for failed_job in failed_jobs if failed_job.is_tracked]
    tracked_text = ""
    if tracked:
        tracked_text = (
            "\n\nThese jobs also failed, but open issues already track every failing test in "
            "them, so the session was told to leave them alone:\n"
            + "\n".join(format_job_line(failed_job) for failed_job in tracked)
        )
    return TRIAGE_OUTCOME.format(
        workflow=run["name"],
        run_id=run["id"],
        repo=repo,
        jobs="\n".join(format_job_line(failed_job) for failed_job in to_triage),
        tracked=tracked_text,
        ci_failure_label=CI_FAILURE_LABEL,
        classification_labels=", ".join(CLASSIFICATION_LABELS),
        scope=TRIAGE_SCOPE[run["name"]],
    )


def start_triage_session(
    *,
    client: anthropic.Anthropic,
    repo: str,
    run: dict[str, Any],
    github_token: str,
    kickoff_text: str,
    outcome_text: str,
    budget_cents: int,
) -> str:
    lock = json.loads(LOCK_FILE_PATH.read_text())
    session = client.beta.sessions.create(
        agent=read_lock_id(lock=lock, lock_key=AGENT_LOCK_KEY),
        environment_id=read_lock_id(lock=lock, lock_key=ENVIRONMENT_LOCK_KEY),
        vault_ids=[read_lock_id(lock=lock, lock_key=VAULT_LOCK_KEY)],
        title=f"ci triage: {repo} {run['name']} run {run['id']}",
        metadata={
            "repo": repo,
            "issues": "[]",
            "prs": "[]",
            "lane": "ci-triage",
            "run": str(run["id"]),
        },
        budget={
            "type": "limit",
            "max_list_cost": {"amount": str(budget_cents), "currency": "USD"},
        },
        resources=[
            {
                "type": "github_repository",
                "url": f"https://github.com/{repo}",
                "authorization_token": github_token,
                "checkout": {"type": "branch", "name": "main"},
            }
        ],
        initial_events=[
            {"type": "user.message", "content": [{"type": "text", "text": kickoff_text}]},
            {
                "type": "user.define_outcome",
                "description": outcome_text,
                "rubric": {"type": "text", "content": RUBRIC_PATH.read_text()},
                "max_iterations": 2,
            },
        ],
    )
    return session.id


def rerun_once(*, repo: str, run: dict[str, Any], enabled: bool) -> str:
    """Rerun the failed jobs of a run that failed on infrastructure, and return what was done.

    At most one rerun per run: a second attempt that fails the same way is not a blip, and
    each failed attempt starts another triage session. Only the nightly: Python CI cancels
    the run in progress on its branch, so rerunning an older push's run could cancel the run
    of a newer merge, or be cancelled by one and never report back.
    """
    attempt = run.get("run_attempt", 1)
    if attempt > 1:
        return f"this was attempt {attempt}, so the failed jobs were not rerun again"
    if run["name"] != ALL_PLATFORMS_WORKFLOW:
        return (
            f"{run['name']} runs are not rerun automatically, because a rerun can cancel a "
            "newer merge's run; rerun the failed jobs by hand if this is still the latest commit"
        )
    if not enabled:
        return "rerun the failed jobs to clear it"
    if rerun_failed_jobs(repo=repo, run_id=str(run["id"])):
        return "rerunning the failed jobs once; the result will be posted here"
    return "the rerun could not be started; rerun the failed jobs by hand"


def parse_infra_report(*, text: str, job_ids: set[int]) -> dict[int, str]:
    """Return job ID -> cause for the jobs the agent's final message says failed on infrastructure.

    The agent wrote the line after reading untrusted logs, so it is checked: only jobs the
    kickoff listed are kept, and each cause is cut to one short line. Anything malformed
    yields nothing.
    """
    report_lines = [
        line for line in text.splitlines() if line.strip().startswith(INFRA_REPORT_PREFIX)
    ]
    if not report_lines:
        return {}
    try:
        entries = json.loads(report_lines[-1].strip().removeprefix(INFRA_REPORT_PREFIX))
    except ValueError:
        return {}
    if not isinstance(entries, list):
        return {}
    causes: dict[int, str] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        job_id, cause = entry.get("job_id"), entry.get("cause")
        if type(job_id) is not int or job_id not in job_ids or not isinstance(cause, str):
            continue
        causes[job_id] = " ".join(cause.split())[:MAX_INFRA_CAUSE_LENGTH]
    return causes


def read_classification(issue: dict[str, Any]) -> str:
    label_names = {label["name"] for label in issue["labels"]}
    for label in CLASSIFICATION_LABELS:
        if label in label_names:
            return label.removeprefix("ci-")
    return "unclassified"


def call_slack(*, token: str, method: str, payload: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        f"https://slack.com/api/{method}",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body: dict[str, Any] = json.load(response)
    return body


def format_slack_text(*, run: dict[str, Any], lines: list[str]) -> str:
    return "\n".join(
        [
            f"*CI triage* of <{run['html_url']}|{escape_slack(run['name'])} run {run['id']}>:",
            *lines,
        ]
    )


def post_to_slack(
    *, token: str, channel: str, run: dict[str, Any], lines: list[str]
) -> Optional[str]:
    """Post the message and return its ts, which an update needs to edit it, or None."""
    body = call_slack(
        token=token,
        method="chat.postMessage",
        payload={"channel": channel, "text": format_slack_text(run=run, lines=lines)},
    )
    # chat.postMessage answers 200 even on failure; the error is in the body.
    if not body.get("ok"):
        print(f"Slack chat.postMessage failed: {body.get('error')}", file=sys.stderr)
        return None
    print(f"posted to Slack channel {channel}, message ts {body.get('ts')}")
    ts = body.get("ts")
    return ts if isinstance(ts, str) else None


def make_slack_issue(issue: dict[str, Any]) -> dict[str, Any]:
    """What a Slack line needs of a filed issue; the PR and its state are read on each update."""
    return {
        "number": issue["number"],
        "url": issue["url"],
        "title": issue["title"],
        "classification": read_classification(issue),
    }


def format_issue_line(*, issue: dict[str, Any], state: str) -> str:
    """`• filed #18607 <title> (deterministic) → PR #18612, ready for review`, with links."""
    return (
        f"• filed <{issue['url']}|#{issue['number']}> {escape_slack(issue['title'])} "
        f"({issue['classification']}) → {state}"
    )


def format_pr_state(
    *, pr: Optional[dict[str, Any]], session_running: bool, issue_closed: bool = False
) -> str:
    """Say where the factory's work on an issue stands.

    `session_running` is whether the issue still has the factory label: dispatch.py removes
    it when its session and the watch on the PR end, so an open PR without it is either
    ready for review or left draft for a human.
    """
    if pr is None:
        if session_running:
            return "session running"
        return "issue closed, no PR" if issue_closed else "no PR"
    link = f"<{pr['url']}|PR #{pr['number']}>"
    if pr["state"] == "MERGED":
        return f"{link}, merged"
    if pr["state"] == "CLOSED":
        return f"{link}, closed without merging"
    if session_running:
        return f"{link}, session running"
    if pr["isDraft"]:
        return f"{link}, draft, needs a human"
    return f"{link}, ready for review"


def find_issue_pr(
    *, repo: str, issue_number: int, closing_pr_urls: list[str]
) -> Optional[dict[str, Any]]:
    """Return the PR for an issue the way dispatch.py finds one: the factory's PR on
    `factory/issue-<N>`, else a PR that closes the issue.

    Unlike dispatch.find_factory_pr this keeps merged and closed PRs, since a merge is what
    the message ends on. An open PR wins over a merged one, and a merged one over a closed one.
    """
    prs = [
        pr
        for pr in json.loads(
            run_gh(
                "pr",
                "list",
                "--repo",
                repo,
                "--head",
                FACTORY_PR_BRANCH.format(number=issue_number),
                "--state",
                "all",
                "--json",
                "number,url,state,isDraft,isCrossRepository",
            )
        )
        # A fork can name its branch factory/issue-<N> too.
        if not pr["isCrossRepository"]
    ]
    if not prs:
        prs = [
            json.loads(run_gh("pr", "view", url, "--json", "number,url,state,isDraft"))
            for url in closing_pr_urls
        ]
    for state in ("OPEN", "MERGED"):
        for pr in prs:
            if pr["state"] == state:
                return pr
    return prs[0] if prs else None


def read_issue_pr_state(*, repo: str, issue_number: int) -> str:
    issue = json.loads(
        run_gh(
            "issue",
            "view",
            str(issue_number),
            "--repo",
            repo,
            "--json",
            "state,labels,closedByPullRequestsReferences",
        )
    )
    pr = find_issue_pr(
        repo=repo,
        issue_number=issue_number,
        closing_pr_urls=[pr["url"] for pr in issue["closedByPullRequestsReferences"]],
    )
    return format_pr_state(
        pr=pr,
        session_running=FACTORY_LABEL in {label["name"] for label in issue["labels"]},
        issue_closed=issue["state"] == "CLOSED",
    )


def render_slack_message(*, repo: str, message: dict[str, Any]) -> str:
    """Redraw a saved message from GitHub: every issue's line, then the other lines as posted."""
    lines = [
        format_issue_line(
            issue=issue, state=read_issue_pr_state(repo=repo, issue_number=issue["number"])
        )
        for issue in message["issues"]
    ]
    return format_slack_text(run=message["run"], lines=[*lines, *message["extra_lines"]])


def save_slack_message(
    *,
    path: Path,
    channel: str,
    ts: str,
    run: dict[str, Any],
    issues: list[dict[str, Any]],
    extra_lines: list[str],
) -> None:
    """Write what an update needs to find and redraw the message; the workflow uploads it."""
    message = {
        "version": SLACK_MESSAGE_VERSION,
        "channel": channel,
        "ts": ts,
        "run": {"id": run["id"], "name": run["name"], "html_url": run["html_url"]},
        "issues": issues,
        "extra_lines": extra_lines,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(message, indent=2) + "\n")


def parse_slack_message(data: Any) -> Optional[dict[str, Any]]:
    """Return a saved message if it has the shape save_slack_message writes, else None."""
    if not isinstance(data, dict) or data.get("version") != SLACK_MESSAGE_VERSION:
        return None
    run, issues, extra_lines = data.get("run"), data.get("issues"), data.get("extra_lines")
    if not (
        isinstance(data.get("channel"), str)
        and isinstance(data.get("ts"), str)
        and SLACK_TS_PATTERN.match(data["ts"])
        and isinstance(run, dict)
        and all(isinstance(run.get(key), str) for key in ("name", "html_url"))
        and type(run.get("id")) is int
        and isinstance(issues, list)
        and all(
            isinstance(issue, dict)
            and type(issue.get("number")) is int
            and all(isinstance(issue.get(key), str) for key in ("url", "title", "classification"))
            for issue in issues
        )
        and isinstance(extra_lines, list)
        and all(isinstance(line, str) for line in extra_lines)
    ):
        return None
    return data


def is_scan_run(*, repo: str, run_id: int) -> bool:
    """True when the run is Factory CI Scan on this repository's code."""
    run = read_run(repo=repo, run_id=str(run_id))
    return (
        run.get("path") == SCAN_WORKFLOW_PATH
        and run.get("event") in SCAN_WORKFLOW_EVENTS
        and (run.get("head_repository") or {}).get("full_name") == repo
    )


def download_slack_message(*, repo: str, run_id: int) -> Optional[dict[str, Any]]:
    with tempfile.TemporaryDirectory() as directory:
        run_gh(
            "run",
            "download",
            str(run_id),
            "--repo",
            repo,
            "--name",
            SLACK_MESSAGE_ARTIFACT,
            "--dir",
            directory,
        )
        return parse_slack_message(
            json.loads((Path(directory) / SLACK_MESSAGE_FILE_NAME).read_text())
        )


def list_saved_slack_messages(*, repo: str) -> list[dict[str, Any]]:
    """Return the messages the scan saved whose artifacts haven't expired, newest first.

    Any artifact that can't be read, or wasn't saved by a Factory CI Scan run of this
    repository, is skipped with a warning.
    """
    artifacts = json.loads(
        run_gh(
            "api",
            "--method",
            "GET",
            f"repos/{repo}/actions/artifacts",
            "-f",
            f"name={SLACK_MESSAGE_ARTIFACT}",
            "-f",
            f"per_page={MAX_SLACK_MESSAGES}",
            "--jq",
            "[.artifacts[] | select(.expired | not) | {id, run_id: .workflow_run.id}]",
        )
    )
    messages = []
    for artifact in artifacts:
        run_id = artifact["run_id"]
        try:
            if not is_scan_run(repo=repo, run_id=run_id):
                print(f"::warning::Skipping artifact {artifact['id']}: run {run_id} is not a scan")
                continue
            message = download_slack_message(repo=repo, run_id=run_id)
        except (subprocess.CalledProcessError, OSError, ValueError) as error:
            print(f"::warning::Could not read the Slack message saved by run {run_id}: {error}")
            continue
        if message is None:
            print(f"::warning::The Slack message saved by run {run_id} is malformed")
            continue
        messages.append(message)
    return messages


def update_slack_message(*, token: str, message: dict[str, Any], text: str) -> bool:
    """Edit the saved message in place. chat.update never posts a new message."""
    try:
        body = call_slack(
            token=token,
            method="chat.update",
            payload={"channel": message["channel"], "ts": message["ts"], "text": text},
        )
    except (OSError, ValueError) as error:
        print(f"::warning::Slack chat.update failed: {error}")
        return False
    if not body.get("ok"):
        print(f"::warning::Slack chat.update failed: {body.get('error')}")
        return False
    return True


def run_slack_update(
    *,
    repo: str,
    token: Optional[str],
    channel: Optional[str],
    message_path: Optional[Path],
    dry_run: bool,
) -> None:
    """Redraw every saved message from GitHub and edit it in Slack.

    Every message is redrawn whole each time, so updates that run in any order end on
    GitHub's current state. Nothing here raises: a missing or expired artifact, a GitHub or
    Slack error, or an issue with no PR is a warning, and no new message is ever posted.
    """
    try:
        if message_path is not None:
            saved = parse_slack_message(json.loads(message_path.read_text()))
            messages = [saved] if saved is not None else []
        else:
            messages = list_saved_slack_messages(repo=repo)
    except (subprocess.CalledProcessError, OSError, ValueError) as error:
        print(f"::warning::Could not list the saved Slack messages: {error}")
        return
    if not messages:
        print("no saved Slack messages to update")
        return
    for message in messages:
        run_label = f"run {message['run']['id']}"
        try:
            text = render_slack_message(repo=repo, message=message)
        except (subprocess.CalledProcessError, ValueError, KeyError) as error:
            print(f"::warning::Could not redraw the Slack message for {run_label}: {error}")
            continue
        if dry_run:
            print(f"dry run: the Slack message for {run_label} would read:\n{text}\n")
            continue
        if not token or not channel:
            print("::warning::SLACK_BOT_TOKEN or SLACK_CHANNEL_ID is not set; not updating")
            return
        # The message was saved by a trusted run, but only ever edit the configured channel.
        if message["channel"] != channel:
            print(f"::warning::The Slack message for {run_label} is in another channel; skipped")
            continue
        if update_slack_message(token=token, message=message, text=text):
            print(f"updated the Slack message for {run_label}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="owner/name, e.g. Arize-ai/phoenix")
    parser.add_argument("--run-id", help="The failed workflow run to triage")
    parser.add_argument(
        "--budget-cents", type=int, default=1000, help="Session spend cap, USD cents"
    )
    parser.add_argument(
        "--watch-minutes", type=int, default=90, help="How long to wait for the session"
    )
    parser.add_argument(
        "--no-dispatch",
        action="store_true",
        help="Don't label the issues the session files `factory`",
    )
    parser.add_argument(
        "--no-rerun",
        action="store_true",
        help="Don't rerun the failed jobs when one failed on infrastructure",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the jobs, the kickoff message and the outcome description, and start "
        "nothing; with --update-slack, print the redrawn messages and edit nothing",
    )
    parser.add_argument(
        "--save-slack-message",
        type=Path,
        help="Write the posted Slack message's channel, ts, run and lines here for --update-slack",
    )
    parser.add_argument(
        "--update-slack",
        action="store_true",
        help="Instead of triaging, redraw the saved Slack messages from GitHub and edit them",
    )
    parser.add_argument(
        "--slack-message",
        type=Path,
        help="With --update-slack, read this saved message instead of the workflow artifacts",
    )
    args = parser.parse_args()

    slack_token = os.environ.get("SLACK_BOT_TOKEN")
    slack_channel = os.environ.get("SLACK_CHANNEL_ID")
    if args.update_slack:
        run_slack_update(
            repo=args.repo,
            token=slack_token,
            channel=slack_channel,
            message_path=args.slack_message,
            dry_run=args.dry_run,
        )
        return
    if args.run_id is None:
        parser.error("--run-id is required unless --update-slack is given")

    run = read_run(repo=args.repo, run_id=args.run_id)
    summary = [f"## CI triage\n\n[{run.get('name')} run {args.run_id}]({run.get('html_url')})\n\n"]
    if is_passed_rerun(run=run, repo=args.repo):
        passed_line = f"passed on attempt {run['run_attempt']}, after a rerun"
        print(passed_line)
        summary.append(f"It {passed_line}.\n")
        write_step_summary(summary)
        if not args.dry_run and slack_token and slack_channel:
            post_to_slack(
                token=slack_token, channel=slack_channel, run=run, lines=[f"• {passed_line}."]
            )
        return
    if run_problem := find_run_problem(run=run, repo=args.repo):
        print(f"skipped: {run_problem}")
        summary.append(f"Skipped: {run_problem}.\n")
        write_step_summary(summary)
        return

    failed_jobs = read_failed_jobs(run_id=args.run_id, workflow_name=run["name"])
    open_issues = list_ci_failure_issues(repo=args.repo)
    mark_tracked_tests(failed_jobs=failed_jobs, issues=open_issues)
    for failed_job in failed_jobs:
        tests = ", ".join(
            f"{test_id} (#{failed_job.tracked_by[test_id]})"
            if test_id in failed_job.tracked_by
            else test_id
            for test_id in failed_job.test_ids
        )
        log_note = "" if failed_job.log_available else " [log unavailable]"
        print(f"job {failed_job.job_id} {failed_job.name}{log_note}: {tests or 'no test IDs'}")
        summary.append(f"- {failed_job.name}: {tests or 'no failing test IDs in the log'}\n")
    to_triage = [failed_job for failed_job in failed_jobs if not failed_job.is_tracked]
    if not failed_jobs:
        print("skipped: no failed job tests main")
        summary.append("No failed job tests main.\n")
        write_step_summary(summary)
        return
    if not to_triage:
        print("skipped: open ci-failure issues track every failing test")
        summary.append("\nOpen `ci-failure` issues track every failing test.\n")
        write_step_summary(summary)
        return

    job_names = [failed_job.name for failed_job in to_triage]
    kickoff_text = format_kickoff(
        repo=args.repo,
        run=run,
        failed_jobs=failed_jobs,
        open_issue_numbers=sorted(issue["number"] for issue in open_issues),
        history_table=format_history_table(
            history=read_job_history(repo=args.repo, run=run, job_names=job_names),
            job_names=job_names,
        ),
    )
    outcome_text = format_triage_outcome(repo=args.repo, run=run, failed_jobs=failed_jobs)
    if args.dry_run:
        print("dry run: would start a ci-triage session with this kickoff message:\n")
        print(kickoff_text)
        print("\nand this outcome description, which the grader sees:\n")
        print(outcome_text)
        summary.append("\nDry run: no session started.\n")
        write_step_summary(summary)
        return

    client = anthropic.Anthropic()
    app_token = create_app_token(
        client=client,
        repo=args.repo,
        vault_lock_key=VAULT_LOCK_KEY,
        permissions=SESSION_PERMISSIONS,
        mcp_server_urls=CI_MCP_SERVER_URLS,
    )
    session_start = datetime.now(timezone.utc)
    session_id = start_triage_session(
        client=client,
        repo=args.repo,
        run=run,
        github_token=app_token.refresh(),
        kickoff_text=kickoff_text,
        outcome_text=outcome_text,
        budget_cents=args.budget_cents,
    )
    print(f"session_id={session_id}")
    summary.append(f"\nSession {format_session_link(session_id=session_id)}\n\n")
    app_token.follow_session(session_id=session_id)

    session, idle_event = wait_for_session(
        client=client,
        app_token=app_token,
        session_id=session_id,
        previous_idle_event_id=None,
        deadline=time.monotonic() + args.watch_minutes * 60,
    )
    if session is None:
        summary.append(f"Still running after {args.watch_minutes} minutes.\n")
        write_step_summary(summary)
        raise SystemExit("The ci-triage session is still running; see the Claude Console.")
    latest_outcome = session.outcome_evaluations[-1] if session.outcome_evaluations else None
    outcome_result = latest_outcome.result if latest_outcome else "not graded"
    stop_reason = idle_event.stop_reason.type if idle_event else "terminated"
    cost = format_cost(session=session)
    print(f"stop_reason={stop_reason} outcome={outcome_result} cost={cost}")
    summary.append(f"Ended with `{stop_reason}`, rubric `{outcome_result}`, cost {cost}\n\n")

    # The session files and comments as the factory app; find what it touched by time.
    touched_issues = [
        issue
        for issue in list_ci_failure_issues(repo=args.repo)
        if parse_timestamp(issue["updatedAt"]) >= session_start
    ]
    labeling_token = create_app_token(
        client=client, repo=args.repo, vault_lock_key=None, permissions=LABELING_PERMISSIONS
    )
    dispatch_numbers = (
        set()
        if args.no_dispatch
        else {
            issue["number"]
            for issue in select_dispatches(issues=touched_issues, session_start=session_start)
        }
    )
    # The filed issues' lines, which updates redraw, and the lines after them, which they keep.
    slack_issues: list[dict[str, Any]] = []
    slack_issue_lines: list[str] = []
    slack_lines: list[str] = []
    infra_causes: dict[int, str] = {}
    if idle_event is not None and stop_reason == "end_turn":
        infra_causes = parse_infra_report(
            text=read_completion_text(
                client=client, session_id=session_id, completed_at=idle_event.processed_at
            ),
            job_ids={failed_job.job_id for failed_job in to_triage},
        )
    for issue in sorted(touched_issues, key=lambda issue: issue["createdAt"]):
        is_new = parse_timestamp(issue["createdAt"]) >= session_start
        if issue["number"] in dispatch_numbers:
            run_gh(
                "issue",
                "edit",
                str(issue["number"]),
                "--repo",
                args.repo,
                "--add-label",
                FACTORY_LABEL,
                token=labeling_token.refresh(),
            )
        verb = "filed" if is_new else "updated"
        classification = read_classification(issue)
        suffix = ", labeled factory" if issue["number"] in dispatch_numbers else ""
        print(f"{verb} ({classification}){suffix} #{issue['number']}: {issue['title']}")
        summary.append(
            f"- {verb} ({classification}){suffix}: "
            f"[#{issue['number']}]({issue['url']}) {issue['title']}\n"
        )
        if is_new:
            slack_issue = make_slack_issue(issue)
            slack_issues.append(slack_issue)
            # The label was just added, so a dispatched issue's session is starting.
            state = format_pr_state(pr=None, session_running=issue["number"] in dispatch_numbers)
            slack_issue_lines.append(format_issue_line(issue=slack_issue, state=state))
    if not touched_issues:
        summary.append("No issues filed or updated.\n")
    for failed_job in to_triage:
        if (cause := infra_causes.get(failed_job.job_id)) is None:
            continue
        job_url = f"{run['html_url']}/job/{failed_job.job_id}"
        print(f"infrastructure, no issue: {failed_job.name}: {cause}")
        summary.append(f"- infrastructure, no issue: [{failed_job.name}]({job_url}): {cause}\n")
        slack_lines.append(
            f"• infrastructure, no issue: <{job_url}|{escape_slack(failed_job.name)}>: "
            f"{escape_slack(cause)}"
        )
    if infra_causes:
        rerun_note = rerun_once(repo=args.repo, run=run, enabled=not args.no_rerun)
        print(rerun_note)
        summary.append(f"\n{rerun_note[0].upper()}{rerun_note[1:]}.\n")
        slack_lines.append(f"• {rerun_note}.")
    write_step_summary(summary)
    if (slack_issue_lines or slack_lines) and slack_token and slack_channel:
        ts = post_to_slack(
            token=slack_token,
            channel=slack_channel,
            run=run,
            lines=[*slack_issue_lines, *slack_lines],
        )
        # Only a message with issues on it changes later.
        if ts is not None and slack_issues and args.save_slack_message is not None:
            try:
                save_slack_message(
                    path=args.save_slack_message,
                    channel=slack_channel,
                    ts=ts,
                    run=run,
                    issues=slack_issues,
                    extra_lines=slack_lines,
                )
            except OSError as error:
                print(f"::warning::Could not save the Slack message for updates: {error}")
    if stop_reason != "end_turn":
        raise SystemExit(f"The session stopped with {stop_reason}; see the Claude Console.")


if __name__ == "__main__":
    main()
