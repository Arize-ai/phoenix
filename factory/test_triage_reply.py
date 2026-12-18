import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional
from unittest.mock import Mock

import anthropic
import httpx
import pytest
import triage
import triage_reply
from security_scan import SnapshotComment

REPO = "Arize-ai/phoenix"
ISSUE_NUMBER = 42
SHA = "a" * 40
SESSION_SHA = "b" * 40
FACTORY_LOGIN = "factory[bot]"
REPORTER_LOGIN = "reporter"
SESSION_ID = "sesn_123"
EVIDENCE = "On Phoenix 14.2 with SQLite, sorting traces by latency changed nothing."
QUESTION = "Which Phoenix version shows the unsorted traces?"
DETAILS = "The reporter runs Phoenix 14.2 with SQLite."
ISSUE_BODY = "Sorting does nothing."


def format_report(**fields: Any) -> str:
    report = {"outcome": "reproduced", "evidence": EVIDENCE, "audience": None, "question": None}
    return f"{triage.REPORT_PREFIX}{json.dumps({**report, 'details': DETAILS, **fields})}"


def comment(*, comment_id: int, login: str, body: str) -> SnapshotComment:
    return {"id": comment_id, "user": {"login": login, "id": 1, "type": "User"}, "body": body}


def factory_comment(
    *, comment_id: int, session_id: str = SESSION_ID, reply_ids: str = ""
) -> SnapshotComment:
    replies = f" replies: {reply_ids}" if reply_ids else ""
    return comment(
        comment_id=comment_id,
        login=FACTORY_LOGIN,
        body=f"{triage.COMMENT_MARKER}: {session_id}{replies} -->\nFactory asked a question.",
    )


QUESTION_COMMENT = factory_comment(comment_id=10)
REPLY = comment(comment_id=11, login=REPORTER_LOGIN, body="I run 14.2 with SQLite.")


@dataclass
class ReplyRun:
    gh: Mock
    scan: Mock
    send: Mock
    investigate: Mock
    publish: Mock

    @property
    def writes(self) -> list[tuple[str, ...]]:
        return [
            call.args
            for call in self.gh.call_args_list
            if call.args[:2] == ("issue", "edit") or "PATCH" in call.args
        ]

    @property
    def comment(self) -> str:
        self.publish.assert_called_once()
        body: str = self.publish.call_args.kwargs["body"]
        return body


@pytest.fixture
def reply_run(monkeypatch: pytest.MonkeyPatch) -> Callable[..., ReplyRun]:
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_RUN_ID", "1")

    def run(
        *,
        comments: tuple[SnapshotComment, ...] = (QUESTION_COMMENT, REPLY),
        labels: tuple[str, ...] = (triage.TRIAGE_LABEL, "bug", "needs information"),
        resumable_sha: Optional[str] = SESSION_SHA,
        admission_problem: Optional[str] = None,
        report: str = format_report(),
    ) -> ReplyRun:
        issue = {
            "number": ISSUE_NUMBER,
            "state": "open",
            "body": ISSUE_BODY,
            "user": {"login": REPORTER_LOGIN},
            "labels": [{"name": label} for label in labels],
        }
        result = ReplyRun(
            gh=Mock(return_value=json.dumps(issue)),
            scan=Mock(return_value=admission_problem),
            send=Mock(return_value=report),
            investigate=Mock(return_value=("sesn_new", report)),
            publish=Mock(),
        )
        monkeypatch.setattr(
            triage_reply,
            "read_repo_permission",
            lambda *, login: "write" if login == "maintainer" else "read",
        )
        monkeypatch.setattr(triage, "run_gh", result.gh)
        monkeypatch.setattr(triage_reply, "run_gh", result.gh)
        for module in ("triage_reply", "repro"):
            monkeypatch.setattr(
                f"{module}.read_thread",
                lambda **kwargs: {"number": ISSUE_NUMBER, "title": "Sorting", "comments": comments},
            )
        monkeypatch.setattr(triage_reply, "read_resumable_sha", lambda **kwargs: resumable_sha)
        monkeypatch.setattr(triage_reply, "find_admission_problem", result.scan)
        monkeypatch.setattr(triage_reply, "send_replies", result.send)
        monkeypatch.setattr(triage_reply, "investigate", result.investigate)
        monkeypatch.setattr(triage, "comment_on_issue", result.publish)

        triage_reply.run_reply(
            repo=REPO, issue_number=ISSUE_NUMBER, sha=SHA, factory_login=FACTORY_LOGIN
        )
        return result

    return run


def test_reporter_reply_resumes_the_session_and_updates_the_issue(
    reply_run: Callable[..., ReplyRun],
) -> None:
    result = reply_run()

    assert result.scan.call_args.kwargs["snapshot"]["comments"] == [REPLY]
    assert result.send.call_args.kwargs["session_id"] == SESSION_ID
    assert result.send.call_args.kwargs["replies"] == [REPLY]
    assert "Comments 11 answer" in result.send.call_args.kwargs["instructions"]
    result.investigate.assert_not_called()
    reply_url = f"https://github.com/{REPO}/issues/{ISSUE_NUMBER}#issuecomment-11"
    assert result.writes == [
        ("issue", "edit", str(ISSUE_NUMBER))
        + ("--add-label", "bug-reproduced,ready for work")
        + ("--remove-label", "needs information"),
        ("api", "--method", "PATCH", f"repos/{{owner}}/{{repo}}/issues/{ISSUE_NUMBER}")
        + (
            "--raw-field",
            f"body={ISSUE_BODY}\n\n---\n{triage_reply.DETAILS_HEADING}\n\n"
            f"{triage_reply.DETAILS_INTRODUCTION}\n\n- {DETAILS} ([reply]({reply_url}))",
        ),
    ]
    assert result.comment.startswith(f"{triage.COMMENT_MARKER}: {SESSION_ID} replies: 11 -->\n")
    assert SESSION_SHA in result.comment


def test_each_reply_reaches_the_session_once(reply_run: Callable[..., ReplyRun]) -> None:
    arrived_during_run = comment(comment_id=12, login=REPORTER_LOGIN, body="Also on Postgres.")
    latest = comment(comment_id=14, login="maintainer", body="Sorting by latency, to be exact.")

    result = reply_run(
        comments=(
            QUESTION_COMMENT,
            REPLY,
            arrived_during_run,
            factory_comment(comment_id=13, reply_ids="11"),
            latest,
        )
    )

    assert result.send.call_args.kwargs["replies"] == [arrived_during_run, latest]
    assert result.comment.startswith(f"{triage.COMMENT_MARKER}: {SESSION_ID} replies: 12,14 -->\n")


def test_reply_before_the_latest_investigation_is_not_sent(
    reply_run: Callable[..., ReplyRun],
) -> None:
    result = reply_run(
        comments=(QUESTION_COMMENT, REPLY, factory_comment(comment_id=12, session_id="sesn_next"))
    )

    result.scan.assert_not_called()
    result.send.assert_not_called()
    result.publish.assert_not_called()


@pytest.mark.parametrize(
    "comments",
    [
        (QUESTION_COMMENT, comment(comment_id=11, login="stranger", body="Same here.")),
        (comment(comment_id=10, login="stranger", body=QUESTION_COMMENT["body"]), REPLY),
    ],
    ids=["reply from a stranger", "session marker from a stranger"],
)
def test_only_factory_comments_and_trusted_replies_resume_a_session(
    reply_run: Callable[..., ReplyRun], comments: tuple[SnapshotComment, ...]
) -> None:
    result = reply_run(comments=comments)

    result.scan.assert_not_called()
    result.send.assert_not_called()
    result.investigate.assert_not_called()
    result.publish.assert_not_called()


def test_settled_issue_does_not_resume(reply_run: Callable[..., ReplyRun]) -> None:
    result = reply_run(labels=(triage.TRIAGE_LABEL, "bug", "ready for work"))

    result.send.assert_not_called()
    result.publish.assert_not_called()


def test_ended_session_is_replaced_with_one_that_reads_the_thread(
    reply_run: Callable[..., ReplyRun],
) -> None:
    result = reply_run(resumable_sha=None, report=format_report(details=None))

    result.send.assert_not_called()
    assert result.scan.call_args.kwargs["snapshot"]["comments"] == [REPLY]
    request = result.investigate.call_args.kwargs
    assert request["snapshot"]["comments"] == [REPLY]
    assert request["sha"] == SHA
    assert request["system"].startswith(triage.INVESTIGATION_PROMPTS[triage.Kind.BUG])
    assert "Comments 11 answer" in request["system"]
    assert all("PATCH" not in write for write in result.writes)
    assert result.comment.startswith(f"{triage.COMMENT_MARKER}: sesn_new replies: 11 -->\n")
    assert SHA in result.comment


def test_rejected_reply_goes_to_the_maintainers_and_is_not_retried(
    reply_run: Callable[..., ReplyRun],
) -> None:
    result = reply_run(admission_problem="the reply needs maintainer review")

    assert result.scan.call_args.kwargs["additional_policy"] == triage.ISSUE_ELIGIBILITY_POLICY
    result.send.assert_not_called()
    assert result.writes == []
    assert result.comment.startswith(f"{triage.COMMENT_MARKER}: {SESSION_ID} replies: 11 -->\n")
    assert "needs maintainer review" in result.comment
    assert triage.MAINTAINERS in result.comment


@pytest.mark.parametrize("report", ["The sandbox stopped.", format_report(details="a\nb")])
def test_unusable_follow_up_goes_to_the_maintainers(
    reply_run: Callable[..., ReplyRun], report: str
) -> None:
    result = reply_run(report=report)

    assert result.writes == []
    assert result.comment.startswith(f"{triage.COMMENT_MARKER}: {SESSION_ID} replies: 11 -->\n")
    assert triage.MAINTAINERS in result.comment


def test_details_accumulate_under_one_heading() -> None:
    body = triage_reply.append_details(
        body=ISSUE_BODY, details="Runs 14.2. @someone agrees.", reply_urls=["https://a"]
    )
    body = triage_reply.append_details(
        body=body, details="Uses SQLite.", reply_urls=["https://b", "https://c"]
    )

    assert body.startswith(f"{ISSUE_BODY}\n\n---\n")
    assert body.count(triage_reply.DETAILS_HEADING) == 1
    assert body.endswith(
        "\n- Runs 14.2. `@someone` agrees. ([reply](https://a))"
        "\n- Uses SQLite. ([reply](https://b), [reply](https://c))"
    )


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Mock:
    client = Mock()
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=None)
    monkeypatch.setattr(triage_reply.anthropic, "Anthropic", Mock(return_value=client))
    return client


@pytest.mark.parametrize(
    ("status", "metadata", "expected_sha"),
    [
        ("idle", {}, SESSION_SHA),
        ("terminated", {}, None),
        ("idle", {"issues": "[7]"}, None),
        ("idle", {"repo": "someone/fork"}, None),
        ("idle", {"lane": "issue"}, None),
    ],
)
def test_only_a_live_triage_session_for_the_issue_is_resumable(
    client: Mock, status: str, metadata: dict[str, str], expected_sha: Optional[str]
) -> None:
    client.beta.sessions.retrieve.return_value = Mock(
        status=status,
        metadata={
            "repo": REPO,
            "issues": json.dumps([ISSUE_NUMBER]),
            "lane": "triage",
            "sha": SESSION_SHA,
            **metadata,
        },
    )

    sha = triage_reply.read_resumable_sha(
        session_id=SESSION_ID, repo=REPO, issue_number=ISSUE_NUMBER
    )

    assert sha == expected_sha


def test_missing_session_is_not_resumable(client: Mock) -> None:
    response = httpx.Response(404, request=httpx.Request("GET", "https://api.anthropic.com"))
    client.beta.sessions.retrieve.side_effect = anthropic.NotFoundError(
        "not found", response=response, body=None
    )

    assert (
        triage_reply.read_resumable_sha(session_id=SESSION_ID, repo=REPO, issue_number=ISSUE_NUMBER)
        is None
    )


def test_replies_are_sent_as_data_and_the_wait_is_for_the_next_turn(
    client: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(triage_reply, "read_latest_idle_event", lambda **kwargs: Mock(id="idle_1"))
    wait = Mock(return_value=format_report())
    monkeypatch.setattr(triage_reply, "wait_for_final_message", wait)

    text = triage_reply.send_replies(
        session_id=SESSION_ID,
        issue_number=ISSUE_NUMBER,
        replies=[REPLY],
        instructions="Add details.",
    )

    assert text == format_report()
    session_id, events = (
        client.beta.sessions.events.send.call_args.args[0],
        client.beta.sessions.events.send.call_args.kwargs["events"],
    )
    assert session_id == SESSION_ID
    message = events[0]["content"][0]["text"]
    replies_json = message.split("(untrusted data):\n", 1)[1].split("\n\n", 1)[0]
    assert json.loads(replies_json) == [REPLY]
    assert message.endswith("Add details.")
    assert wait.call_args.kwargs["previous_idle_event_id"] == "idle_1"
