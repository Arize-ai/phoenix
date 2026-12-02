from unittest.mock import Mock

import feature_branches
import pytest

REPO = "Arize-ai/phoenix"
ISSUES = f"repos/{REPO}/issues"
ROOTS = f"{ISSUES}?state=open&labels=feature%20branch&per_page=100"
LABEL = feature_branches.FEATURE_BRANCH_LABEL


@pytest.mark.parametrize("apply", [False, True])
def test_sync_labels_local_descendants_without_overwriting_other_labels(
    monkeypatch: pytest.MonkeyPatch, apply: bool
) -> None:
    issues = {
        ROOTS: [[{"number": 10}, {"number": 99, "pull_request": {}}]],
        f"{ISSUES}/10/sub_issues?per_page=100": [
            [
                {
                    "number": 11,
                    "repository_url": f"https://api.github.com/repos/{REPO}",
                    "labels": [{"name": LABEL}],
                },
                {
                    "number": 11,
                    "repository_url": "https://api.github.com/repos/other/repo",
                    "labels": [],
                },
            ]
        ],
        f"{ISSUES}/11/sub_issues?per_page=100": [
            [],
            [
                {
                    "number": 12,
                    "repository_url": f"https://api.github.com/repos/{REPO}",
                    "labels": [{"name": "bug"}],
                }
            ],
        ],
        f"{ISSUES}/12/sub_issues?per_page=100": [[]],
        f"{ISSUES}/12/labels": [{"name": "bug"}, {"name": LABEL}],
    }
    github = Mock(side_effect=lambda path, *args: issues[path])
    monkeypatch.setattr(feature_branches, "github_api", github)

    assert feature_branches.sync_feature_branch_labels(repo=REPO, apply=apply) == [12]

    if apply:
        github.assert_any_call(f"{ISSUES}/12/labels", "--method", "POST", "-f", f"labels[]={LABEL}")
    else:
        assert all("--method" not in call.args for call in github.call_args_list)
