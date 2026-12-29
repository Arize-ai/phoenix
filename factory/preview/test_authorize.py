import json
from typing import Any

import authorize
import pytest

HEAD_SHA = "a" * 40
BASE_SHA = "b" * 40


@pytest.fixture
def fork_pr() -> dict[str, Any]:
    return {
        "state": "OPEN",
        "isCrossRepository": True,
        "labels": [{"name": "factory-preview"}],
        "headRefOid": HEAD_SHA,
        "baseRefOid": BASE_SHA,
    }


@pytest.mark.parametrize(
    "change",
    [{"state": "CLOSED"}, {"labels": []}, {"isCrossRepository": False}, {"headRefOid": BASE_SHA}],
)
def test_rejects_ineligible_or_superseded_fork(
    monkeypatch: pytest.MonkeyPatch, fork_pr: dict[str, Any], change: dict[str, Any]
) -> None:
    monkeypatch.setattr(
        authorize,
        "run_gh",
        lambda command, *args: "write" if command == "api" else json.dumps({**fork_pr, **change}),
    )
    with pytest.raises(ValueError, match="open fork PR"):
        authorize.authorize_fork_preview(pr_number=17, head_sha=HEAD_SHA, requesters=["maintainer"])


def test_rejects_rerun_requested_by_nonmaintainer(
    monkeypatch: pytest.MonkeyPatch, fork_pr: dict[str, Any]
) -> None:
    def fetch_from_github(command: str, *args: str) -> str:
        if command == "pr":
            return json.dumps(fork_pr)
        return "write" if args[0].endswith("/maintainer/permission") else "triage"

    monkeypatch.setattr(authorize, "run_gh", fetch_from_github)
    with pytest.raises(ValueError, match="repository write access"):
        authorize.authorize_fork_preview(
            pr_number=17, head_sha=HEAD_SHA, requesters=["maintainer", "contributor"]
        )


@pytest.mark.parametrize("permission", ["write", "maintain", "admin"])
def test_accepts_one_exact_fork_commit_from_a_maintainer(
    monkeypatch: pytest.MonkeyPatch, fork_pr: dict[str, Any], permission: str
) -> None:
    monkeypatch.setattr(
        authorize,
        "run_gh",
        lambda command, *args: permission if command == "api" else json.dumps(fork_pr),
    )
    assert (
        authorize.authorize_fork_preview(pr_number=17, head_sha=HEAD_SHA, requesters=["maintainer"])
        == BASE_SHA
    )
