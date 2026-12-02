import os
from pathlib import Path

import pytest
from security_scan import semgrep_findings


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
