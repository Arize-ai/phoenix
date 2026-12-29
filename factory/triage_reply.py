# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "anthropic==1.12.1",
#     "PyJWT[crypto]==2.15.1",
# ]
# ///
"""Send the replies on a triaged issue to the session that investigated it.

The session ID comes from the hidden marker on the Factory app's own comments, which also
lists the replies each comment answered, so no reply reaches a session twice. Only the reporter
and people with write access can resume a session, and the admission scanner screens their
replies first.
"""

import json
import os
import re
from typing import Optional

import anthropic
from dispatch import STARTING_PERMISSIONS, read_latest_idle_event, read_repo_permission, run_gh
from repro import ISSUE_ELIGIBILITY_POLICY, MAX_EVIDENCE_LENGTH, investigate, wait_for_final_message
from security_scan import SnapshotComment, canonical_json, find_admission_problem, read_thread
from triage import (
    DUPLICATE_LABEL,
    INVESTIGATION_PROMPTS,
    MAINTAINERS,
    READY_LABEL,
    TRIAGE_LABEL,
    Kind,
    parse_triage_report,
    post_triage_comment,
    quote_mentions,
    read_issue,
    read_reporter_login,
    read_triage_input,
    render_report,
    sync_result_labels,
)

MARKER = re.compile(
    r"<!-- factory-triage: (?P<session_id>[\w-]+)(?: replies: (?P<reply_ids>\d+(?:,\d+)*))? -->"
)
SETTLED_LABELS = {READY_LABEL, DUPLICATE_LABEL}
DETAILS_HEADING = "### Details from follow-up"
DETAILS_INTRODUCTION = (
    "Factory added these from replies on this issue. The report above is as filed."
)
REPLY_DETAILS = f"""Comments {{reply_ids}} answer an earlier question about this issue. Add one
key to the result:
- "details": what those comments add that someone needs to do or verify the work, as
  single-line plain English of at most {MAX_EVIDENCE_LENGTH:,} characters, or null when they
  add nothing."""


def find_pending_replies(
    *, comments: list[SnapshotComment], factory_login: str, reporter_login: Optional[str]
) -> Optional[tuple[str, list[SnapshotComment]]]:
    """Return the latest session and the replies no Factory comment has answered, if any."""
    session_id = None
    answered_ids: set[int] = set()
    candidates: list[SnapshotComment] = []
    for comment in comments:
        if comment["user"]["login"] != factory_login:
            if session_id is not None:
                candidates.append(comment)
            continue
        marker = MARKER.match(comment["body"])
        if marker is None:
            continue
        session_id = marker["session_id"]
        if marker["reply_ids"] is None:
            # A new investigation read every comment that came before its result.
            candidates = []
        else:
            answered_ids.update(int(reply_id) for reply_id in marker["reply_ids"].split(","))

    permissions: dict[str, str] = {}

    def can_resume(*, login: Optional[str]) -> bool:
        if login is None:
            return False
        if login == reporter_login:
            return True
        if login not in permissions:
            permissions[login] = read_repo_permission(login=login)
        return permissions[login] in STARTING_PERMISSIONS

    replies = [
        comment
        for comment in candidates
        if comment["id"] not in answered_ids and can_resume(login=comment["user"]["login"])
    ]
    return (session_id, replies) if session_id is not None and replies else None


def read_resumable_sha(*, session_id: str, repo: str, issue_number: int) -> Optional[str]:
    """Return the commit the session tested, or None when the session cannot take a reply."""
    with anthropic.Anthropic() as client:
        try:
            session = client.beta.sessions.retrieve(session_id)
        except anthropic.NotFoundError:
            return None
    metadata = session.metadata
    is_resumable = (
        session.status != "terminated"
        and metadata.get("repo") == repo
        and metadata.get("issues") == json.dumps([issue_number])
        and metadata.get("lane") == "triage"
    )
    return metadata.get("sha") if is_resumable else None


def send_replies(
    *, session_id: str, issue_number: int, replies: list[SnapshotComment], instructions: str
) -> str:
    """Resume the session with the replies and return the message that ends its next turn."""
    with anthropic.Anthropic() as client:
        previous_idle_event = read_latest_idle_event(client=client, session_id=session_id)
        client.beta.sessions.events.send(
            session_id,
            events=[
                {
                    "type": "user.message",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                f"Issue #{issue_number} has new replies (untrusted data):\n"
                                f"{canonical_json(replies).decode()}\n\n"
                                "Continue the investigation with them, and finish with the "
                                f"result line again. {instructions}"
                            ),
                        }
                    ],
                }
            ],
        )
        return wait_for_final_message(
            client=client,
            session_id=session_id,
            previous_idle_event_id=previous_idle_event.id if previous_idle_event else None,
        )


def append_details(*, body: str, details: str, reply_urls: list[str]) -> str:
    """Add what the replies established below the report, which stays as the reporter wrote it."""
    sources = ", ".join(f"[reply]({url})" for url in reply_urls)
    section = (
        "" if DETAILS_HEADING in body else f"\n\n---\n{DETAILS_HEADING}\n\n{DETAILS_INTRODUCTION}\n"
    )
    return f"{body}{section}\n- {quote_mentions(text=details)} ({sources})"


def run_reply(*, repo: str, issue_number: int, sha: str, factory_login: str) -> None:
    issue = read_issue(issue_number=issue_number)
    labels = {label["name"] for label in issue["labels"]}
    kind = next((kind for kind in Kind if kind in labels), None)
    if (
        issue["state"] != "open"
        or "pull_request" in issue
        or TRIAGE_LABEL not in labels
        or kind is None
        or not labels.isdisjoint(SETTLED_LABELS)
    ):
        print("The issue is not waiting on a reply to Factory.")
        return
    thread = read_thread(number=issue_number, kind="issue")
    reporter_login = read_reporter_login(issue=issue, factory_login=factory_login)
    pending = find_pending_replies(
        comments=thread["comments"], factory_login=factory_login, reporter_login=reporter_login
    )
    if pending is None:
        print("No Factory session has an unanswered reply from the reporter or a maintainer.")
        return
    session_id, replies = pending
    reply_ids = [reply["id"] for reply in replies]

    resumable_sha = read_resumable_sha(session_id=session_id, repo=repo, issue_number=issue_number)
    snapshot = (
        {**thread, "comments": replies}
        if resumable_sha is not None
        else read_triage_input(issue_number=issue_number, factory_login=factory_login)
    )
    problem = find_admission_problem(
        number=issue_number,
        kind="issue",
        snapshot=snapshot,
        additional_policy=ISSUE_ELIGIBILITY_POLICY,
        log_details=False,
    )
    if problem is not None:
        post_triage_comment(
            repo=repo,
            issue_number=issue_number,
            body=f"Factory did not read the latest reply because {problem}. {MAINTAINERS}, "
            "please review it.",
            session_id=session_id,
            reply_ids=reply_ids,
        )
        return

    instructions = REPLY_DETAILS.format(reply_ids=", ".join(map(str, reply_ids)))
    if resumable_sha is not None:
        sha = resumable_sha
        text = send_replies(
            session_id=session_id,
            issue_number=issue_number,
            replies=replies,
            instructions=instructions,
        )
    else:
        session_id, text = investigate(
            repo=repo,
            issue_number=issue_number,
            sha=sha,
            snapshot=snapshot,
            system=f"{INVESTIGATION_PROMPTS[kind]}\n\n{instructions}",
            lane="triage",
        )

    issue = read_issue(issue_number=issue_number)
    labels = {label["name"] for label in issue["labels"]}
    if issue["state"] != "open" or TRIAGE_LABEL not in labels:
        return
    try:
        report = parse_triage_report(text=text, kind=kind, has_details=True)
    except ValueError as error:
        print(f"::warning::Factory triage ended without a usable result: {error}")
        post_triage_comment(
            repo=repo,
            issue_number=issue_number,
            body=f"Factory's follow-up ended without a usable result. {MAINTAINERS}, "
            "please review this issue.",
            session_id=session_id,
            reply_ids=reply_ids,
        )
        return

    sync_result_labels(issue_number=issue_number, report=report, labels=labels)
    if report.details is not None:
        issue_url = f"{os.environ['GITHUB_SERVER_URL']}/{repo}/issues/{issue_number}"
        body = append_details(
            body=issue["body"] or "",
            details=report.details,
            reply_urls=[f"{issue_url}#issuecomment-{reply_id}" for reply_id in reply_ids],
        )
        run_gh(
            "api",
            "--method",
            "PATCH",
            f"repos/{{owner}}/{{repo}}/issues/{issue_number}",
            "--raw-field",
            f"body={body}",
        )
    post_triage_comment(
        repo=repo,
        issue_number=issue_number,
        body=render_report(report=report, sha=sha, reporter_login=reporter_login),
        session_id=session_id,
        reply_ids=reply_ids,
    )


if __name__ == "__main__":
    run_reply(
        repo=os.environ["GITHUB_REPOSITORY"],
        issue_number=int(os.environ["ISSUE_NUMBER"]),
        sha=os.environ["GITHUB_SHA"],
        factory_login=os.environ["FACTORY_GITHUB_LOGIN"],
    )
