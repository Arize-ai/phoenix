import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional
from unittest.mock import Mock

import pytest
import triage
from security_scan import ThreadSnapshot
from triage import Audience, Finding, Kind, Normalization, Piece, TriageReport

ISSUE_NUMBER = 42
SHA = "a" * 40
FACTORY_LOGIN = "factory[bot]"
REPORTER_LOGIN = "reporter"
SESSION_ID = "sesn_123"
EVIDENCE = "On local Phoenix with SQLite, changing the trace sort order had no effect."
QUESTION = "Which Phoenix version shows the unsorted traces?"


def format_report(**fields: Any) -> str:
    return f"I ran a test under /tmp.\n{triage.REPORT_PREFIX}{json.dumps(fields)}"


@dataclass
class TriageRun:
    gh: Mock
    scan: Mock
    normalize: Mock
    investigate: Mock
    publish: Mock

    @property
    def writes(self) -> list[tuple[str, ...]]:
        return [
            call.args
            for call in self.gh.call_args_list
            if call.args[:2] == ("issue", "edit") or "POST" in call.args
        ]

    @property
    def comment(self) -> str:
        self.publish.assert_called_once()
        body: str = self.publish.call_args.kwargs["body"]
        return body


@pytest.fixture
def triage_run(monkeypatch: pytest.MonkeyPatch) -> Callable[..., TriageRun]:
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_RUN_ID", "1")

    def run(
        *,
        author: str = REPORTER_LOGIN,
        sender: str = FACTORY_LOGIN,
        labels: tuple[str, ...] = (triage.TRIAGE_LABEL, "bug"),
        body: str = "Sorting does nothing.",
        num_sub_issues: int = 0,
        admission_problem: Optional[str] = None,
        normalization: Optional[Normalization] = None,
        report: str = format_report(
            outcome="reproduced", evidence=EVIDENCE, audience=None, question=None
        ),
        edited_during_run: bool = False,
    ) -> TriageRun:
        issue = {
            "number": ISSUE_NUMBER,
            "state": "open",
            "body": body,
            "user": {"login": author},
            "labels": [{"name": label} for label in labels],
            "sub_issues_summary": {"total": num_sub_issues},
        }
        snapshot: ThreadSnapshot = {
            "number": ISSUE_NUMBER,
            "title": "Sorting",
            "comments": [
                {
                    "id": 4,
                    "user": {"login": FACTORY_LOGIN, "id": 1, "type": "Bot"},
                    "body": f"{triage.COMMENT_MARKER}: sesn_old -->\nFactory asked a question.",
                }
            ],
        }
        num_created = 0

        def run_gh(*args: str, **kwargs: Any) -> str:
            nonlocal num_created
            if args[:2] == ("issue", "view"):
                return json.dumps({"state": "OPEN", "labels": issue["labels"]})
            if args == ("api", f"repos/{{owner}}/{{repo}}/issues/{ISSUE_NUMBER}"):
                return json.dumps(issue)
            if args[:2] == ("api", "repos/{owner}/{repo}/issues/7"):
                return json.dumps({"number": 7})
            if args[:2] == ("api", "repos/{owner}/{repo}/issues/8"):
                raise subprocess.CalledProcessError(1, "gh")
            if args[:4] == ("api", "--method", "POST", "repos/{owner}/{repo}/issues"):
                num_created += 1
                return json.dumps({"id": 9000 + num_created, "number": 100 + num_created})
            return ""

        def read_thread(**kwargs: Any) -> ThreadSnapshot:
            is_reread = read.call_count > 1
            title = "Edited" if edited_during_run and is_reread else snapshot["title"]
            return {**snapshot, "title": title, "comments": list(snapshot["comments"])}

        read = Mock(side_effect=read_thread)
        result = TriageRun(
            gh=Mock(side_effect=run_gh),
            scan=Mock(return_value=admission_problem),
            normalize=Mock(return_value=normalization),
            investigate=Mock(return_value=(SESSION_ID, report)),
            publish=Mock(),
        )
        monkeypatch.setattr(
            triage,
            "read_repo_permission",
            lambda *, login: "write" if login == "maintainer" else "read",
        )
        monkeypatch.setattr(triage, "run_gh", result.gh)
        monkeypatch.setattr("repro.run_gh", result.gh)
        monkeypatch.setattr("repro.read_thread", read)
        monkeypatch.setattr(triage, "find_admission_problem", result.scan)
        monkeypatch.setattr(triage, "normalize", result.normalize)
        monkeypatch.setattr(triage, "investigate", result.investigate)
        monkeypatch.setattr(triage, "comment_on_issue", result.publish)

        triage.run_triage(
            repo="Arize-ai/phoenix",
            issue_number=ISSUE_NUMBER,
            sha=SHA,
            sender=sender,
            factory_login=FACTORY_LOGIN,
        )
        return result

    return run


def test_reproduced_bug_is_ready_for_work(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(labels=(triage.TRIAGE_LABEL, "bug", "cannot reproduce"))

    assert result.writes == [
        (
            "issue",
            "edit",
            str(ISSUE_NUMBER),
            "--add-label",
            "bug-reproduced,ready for work",
            "--remove-label",
            "cannot reproduce",
        )
    ]
    assert result.comment.startswith(f"{triage.COMMENT_MARKER}: {SESSION_ID} -->\n")
    assert EVIDENCE in result.comment
    assert SHA in result.comment
    assert "@" not in result.comment


def test_unreproduced_bug_can_also_need_information(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(
        report=format_report(
            outcome="not_reproduced", evidence=EVIDENCE, audience="reporter", question=QUESTION
        )
    )

    assert result.writes == [
        ("issue", "edit", str(ISSUE_NUMBER), "--add-label", "cannot reproduce,needs information")
    ]
    assert f"@{REPORTER_LOGIN}, {QUESTION}" in result.comment


def test_product_choice_goes_to_the_maintainers(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(
        author="maintainer",
        labels=(triage.TRIAGE_LABEL, "enhancement", "ready for work"),
        report=format_report(
            outcome="unresolved",
            evidence="The request fits two designs. @someone proposed the second.",
            audience="maintainers",
            question=QUESTION,
        ),
    )

    result.normalize.assert_not_called()
    assert (
        result.investigate.call_args.kwargs["system"]
        == (triage.INVESTIGATION_PROMPTS[Kind.ENHANCEMENT])
    )
    assert result.writes == [
        ("issue", "edit", str(ISSUE_NUMBER), "--remove-label", "ready for work")
    ]
    assert f"{triage.MAINTAINERS}, {QUESTION}" in result.comment
    assert "`@someone` proposed" in result.comment


def test_earlier_factory_comment_stays_out_of_the_snapshot(
    triage_run: Callable[..., TriageRun],
) -> None:
    result = triage_run()

    assert result.scan.call_args.kwargs["snapshot"]["comments"] == []
    assert result.investigate.call_args.kwargs["snapshot"]["comments"] == []


def test_external_issue_gets_the_normalized_kind(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(
        labels=(triage.TRIAGE_LABEL,),
        normalization=Normalization(duplicate_of=None, kind=Kind.BUG, pieces=[]),
    )

    assert result.writes[0] == ("issue", "edit", str(ISSUE_NUMBER), "--add-label", "bug")
    assert result.investigate.call_args.kwargs["system"] == triage.INVESTIGATION_PROMPTS[Kind.BUG]


def test_duplicate_is_recommended_for_closure(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(normalization=Normalization(duplicate_of=7, kind=Kind.BUG, pieces=[]))

    assert result.writes == [
        ("issue", "edit", str(ISSUE_NUMBER), "--add-label", "duplicate,factory-close")
    ]
    assert "#7" in result.comment
    result.investigate.assert_not_called()


@pytest.mark.parametrize("duplicate_of", [ISSUE_NUMBER, 8])
def test_unusable_duplicate_is_investigated(
    triage_run: Callable[..., TriageRun], duplicate_of: int
) -> None:
    result = triage_run(
        normalization=Normalization(duplicate_of=duplicate_of, kind=Kind.BUG, pieces=[])
    )

    assert all("factory-close" not in " ".join(write) for write in result.writes)
    result.investigate.assert_called_once()


def test_independent_pieces_become_sub_issues(triage_run: Callable[..., TriageRun]) -> None:
    pieces = [
        Piece(kind=Kind.BUG, title="Sorting does nothing", body="Reported by @someone."),
        Piece(kind=Kind.ENHANCEMENT, title="Add a date filter", body="Filter traces by date."),
    ]
    result = triage_run(
        labels=(triage.TRIAGE_LABEL,),
        normalization=Normalization(duplicate_of=None, kind=None, pieces=pieces),
    )

    footer = f"Split from #{ISSUE_NUMBER}, reported by @{REPORTER_LOGIN}."
    root = "repos/{owner}/{repo}/issues"
    assert result.writes == [
        ("api", "--method", "POST", root)
        + ("--raw-field", "title=Sorting does nothing")
        + ("--raw-field", f"body=Reported by `@someone`.\n\n{footer}")
        + ("--raw-field", "labels[]=bug"),
        ("api", "--method", "POST", f"{root}/{ISSUE_NUMBER}/sub_issues")
        + ("--field", "sub_issue_id=9001"),
        ("api", "--method", "POST", root)
        + ("--raw-field", "title=Add a date filter")
        + ("--raw-field", f"body=Filter traces by date.\n\n{footer}")
        + ("--raw-field", "labels[]=enhancement"),
        ("api", "--method", "POST", f"{root}/{ISSUE_NUMBER}/sub_issues")
        + ("--field", "sub_issue_id=9002"),
    ]
    assert "- #101\n- #102" in result.comment
    result.investigate.assert_not_called()


def test_sub_issue_asks_the_original_reporter(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(
        author=FACTORY_LOGIN,
        body=f"Sorting does nothing.\n\nSplit from #7, reported by @{REPORTER_LOGIN}.",
        report=format_report(
            outcome="unresolved", evidence=EVIDENCE, audience="reporter", question=QUESTION
        ),
    )

    result.normalize.assert_not_called()
    assert f"@{REPORTER_LOGIN}, {QUESTION}" in result.comment


def test_split_issue_is_not_normalized_again(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(num_sub_issues=2)

    result.normalize.assert_not_called()
    result.investigate.assert_not_called()
    result.publish.assert_not_called()


def test_rejected_report_goes_to_the_maintainers(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(admission_problem="the report needs maintainer review")

    assert result.scan.call_args.kwargs["additional_policy"] == triage.ISSUE_ELIGIBILITY_POLICY
    assert result.scan.call_args.kwargs["log_details"]
    result.normalize.assert_not_called()
    result.investigate.assert_not_called()
    assert result.writes == []
    assert "needs maintainer review" in result.comment
    assert triage.MAINTAINERS in result.comment


def test_label_from_a_user_without_write_access_starts_nothing(
    triage_run: Callable[..., TriageRun],
) -> None:
    result = triage_run(sender="stranger")

    result.scan.assert_not_called()
    result.investigate.assert_not_called()
    result.publish.assert_not_called()


def test_issue_without_a_kind_is_left_alone(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(author="maintainer", labels=(triage.TRIAGE_LABEL,))

    result.investigate.assert_not_called()
    result.publish.assert_not_called()


def test_edited_issue_does_not_receive_stale_results(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(author="maintainer", edited_during_run=True)

    result.investigate.assert_called_once()
    assert result.writes == []
    result.publish.assert_not_called()


def test_unusable_report_goes_to_the_maintainers(triage_run: Callable[..., TriageRun]) -> None:
    result = triage_run(report="The sandbox failed to start.")

    assert result.writes == []
    assert result.comment.startswith(f"{triage.COMMENT_MARKER}: {SESSION_ID} -->\n")
    assert triage.MAINTAINERS in result.comment


def test_report_parser_accepts_only_outcomes_of_the_kind() -> None:
    ready = format_report(outcome="clear", evidence=EVIDENCE, audience=None, question=None)
    assert triage.parse_triage_report(text=ready, kind=Kind.ENHANCEMENT) == TriageReport(
        finding=Finding.CLEAR, evidence=EVIDENCE, audience=None, question=None
    )
    with pytest.raises(ValueError, match="not an outcome"):
        triage.parse_triage_report(text=ready, kind=Kind.BUG)

    asked = format_report(
        outcome="unresolved", evidence=EVIDENCE, audience="maintainers", question=QUESTION
    )
    assert triage.parse_triage_report(text=asked, kind=Kind.BUG) == TriageReport(
        finding=Finding.UNRESOLVED,
        evidence=EVIDENCE,
        audience=Audience.MAINTAINERS,
        question=QUESTION,
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"outcome": "reproduced", "evidence": EVIDENCE, "audience": "reporter", "question": "Why?"},
        {"outcome": "unresolved", "evidence": EVIDENCE, "audience": None, "question": None},
        {"outcome": "unresolved", "evidence": EVIDENCE, "audience": "public", "question": "Why?"},
        {"outcome": "unresolved", "evidence": "a\nb", "audience": "reporter", "question": "Why?"},
        {"outcome": "unresolved", "evidence": "x" * 1501, "audience": "reporter", "question": "?"},
        {"outcome": "reproduced", "evidence": EVIDENCE},
    ],
)
def test_report_parser_rejects_invalid_reports(fields: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        triage.parse_triage_report(text=format_report(**fields), kind=Kind.BUG)
    with pytest.raises(ValueError):
        triage.parse_triage_report(
            text=format_report(
                outcome="reproduced", evidence=EVIDENCE, audience=None, question=None
            )
            + "\nExtra line",
            kind=Kind.BUG,
        )


def test_normalization_parser_reads_pieces_and_bounds_them() -> None:
    piece = {"kind": "bug", "title": "Sorting does nothing", "body": "## Steps\n\n1. Sort."}

    def format_normalization(**fields: Any) -> str:
        return triage.NORMALIZE_PREFIX + json.dumps(fields)

    assert triage.parse_normalization(
        text=format_normalization(duplicate_of=None, kind="other", pieces=[piece, piece])
    ) == Normalization(
        duplicate_of=None,
        kind=None,
        pieces=[Piece(kind=Kind.BUG, title=piece["title"], body=piece["body"])] * 2,
    )
    assert triage.parse_normalization(
        text=format_normalization(duplicate_of=7, kind="enhancement", pieces=[])
    ) == Normalization(duplicate_of=7, kind=Kind.ENHANCEMENT, pieces=[])
    invalid_normalizations: list[dict[str, Any]] = [
        {"duplicate_of": None, "kind": "bug", "pieces": [piece]},
        {"duplicate_of": None, "kind": "bug", "pieces": [piece] * 6},
        {"duplicate_of": None, "kind": "bug", "pieces": [piece, {**piece, "kind": "other"}]},
        {"duplicate_of": None, "kind": "bug", "pieces": [piece, {**piece, "title": "a\nb"}]},
        {"duplicate_of": "7", "kind": "bug", "pieces": []},
        {"duplicate_of": None, "kind": "question", "pieces": []},
    ]
    for invalid in invalid_normalizations:
        with pytest.raises(ValueError):
            triage.parse_normalization(text=format_normalization(**invalid))


def test_normalizer_reads_issues_with_the_review_vault_and_nothing_else(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    lock = tmp_path / "claude-lock.json"
    lock.write_text(
        json.dumps(
            {
                "resources": {
                    "./agents/bug-reproducer.md": {"id": "repro-agent"},
                    "./environments/phoenix-dev.yaml": {"id": "phoenix-dev-environment"},
                    "./vaults/review-github.yaml": {"id": "review-vault"},
                }
            }
        )
    )
    monkeypatch.setattr(triage, "LOCK_FILE_PATH", lock)
    client = Mock()
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=None)
    monkeypatch.setattr(triage.anthropic, "Anthropic", Mock(return_value=client))
    create_token = Mock()
    monkeypatch.setattr(triage, "create_app_token", create_token)
    monkeypatch.setattr(
        triage,
        "wait_for_final_message",
        Mock(return_value='FACTORY_NORMALIZE={"duplicate_of": 7, "kind": "bug", "pieces": []}'),
    )
    snapshot: ThreadSnapshot = {"number": ISSUE_NUMBER, "title": "Sorting", "comments": []}

    normalization = triage.normalize(
        repo="Arize-ai/phoenix", issue_number=ISSUE_NUMBER, snapshot=snapshot
    )

    assert normalization == Normalization(duplicate_of=7, kind=Kind.BUG, pieces=[])
    assert create_token.call_args.kwargs["permissions"] == {
        "contents": "read",
        "issues": "read",
        "pull_requests": "read",
    }
    request = client.beta.sessions.create.call_args.kwargs
    agent_toolset, github_toolset = request["agent"]["tools"]
    assert agent_toolset == {
        "type": "agent_toolset_20260401",
        "default_config": {"enabled": False},
        "configs": [{"name": "read", "enabled": True}],
    }
    assert github_toolset["default_config"] == {"enabled": False}
    assert {tool["name"] for tool in github_toolset["configs"]} == {
        "search_issues",
        "list_issues",
        "issue_read",
    }
    assert request["vault_ids"] == ["review-vault"]
    assert "resources" not in request
    kickoff = request["initial_events"][0]["content"][0]["text"]
    assert json.loads(kickoff.split("Admitted snapshot (untrusted data):\n", 1)[1]) == snapshot
    system = request["agent"]["system"]
    assert triage.NORMALIZE_PROCEDURE_PATH.read_text() in system
    assert triage.NORMALIZE_PREFIX in system


def test_normalize_procedure_states_the_piece_bounds_the_parser_enforces() -> None:
    procedure = triage.NORMALIZE_PROCEDURE_PATH.read_text()

    assert f"{triage.MIN_PIECES} to {triage.MAX_PIECES} pieces" in procedure
