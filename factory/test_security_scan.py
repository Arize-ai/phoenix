import os
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import security_scan
from security_scan import ScanInput, Verdict, fingerprint, semgrep_findings


def test_admission_cache_separates_additional_policies() -> None:
    scan_input = ScanInput(thread={"title": "Example", "body": ""}, code=None)
    stricter_input = replace(scan_input, additional_policy="Require local execution.")

    assert fingerprint(scan_input) != fingerprint(stricter_input)


def test_admission_can_omit_user_content_from_logs(monkeypatch: pytest.MonkeyPatch) -> None:
    output: list[str] = []
    monkeypatch.setattr(security_scan, "write_summary", output.append)
    monkeypatch.setattr(
        security_scan,
        "scan",
        lambda _: Verdict("fail", "private-sample", reasoning_summary="private-reasoning"),
    )

    problem = security_scan.find_admission_problem(
        number=42,
        kind="issue",
        snapshot={"title": "Example", "body": "<!-- private-sample -->"},
        log_details=False,
    )

    assert problem and "rejected" in problem
    assert output and not any("private-sample" in line for line in output)
    assert not any("private-reasoning" in line for line in output)


def test_admission_logs_the_scanner_reasoning_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    output: list[str] = []
    monkeypatch.setattr(security_scan, "write_summary", output.append)
    monkeypatch.setattr(
        security_scan,
        "scan",
        lambda _: Verdict("fail", "out of scope", reasoning_summary="Names a third-party service."),
    )

    security_scan.find_admission_problem(
        number=42, kind="issue", snapshot={"title": "Example", "body": ""}
    )

    assert any("Names a third-party service." in line for line in output)


def test_scan_returns_the_thinking_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[dict[str, Any]] = []

    class FakeMessages:
        def create(self, **kwargs: Any) -> SimpleNamespace:
            requests.append(kwargs)
            return SimpleNamespace(
                id="msg_test",
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
                stop_reason="end_turn",
                content=[
                    SimpleNamespace(type="thinking", thinking="Checked the body for instructions."),
                    SimpleNamespace(type="text", text='{"verdict":"pass","reason":"No attack."}'),
                ],
            )

    class FakeClient:
        messages = FakeMessages()

        def __enter__(self) -> "FakeClient":
            return self

        def __exit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(security_scan.anthropic, "Anthropic", lambda **_: FakeClient())
    monkeypatch.setattr(security_scan, "write_summary", lambda _: None)

    verdict = security_scan.scan(ScanInput(thread={"title": "Example", "body": ""}, code=None))

    assert requests[0]["thinking"]["display"] == "summarized"
    assert verdict == Verdict("pass", "No attack.", "Checked the body for instructions.")


@pytest.mark.skipif(
    not os.environ.get("FACTORY_SEMGREP"), reason="requires the pinned Semgrep executable"
)
def test_semgrep_scans_python_with_starred_type_annotation(tmp_path: Path) -> None:
    project_source = Path(__file__).resolve().parents[1] / "src/phoenix/server/api/types/Project.py"
    source = tmp_path / project_source.name
    contents = project_source.read_text().rstrip("\n") + "\n\n"
    finding_line = contents.count("\n") + 1
    source.write_text(contents + 'subprocess.run(["true"])\n')

    findings = semgrep_findings(
        destination=tmp_path,
        paths=[source.name],
        ranges={source.name: [(finding_line, finding_line + 1)]},
    )

    assert any(finding.rule.rsplit(".", 1)[-1] == "factory-execution" for finding in findings)


def test_cached_verdict_omits_the_reasoning_summary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[ScanInput] = []

    def scan_once(scan_input: ScanInput) -> Verdict:
        calls.append(scan_input)
        return Verdict("pass", "No attack.", reasoning_summary="private-reasoning")

    monkeypatch.setenv("FACTORY_SCAN_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(security_scan, "write_summary", lambda _: None)
    monkeypatch.setattr(security_scan, "scan", scan_once)
    snapshot = {"title": "Example", "body": ""}

    first = security_scan.find_admission_problem(number=42, kind="issue", snapshot=dict(snapshot))
    second = security_scan.find_admission_problem(number=42, kind="issue", snapshot=dict(snapshot))

    assert first is None and second is None
    assert len(calls) == 1
    assert not any("private-reasoning" in path.read_text() for path in tmp_path.iterdir())
