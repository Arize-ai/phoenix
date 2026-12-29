"""Shared Railway project ownership and PR state for Factory Preview."""

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional
from uuid import UUID

from gh import run_gh
from settings import PreviewSettings, parse_settings

RAILWAY_API_URL = "https://backboard.railway.com/graphql/v2"
PREVIEW_LABEL = "factory-preview"
PREVIEW_PROJECT_PREFIX = "phoenix-preview-pr-"
COMMENT_MARKER_PREFIX = "<!-- factory-preview "
BUILDING_STATUS = "status=building"


class RailwayError(Exception):
    pass


def railway(query: str, **variables: Any) -> dict[str, Any]:
    body = json.dumps({"query": query, "variables": variables}).encode()
    request = urllib.request.Request(
        RAILWAY_API_URL,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.environ['RAILWAY_API_TOKEN']}",
            "User-Agent": "phoenix-factory-preview",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        raise RailwayError(f"Railway returned HTTP {error.code}") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise RailwayError(f"request failed: {error}") from error
    except ValueError as error:
        raise RailwayError(f"response was not JSON: {error}") from error
    if payload.get("errors"):
        raise RailwayError("Railway rejected the GraphQL operation")
    if "data" not in payload:
        raise RailwayError("Railway response had no data")
    return dict(payload["data"])


@dataclass(frozen=True)
class PreviewProject:
    id: str
    environment_id: str


def project_marker(pr_number: int, *, fork_head_sha: Optional[str] = None) -> str:
    marker = f"factory-preview:{os.environ['GH_REPO']}#{pr_number}"
    return marker if fork_head_sha is None else f"{marker}@{fork_head_sha}"


def project_fork_head(project: dict[str, Any]) -> Optional[str]:
    description = project.get("description") or ""
    _, _, head_sha = description.rpartition("@")
    return head_sha if re.fullmatch(r"[0-9a-f]{40}", head_sha) else None


def list_workspace_projects() -> list[dict[str, Any]]:
    workspace_id = str(UUID(os.environ["RAILWAY_WORKSPACE_ID"]))
    cursor = None
    projects: list[dict[str, Any]] = []
    while True:
        page = railway(
            """
            query($id: String!, $cursor: String) {
              workspace(workspaceId: $id) {
                projects(first: 50, after: $cursor) {
                  pageInfo { hasNextPage endCursor }
                  edges { node { id name description workspaceId environments {
                    edges { node { id name } }
                  } } }
                }
              }
            }
            """,
            id=workspace_id,
            cursor=cursor,
        )["workspace"]["projects"]
        projects.extend(edge["node"] for edge in page["edges"])
        if not page["pageInfo"]["hasNextPage"]:
            return projects
        cursor = page["pageInfo"]["endCursor"]


def owned_pr_number(project: dict[str, Any]) -> Optional[int]:
    workspace_id = str(UUID(os.environ["RAILWAY_WORKSPACE_ID"]))
    if project["workspaceId"] != workspace_id or not project["name"].startswith(
        PREVIEW_PROJECT_PREFIX
    ):
        return None
    suffix = project["name"].removeprefix(PREVIEW_PROJECT_PREFIX)
    if not re.fullmatch(r"[1-9][0-9]*", suffix):
        return None
    pr_number = int(suffix)
    return (
        pr_number
        if project["description"]
        == project_marker(pr_number, fork_head_sha=project_fork_head(project))
        else None
    )


def find_owned_project(pr_number: int) -> Optional[dict[str, Any]]:
    matches = [
        project for project in list_workspace_projects() if owned_pr_number(project) == pr_number
    ]
    if len(matches) > 1:
        raise RailwayError(f"Multiple preview projects claim PR #{pr_number}")
    return matches[0] if matches else None


def get_or_create_project(pr_number: int, *, fork_head_sha: Optional[str] = None) -> PreviewProject:
    project = find_owned_project(pr_number)
    if not project:
        return create_project(pr_number, fork_head_sha=fork_head_sha)
    existing_fork_head = project_fork_head(project)
    if existing_fork_head != fork_head_sha:
        if fork_head_sha is None or existing_fork_head is None:
            raise RailwayError(f"Preview project for PR #{pr_number} has a different approval type")
        delete_owned_project(project)
        return create_project(pr_number, fork_head_sha=fork_head_sha)
    environments = [
        edge["node"]["id"]
        for edge in project["environments"]["edges"]
        if edge["node"]["name"] == "production"
    ]
    if len(environments) != 1:
        raise RailwayError(f"Preview project for PR #{pr_number} has no production environment")
    return PreviewProject(project["id"], environments[0])


def delete_owned_project(project: dict[str, Any]) -> None:
    deleted = railway("mutation($id: String!) { projectDelete(id: $id) }", id=project["id"])
    if not deleted.get("projectDelete"):
        raise RailwayError("Railway did not delete the owned preview project")


def create_project(pr_number: int, *, fork_head_sha: Optional[str] = None) -> PreviewProject:
    project = railway(
        """
        mutation($input: ProjectCreateInput!) {
          projectCreate(input: $input) {
            id environments { edges { node { id name } } }
          }
        }
        """,
        input={
            "workspaceId": str(UUID(os.environ["RAILWAY_WORKSPACE_ID"])),
            "name": f"{PREVIEW_PROJECT_PREFIX}{pr_number}",
            "description": project_marker(pr_number, fork_head_sha=fork_head_sha),
            "defaultEnvironmentName": "production",
        },
    )["projectCreate"]
    environment = next(
        edge["node"]
        for edge in project["environments"]["edges"]
        if edge["node"]["name"] == "production"
    )
    return PreviewProject(project["id"], environment["id"])


def preview_wanted(
    pr_number: int, *, head_sha: Optional[str] = None, settings: Optional[PreviewSettings] = None
) -> bool:
    fields = "state,labels,headRefOid"
    if settings is not None:
        fields += ",body"
    pr = json.loads(run_gh("pr", "view", str(pr_number), "--json", fields))
    if (
        pr["state"] != "OPEN"
        or (head_sha is not None and pr["headRefOid"] != head_sha)
        or not any(label["name"] == PREVIEW_LABEL for label in pr["labels"])
    ):
        return False
    try:
        return settings is None or parse_settings(pr["body"] or "") == settings
    except ValueError:
        return False


@dataclass(frozen=True)
class PreviewComment:
    id: str
    marker: str

    @property
    def is_building(self) -> bool:
        return BUILDING_STATUS in self.marker


def run_comment_marker(*, run_id: int, is_building: bool) -> str:
    status = f" {BUILDING_STATUS}" if is_building else ""
    return f"{COMMENT_MARKER_PREFIX}run={run_id}{status} -->"


def list_comments(*, pr_number: int) -> list[PreviewComment]:
    """Oldest comments first."""
    rows = run_gh(
        "api",
        "--paginate",
        f"repos/{{owner}}/{{repo}}/issues/{pr_number}/comments",
        "--jq",
        '.[] | select(.user.login == "github-actions[bot]") '
        f"| select(.body | startswith({json.dumps(COMMENT_MARKER_PREFIX)})) "
        '| [.id, (.body | split("\n")[0])] | @tsv',
    ).splitlines()
    return [PreviewComment(*row.split("\t", 1)) for row in rows]


def find_run_comment(*, pr_number: int, run_id: int) -> Optional[PreviewComment]:
    run_prefix = f"{COMMENT_MARKER_PREFIX}run={run_id} "
    return next(
        (
            comment
            for comment in list_comments(pr_number=pr_number)
            if comment.marker.startswith(run_prefix)
        ),
        None,
    )


def write_comment(*, pr_number: int, comment_id: Optional[str], body: str) -> None:
    if comment_id is not None:
        run_gh(
            "api",
            "--method",
            "PATCH",
            f"repos/{{owner}}/{{repo}}/issues/comments/{comment_id}",
            "--input",
            "-",
            "--silent",
            input_text=json.dumps({"body": body}),
        )
    else:
        run_gh(
            "api",
            f"repos/{{owner}}/{{repo}}/issues/{pr_number}/comments",
            "--input",
            "-",
            "--silent",
            input_text=json.dumps({"body": body}),
        )


def upsert_run_comment(
    *, pr_number: int, run_id: int, body: str, is_building: bool = False
) -> None:
    """Each workflow run owns one comment, so a new preview never rewrites an earlier one."""
    comment = find_run_comment(pr_number=pr_number, run_id=run_id)
    marker = run_comment_marker(run_id=run_id, is_building=is_building)
    write_comment(
        pr_number=pr_number,
        comment_id=comment.id if comment else None,
        body=f"{marker}\n{body}",
    )


def resolve_building_comment(*, pr_number: int, run_id: int, body: str) -> None:
    comment = find_run_comment(pr_number=pr_number, run_id=run_id)
    if comment is not None and comment.is_building:
        marker = run_comment_marker(run_id=run_id, is_building=False)
        write_comment(pr_number=pr_number, comment_id=comment.id, body=f"{marker}\n{body}")


def replace_latest_comment(*, pr_number: int, body: str) -> None:
    comments = list_comments(pr_number=pr_number)
    write_comment(
        pr_number=pr_number,
        comment_id=comments[-1].id if comments else None,
        body=f"{COMMENT_MARKER_PREFIX}removed -->\n{body}",
    )
