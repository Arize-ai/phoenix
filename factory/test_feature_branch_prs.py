import json
import subprocess
from unittest.mock import Mock, call

import feature_branch_prs
import pytest

REPO = "Arize-ai/phoenix"
PULL = f"repos/{REPO}/pulls/42"
COMMENTS = f"repos/{REPO}/issues/42/comments"
PERMISSION = f"repos/{REPO}/collaborators/contributor/permission"


def graphql_failure(*, error_type: str) -> subprocess.CalledProcessError:
    output = json.dumps(
        {
            "data": {"repository": {"issue": None}},
            "errors": [{"type": error_type, "path": ["repository", "issue"]}],
        }
    )
    return subprocess.CalledProcessError(1, ["gh", "api", "graphql"], output=output)


def test_explicit_issue_links_ignore_unrelated_references_and_examples() -> None:
    body = """
Addresses #11
- Fixes: arize-ai/Phoenix#12.
Closes other/repo#13
> Resolves #14
    Fixes #15
```text
Closes #16
````
<!--
Resolves #17
-->
Relates to #18
Also see #19
Resolves #20.
"""
    assert feature_branch_prs.declared_issue_numbers(repo=REPO, body=body) == {11, 12, 20}


@pytest.mark.parametrize("base", ["main", "version-online-evals"])
@pytest.mark.parametrize("previous_notice", [False, True])
def test_closes_external_pr_linked_to_an_unlabeled_sub_issue(
    monkeypatch: pytest.MonkeyPatch, base: str, previous_notice: bool
) -> None:
    pull = {
        "state": "open",
        "user": {"type": "User", "login": "contributor"},
        "body": "Fixes #9\nAddresses #11",
        "base": {"ref": base},
    }
    labels = {"nodes": [{"name": "feature-branch"}]}
    parent = {"number": 10, "repository": {"nameWithOwner": REPO}}
    issues = {
        "number=11": {"labels": {"nodes": []}, "parent": parent},
        "number=10": {"labels": labels, "parent": None},
    }
    comments = (
        [
            {
                "body": feature_branch_prs.CLOSURE_NOTICE,
                "user": {"login": "github-actions[bot]"},
            }
        ]
        if previous_notice
        else []
    )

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
            if args[-1] == "number=9":
                raise graphql_failure(error_type="NOT_FOUND")
            return {"data": {"repository": {"issue": issues[args[-1]]}}}
        return {
            PULL: pull,
            PERMISSION: {"permission": "read"},
            f"{COMMENTS}?per_page=100": [comments],
            COMMENTS: {},
        }[args[0]]

    github = Mock(side_effect=respond)
    monkeypatch.setattr(feature_branch_prs, "github_api", github)

    assert feature_branch_prs.close_feature_branch_pr(repo=REPO, number=42)

    writes = [entry for entry in github.call_args_list if "--method" in entry.args]
    assert writes[-1] == call(PULL, "--method", "PATCH", "-f", "state=closed")
    if previous_notice:
        assert len(writes) == 1
    else:
        assert len(writes) == 2
        assert writes[0].args[:4] == (COMMENTS, "--method", "POST", "-f")
        assert "addresses #11" in writes[0].args[4]


@pytest.mark.parametrize(
    "author_type,permission", [("User", "write"), ("User", "admin"), ("Bot", "")]
)
def test_leaves_maintainer_and_bot_prs_open(
    monkeypatch: pytest.MonkeyPatch, author_type: str, permission: str
) -> None:
    github = Mock(
        side_effect=[
            {
                "state": "open",
                "user": {"type": author_type, "login": "contributor"},
                "body": "Resolves #10",
            },
            {"permission": permission},
        ]
    )
    monkeypatch.setattr(feature_branch_prs, "github_api", github)

    assert not feature_branch_prs.close_feature_branch_pr(repo=REPO, number=42)
    assert github.call_args_list == (
        [call(PULL)] if author_type == "Bot" else [call(PULL), call(PERMISSION)]
    )


def test_checks_github_linked_issues_in_the_same_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = Mock(
        return_value=[
            {
                "data": {
                    "repository": {
                        "pullRequest": {
                            "closingIssuesReferences": {
                                "nodes": [
                                    {"number": 10, "repository": {"nameWithOwner": REPO}},
                                    {"number": 11, "repository": {"nameWithOwner": "other/repo"}},
                                ]
                            }
                        }
                    }
                }
            }
        ]
    )
    monkeypatch.setattr(feature_branch_prs, "github_api", github)

    assert feature_branch_prs.linked_issue_numbers(repo=REPO, number=42) == {10}


def test_leaves_pr_open_if_issue_was_unlinked_while_checking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pull = {
        "state": "open",
        "user": {"type": "User", "login": "contributor"},
        "body": "Addresses #11",
        "base": {"ref": "main"},
    }
    github = Mock(side_effect=[pull, {"permission": "read"}, {**pull, "body": ""}])
    monkeypatch.setattr(feature_branch_prs, "github_api", github)
    monkeypatch.setattr(feature_branch_prs, "linked_issue_numbers", Mock(return_value=set()))
    monkeypatch.setattr(feature_branch_prs, "is_feature_branch_issue", Mock(return_value=True))

    assert not feature_branch_prs.close_feature_branch_pr(repo=REPO, number=42)
    assert all("--method" not in entry.args for entry in github.call_args_list)


def test_leaves_organization_member_prs_open(monkeypatch: pytest.MonkeyPatch) -> None:
    github = Mock(
        return_value={
            "state": "open",
            "user": {"type": "User", "login": "team-member"},
            "author_association": "MEMBER",
            "body": "Resolves #10",
        }
    )
    monkeypatch.setattr(feature_branch_prs, "github_api", github)

    assert not feature_branch_prs.close_feature_branch_pr(repo=REPO, number=42)
    github.assert_called_once_with(PULL)


def test_raises_when_an_issue_lookup_fails_for_another_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    github = Mock(side_effect=graphql_failure(error_type="FORBIDDEN"))
    monkeypatch.setattr(feature_branch_prs, "github_api", github)

    with pytest.raises(subprocess.CalledProcessError):
        feature_branch_prs.is_feature_branch_issue(repo=REPO, number=10)
