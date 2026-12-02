import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import deploy
import gh
import preview_project
import pytest
from settings import PreviewSettings


def test_comparison_links_each_engine_and_reports_seed_failures() -> None:
    def result(name: str, outcome: str = "preview: seed finished") -> Any:
        return deploy.PreviewResult(
            f"phoenix-{name}", f"https://{name}.example.com", "SUCCESS", outcome, ""
        )

    results = [
        result("base-sqlite"),
        result("base-postgres", "preview: seed failed with exit 1"),
        result("head-sqlite"),
        result("head-postgres"),
    ]
    comment = deploy.format_comment(
        args=SimpleNamespace(
            base_sha="bbbbbbbb", head_sha="cccccccc", run_url="run", seed="1 line"
        ),
        results=results,
        settings=PreviewSettings(),
        project=deploy.PreviewProject("owned", "production"),
        grafana="grafana.example.com",
        mcp="mcp.example.com",
    )

    sqlite, postgres = (
        line for line in comment.splitlines() if line.startswith(("| sqlite", "| postgres"))
    )
    assert sqlite == (
        "| sqlite | [Open](https://base-sqlite.example.com) · success, seed finished "
        "| [Open](https://head-sqlite.example.com) · success, seed finished |"
    )
    assert postgres == (
        "| postgres | [Open](https://base-postgres.example.com) · success, seed failed with exit 1 "
        "| [Open](https://head-postgres.example.com) · success, seed finished |"
    )
    assert [result.succeeded for result in results] == [True, False, True, True]


def test_wait_for_deployment_ignores_success_for_an_older_image(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        deploy,
        "list_deployments",
        lambda **kwargs: [
            {"id": "older", "status": "SUCCESS", "meta": {"image": "old"}},
            {"id": "new", "status": "FAILED", "meta": {"image": "expected"}},
        ],
    )

    assert deploy.wait_for_deployment(
        environment_id="env", service_id="service", image="expected"
    ) == (
        "new",
        "FAILED",
    )


def test_comment_omits_unselected_revisions_and_engines() -> None:
    comment = deploy.format_comment(
        args=SimpleNamespace(
            base_sha="bbbbbbbb", head_sha="cccccccc", run_url="run", seed="1 line"
        ),
        results=[
            deploy.PreviewResult(
                "phoenix-head-postgres",
                "https://head.example.com",
                "SUCCESS",
                "preview: seed finished",
                "",
            )
        ],
        settings=PreviewSettings(include_baseline=False, database="postgres"),
        project=deploy.PreviewProject("owned", "production"),
        grafana="grafana.example.com",
        mcp="mcp.example.com",
    )

    assert "Baseline: off. Database: postgres." in comment
    assert "| postgres | [Open](https://head.example.com)" in comment
    assert "Target commit" not in comment
    assert "bbbbbbb" not in comment
    assert "| sqlite" not in comment


@pytest.mark.parametrize(
    ("summary", "kind"),
    [
        ("Delete volume lgtm-data", "resource.delete"),
        ("Delete service phoenix-head-sqlite", "resource.delete"),
        ("Delete database phoenix-head-postgres-db", "variable.delete"),
    ],
)
def test_plan_rejects_unrelated_destructive_changes(summary: str, kind: str) -> None:
    with pytest.raises(deploy.RailwayError, match="outside the disabled previews"):
        deploy.allow_preview_removals(
            settings=PreviewSettings(include_baseline=False, database="sqlite"),
            changes=[{"summary": summary, "kind": kind, "severity": "destructive"}],
        )


def test_plan_allows_removing_disabled_instances_and_databases() -> None:
    changes = [
        {"summary": summary, "kind": "resource.delete", "severity": "destructive"}
        for summary in (
            "Delete service phoenix-base-sqlite",
            "Delete service phoenix-base-postgres",
            "Delete database phoenix-base-postgres-db",
            "Delete service phoenix-head-postgres",
            "Delete database phoenix-head-postgres-db",
        )
    ]
    assert deploy.allow_preview_removals(
        changes=changes, settings=PreviewSettings(include_baseline=False, database="sqlite")
    )


def test_deploy_skips_a_plan_for_outdated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        preview_project,
        "run_gh",
        lambda *args: (
            '{"state":"OPEN","labels":[{"name":"factory-preview"}],'
            '"headRefOid":"current","body":"Preview database: sqlite"}'
        ),
    )
    assert deploy.preview_wanted(
        17, head_sha="current", settings=PreviewSettings(database="sqlite")
    )
    assert not deploy.preview_wanted(
        17, head_sha="current", settings=PreviewSettings(database="both")
    )


class FakeIssueComments:
    """Stands in for `gh api` on one PR's comments."""

    def __init__(self) -> None:
        self.bodies: dict[str, str] = {}

    def run_gh(self, *args: str, input_text: str = "") -> str:
        if "--paginate" in args:
            return "".join(
                f"{comment_id}\t{body.splitlines()[0]}\n"
                for comment_id, body in self.bodies.items()
                if body.startswith(preview_project.COMMENT_MARKER_PREFIX)
            )
        body = json.loads(input_text)["body"]
        path = next(arg for arg in args if arg.startswith("repos/"))
        comment_id = path.rsplit("/", 1)[1] if "PATCH" in args else str(len(self.bodies) + 1)
        self.bodies[comment_id] = body
        return ""


def test_each_run_updates_its_own_comment(monkeypatch: pytest.MonkeyPatch) -> None:
    comments = FakeIssueComments()
    monkeypatch.setattr(preview_project, "run_gh", comments.run_gh)
    args = argparse.Namespace(pr=17, head_sha="cccccccc", run_url="run")

    monkeypatch.setenv("GITHUB_RUN_ID", "100")
    deploy.run_announce(args)
    assert "Building preview of ccccccc" in comments.bodies["1"]
    preview_project.upsert_run_comment(pr_number=17, run_id=100, body="first links")
    assert list(comments.bodies) == ["1"]
    assert "first links" in comments.bodies["1"]
    assert "Building" not in comments.bodies["1"]

    monkeypatch.setenv("GITHUB_RUN_ID", "1001")
    deploy.run_announce(args)
    assert "first links" in comments.bodies["1"]
    assert "Building preview of ccccccc" in comments.bodies["2"]
    preview_project.upsert_run_comment(pr_number=17, run_id=1001, body="second links")
    assert "first links" in comments.bodies["1"]
    assert "second links" in comments.bodies["2"]
    assert len(comments.bodies) == 2


def test_finish_rewrites_only_a_comment_that_still_says_building(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    comments = FakeIssueComments()
    monkeypatch.setattr(preview_project, "run_gh", comments.run_gh)
    monkeypatch.setenv("GITHUB_RUN_ID", "100")
    args = argparse.Namespace(pr=17, head_sha="cccccccc", run_url="run")

    deploy.run_announce(args)
    deploy.run_finish(args)
    assert "was not completed" in comments.bodies["1"]

    preview_project.upsert_run_comment(pr_number=17, run_id=100, body="links")
    deploy.run_finish(args)
    assert "links" in comments.bodies["1"]
    assert "was not completed" not in comments.bodies["1"]


def test_sweep_notice_replaces_the_newest_preview_comment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    comments = FakeIssueComments()
    monkeypatch.setattr(preview_project, "run_gh", comments.run_gh)
    preview_project.upsert_run_comment(pr_number=17, run_id=100, body="first links")
    preview_project.upsert_run_comment(pr_number=17, run_id=101, body="second links")

    preview_project.replace_latest_comment(pr_number=17, body="removed")
    assert "first links" in comments.bodies["1"]
    assert comments.bodies["2"].endswith("removed")


@pytest.mark.parametrize(
    ("current_attempt", "expected_heading"),
    [(1, "was not completed"), (2, "Building preview")],
)
def test_reconcile_cancelled_run_without_pr_in_event(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    current_attempt: int,
    expected_heading: str,
) -> None:
    comments = FakeIssueComments()
    created_at = "2026-12-02T18:41:56Z"
    issue_url = "https://api.github.com/repos/Arize-ai/phoenix/issues/17"
    event_path = tmp_path / "event.json"
    event_path.write_text(
        json.dumps(
            {
                "workflow_run": {
                    "id": 100,
                    "conclusion": "cancelled",
                    "run_attempt": 1,
                    "created_at": created_at,
                    "head_sha": "cccccccc",
                    "html_url": "https://github.com/Arize-ai/phoenix/actions/runs/100",
                    "pull_requests": [],
                }
            }
        )
    )
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event_path))
    monkeypatch.setenv("GITHUB_RUN_ID", "200")

    def run_gh(*args: str, input_text: str = "") -> str:
        if "repos/{owner}/{repo}/issues/comments" in args:
            assert "--paginate" in args
            assert f"since={created_at}" in args
            return json.dumps(
                [
                    [
                        {
                            "user": {"login": "pr-author"},
                            "body": comments.bodies["1"],
                            "issue_url": issue_url.rsplit("/", 1)[0] + "/18",
                        },
                        {
                            "user": {"login": "github-actions[bot]"},
                            "body": comments.bodies["2"],
                            "issue_url": issue_url,
                        },
                    ],
                    [
                        {
                            "user": {"login": "github-actions[bot]"},
                            "body": comments.bodies["1"],
                            "issue_url": issue_url,
                        },
                    ],
                ]
            )
        if "repos/{owner}/{repo}/actions/runs/100" in args:
            return json.dumps({"run_attempt": current_attempt})
        if "--paginate" in args:
            assert "repos/{owner}/{repo}/issues/17/comments" in args
        return comments.run_gh(*args, input_text=input_text)

    monkeypatch.setattr(preview_project, "run_gh", run_gh)
    monkeypatch.setattr(gh, "run_gh", run_gh)
    preview_project.upsert_run_comment(
        pr_number=17, run_id=100, is_building=True, body="Building preview"
    )
    preview_project.upsert_run_comment(
        pr_number=17, run_id=101, is_building=True, body="Another build"
    )

    assert deploy.run_reconcile(argparse.Namespace()) == 0
    assert expected_heading in comments.bodies["1"]
    assert comments.bodies["2"].endswith("Another build")

    preview_project.upsert_run_comment(pr_number=17, run_id=100, body="Ready with links")
    assert deploy.run_reconcile(argparse.Namespace()) == 0
    assert comments.bodies["1"].endswith("Ready with links")
    assert len(comments.bodies) == 2
