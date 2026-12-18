import argparse
import json
import os
import re
import subprocess
from typing import Any

from feature_branches import FEATURE_BRANCH_LABEL, github_api

MAINTAINER_PERMISSIONS = {"write", "maintain", "admin"}
CONTRIBUTOR_PERMISSIONS = {"none", "read", "triage"}
CLOSURE_NOTICE = (
    "Thanks for contributing to Phoenix. We’re currently keeping work on ongoing feature "
    "branches and their associated issues within the Phoenix team."
)


def declared_issue_numbers(*, repo: str, body: str) -> set[int]:
    pattern = re.compile(
        r"^ {0,3}(?:[-*+] )?(?:addresses|clos(?:e|es|ed)|fix(?:es|ed)?|resolv(?:e|es|ed))"
        rf"\s*:?\s+(?:{re.escape(repo)})?#([1-9][0-9]{{0,8}})(?=\s|[.,;]|$)",
        re.IGNORECASE,
    )
    numbers: set[int] = set()
    fence = ""
    visible = re.sub(r"<!--.*?(?:-->|\Z)", "", body, flags=re.DOTALL)
    for line in visible.splitlines():
        if marker := re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line):
            delimiter, suffix = marker.groups()
            if not fence:
                fence = delimiter
            elif delimiter.startswith(fence) and not suffix.strip():
                fence = ""
            continue
        if not fence and (match := pattern.match(line)):
            numbers.add(int(match[1]))
    return numbers


def linked_issue_numbers(*, repo: str, number: int) -> set[int]:
    owner, name = repo.split("/", 1)
    pages = github_api(
        "graphql",
        "--paginate",
        "--slurp",
        "-f",
        "query=query($owner:String!,$name:String!,$number:Int!,$endCursor:String) { "
        "repository(owner:$owner,name:$name) { pullRequest(number:$number) { "
        "closingIssuesReferences(first:100,after:$endCursor) { "
        "nodes { number repository { nameWithOwner } } pageInfo { hasNextPage endCursor } "
        "} } } }",
        "-f",
        f"owner={owner}",
        "-f",
        f"name={name}",
        "-F",
        f"number={number}",
    )
    return {
        issue["number"]
        for page in pages
        for issue in page["data"]["repository"]["pullRequest"]["closingIssuesReferences"]["nodes"]
        if issue["repository"]["nameWithOwner"].casefold() == repo.casefold()
    }


def is_missing_issue_error(error: subprocess.CalledProcessError) -> bool:
    """Whether gh failed because the number is a pull request or does not exist."""
    errors = json.loads(error.output or "{}").get("errors", [])
    return bool(errors) and all(
        entry.get("type") == "NOT_FOUND" and entry.get("path") == ["repository", "issue"]
        for entry in errors
    )


def is_feature_branch_issue(*, repo: str, number: int) -> bool:
    owner, name = repo.split("/", 1)
    visited: set[int] = set()
    while number not in visited:
        visited.add(number)
        try:
            response = github_api(
                "graphql",
                "-f",
                "query=query($owner:String!,$name:String!,$number:Int!) { "
                "repository(owner:$owner,name:$name) { issue(number:$number) { "
                "labels(first:100) { nodes { name } } "
                "parent { number repository { nameWithOwner } } } } }",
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
        if any(label["name"] == FEATURE_BRANCH_LABEL for label in issue["labels"]["nodes"]):
            return True
        parent = issue["parent"]
        if parent is None or parent["repository"]["nameWithOwner"].casefold() != repo.casefold():
            return False
        number = parent["number"]
    return False


def read_repo_permission(*, repo: str, login: str) -> str:
    permission: str = github_api(f"repos/{repo}/collaborators/{login}/permission")["permission"]
    if permission not in MAINTAINER_PERMISSIONS | CONTRIBUTOR_PERMISSIONS:
        raise ValueError("GitHub returned an unknown repository permission")
    return permission


def is_open_community_pr(*, repo: str, pull: dict[str, Any]) -> bool:
    author = pull["user"]
    if (
        pull["state"] != "open"
        or author["type"] == "Bot"
        or pull.get("author_association") in {"MEMBER", "OWNER"}
    ):
        return False
    return read_repo_permission(repo=repo, login=author["login"]) in CONTRIBUTOR_PERMISSIONS


def close_feature_branch_pr(*, repo: str, number: int) -> bool:
    pull_endpoint = f"repos/{repo}/pulls/{number}"
    pull = github_api(pull_endpoint)
    if not is_open_community_pr(repo=repo, pull=pull):
        return False

    body = pull["body"] or ""
    issues = linked_issue_numbers(repo=repo, number=number) | declared_issue_numbers(
        repo=repo, body=body
    )
    for issue_number in sorted(issues):
        if is_feature_branch_issue(repo=repo, number=issue_number):
            break
    else:
        return False

    current_pull = github_api(pull_endpoint)
    if (
        current_pull["state"] != "open"
        or current_pull["body"] != pull["body"]
        or current_pull["base"]["ref"] != pull["base"]["ref"]
    ):
        return False
    comments_endpoint = f"repos/{repo}/issues/{number}/comments"
    comments = github_api(f"{comments_endpoint}?per_page=100", "--paginate", "--slurp")
    if not any(
        comment["user"]["login"] == "github-actions[bot]"
        and comment["body"].startswith(CLOSURE_NOTICE)
        for page in comments
        for comment in page
    ):
        github_api(
            comments_endpoint,
            "--method",
            "POST",
            "-f",
            f"body={CLOSURE_NOTICE}\n\n"
            f"This PR addresses #{issue_number}, which is part of that work, so I’m closing it. "
            "For ways to contribute, see the [contribution guide]"
            f"(https://github.com/{repo}/blob/main/CONTRIBUTING.md#branch-organization).",
        )
    github_api(pull_endpoint, "--method", "PATCH", "-f", "state=closed")
    return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("number", type=int)
    args = parser.parse_args()
    closed = close_feature_branch_pr(repo=os.environ["GH_REPO"], number=args.number)
    print(f"PR #{args.number}: {'closed' if closed else 'no policy action'}")


if __name__ == "__main__":
    main()
