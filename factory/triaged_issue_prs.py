"""Close a community pull request that resolves neither a ready bug nor a documentation issue.

A pull request that changes only Markdown files, files under docs/ and docs.json stays open.
Runs when a pull request is opened or reopened. A maintainer who reopens a closed pull request
overrides the check.
"""

import argparse
import os
import subprocess
from typing import Literal

from feature_branch_prs import (
    MAINTAINER_PERMISSIONS,
    declared_issue_numbers,
    is_missing_issue_error,
    is_open_community_pr,
    linked_issue_numbers,
    read_repo_permission,
)
from feature_branches import github_api

BUG_LABEL = "bug"
READY_LABEL = "ready for work"
DOCUMENTATION_LABEL = "documentation"
DOCUMENTATION_DIRECTORY = "docs/"
# The docs site's navigation, which a new docs page has to be added to.
DOCUMENTATION_NAVIGATION = "docs.json"
MARKDOWN_SUFFIXES = (".md", ".mdx")
CLOSURE_NOTICE = (
    "Thanks for contributing to Phoenix! Every community pull request needs to resolve a "
    f"`{DOCUMENTATION_LABEL}` issue, or a `{BUG_LABEL}` issue that our triage process has "
    f"labeled `{READY_LABEL}`. This "
    "pull request doesn't link one yet, so we're closing it for now."
)


def build_closure_comment(*, repo: str) -> str:
    return (
        f"{CLOSURE_NOTICE}\n\n"
        "To get it reviewed:\n\n"
        "1. Find or open an issue for the change. Triage runs on every new issue, and labels a "
        f"bug `{READY_LABEL}` once it reproduces it. Maintainers label documentation issues "
        f"`{DOCUMENTATION_LABEL}`.\n"
        "2. Once the issue has one of those labels, add `resolves #<issue-number>` to this "
        "pull request's description.\n"
        "3. Reopen this pull request, or open a new one.\n\n"
        f"See [Issues First](https://github.com/{repo}/blob/main/CONTRIBUTING.md#issues-first) "
        "in the contribution guide."
    )


def normalize_login(login: str) -> str:
    return login.removesuffix("[bot]")


def is_open_to_contributors(*, repo: str, number: int, factory_login: str) -> bool:
    """Whether the issue is open and labeled `documentation`, or is a bug whose `ready for work`
    label came from Factory Triage."""
    owner, name = repo.split("/", 1)
    try:
        response = github_api(
            "graphql",
            "-f",
            "query=query($owner:String!,$name:String!,$number:Int!) { "
            "repository(owner:$owner,name:$name) { issue(number:$number) { state "
            "labels(first:100) { nodes { name } } "
            "timelineItems(itemTypes:[LABELED_EVENT],last:100) { nodes { "
            "... on LabeledEvent { actor { login } label { name } } } } } } }",
            "-f",
            f"owner={owner}",
            "-f",
            f"name={name}",
            "-F",
            f"number={number}",
        )
    except subprocess.CalledProcessError as error:
        if is_missing_issue_error(error):
            return False
        raise
    issue = response["data"]["repository"]["issue"]
    label_names = {label["name"] for label in issue["labels"]["nodes"]}
    if issue["state"] != "OPEN":
        return False
    if DOCUMENTATION_LABEL in label_names:
        return True
    if not {BUG_LABEL, READY_LABEL} <= label_names:
        return False
    ready_events = [
        event for event in issue["timelineItems"]["nodes"] if event["label"]["name"] == READY_LABEL
    ]
    if not ready_events or ready_events[-1]["actor"] is None:
        return False
    return normalize_login(ready_events[-1]["actor"]["login"]) == normalize_login(factory_login)


def is_documentation_path(path: str) -> bool:
    return (
        path == DOCUMENTATION_NAVIGATION
        or path.startswith(DOCUMENTATION_DIRECTORY)
        or path.lower().endswith(MARKDOWN_SUFFIXES)
    )


def changes_only_documentation(*, repo: str, number: int) -> bool:
    pages = github_api(f"repos/{repo}/pulls/{number}/files?per_page=100", "--paginate", "--slurp")
    # A rename moves a file out of its old path too, so both paths must be documentation.
    paths = [
        path
        for page in pages
        for changed_file in page
        for path in (changed_file["filename"], changed_file.get("previous_filename"))
        if path is not None
    ]
    return bool(paths) and all(is_documentation_path(path) for path in paths)


def close_untriaged_pr(
    *,
    repo: str,
    number: int,
    action: Literal["opened", "reopened"],
    sender_login: str,
    factory_login: str,
) -> bool:
    pull_endpoint = f"repos/{repo}/pulls/{number}"
    pull = github_api(pull_endpoint)
    if not is_open_community_pr(repo=repo, pull=pull):
        return False
    if action == "reopened" and (
        read_repo_permission(repo=repo, login=sender_login) in MAINTAINER_PERMISSIONS
    ):
        return False
    if changes_only_documentation(repo=repo, number=number):
        return False

    issue_numbers = linked_issue_numbers(repo=repo, number=number) | declared_issue_numbers(
        repo=repo, body=pull["body"] or ""
    )
    if any(
        is_open_to_contributors(repo=repo, number=issue_number, factory_login=factory_login)
        for issue_number in sorted(issue_numbers)
    ):
        return False

    current_pull = github_api(pull_endpoint)
    if current_pull["state"] != "open" or current_pull["body"] != pull["body"]:
        return False
    github_api(
        f"repos/{repo}/issues/{number}/comments",
        "--method",
        "POST",
        "-f",
        f"body={build_closure_comment(repo=repo)}",
    )
    github_api(pull_endpoint, "--method", "PATCH", "-f", "state=closed")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=int)
    parser.add_argument("--action", choices=["opened", "reopened"], required=True)
    parser.add_argument("--sender", required=True)
    args = parser.parse_args()
    factory_login = os.environ.get("FACTORY_GITHUB_LOGIN", "")
    if not factory_login:
        raise SystemExit("Set FACTORY_GITHUB_LOGIN to the factory app's bot login.")
    closed = close_untriaged_pr(
        repo=os.environ["GH_REPO"],
        number=args.number,
        action=args.action,
        sender_login=args.sender,
        factory_login=factory_login,
    )
    print(f"PR #{args.number}: {'closed' if closed else 'no policy action'}")


if __name__ == "__main__":
    main()
