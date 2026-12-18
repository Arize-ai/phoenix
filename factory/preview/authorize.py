# /// script
# requires-python = ">=3.12"
# ///
"""Authorize a maintainer's request to preview one fork commit."""

import argparse
import json
import re
import subprocess
import sys

from gh import run_gh
from preview_project import PREVIEW_LABEL

SHA_PATTERN = re.compile(r"[0-9a-f]{40}")
MAINTAINER_PERMISSIONS = {"admin", "maintain", "write"}


def authorize_fork_preview(*, pr_number: int, head_sha: str, requesters: list[str]) -> str:
    if pr_number < 1 or not SHA_PATTERN.fullmatch(head_sha):
        raise ValueError("Enter a pull request number and a full commit SHA.")
    for requester in dict.fromkeys(requesters):
        permission = run_gh(
            "api",
            f"repos/{{owner}}/{{repo}}/collaborators/{requester}/permission",
            "--jq",
            ".permission",
        ).strip()
        if permission not in MAINTAINER_PERMISSIONS:
            raise ValueError("Fork previews require repository write access.")

    pr = json.loads(
        run_gh(
            "pr",
            "view",
            str(pr_number),
            "--json",
            "state,isCrossRepository,labels,headRefOid,baseRefOid",
        )
    )
    if (
        not pr["isCrossRepository"]
        or pr["state"] != "OPEN"
        or pr["headRefOid"] != head_sha
        or not any(label["name"] == PREVIEW_LABEL for label in pr["labels"])
    ):
        raise ValueError(
            "Select an open fork PR with the factory-preview label and its current head SHA."
        )
    base_sha = pr["baseRefOid"]
    if not SHA_PATTERN.fullmatch(base_sha):
        raise ValueError("GitHub did not return a full SHA for the target commit.")
    return str(base_sha)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--requester", action="append", required=True)
    args = parser.parse_args()
    try:
        base_sha = authorize_fork_preview(
            pr_number=args.pr, head_sha=args.head_sha, requesters=args.requester
        )
    except ValueError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError:
        print("::error::Could not verify fork preview approval with GitHub.", file=sys.stderr)
        return 1
    print(f"pr-number={args.pr}\nhead-sha={args.head_sha}\nbase-sha={base_sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
