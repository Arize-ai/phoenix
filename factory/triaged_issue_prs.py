"""Close a community pull request that resolves neither a ready bug nor a documentation issue.

A pull request that changes only Markdown files, files under docs/ and docs.json stays open.
The check runs when a pull request is opened or reopened, and a maintainer who reopens a closed
pull request overrides it. A pull request that resolves a new issue Factory Triage has not
finished with is labeled `awaiting-triage` instead, and a scheduled sweep checks it again until
triage finishes. A maintainer who removes that label exempts the pull request.
"""

import argparse
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Any, Literal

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
AWAITING_TRIAGE_LABEL = "awaiting-triage"
DOCUMENTATION_DIRECTORY = "docs/"
# The docs site's navigation, which a new docs page has to be added to.
DOCUMENTATION_NAVIGATION = "docs.json"
MARKDOWN_SUFFIXES = (".md", ".mdx")
# Starts every comment Factory Triage posts; equal to triage.COMMENT_MARKER, which this script
# can't import because triage.py needs the anthropic package.
TRIAGE_COMMENT_MARKER = "<!-- factory-triage"
# Some triage runs end without a comment, so an issue this old counts as triaged regardless.
TRIAGE_WINDOW = timedelta(hours=3)
CLOSURE_NOTICE = (
    "Thanks for contributing to Phoenix! Every community pull request needs to resolve a "
    f"`{DOCUMENTATION_LABEL}` issue, or a `{BUG_LABEL}` issue that our triage process has "
    f"labeled `{READY_LABEL}`. This pull request doesn't link one yet, so we're closing it "
    "for now."
)

Outcome = Literal["closed", "awaiting triage", "kept open", "no policy action"]


class IssueStatus(StrEnum):
    OPEN_TO_CONTRIBUTORS = "open to contributors"
    AWAITING_TRIAGE = "awaiting triage"
    CLOSED_TO_CONTRIBUTORS = "closed to contributors"


@dataclass(frozen=True)
class PullRequestCheck:
    repo: str
    factory_login: str
    now: datetime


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


def build_awaiting_triage_comment(*, issue_numbers: list[int]) -> str:
    issues = ", ".join(f"#{number}" for number in issue_numbers)
    return (
        f"Thanks for contributing to Phoenix! This pull request resolves {issues}, which our "
        f"triage process hasn't finished with yet. If triage labels the bug `{READY_LABEL}`, this "
        "pull request stays open for review. Otherwise we'll close it, with a comment saying how "
        "to get it reviewed. Triage usually finishes within an hour."
    )


def normalize_login(login: str) -> str:
    return login.removesuffix("[bot]")


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def is_written_by(*, node: dict[str, Any], key: str, login: str) -> bool:
    author = node[key]
    return author is not None and normalize_login(author["login"]) == normalize_login(login)


def read_issue_status(*, check: PullRequestCheck, number: int) -> IssueStatus:
    owner, name = check.repo.split("/", 1)
    try:
        response = github_api(
            "graphql",
            "-f",
            "query=query($owner:String!,$name:String!,$number:Int!) { "
            "repository(owner:$owner,name:$name) { issue(number:$number) { state createdAt "
            "labels(first:100) { nodes { name } } "
            "comments(first:100) { nodes { author { login } body } } "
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
            return IssueStatus.CLOSED_TO_CONTRIBUTORS
        raise
    issue = response["data"]["repository"]["issue"]
    if issue["state"] != "OPEN":
        return IssueStatus.CLOSED_TO_CONTRIBUTORS
    label_names = {label["name"] for label in issue["labels"]["nodes"]}
    if DOCUMENTATION_LABEL in label_names:
        return IssueStatus.OPEN_TO_CONTRIBUTORS
    ready_events = [
        event for event in issue["timelineItems"]["nodes"] if event["label"]["name"] == READY_LABEL
    ]
    if (
        {BUG_LABEL, READY_LABEL} <= label_names
        and ready_events
        and is_written_by(node=ready_events[-1], key="actor", login=check.factory_login)
    ):
        return IssueStatus.OPEN_TO_CONTRIBUTORS
    is_triaged = any(
        is_written_by(node=comment, key="author", login=check.factory_login)
        and comment["body"].startswith(TRIAGE_COMMENT_MARKER)
        for comment in issue["comments"]["nodes"]
    )
    if not is_triaged and check.now - parse_timestamp(issue["createdAt"]) < TRIAGE_WINDOW:
        return IssueStatus.AWAITING_TRIAGE
    return IssueStatus.CLOSED_TO_CONTRIBUTORS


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


def remove_awaiting_triage_label(*, repo: str, pull: dict[str, Any]) -> None:
    if any(label["name"] == AWAITING_TRIAGE_LABEL for label in pull["labels"]):
        github_api(
            f"repos/{repo}/issues/{pull['number']}/labels/{AWAITING_TRIAGE_LABEL}",
            "--method",
            "DELETE",
        )


def check_pull_request(*, check: PullRequestCheck, number: int) -> Outcome:
    """Keep the pull request open, wait for triage, or close it, by the issues it resolves."""
    repo = check.repo
    pull_endpoint = f"repos/{repo}/pulls/{number}"
    pull = github_api(pull_endpoint)
    if not is_open_community_pr(repo=repo, pull=pull):
        return "no policy action"
    if changes_only_documentation(repo=repo, number=number):
        remove_awaiting_triage_label(repo=repo, pull=pull)
        return "kept open"

    issue_numbers = linked_issue_numbers(repo=repo, number=number) | declared_issue_numbers(
        repo=repo, body=pull["body"] or ""
    )
    statuses = {
        issue_number: read_issue_status(check=check, number=issue_number)
        for issue_number in sorted(issue_numbers)
    }
    if IssueStatus.OPEN_TO_CONTRIBUTORS in statuses.values():
        remove_awaiting_triage_label(repo=repo, pull=pull)
        return "kept open"

    current_pull = github_api(pull_endpoint)
    if current_pull["state"] != "open" or current_pull["body"] != pull["body"]:
        return "no policy action"
    awaiting_numbers = [
        issue_number
        for issue_number, status in statuses.items()
        if status is IssueStatus.AWAITING_TRIAGE
    ]
    if awaiting_numbers:
        if not any(label["name"] == AWAITING_TRIAGE_LABEL for label in pull["labels"]):
            github_api(
                f"repos/{repo}/issues/{number}/labels",
                "--method",
                "POST",
                "-f",
                f"labels[]={AWAITING_TRIAGE_LABEL}",
            )
            github_api(
                f"repos/{repo}/issues/{number}/comments",
                "--method",
                "POST",
                "-f",
                f"body={build_awaiting_triage_comment(issue_numbers=awaiting_numbers)}",
            )
        return "awaiting triage"
    github_api(
        f"repos/{repo}/issues/{number}/comments",
        "--method",
        "POST",
        "-f",
        f"body={build_closure_comment(repo=repo)}",
    )
    github_api(pull_endpoint, "--method", "PATCH", "-f", "state=closed")
    remove_awaiting_triage_label(repo=repo, pull=pull)
    return "closed"


def check_pull_request_event(
    *,
    check: PullRequestCheck,
    number: int,
    action: Literal["opened", "reopened"],
    sender_login: str,
) -> Outcome:
    if action == "reopened" and (
        read_repo_permission(repo=check.repo, login=sender_login) in MAINTAINER_PERMISSIONS
    ):
        return "no policy action"
    return check_pull_request(check=check, number=number)


def sweep_awaiting_triage(*, check: PullRequestCheck) -> dict[int, Outcome]:
    pages = github_api(
        f"repos/{check.repo}/issues?state=open&labels={AWAITING_TRIAGE_LABEL}&per_page=100",
        "--paginate",
        "--slurp",
    )
    return {
        item["number"]: check_pull_request(check=check, number=item["number"])
        for page in pages
        for item in page
        if "pull_request" in item
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    event_parser = commands.add_parser("event", help="check a pull request that was just opened")
    event_parser.add_argument("number", type=int)
    event_parser.add_argument("--action", choices=["opened", "reopened"], required=True)
    event_parser.add_argument("--sender", required=True)
    commands.add_parser("sweep", help=f"check every pull request labeled {AWAITING_TRIAGE_LABEL}")
    args = parser.parse_args()
    factory_login = os.environ.get("FACTORY_GITHUB_LOGIN", "")
    if not factory_login:
        raise SystemExit("Set FACTORY_GITHUB_LOGIN to the factory app's bot login.")
    check = PullRequestCheck(
        repo=os.environ["GH_REPO"], factory_login=factory_login, now=datetime.now(timezone.utc)
    )
    if args.command == "event":
        outcome = check_pull_request_event(
            check=check, number=args.number, action=args.action, sender_login=args.sender
        )
        print(f"PR #{args.number}: {outcome}")
        return
    for number, outcome in sweep_awaiting_triage(check=check).items():
        print(f"PR #{number}: {outcome}")


if __name__ == "__main__":
    main()
