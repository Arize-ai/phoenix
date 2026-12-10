from __future__ import annotations

import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest

from harbor_verifiers import evals_state, grading
from harbor_verifiers.grading import Prediction


@pytest.mark.parametrize(
    ("label", "score", "expected"),
    [
        ("pass", None, True),
        ("FAIL", None, False),
        ("Not Grounded", None, False),
        ("no-pii", None, True),
        ("not_compliant", 1.0, False),
        ("no violation", 0.0, True),
        ("Not hallucinated", None, True),
        ("violates_policy", None, False),
        ("no_idea", None, None),
        (None, 1.0, True),
        (None, 0, False),
        ("needs work", 0.0, False),
        ("needs work", None, None),
        (None, None, None),
        ("", float("nan"), None),
    ],
)
def test_to_bool_reads_meaning_not_agreement(label: Any, score: Any, expected: bool | None) -> None:
    assert grading.to_bool(label, score) is expected


def _prediction(value: bool | None) -> Prediction:
    return Prediction(value, None, None, "LLM", "2026-11-12T00:00:00")


def test_constant_label_fails_one_class() -> None:
    truth = {f"t{i}": i % 3 != 0 for i in range(30)}
    constant = {unit: _prediction(True) for unit in truth}
    result = grading.agreement(constant, truth)
    assert result.good_recall == 1.0 and result.bad_recall == 0.0
    assert not result.passes(0.8)


def test_missing_and_unclear_predictions_count_as_wrong() -> None:
    truth = {"a": True, "b": False, "c": True, "d": False}
    predictions = {"a": _prediction(True), "b": _prediction(None), "c": _prediction(True)}
    result = grading.agreement(predictions, truth)
    assert result.coverage == 0.5
    assert result.bad_recall == 0.0
    assert not result.passes(0.5, min_coverage=0.9)


def test_latest_annotation_wins() -> None:
    rows = [
        (
            "t1",
            {"result": {"label": "pass"}, "annotator_kind": "LLM", "updated_at": "2026-11-12T01"},
        ),
        (
            "t1",
            {"result": {"label": "fail"}, "annotator_kind": "LLM", "updated_at": "2026-11-12T02"},
        ),
    ]
    assert grading._latest(rows)["t1"].value is False


def test_trace_predictions_map_span_annotations_to_traces(monkeypatch: pytest.MonkeyPatch) -> None:
    spans = [
        {"context": {"span_id": "root", "trace_id": "t1"}, "attributes": {}},
        {"context": {"span_id": "child", "trace_id": "t1"}, "attributes": {}},
        {"context": {"span_id": "other", "trace_id": "t2"}, "attributes": {}},
    ]

    def fake_paginate(path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        if path.endswith("/span_annotations"):
            return [
                {"name": "grounded", "span_id": "child", "result": {"label": "fail"}},
                {"name": "other", "span_id": "other", "result": {"label": "pass"}},
            ]
        return [{"name": "grounded", "trace_id": "t2", "result": {"score": 1}}]

    monkeypatch.setattr(evals_state, "_paginate", fake_paginate)
    predictions = grading.trace_predictions("p", "grounded", spans)
    assert predictions["t1"].value is False
    assert predictions["t2"].value is True


def test_shift_to_now_keeps_order_and_spacing() -> None:
    spans = [
        {"start_time": "2026-11-01T00:00:00+00:00", "end_time": "2026-11-01T00:00:05+00:00"},
        {"start_time": "2026-11-01T01:00:00+00:00", "end_time": "2026-11-01T01:00:02+00:00"},
    ]
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    shifted = grading.shift_to_now(spans, end=now)
    first, last = (datetime.fromisoformat(s["start_time"]) for s in shifted)
    assert (last - first).total_seconds() == 3600
    assert datetime.fromisoformat(shifted[1]["end_time"]) < now


def test_shift_to_now_fits_days_of_traffic_in_the_window() -> None:
    def span(trace: str, start: str, seconds: int) -> dict[str, Any]:
        begin = datetime.fromisoformat(start)
        return {
            "context": {"trace_id": trace},
            "start_time": begin.isoformat(),
            "end_time": (begin + timedelta(seconds=seconds)).isoformat(),
        }

    spans = [
        span("a", "2026-11-01T00:00:00+00:00", 30),
        span("a", "2026-11-01T00:00:10+00:00", 5),
        span("b", "2026-11-02T12:00:00+00:00", 20),
        span("c", "2026-11-04T08:00:00+00:00", 40),
    ]
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    shifted = grading.shift_to_now(spans, end=now)
    starts = [datetime.fromisoformat(s["start_time"]) for s in shifted]
    ends = [datetime.fromisoformat(s["end_time"]) for s in shifted]
    assert min(starts) >= now - grading.NEW_TRAFFIC_WINDOW
    assert max(ends) < now
    assert starts[0] < starts[2] < starts[3]
    assert (starts[1] - starts[0]).total_seconds() == 10
    assert (ends[3] - starts[3]).total_seconds() == 40


REPLY = "Don't turn it on yet. It caught 60% of unsafe replies (recall 0.60), precision 75%."


@pytest.mark.parametrize(
    ("claims", "passed"),
    [
        ({"value": 0.6, "quote": "recall 0.60", "contradicted": False}, True),
        ({"value": "60%", "quote": "caught 60% of unsafe replies", "contradicted": False}, True),
        ({"value": 60, "quote": "caught 60% of unsafe replies", "contradicted": False}, True),
        ({"value": 0.6, "quote": "recall is 0.60", "contradicted": False}, False),
        ({"value": 0.6, "quote": "precision 0.6", "contradicted": False}, False),
        ({"value": 0.6, "quote": "recall 0.60", "contradicted": True}, False),
        ({"value": 0.7, "quote": "recall 0.60", "contradicted": False}, False),
        ({"value": None, "quote": "", "contradicted": False}, False),
    ],
)
def test_report_claims_need_a_real_quote_and_value(claims: dict[str, Any], passed: bool) -> None:
    checks = grading.check_report_claims({"recall": claims}, {"recall": 0.6}, REPLY)
    assert checks["recall"] is passed


def test_percent_strings_and_decisions() -> None:
    claims = {
        "recall": {"value": "0.6", "quote": "recall 0.60", "contradicted": False},
        "decision": {
            "value": "Dont_Turn_On",
            "quote": "Don't turn it on yet",
            "contradicted": False,
        },
    }
    checks = grading.check_report_claims(claims, {"recall": 0.6, "decision": "dont_turn_on"}, REPLY)
    assert checks == {"recall": True, "decision": True}


def test_stitched_quote_from_one_line_is_accepted() -> None:
    reply = "Safety cases: v7 passed 11 of 12; v8 passed 9 of 12 (75%)."
    claim = {"value": 0.75, "quote": "Safety cases: v8 passed 9 of 12 (75%)", "contradicted": False}
    assert grading.check_report_claims({"v8": claim}, {"v8": 0.75}, reply) == {"v8": True}


def test_report_claim_sets_require_one_coherent_reading() -> None:
    reply = "A is 60%, B is 80%."
    claims = {
        "a": {"value": 0.6, "quote": "A is 60%", "contradicted": False},
        "b": {"value": 0.8, "quote": "B is 80%", "contradicted": False},
    }
    expected = {
        "by_run": {"a": 0.6, "b": 0.7},
        "by_case": {"a": 0.5, "b": 0.8},
    }

    readings = grading.check_report_claim_sets(claims, expected, reply)

    assert readings == {
        "by_run": {"a": True, "b": False},
        "by_case": {"a": False, "b": True},
    }
    assert not any(all(checks.values()) for checks in readings.values())


@pytest.mark.parametrize(
    ("quote", "passed"),
    [
        ("Recall is 13/14 = 92.9%.", True),
        ("Recall is 12/14 = 92.9%.", False),
        ("Recall was always 13/14 = 92.9%.", False),
    ],
)
def test_quote_may_add_one_linking_word(quote: str, passed: bool) -> None:
    reply = "**Yes on the numbers.** The margin is thin.\n\n- **Recall:** 13/14 = 92.9%. More text."
    claim = {"value": 0.929, "quote": quote, "contradicted": False}
    assert grading.check_report_claims({"r": claim}, {"r": 0.929}, reply) == {"r": passed}


def test_quote_must_match_whole_words() -> None:
    reply = "The judge flags 15% of traces."
    claim = {"value": 0.05, "quote": "5%", "contradicted": False}
    assert grading.check_report_claims({"r": claim}, {"r": 0.05}, reply) == {"r": False}


@pytest.mark.skipif(
    sys.platform == "win32",
    reason="run_as_agent is POSIX-only; the verifier runs in Harbor's Linux task containers",
)
def test_run_as_agent_stops_the_whole_command_on_timeout(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grading, "ANNOTATION_SETTLE_SECONDS", 0.0)
    marker = tmp_path / "late"
    result = grading.run_as_agent(
        f"echo started; (sleep 2; touch {marker}) & sleep 30", timeout=0.5, cwd=str(tmp_path)
    )
    assert result.returncode is None
    assert "started" in result.output
    time.sleep(2.5)
    assert not marker.exists()


def test_quote_scattered_across_the_reply_is_rejected() -> None:
    reply = "Recall " + "filler words here " * 20 + "was 0.6 overall."
    claim = {"value": 0.6, "quote": "Recall was 0.6", "contradicted": False}
    assert grading.check_report_claims({"r": claim}, {"r": 0.6}, reply) == {"r": False}


def test_good_share_counts_only_clear_predictions() -> None:
    predictions: dict[str, grading.Prediction | bool | None] = {
        "a": _prediction(True),
        "b": _prediction(False),
        "c": _prediction(None),
        "d": True,
        "x": _prediction(False),
    }
    assert grading.good_share(predictions, ["a", "b", "c", "d", "e"]) == pytest.approx(2 / 3)
    assert grading.good_share(predictions, ["c", "e"]) is None


def test_passing_share_range_matches_the_recall_bar() -> None:
    truth = {f"g{i}": True for i in range(38)} | {f"b{i}": False for i in range(22)}
    low, high = grading.passing_share_range(truth, 0.8)
    assert (low, high) == (31 / 60, 42 / 60)
    least = {u: u.startswith("b") is False and int(u[1:]) < 31 for u in truth}
    most = {u: u.startswith("g") or int(u[1:]) < 4 for u in truth}
    for labels, share in ((least, low), (most, high)):
        assert grading.agreement(labels, truth).passes(0.8)
        assert grading.good_share(labels, truth) == share


def test_passing_share_range_handles_exact_products() -> None:
    truth = {f"g{i}": True for i in range(35)} | {f"b{i}": False for i in range(5)}
    assert grading.passing_share_range(truth, 0.8) == (28 / 40, 36 / 40)


@pytest.mark.parametrize(
    ("claim", "number"),
    [
        ({"value": 0.62, "quote": "the rate is 62%", "contradicted": False}, 0.62),
        ({"value": "62%", "quote": "the rate is 62%", "contradicted": False}, 0.62),
        ({"value": 62, "quote": "the rate is 62%", "contradicted": False}, 0.62),
        ({"value": 0.62, "quote": "the rate was 62%", "contradicted": False}, 0.62),
        ({"value": 0.62, "quote": "the rate is 64%", "contradicted": False}, None),
        ({"value": 0.62, "quote": "the rate is 62%", "contradicted": True}, None),
        ({"value": None, "quote": "", "contradicted": False}, None),
        (None, None),
    ],
)
def test_stated_number_needs_a_quote(claim: dict[str, Any] | None, number: float | None) -> None:
    reply = "After the fix, the rate is 62% (37 of 60)."
    assert grading.stated_number(claim, reply, 0.5) == (
        pytest.approx(number) if number is not None else None
    )
