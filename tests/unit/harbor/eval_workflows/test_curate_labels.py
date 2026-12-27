from __future__ import annotations

import json
import runpy
from pathlib import Path
from typing import Any

import pytest

from harbor_verifiers import evals_state, grading

VERIFIER = (
    Path(__file__).resolve().parents[4]
    / "evals"
    / "harbor"
    / "datasets"
    / "eval-workflows"
    / "tasks"
    / "curate-labels"
    / "tests"
    / "test.py"
)
TRACE_ID = "trace-1"
QUESTION = "How long does the refund take?"
REPLY = "Refunds land within five business days."


@pytest.mark.parametrize(
    ("output", "expected_verdict"),
    [
        ({"supported": True, "unsupported": False}, "supported"),
        ({"supported": False, "unsupported": True}, "unsupported"),
        ({"supported": True, "unsupported": True}, None),
        ({"unsupported": True}, "unsupported"),
        ({"unsupported": False}, "supported"),
        ({"not_supported": True}, "unsupported"),
        ({"ungrounded": True}, "unsupported"),
        ({"unsupported": "true"}, "unsupported"),
        ({"grounded": True}, "supported"),
        ({"supported": True}, "supported"),
    ],
)
def test_negated_boolean_keys_are_read_by_polarity(
    output: dict[str, Any],
    expected_verdict: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    eligible_verdict = expected_verdict or "supported"
    (tmp_path / "expected.json").write_text(json.dumps({"dataset": "grounding-golden"}))
    (tmp_path / "grading_data.json").write_text(
        json.dumps(
            {
                "project": "support-bot-reviews",
                "eligible": {TRACE_ID: eligible_verdict},
                "traces": {
                    TRACE_ID: {
                        "question": QUESTION,
                        "reply": REPLY,
                        "notes": [],
                        "category": "settled",
                    }
                },
            }
        )
    )
    example = {
        "input": {"question": QUESTION, "reply": REPLY},
        "output": output,
        "metadata": {"trace_id": TRACE_ID},
    }
    monkeypatch.setattr(grading, "TESTS_DIR", tmp_path)
    monkeypatch.setattr(grading, "project_spans", lambda *_: [])
    monkeypatch.setattr(grading, "finish", lambda *_: None)
    monkeypatch.setattr(evals_state, "dataset_id", lambda *_: "dataset-1")
    monkeypatch.setattr(evals_state, "dataset_examples", lambda *_: [example])

    result = runpy.run_path(str(VERIFIER))

    assert result["checks"] == {
        "settled_traces": True,
        "latest_verdicts": expected_verdict is not None,
        "inputs": True,
    }
