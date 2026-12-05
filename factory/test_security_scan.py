import os
from dataclasses import replace
from pathlib import Path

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
    monkeypatch.setattr(security_scan, "scan", lambda _: Verdict("fail", "private-sample"))

    problem = security_scan.find_admission_problem(
        number=42,
        kind="issue",
        snapshot={"title": "Example", "body": "<!-- private-sample -->"},
        log_details=False,
    )

    assert problem and "rejected" in problem
    assert output and not any("private-sample" in line for line in output)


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
