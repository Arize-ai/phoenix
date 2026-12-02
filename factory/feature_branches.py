import argparse
import json
import os
import subprocess
from typing import Any
from urllib.parse import quote

FEATURE_BRANCH_LABEL = "feature-branch"


def github_api(*arguments: str) -> Any:
    return json.loads(subprocess.check_output(["gh", "api", *arguments], text=True, timeout=60))


def sync_feature_branch_labels(*, repo: str, apply: bool) -> list[int]:
    issues_endpoint = f"repos/{repo}/issues"
    repository_url = f"https://api.github.com/repos/{repo}".casefold()
    root_pages = github_api(
        f"{issues_endpoint}?state=open&labels={quote(FEATURE_BRANCH_LABEL)}&per_page=100",
        "--paginate",
        "--slurp",
    )
    pending = [
        issue["number"] for page in root_pages for issue in page if "pull_request" not in issue
    ]
    labeled = set(pending)
    visited: set[int] = set()
    added: list[int] = []
    while pending:
        number = pending.pop()
        if number in visited:
            continue
        visited.add(number)
        child_pages = github_api(
            f"{issues_endpoint}/{number}/sub_issues?per_page=100", "--paginate", "--slurp"
        )
        for page in child_pages:
            for child in page:
                if child["repository_url"].casefold() != repository_url:
                    continue
                child_number = child["number"]
                pending.append(child_number)
                if child_number in labeled or any(
                    label["name"] == FEATURE_BRANCH_LABEL for label in child["labels"]
                ):
                    continue
                if apply:
                    github_api(
                        f"{issues_endpoint}/{child_number}/labels",
                        "--method",
                        "POST",
                        "-f",
                        f"labels[]={FEATURE_BRANCH_LABEL}",
                    )
                added.append(child_number)
                labeled.add(child_number)
    return added


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    added = sync_feature_branch_labels(repo=os.environ["GH_REPO"], apply=args.apply)
    print(f"{'Labeled' if args.apply else 'Would label'} {len(added)} issue(s): {sorted(added)}")


if __name__ == "__main__":
    main()
