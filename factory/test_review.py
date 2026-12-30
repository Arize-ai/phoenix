import argparse
import importlib.util
import json
import re
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from subprocess import CalledProcessError
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock, call

import github_app
import pytest
import review
import yaml
from anthropic._response import BinaryAPIResponse

HEAD_SHA = "1" * 40
START_SESSION = review.start_session


def start_args(*, automatic: bool = True, head_sha: str = HEAD_SHA) -> argparse.Namespace:
    return argparse.Namespace(
        pr=42,
        repo="Arize-ai/phoenix",
        head_sha=head_sha,
        automatic=automatic,
        dry_run=False,
        budget_cents=1000,
    )


@pytest.fixture
def ready_pr() -> dict[str, Any]:
    return {
        "number": 42,
        "state": "OPEN",
        "isDraft": False,
        "labels": [],
        "headRefOid": HEAD_SHA,
        "isCrossRepository": True,
    }


@pytest.fixture
def github_and_session(monkeypatch: pytest.MonkeyPatch, ready_pr: dict[str, Any]) -> Mock:
    calls = Mock()
    calls.read_pr.return_value = ready_pr
    calls.scan_admission.return_value = None
    calls.read_factory_login.return_value = "factory[bot]"
    calls.create_app_token.return_value.refresh.return_value = "app-token"
    calls.start_session.return_value = "session"
    calls.post_status_comment.return_value = 123
    for name in (
        "read_pr",
        "scan_admission",
        "read_factory_login",
        "create_app_token",
        "start_session",
        "post_status_comment",
        "run_gh",
        "write_github_outputs",
        "set_verdict_label",
        "comment_on_pr",
        "read_changed_paths",
    ):
        monkeypatch.setattr(review, name, getattr(calls, name))
    monkeypatch.setattr(review.anthropic, "Anthropic", Mock())
    return calls


def test_automatic_review_screens_and_labels_a_ready_fork(github_and_session: Mock) -> None:
    review.run_start(args=start_args())

    names = [call[0] for call in github_and_session.mock_calls]
    assert names.index("scan_admission") < names.index("run_gh") < names.index("start_session")
    github_and_session.run_gh.assert_called_once_with(
        "api",
        "--method",
        "POST",
        "repos/{owner}/{repo}/issues/42/labels",
        "--raw-field",
        "labels[]=factory-review",
        "--silent",
    )
    assert github_and_session.start_session.call_args.kwargs["pr"]["headRefOid"] == HEAD_SHA
    assert github_and_session.write_github_outputs.call_args.kwargs["started"] == "true"


@pytest.mark.parametrize(
    "change",
    [
        {"state": "CLOSED"},
        {"isDraft": True},
        {"labels": [{"name": "factory-review"}]},
        {"labels": [{"name": "factory-approved"}]},
    ],
)
def test_automatic_review_skips_unready_and_reviewed_prs(
    github_and_session: Mock, ready_pr: dict[str, Any], change: dict[str, Any]
) -> None:
    ready_pr.update(change)
    review.run_start(args=start_args())

    github_and_session.scan_admission.assert_not_called()
    github_and_session.run_gh.assert_not_called()
    github_and_session.start_session.assert_not_called()


def test_automatic_review_blocks_a_stale_event(github_and_session: Mock) -> None:
    review.run_start(args=start_args(head_sha="2" * 40))

    github_and_session.scan_admission.assert_not_called()
    github_and_session.run_gh.assert_not_called()
    github_and_session.start_session.assert_not_called()


def test_automatic_review_respects_admission_rejection(github_and_session: Mock) -> None:
    github_and_session.scan_admission.return_value = "admission rejected the PR"
    review.run_start(args=start_args())

    github_and_session.scan_admission.assert_called_once()
    github_and_session.run_gh.assert_not_called()
    github_and_session.start_session.assert_not_called()
    github_and_session.write_github_outputs.assert_called_once_with(started="false")


def test_automatic_review_yields_to_a_manual_request_during_admission(
    github_and_session: Mock, ready_pr: dict[str, Any]
) -> None:
    github_and_session.read_pr.side_effect = [
        ready_pr,
        {**ready_pr, "labels": [{"name": "factory-review"}]},
    ]
    review.run_start(args=start_args())

    github_and_session.run_gh.assert_not_called()
    github_and_session.start_session.assert_not_called()


def test_failed_automatic_start_releases_label(github_and_session: Mock) -> None:
    github_and_session.start_session.side_effect = CalledProcessError(1, ["start"])
    with pytest.raises(CalledProcessError):
        review.run_start(args=start_args())

    label_add, label_remove = github_and_session.run_gh.call_args_list
    assert label_add.args[:3] == ("api", "--method", "POST")
    assert label_remove.args == ("pr", "edit", "42", "--remove-label", "factory-review")


def test_explicit_review_rescreens_a_pr_with_a_verdict(
    github_and_session: Mock, ready_pr: dict[str, Any]
) -> None:
    ready_pr["labels"] = [{"name": "factory-request-changes"}]

    review.run_start(args=start_args(automatic=False))

    github_and_session.scan_admission.assert_called_once_with(number=42, kind="pr", pr=ready_pr)
    github_and_session.start_session.assert_called_once()
    github_and_session.comment_on_pr.assert_not_called()
    assert github_and_session.write_github_outputs.call_args.kwargs["started"] == "true"


FACTORY_LOGIN = "arize-phoenix-factory[bot]"
# File lists of real release and GitOps PRs.
CHANGESETS_RELEASE = (  # #18555
    "changeset-release/main",
    [
        "js/.changeset/dataset-get-globalid.md",
        "js/.changeset/px-experiment-export.md",
        "js/packages/phoenix-cli/CHANGELOG.md",
        "js/packages/phoenix-cli/package.json",
    ],
)
PHOENIX_RELEASE = (  # #18556
    "release-please--branches--main--components--arize-phoenix",
    [".release-please-manifest.json", "CHANGELOG.md", "src/phoenix/version.py"],
)
CLIENT_RELEASE = (  # #18212
    "release-please--branches--main--components--arize-phoenix-client",
    [
        ".release-please-manifest.json",
        "packages/phoenix-client/CHANGELOG.md",
        "packages/phoenix-client/pyproject.toml",
        "uv.lock",
    ],
)
SQLEAN_RELEASE = (  # #17817
    "release-please--branches--main--components--arize-phoenix-sqlean",
    [
        ".release-please-manifest.json",
        "packages/phoenix-sqlean/CHANGELOG.md",
        "packages/phoenix-sqlean/setup.py",
    ],
)
# sync-lockfile-release-pr.yml also locks the docs examples since #18966: their workspace, and
# since #18975 each example the workspace excludes.
CLIENT_RELEASE_WITH_DOCS_LOCK = (
    CLIENT_RELEASE[0],
    [*CLIENT_RELEASE[1], "examples/docs/uv.lock", "examples/docs/crewai/python/uv.lock"],
)
GITOPS_BUMP = (  # #18549
    "update-phoenix-version-22.2.0",
    ["helm/Chart.yaml", "helm/README.md", "helm/values.yaml", "kustomize/base/phoenix.yaml"],
)


@pytest.fixture
def factory_chore(
    github_and_session: Mock, ready_pr: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> Mock:
    """A same-repo PR the factory app opened; tests set its branch and files."""
    monkeypatch.setenv("FACTORY_GITHUB_LOGIN", FACTORY_LOGIN)
    monkeypatch.setenv("PR_AUTHOR", FACTORY_LOGIN)
    ready_pr["isCrossRepository"] = False
    ready_pr["baseRefName"] = "main"
    return github_and_session


def use_chore(calls: Mock, pr: dict[str, Any], chore: tuple[str, list[str]]) -> None:
    pr["headRefName"], calls.read_changed_paths.return_value = chore[0], list(chore[1])


def assert_skipped(calls: Mock) -> None:
    calls.scan_admission.assert_not_called()
    calls.run_gh.assert_not_called()
    calls.start_session.assert_not_called()
    calls.write_github_outputs.assert_called_once_with(started="false")


def assert_reviewed(calls: Mock) -> None:
    calls.scan_admission.assert_called_once()
    calls.start_session.assert_called_once()
    assert calls.write_github_outputs.call_args.kwargs["started"] == "true"


@pytest.mark.parametrize(
    "chore",
    [
        CHANGESETS_RELEASE,
        PHOENIX_RELEASE,
        CLIENT_RELEASE,
        CLIENT_RELEASE_WITH_DOCS_LOCK,
        SQLEAN_RELEASE,
        GITOPS_BUMP,
    ],
)
def test_automatic_review_skips_generated_chores(
    factory_chore: Mock,
    ready_pr: dict[str, Any],
    chore: tuple[str, list[str]],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    use_chore(factory_chore, ready_pr, chore)

    review.run_start(args=start_args())

    assert_skipped(factory_chore)
    factory_chore.comment_on_pr.assert_not_called()
    assert "Skipped the automatic review" in summary.read_text()


@pytest.mark.parametrize(
    "chore",
    [
        # One file outside the generator's list.
        (CHANGESETS_RELEASE[0], [*CHANGESETS_RELEASE[1], "js/packages/phoenix-cli/src/cli.ts"]),
        (PHOENIX_RELEASE[0], [*PHOENIX_RELEASE[1], "src/phoenix/server/app.py"]),
        (CLIENT_RELEASE[0], [*CLIENT_RELEASE[1], "examples/docs/pyproject.toml"]),
        (GITOPS_BUMP[0], [*GITOPS_BUMP[1], "helm/templates/deployment.yaml"]),
        # Another generator's files.
        (CHANGESETS_RELEASE[0], GITOPS_BUMP[1]),
        (GITOPS_BUMP[0], ["uv.lock"]),
        # A branch no generator uses, and no files at all.
        ("update-sitemap", ["sitemap.xml"]),
        (CHANGESETS_RELEASE[0], []),
    ],
)
def test_automatic_review_reviews_chores_with_other_changes(
    factory_chore: Mock, ready_pr: dict[str, Any], chore: tuple[str, list[str]]
) -> None:
    use_chore(factory_chore, ready_pr, chore)

    review.run_start(args=start_args())

    assert_reviewed(factory_chore)


@pytest.mark.parametrize(
    ("env", "pr_change"),
    [
        ({"PR_AUTHOR": "mikeldking"}, {}),
        ({"PR_AUTHOR": ""}, {}),
        ({"FACTORY_GITHUB_LOGIN": ""}, {}),
        ({}, {"isCrossRepository": True}),
        ({}, {"baseRefName": "release-22.x"}),
    ],
)
def test_automatic_review_reviews_release_branches_from_anyone_else(
    factory_chore: Mock,
    ready_pr: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    env: dict[str, str],
    pr_change: dict[str, Any],
) -> None:
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    use_chore(factory_chore, ready_pr, CHANGESETS_RELEASE)
    ready_pr.update(pr_change)

    review.run_start(args=start_args())

    factory_chore.read_changed_paths.assert_not_called()
    assert_reviewed(factory_chore)


def test_automatic_review_reviews_a_dependabot_lockfile_bump(
    factory_chore: Mock, ready_pr: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PR_AUTHOR", "dependabot[bot]")
    use_chore(factory_chore, ready_pr, ("dependabot/uv/filelock-4.3.0", ["uv.lock"]))  # #18514

    review.run_start(args=start_args())

    assert_reviewed(factory_chore)


def test_automatic_review_reviews_a_chore_with_too_many_files_to_list(
    factory_chore: Mock, ready_pr: dict[str, Any]
) -> None:
    branch, paths = CHANGESETS_RELEASE
    changesets = [f"js/.changeset/change-{n}.md" for n in range(review.MAX_GENERATED_CHORE_PATHS)]
    use_chore(factory_chore, ready_pr, (branch, [*paths, *changesets]))

    review.run_start(args=start_args())

    assert_reviewed(factory_chore)


def test_generated_chore_check_fails_open_when_listing_fails(
    factory_chore: Mock, ready_pr: dict[str, Any]
) -> None:
    use_chore(factory_chore, ready_pr, GITOPS_BUMP)
    factory_chore.read_changed_paths.side_effect = CalledProcessError(1, ["gh", "api"])

    review.run_start(args=start_args())

    assert_reviewed(factory_chore)


def test_generated_chore_check_fails_open_on_an_unexpected_pr(
    factory_chore: Mock, ready_pr: dict[str, Any]
) -> None:
    use_chore(factory_chore, ready_pr, GITOPS_BUMP)
    del ready_pr["headRefName"]

    review.run_start(args=start_args())

    assert_reviewed(factory_chore)


def test_generated_chore_check_reviews_a_head_that_moved_while_listing(
    factory_chore: Mock, ready_pr: dict[str, Any]
) -> None:
    use_chore(factory_chore, ready_pr, GITOPS_BUMP)
    moved = {**ready_pr, "headRefOid": "2" * 40}
    factory_chore.read_pr.side_effect = [ready_pr, moved, moved]

    review.run_start(args=start_args())

    # Not skipped: admission runs, and the existing re-read then drops the moved head.
    factory_chore.read_changed_paths.assert_called_once()
    factory_chore.scan_admission.assert_called_once()
    factory_chore.start_session.assert_not_called()


# sync-lockfile-release-pr.yml pushes this ~20 s after a release-please PR opens, so the run
# for the `opened` event reads a newer head (#18955: event 4313b95b, run saw be21f63d).
LOCKFILE_SYNC_SHA = "3" * 40


def assert_head_changed_comment(calls: Mock) -> None:
    calls.comment_on_pr.assert_called_once()
    assert "the head changed" in calls.comment_on_pr.call_args.kwargs["body"]
    calls.scan_admission.assert_not_called()
    calls.start_session.assert_not_called()
    calls.write_github_outputs.assert_called_once_with(started="false")


@pytest.mark.parametrize("chore", [CLIENT_RELEASE, CLIENT_RELEASE_WITH_DOCS_LOCK])
def test_automatic_review_skips_a_release_whose_head_moved_to_its_lockfile_sync(
    factory_chore: Mock, ready_pr: dict[str, Any], chore: tuple[str, list[str]]
) -> None:
    use_chore(factory_chore, ready_pr, chore)
    ready_pr["headRefOid"] = LOCKFILE_SYNC_SHA

    review.run_start(args=start_args())

    assert_skipped(factory_chore)
    factory_chore.comment_on_pr.assert_not_called()


def test_automatic_review_judges_a_moved_head_by_its_own_files(
    factory_chore: Mock, ready_pr: dict[str, Any]
) -> None:
    branch, paths = CLIENT_RELEASE
    use_chore(factory_chore, ready_pr, (branch, [*paths, "src/phoenix/server/app.py"]))
    ready_pr["headRefOid"] = LOCKFILE_SYNC_SHA

    review.run_start(args=start_args())

    # The moved head's files were checked, and one isn't generated, so the run goes on to
    # the usual head-changed handling rather than skipping.
    factory_chore.read_changed_paths.assert_called_once()
    assert_head_changed_comment(factory_chore)


def test_generated_chore_check_reviews_a_moved_head_that_moves_again_while_listing(
    factory_chore: Mock, ready_pr: dict[str, Any]
) -> None:
    use_chore(factory_chore, ready_pr, CLIENT_RELEASE)
    ready_pr["headRefOid"] = LOCKFILE_SYNC_SHA
    factory_chore.read_pr.side_effect = [ready_pr, {**ready_pr, "headRefOid": "4" * 40}]

    review.run_start(args=start_args())

    factory_chore.read_changed_paths.assert_called_once()
    assert_head_changed_comment(factory_chore)


def test_explicit_review_of_a_generated_chore_runs(
    factory_chore: Mock, ready_pr: dict[str, Any]
) -> None:
    use_chore(factory_chore, ready_pr, CHANGESETS_RELEASE)

    review.run_start(args=start_args(automatic=False))

    factory_chore.read_changed_paths.assert_not_called()
    factory_chore.scan_admission.assert_called_once()
    factory_chore.start_session.assert_called_once()


# GENERATED_CHORES against the workflows that open those PRs, so a renamed branch or a new
# package shows up here rather than as reviews of release PRs or, worse, skips of others.
REPO_ROOT = Path(review.__file__).resolve().parent.parent
CHORES = {chore.name: chore for chore in review.GENERATED_CHORES}


def read_workflow(name: str) -> dict[Any, Any]:
    return yaml.safe_load((REPO_ROOT / ".github" / "workflows" / name).read_text())


def find_step(steps: list[dict[str, Any]], uses: str) -> dict[str, Any]:
    (step,) = [step for step in steps if step.get("uses", "").startswith(f"{uses}@")]
    return step


def branch_filter(pattern: str) -> re.Pattern[str]:
    """A GitHub Actions branch filter: `**` matches anything, `*` anything but `/`."""
    parts = re.split(r"(\*\*|\*)", pattern)
    return re.compile(
        "".join(
            ".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part) for part in parts
        )
    )


def release_please_packages() -> dict[str, dict[str, Any]]:
    config = json.loads((REPO_ROOT / "release-please-config.json").read_text())
    # One PR per package; otherwise release-please opens a single release-please--branches--main.
    assert config["separate-pull-requests"] is True
    return config["packages"]


def test_release_please_chore_matches_release_yml() -> None:
    workflow = read_workflow("release.yml")
    # PyYAML reads the `on` key as True.
    assert workflow[True]["push"]["branches"] == ["main"]
    step = find_step(workflow["jobs"]["release"]["steps"], "googleapis/release-please-action")
    # No config-file, manifest-file or target-branch: the defaults below apply.
    assert set(step["with"]) == {"token"}
    chore = CHORES["release-please release"]
    assert chore.paths.fullmatch(".release-please-manifest.json")
    for path, package in release_please_packages().items():
        assert package["release-type"] == "python"
        branch = f"release-please--branches--main--components--{package['package-name']}"
        assert chore.branch.fullmatch(branch)
        prefix = "" if path == "." else f"{path}/"
        # The file that holds each package's version, so the PR changes it: a static
        # `version` in pyproject.toml, hatch's version file, or an `extra-files` entry.
        pyproject_path = REPO_ROOT / prefix / "pyproject.toml"
        project = tomllib.loads(pyproject_path.read_text()) if pyproject_path.exists() else {}
        version_files = list(package.get("extra-files", []))
        if "version" in project.get("project", {}):
            version_files.append("pyproject.toml")
        elif "version" in project.get("project", {}).get("dynamic", []):
            version_files.append(project["tool"]["hatch"]["version"]["path"])
        assert version_files, f"{path} has no version file release-please updates"
        for name in ["CHANGELOG.md", *version_files]:
            assert chore.paths.fullmatch(f"{prefix}{name}"), f"{prefix}{name}"


def test_release_please_chore_allows_what_sync_lockfile_pushes() -> None:
    workflow = read_workflow("sync-lockfile-release-pr.yml")
    filters = [branch_filter(pattern) for pattern in workflow[True]["push"]["branches"]]
    for package in release_please_packages().values():
        branch = f"release-please--branches--main--components--{package['package-name']}"
        assert any(pattern.fullmatch(branch) for pattern in filters), branch
    (commit,) = [
        step
        for step in workflow["jobs"]["sync-lockfile"]["steps"]
        if "git add" in step.get("run", "")
    ]
    (added,) = re.findall(r"^\s*git add (.+)$", commit["run"], flags=re.MULTILINE)
    assert added.split() == ["uv.lock", "examples/docs"]
    # The workflow stages all of examples/docs, but its only step that writes there locks the
    # docs workspace and each example the workspace excludes, so those locks are what it pushes.
    (lock,) = [
        step
        for step in workflow["jobs"]["sync-lockfile"]["steps"]
        if step.get("name") == "Update lockfiles"
    ]
    assert lock["run"].split("\n")[:2] == [
        "uv lock",
        "uv run --script scripts/docs_examples.py lock",
    ]
    docs = REPO_ROOT / "examples" / "docs"
    workspace = tomllib.loads((docs / "pyproject.toml").read_text())["tool"]["uv"]["workspace"]
    assert workspace["exclude"]
    pushed = ["uv.lock", "examples/docs/uv.lock"]
    pushed += [f"examples/docs/{project}/uv.lock" for project in workspace["exclude"]]
    for path in pushed:
        assert (REPO_ROOT / path).is_file(), path
        assert CHORES["release-please release"].paths.fullmatch(path), path
    assert not CHORES["release-please release"].paths.fullmatch("examples/docs/pyproject.toml")


def test_changesets_chore_matches_typescript_packages_publish_yml() -> None:
    workflow = read_workflow("typescript-packages-publish.yml")
    assert workflow[True]["push"]["branches"] == ["main"]
    step = find_step(workflow["jobs"]["version"]["steps"], "changesets/action")
    # With no `branch` input, changesets/action pushes changeset-release/<the pushed branch>.
    assert "branch" not in step["with"]
    assert step["with"]["cwd"] == "js"
    js_dir = REPO_ROOT / "js"
    scripts = json.loads((js_dir / "package.json").read_text())["scripts"]
    assert step["with"]["version-script"] == "pnpm ci:version"
    assert scripts["ci:version"] == "pnpm changeset version"
    chore = CHORES["Changesets release"]
    assert chore.branch.fullmatch("changeset-release/main")
    assert chore.paths.fullmatch("js/.changeset/some-change.md")
    # `changeset version` bumps every public workspace package it isn't told to ignore.
    config = json.loads((js_dir / ".changeset" / "config.json").read_text())
    workspace = yaml.safe_load((js_dir / "pnpm-workspace.yaml").read_text())
    versioned = []
    for pattern in workspace["packages"]:
        for manifest_path in sorted(js_dir.glob(f"{pattern}/package.json")):
            manifest = json.loads(manifest_path.read_text())
            if not manifest.get("private") and manifest["name"] not in config["ignore"]:
                versioned.append(manifest_path.parent.relative_to(REPO_ROOT).as_posix())
    assert versioned
    for directory in versioned:
        for name in ("package.json", "CHANGELOG.md"):
            assert chore.paths.fullmatch(f"{directory}/{name}"), f"{directory}/{name}"


def test_gitops_chore_matches_docker_build_release_yml() -> None:
    job = read_workflow("docker-build-release.yml")["jobs"]["update-self-deployment"]
    pull_request = find_step(job["steps"], "peter-evans/create-pull-request")["with"]
    assert pull_request["base"] == "main"
    version = "${{ needs.version.outputs.version }}"
    assert version in pull_request["branch"]
    chore = CHORES["GitOps version bump"]
    for release in ("23.2.0", "24.0.0rc1"):
        assert chore.branch.fullmatch(pull_request["branch"].replace(version, release))
    runs = [step["run"].strip() for step in job["steps"] if "run" in step]
    scripts = [match for run in runs for match in re.findall(r"python (scripts/\S+\.py)", run)]
    assert sorted(scripts) == ["scripts/update_helm.py", "scripts/update_kustomize.py"]
    written = []
    for script in scripts:
        spec = importlib.util.spec_from_file_location(Path(script).stem, REPO_ROOT / script)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        written += [
            value.relative_to(REPO_ROOT).as_posix()
            for name, value in vars(module).items()
            if name.endswith("_PATH") and isinstance(value, Path)
        ]
    assert sorted(written) == ["helm/Chart.yaml", "helm/values.yaml", "kustomize/base/phoenix.yaml"]
    # helm-docs writes README.md next to each chart it finds, and helm/ holds one chart.
    assert "helm-docs --chart-search-root=helm" in runs
    assert [
        p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / "helm").rglob("Chart.yaml")
    ] == ["helm/Chart.yaml"]
    for path in [*written, "helm/README.md"]:
        assert chore.paths.fullmatch(path), path


def test_docs_gap_audit_only_publishes_with_the_factory_app() -> None:
    job = read_workflow("claude-docs-gap-audit.yml")["jobs"]["docs-gap-audit"]
    steps = job["steps"]
    audit = find_step(steps, "anthropics/claude-code-action")
    assert job["permissions"]["contents"] == "read"
    assert audit["with"]["github_token"] == "${{ github.token }}"

    (publish,) = [step for step in steps if "gh pr create" in step.get("run", "")]
    mint = find_step(steps, "actions/create-github-app-token")
    assert steps.index(audit) < steps.index(mint) < steps.index(publish)
    assert mint["with"]["client-id"] == "${{ vars.FACTORY_APP_CLIENT_ID }}"
    assert mint["with"]["private-key"] == "${{ secrets.FACTORY_APP_PRIVATE_KEY }}"
    assert publish["env"]["GH_TOKEN"] == "${{ steps." + mint["id"] + ".outputs.token }}"


def test_review_only_mounts_read_credentials(
    github_and_session: Mock, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    read_token = Mock()
    read_token.refresh.return_value = "read-token"
    write_token = Mock()
    write_token.refresh.return_value = "write-token"
    github_and_session.create_app_token.side_effect = [write_token, read_token]
    lock_path = tmp_path / "claude-lock.json"
    lock_path.write_text(
        json.dumps(
            {
                "resources": {
                    "./agents/pr-reviewer.md": {"id": "review-agent"},
                    review.ENVIRONMENT_LOCK_KEY: {"id": "environment"},
                    "./vaults/review-github.yaml": {"id": "read-vault"},
                    "./vaults/github.yaml": {"id": "write-vault"},
                    "./vaults/grafana.yaml": {"id": "grafana-vault"},
                }
            }
        )
    )
    monkeypatch.setattr(review, "LOCK_FILE_PATH", lock_path)
    monkeypatch.setattr(review, "start_session", START_SESSION)
    monkeypatch.setattr(review, "read_open_factory_threads", Mock(return_value=[]))
    client = review.anthropic.Anthropic.return_value
    client.beta.sessions.create.return_value.id = "session"
    github_and_session.read_pr.return_value.update(
        baseRefName="main",
        baseRefOid="2" * 40,
        headRefName="change",
        headRepository={"name": "fork"},
        headRepositoryOwner={"login": "contributor"},
        _factory_snapshot={},
    )

    review.run_start(args=start_args(automatic=False))

    assert github_and_session.create_app_token.call_args_list == [
        call(
            client=client,
            repo="Arize-ai/phoenix",
            vault_lock_key=None,
            permissions={"pull_requests": "write"},
        ),
        call(
            client=client,
            repo="Arize-ai/phoenix",
            vault_lock_key="./vaults/review-github.yaml",
            permissions={"contents": "read", "issues": "read", "pull_requests": "read"},
        ),
    ]
    session = client.beta.sessions.create.call_args.kwargs
    assert session["vault_ids"] == ["read-vault", "grafana-vault"]
    assert session["resources"] == [
        {
            "type": "github_repository",
            "url": "https://github.com/Arize-ai/phoenix",
            "authorization_token": "read-token",
            "checkout": {"type": "commit", "sha": HEAD_SHA},
        }
    ]
    assert github_and_session.write_github_outputs.call_args.kwargs["head_sha"] == HEAD_SHA


@pytest.mark.parametrize(
    "outcome", ["post", "stale", "invalid", "untrusted-destination", "with-video"]
)
def test_workflow_posts_a_comment_review_only_to_the_pinned_pr(
    outcome: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    report = {
        "body": f"## ❌ Factory review of {HEAD_SHA[:10]}: Request changes",
        "comments": [{"path": "factory/review.py", "line": 42, "side": "RIGHT", "body": "Finding"}],
    }
    client = Mock()
    files = client.with_options.return_value
    if outcome == "with-video":
        report["body"] += "\n\n**UI evidence**\n\n<!-- factory-ui-evidence -->"
        files.beta.files.list.return_value.data = [
            SimpleNamespace(
                filename="review-change.mp4", id="video-file", downloadable=True, size_bytes=12
            ),
            SimpleNamespace(
                filename="../unsafe.mp4", id="unrelated-file", downloadable=True, size_bytes=12
            ),
        ]
        download = Mock(spec=BinaryAPIResponse)
        download.read.return_value = b"\x00\x00\x00\x0cftypmp42"
        files.files.download.return_value = download
        monkeypatch.setenv("GITHUB_RUN_ID", "12345")
        monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "outputs"))
    if outcome == "untrusted-destination":
        report["event"] = "APPROVE"
        report["pr_number"] = 999
    stop = SimpleNamespace(stop_reason=SimpleNamespace(type="end_turn"), processed_at="finished")
    wait = Mock(return_value=(Mock(), stop))
    monkeypatch.setattr(review, "wait_for_session", wait)
    monkeypatch.setattr(review, "format_cost", Mock(return_value="cost"))
    monkeypatch.setattr(review, "format_session_link", Mock(return_value="session link"))
    monkeypatch.setattr(
        review,
        "read_completion_text",
        Mock(
            return_value="invalid"
            if outcome == "invalid"
            else "FACTORY_REVIEW=" + json.dumps(report)
        ),
    )
    monkeypatch.setattr(
        review,
        "read_pr",
        Mock(
            return_value={
                "state": "OPEN",
                "headRefOid": "2" * 40 if outcome == "stale" else HEAD_SHA,
            }
        ),
    )
    github = Mock(return_value='{"html_url":"https://github.com/review"}')
    monkeypatch.setattr(review, "run_gh", github)
    monkeypatch.setattr(review, "resolve_reported_threads", Mock(return_value=0))
    read_token = Mock()
    write_token = Mock()
    write_token.refresh.return_value = "write-token"

    _, verdict = review.watch_session(
        client=client,
        review_token=read_token,
        reporting_token=write_token,
        repo="Arize-ai/phoenix",
        session_id="session",
        pr_number=42,
        head_sha=HEAD_SHA,
        factory_login="factory[bot]",
        watch_minutes=100,
        artifact_dir=tmp_path / "artifacts",
    )

    assert wait.call_args.kwargs["app_token"] is read_token
    if outcome not in ("post", "with-video"):
        assert verdict is None
        github.assert_not_called()
        write_token.refresh.assert_not_called()
        return
    assert verdict == "Request changes"
    assert github.call_args.args == (
        "api",
        "--method",
        "POST",
        "repos/Arize-ai/phoenix/pulls/42/reviews",
        "--input",
        "-",
    )
    assert github.call_args.kwargs["token"] == "write-token"
    if outcome == "with-video":
        files.beta.files.list.assert_called_once_with(
            scope_id="session", betas=["managed-agents-2026-04-01"]
        )
        files.files.download.assert_called_once_with("video-file")
        assert (
            tmp_path / "artifacts" / "review-change.mp4"
        ).read_bytes() == b"\x00\x00\x00\x0cftypmp42"
        assert (tmp_path / "outputs").read_text() == "ui_evidence=true\n"
        report["body"] = report["body"].replace(
            "<!-- factory-ui-evidence -->",
            "[Download UI evidence for `1111111111`]"
            "(https://github.com/Arize-ai/phoenix/actions/runs/12345#artifacts)",
        )
    else:
        client.with_options.assert_not_called()
    assert json.loads(github.call_args.kwargs["input_text"]) == {
        "commit_id": HEAD_SHA,
        "event": "COMMENT",
        **report,
    }


def test_token_minting_scopes_the_review_credential_and_keeps_publisher_out_of_vaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    request = Mock(
        side_effect=[
            {"id": 42},
            {"token": "scoped-token", "expires_at": expires},
            {"id": 42},
            {"token": "publishing-token", "expires_at": expires},
        ]
    )
    monkeypatch.setattr(github_app, "request_github", request)
    monkeypatch.setattr(github_app.jwt, "encode", Mock(return_value="signed-app-jwt"))
    client = Mock()
    client.beta.vaults.credentials.list.return_value = []
    common = {
        "client": client,
        "repo": "Arize-ai/phoenix",
        "app_client_id": "factory",
        "app_private_key": "placeholder",
    }
    reviewer = github_app.GitHubAppToken(
        **common, vault_id="review-vault", permissions=review.REVIEW_PERMISSIONS
    )
    publisher = github_app.GitHubAppToken(
        **common, vault_id=None, permissions=review.REPORTING_PERMISSIONS
    )

    assert reviewer.refresh() == "scoped-token"
    assert publisher.refresh() == "publishing-token"

    assert request.call_args_list[1].kwargs["body"] == {
        "repositories": ["phoenix"],
        "permissions": {"contents": "read", "issues": "read", "pull_requests": "read"},
    }
    assert request.call_args_list[3].kwargs["body"] == {
        "repositories": ["phoenix"],
        "permissions": {"pull_requests": "write"},
    }
    assert client.beta.vaults.credentials.create.call_args_list == [
        call(
            "review-vault",
            display_name="GitHub MCP",
            auth={
                "type": "static_bearer",
                "mcp_server_url": "https://api.githubcopilot.com/mcp/",
                "token": "scoped-token",
            },
        ),
        call(
            "review-vault",
            display_name="gh CLI",
            auth={
                "type": "environment_variable",
                "secret_name": "GH_TOKEN",
                "secret_value": "scoped-token",
                "networking": {"type": "limited", "allowed_hosts": ["api.github.com"]},
                "injection_location": {"header": True},
            },
        ),
    ]
