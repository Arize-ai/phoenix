import subprocess
from typing import Any, Optional
from unittest.mock import Mock, call

import pytest
import triaged_issue_prs

REPO = "Arize-ai/phoenix"
PULL = f"repos/{REPO}/pulls/42"
COMMENTS = f"repos/{REPO}/issues/42/comments"
AUTHOR_PERMISSION = f"repos/{REPO}/collaborators/contributor/permission"
SENDER_PERMISSION = f"repos/{REPO}/collaborators/maintainer/permission"
FACTORY_LOGIN = "arize-phoenix-factory[bot]"
OPEN_PULL = {
    "state": "open",
    "user": {"type": "User", "login": "contributor"},
    "body": "Resolves #10",
}


def build_issue(
    *,
    state: str = "OPEN",
    labels: tuple[str, ...] = (triaged_issue_prs.BUG_LABEL, triaged_issue_prs.READY_LABEL),
    labelers: tuple[Optional[str], ...] = ("arize-phoenix-factory",),
) -> dict[str, Any]:
    return {
        "state": state,
        "labels": {"nodes": [{"name": label} for label in labels]},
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


def stub_github(
    *,
    monkeypatch: pytest.MonkeyPatch,
    issue: Optional[dict[str, Any]],
    sender_permission: str = "write",
) -> Mock:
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
            PULL: OPEN_PULL,
            AUTHOR_PERMISSION: {"permission": "read"},
            SENDER_PERMISSION: {"permission": sender_permission},
            COMMENTS: {},
        }[args[0]]

    github = Mock(side_effect=respond)
    monkeypatch.setattr(triaged_issue_prs, "github_api", github)
    monkeypatch.setattr("feature_branch_prs.github_api", github)
    return github


def run_check(*, action: str = "opened", sender_login: str = "contributor") -> bool:
    return triaged_issue_prs.close_untriaged_pr(
        repo=REPO,
        number=42,
        action=action,  # type: ignore[arg-type]
        sender_login=sender_login,
        factory_login=FACTORY_LOGIN,
    )


def writes(github: Mock) -> list[Any]:
    return [entry for entry in github.call_args_list if "--method" in entry.args]


def test_leaves_pr_open_when_it_resolves_a_triaged_ready_bug(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=build_issue())

    assert not run_check()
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
    ],
)
def test_closes_pr_without_a_triaged_ready_issue(
    monkeypatch: pytest.MonkeyPatch, issue: Optional[dict[str, Any]]
) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=issue)

    assert run_check()
    comment, close = writes(github)
    assert comment.args[:4] == (COMMENTS, "--method", "POST", "-f")
    assert triaged_issue_prs.CLOSURE_NOTICE in comment.args[4]
    assert close == call(PULL, "--method", "PATCH", "-f", "state=closed")


def test_leaves_pr_open_when_it_resolves_a_documentation_issue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = stub_github(
        monkeypatch=monkeypatch,
        issue=build_issue(labels=(triaged_issue_prs.DOCUMENTATION_LABEL,), labelers=()),
    )

    assert not run_check()
    assert writes(github) == []


def test_closes_pr_that_links_no_issue(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=build_issue())
    monkeypatch.setitem(OPEN_PULL, "body", "A drive-by fix.")

    assert run_check()
    assert len(writes(github)) == 2


def test_maintainer_reopening_overrides_the_check(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=None)

    assert not run_check(action="reopened", sender_login="maintainer")
    assert writes(github) == []


def test_author_reopening_reruns_the_check(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=None, sender_permission="read")

    assert run_check(action="reopened", sender_login="maintainer")
    assert len(writes(github)) == 2


def test_leaves_maintainer_prs_open(monkeypatch: pytest.MonkeyPatch) -> None:
    github = stub_github(monkeypatch=monkeypatch, issue=None)
    monkeypatch.setitem(OPEN_PULL, "author_association", "MEMBER")

    assert not run_check()
    assert writes(github) == []
