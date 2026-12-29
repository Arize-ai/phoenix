import subprocess
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from unittest.mock import Mock, call

import pytest
import triage
import triaged_issue_prs
from triaged_issue_prs import AWAITING_TRIAGE_LABEL, PullRequestCheck

REPO = "Arize-ai/phoenix"
PULL = f"repos/{REPO}/pulls/42"
COMMENTS = f"repos/{REPO}/issues/42/comments"
LABELS = f"repos/{REPO}/issues/42/labels"
AWAITING_LABEL = f"{LABELS}/{AWAITING_TRIAGE_LABEL}"
FILES = f"repos/{REPO}/pulls/42/files?per_page=100"
AWAITING_PULLS = f"repos/{REPO}/issues?state=open&labels={AWAITING_TRIAGE_LABEL}&per_page=100"
AUTHOR_PERMISSION = f"repos/{REPO}/collaborators/contributor/permission"
SENDER_PERMISSION = f"repos/{REPO}/collaborators/maintainer/permission"
FACTORY_LOGIN = "arize-phoenix-factory[bot]"
NOW = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
CHECK = PullRequestCheck(repo=REPO, factory_login=FACTORY_LOGIN, now=NOW)
TRIAGE_COMMENT = {
    "author": {"login": "arize-phoenix-factory"},
    "body": f"{triage.COMMENT_MARKER}: sesn_1 -->\nFactory could not reproduce this bug.",
}


def build_issue(
    *,
    state: str = "OPEN",
    labels: tuple[str, ...] = (triaged_issue_prs.BUG_LABEL, triaged_issue_prs.READY_LABEL),
    labelers: tuple[Optional[str], ...] = ("arize-phoenix-factory",),
    age: timedelta = timedelta(days=2),
    comments: tuple[dict[str, Any], ...] = (),
) -> dict[str, Any]:
    return {
        "state": state,
        "createdAt": (NOW - age).isoformat().replace("+00:00", "Z"),
        "labels": {"nodes": [{"name": label} for label in labels]},
        "comments": {"nodes": list(comments)},
        "timelineItems": {
            "nodes": [
                {
                    "actor": None if login is None else {"login": login},
                    "label": {"name": triaged_issue_prs.READY_LABEL},
                }
                for login in labelers
            ]
        },
    }


NEW_ISSUE = build_issue(labels=(triaged_issue_prs.BUG_LABEL,), labelers=(), age=timedelta(hours=1))


OPEN_PULL = {
    "state": "open",
    "user": {"type": "User", "login": "contributor"},
    "body": "Resolves #10",
}


def stub_github(
    *,
    monkeypatch: pytest.MonkeyPatch,
    issue: Optional[dict[str, Any]],
    sender_permission: str = "write",
    changed_files: tuple[dict[str, str], ...] = ({"filename": "src/phoenix/server/app.py"},),
    pull_labels: tuple[str, ...] = (),
) -> Mock:
    pull_fields = {"number": 42, "labels": [{"name": label} for label in pull_labels]}

    def respond(*args: str) -> object:
        if args[0] == "graphql":
            if "--paginate" in args:
                return [
                    {
                        "data": {
                            "repository": {
                                "pullRequest": {"closingIssuesReferences": {"nodes": []}}
                            }
                        }
                    }
                ]
            if issue is None:
                raise subprocess.CalledProcessError(
                    1,
                    ["gh", "api", "graphql"],
                    output='{"errors":[{"type":"NOT_FOUND","path":["repository","issue"]}]}',
                )
            return {"data": {"repository": {"issue": issue}}}
        return {
            PULL: {**OPEN_PULL, **pull_fields},
            AUTHOR_PERMISSION: {"permission": "read"},
            SENDER_PERMISSION: {"permission": sender_permission},
            COMMENTS: {},
            LABELS: [],
            AWAITING_LABEL: [],
            FILES: [list(changed_files)],
            AWAITING_PULLS: [[{"number": 42, "pull_request": {}}, {"number": 7}]],
        }[args[0]]

    github = Mock(side_effect=respond)
    monkeypatch.setattr(triaged_issue_prs, "github_api", github)
    monkeypatch.setattr("feature_branch_prs.github_api", github)
    return github


def run_check(*, action: str = "opened", sender_login: str = "contributor") -> str:
    return triaged_issue_prs.check_pull_request_event(
        check=CHECK,
        number=42,
        action=action,  # type: ignore[arg-type]
        sender_login=sender_login,
    )


def writes(github: Mock) -> list[Any]:
    return [entry for entry in github.call_args_list if "--method" in entry.args]


def assert_closed(github: Mock) -> None:
    comment, close = writes(github)
    assert comment.args[:4] == (COMMENTS, "--method", "POST", "-f")
    assert triaged_issue_prs.CLOSURE_NOTICE in comment.args[4]
    assert close == call(PULL, "--method", "PATCH", "-f", "state=closed")


def test_triage_comment_marker_matches_triage() -> None:
    assert triaged_issue_prs.TRIAGE_COMMENT_MARKER == triage.COMMENT_MARKER


def test_leaves_pr_open_when_it_resolves_a_triaged_ready_bug(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=build_issue())

    assert run_check() == "kept open"
    assert writes(github) == []


@pytest.mark.parametrize(
    "issue",
    [
        pytest.param(None, id="no such issue"),
        pytest.param(build_issue(labels=()), id="not labeled"),
        pytest.param(build_issue(labels=("bug",)), id="bug not ready"),
        pytest.param(
            build_issue(labels=("enhancement", triaged_issue_prs.READY_LABEL)),
            id="ready enhancement",
        ),
        pytest.param(build_issue(labelers=("maintainer",)), id="labeled by a person"),
        pytest.param(
            build_issue(labelers=("arize-phoenix-factory", "maintainer")),
            id="relabeled by a person after triage",
        ),
        pytest.param(build_issue(labelers=(None,)), id="labeled by a deleted account"),
        pytest.param(build_issue(state="CLOSED"), id="issue closed"),
        pytest.param(
            build_issue(state="CLOSED", labels=(triaged_issue_prs.DOCUMENTATION_LABEL,)),
            id="documentation issue closed",
        ),
        pytest.param(
            build_issue(labels=("bug",), age=timedelta(hours=1), comments=(TRIAGE_COMMENT,)),
            id="new bug triage found not ready",
        ),
        pytest.param(
            build_issue(labels=("bug",), age=timedelta(hours=4)),
            id="bug past the triage window",
        ),
    ],
)
def test_closes_pr_without_a_triaged_ready_issue(
    monkeypatch: pytest.MonkeyPatch, issue: Optional[dict[str, Any]]
) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=issue)

    assert run_check() == "closed"
    assert_closed(github)


def test_waits_for_triage_on_a_new_issue(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=NEW_ISSUE)

    assert run_check() == "awaiting triage"
    label, comment = writes(github)
    assert label == call(LABELS, "--method", "POST", "-f", f"labels[]={AWAITING_TRIAGE_LABEL}")
    assert comment.args[:4] == (COMMENTS, "--method", "POST", "-f")
    assert "#10" in comment.args[4]


def test_a_comment_from_someone_else_does_not_end_triage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    impostor_comment = {**TRIAGE_COMMENT, "author": {"login": "contributor"}}
    stub_github(
        monkeypatch=monkeypatch,
        issue=build_issue(
            labels=("bug",), labelers=(), age=timedelta(hours=1), comments=(impostor_comment,)
        ),
    )

    assert run_check() == "awaiting triage"


def test_sweep_waits_without_commenting_again(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(
        monkeypatch=monkeypatch, issue=NEW_ISSUE, pull_labels=(AWAITING_TRIAGE_LABEL,)
    )

    assert triaged_issue_prs.sweep_awaiting_triage(check=CHECK) == {42: "awaiting triage"}
    assert writes(github) == []


def test_sweep_keeps_pr_open_once_triage_marks_the_bug_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = stub_github(
        monkeypatch=monkeypatch,
        issue=build_issue(age=timedelta(hours=1), comments=(TRIAGE_COMMENT,)),
        pull_labels=(AWAITING_TRIAGE_LABEL,),
    )

    assert triaged_issue_prs.sweep_awaiting_triage(check=CHECK) == {42: "kept open"}
    assert writes(github) == [call(AWAITING_LABEL, "--method", "DELETE")]


def test_sweep_closes_pr_once_triage_finds_the_bug_not_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = stub_github(
        monkeypatch=monkeypatch,
        issue=build_issue(labels=("bug",), age=timedelta(hours=1), comments=(TRIAGE_COMMENT,)),
        pull_labels=(AWAITING_TRIAGE_LABEL,),
    )

    assert triaged_issue_prs.sweep_awaiting_triage(check=CHECK) == {42: "closed"}
    comment, close, unlabel = writes(github)
    assert triaged_issue_prs.CLOSURE_NOTICE in comment.args[4]
    assert close == call(PULL, "--method", "PATCH", "-f", "state=closed")
    assert unlabel == call(AWAITING_LABEL, "--method", "DELETE")


def test_leaves_pr_open_when_it_resolves_a_documentation_issue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = stub_github(
        monkeypatch=monkeypatch,
        issue=build_issue(labels=(triaged_issue_prs.DOCUMENTATION_LABEL,), labelers=()),
    )

    assert run_check() == "kept open"
    assert writes(github) == []


def test_leaves_documentation_only_pr_open(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(
        monkeypatch=monkeypatch,
        issue=None,
        changed_files=(
            {"filename": "docs/phoenix/tracing/overview.mdx"},
            {"filename": "docs/phoenix/images/trace.png"},
            {"filename": "docs.json"},
            {"filename": "js/packages/phoenix-client/README.md"},
        ),
    )

    assert run_check() == "kept open"
    assert writes(github) == []


@pytest.mark.parametrize(
    "changed_files",
    [
        pytest.param(
            ({"filename": "README.md"}, {"filename": "src/phoenix/server/app.py"}),
            id="markdown and code",
        ),
        pytest.param(
            ({"filename": "docs/phoenix/notes.md", "previous_filename": "src/notes.py"},),
            id="code renamed into docs",
        ),
    ],
)
def test_closes_pr_that_changes_more_than_documentation(
    monkeypatch: pytest.MonkeyPatch, changed_files: tuple[dict[str, str], ...]
) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=None, changed_files=changed_files)

    assert run_check() == "closed"
    assert_closed(github)


def test_closes_pr_that_links_no_issue(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=build_issue())
    monkeypatch.setitem(OPEN_PULL, "body", "A drive-by fix.")

    assert run_check() == "closed"
    assert_closed(github)


def test_maintainer_reopening_overrides_the_check(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=None)

    assert run_check(action="reopened", sender_login="maintainer") == "no policy action"
    assert writes(github) == []


def test_author_reopening_reruns_the_check(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=None, sender_permission="read")

    assert run_check(action="reopened", sender_login="maintainer") == "closed"
    assert_closed(github)


def test_leaves_maintainer_prs_open(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=None)
    monkeypatch.setitem(OPEN_PULL, "author_association", "MEMBER")

    assert run_check() == "no policy action"
    assert writes(github) == []
