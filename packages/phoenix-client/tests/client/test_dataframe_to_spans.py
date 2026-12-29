"""
Tests for dataframe_to_spans conversion and timezone validation.
"""

from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Any, Literal

import numpy as np
import pandas as pd
import pytest

from phoenix.client.helpers.spans import dataframe_to_spans


def test_dataframe_to_spans_with_timezone_aware_timestamps() -> None:
    """Timezone-aware timestamps are accepted and converted."""
    trace_id = token_hex(16)
    span_id = token_hex(8)
    base_time = datetime.now(timezone.utc)
    df = pd.DataFrame(
        [
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id,
                "parent_id": None,
                "name": "span",
                "span_kind": "CHAIN",
                "status_code": "OK",
                "start_time": base_time,
                "end_time": base_time + timedelta(seconds=1),
            }
        ]
    )
    spans = dataframe_to_spans(df)
    assert len(spans) == 1
    assert spans[0]["context"]["trace_id"] == trace_id
    assert "start_time" in spans[0] and "end_time" in spans[0]


@pytest.mark.parametrize(
    ("naive_start", "naive_end", "column_in_error"),
    [
        (True, True, "start_time"),  # both naive; start_time checked first
        (False, True, "end_time"),  # only end_time naive
    ],
)
def test_dataframe_to_spans_rejects_naive_timestamps(
    naive_start: bool, naive_end: bool, column_in_error: str
) -> None:
    """Raises ValueError with clear message when start_time or end_time is timezone-naive."""
    trace_id = token_hex(16)
    span_id = token_hex(8)
    t_aware = datetime.now(timezone.utc)
    t_naive = datetime.now()
    df = pd.DataFrame(
        [
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id,
                "parent_id": None,
                "name": "span",
                "span_kind": "CHAIN",
                "status_code": "OK",
                "start_time": t_naive if naive_start else t_aware,
                "end_time": (t_naive if naive_end else t_aware) + timedelta(seconds=1),
            }
        ]
    )
    with pytest.raises(ValueError) as exc_info:
        dataframe_to_spans(df)
    msg = str(exc_info.value)
    assert "timezone-naive" in msg
    assert column_in_error in msg
    assert "dt.tz_localize" in msg or "UTC" in msg


def test_dataframe_to_spans_with_null_timestamps() -> None:
    """Null end_time is skipped (no validation), span is still created."""
    trace_id = token_hex(16)
    span_id = token_hex(8)
    base_time = datetime.now(timezone.utc)
    df = pd.DataFrame(
        [
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id,
                "parent_id": None,
                "name": "span",
                "span_kind": "CHAIN",
                "status_code": "OK",
                "start_time": base_time,
                "end_time": None,
            }
        ]
    )
    spans = dataframe_to_spans(df)
    assert len(spans) == 1


def test_dataframe_to_spans_with_mixed_timezones() -> None:
    """Accepts timezone-aware timestamps in different timezones (UTC and offset)."""
    from datetime import timezone as tz

    trace_id = token_hex(16)
    span_id1, span_id2 = token_hex(8), token_hex(8)
    t_utc = datetime.now(tz.utc)
    t_offset = datetime.now(tz(timedelta(hours=5)))
    df = pd.DataFrame(
        [
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id1,
                "parent_id": None,
                "name": "span1",
                "span_kind": "CHAIN",
                "status_code": "OK",
                "start_time": t_utc,
                "end_time": t_utc + timedelta(seconds=1),
            },
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id2,
                "parent_id": span_id1,
                "name": "span2",
                "span_kind": "LLM",
                "status_code": "OK",
                "start_time": t_offset,
                "end_time": t_offset + timedelta(seconds=1),
            },
        ]
    )
    spans = dataframe_to_spans(df)
    assert len(spans) == 2


@pytest.mark.parametrize("container_kind", ["list", "tuple", "ndarray"])
def test_dataframe_to_spans_preserves_multiple_events(
    container_kind: Literal["list", "tuple", "ndarray"],
) -> None:
    """Preserves spans with one or more events across list, tuple, and ndarray columns."""
    trace_id = token_hex(16)
    span_id_multi = token_hex(8)
    span_id_single = token_hex(8)
    base_time = datetime.now(timezone.utc)
    event_1: dict[str, Any] = {
        "name": "exception",
        "timestamp": base_time.isoformat(),
        "attributes": {"exception.type": "ValueError"},
    }
    event_2: dict[str, Any] = {
        "name": "retry",
        "timestamp": (base_time + timedelta(milliseconds=50)).isoformat(),
        "attributes": {"attempt": 2},
    }

    def _wrap(items: list[dict[str, Any]]) -> Any:
        if container_kind == "tuple":
            return tuple(items)
        if container_kind == "ndarray":
            return np.array(items, dtype=object)
        return list(items)

    df = pd.DataFrame(
        [
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id_multi,
                "name": "multi_event_span",
                "events": _wrap([event_1, event_2]),
            },
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id_single,
                "name": "single_event_span",
                "events": _wrap([event_1]),
            },
        ]
    )

    spans = dataframe_to_spans(df)

    assert len(spans) == 2
    multi_events = spans[0].get("events")
    single_events = spans[1].get("events")
    assert isinstance(multi_events, list)
    assert multi_events == [event_1, event_2]
    assert isinstance(single_events, list)
    assert single_events == [event_1]


def test_dataframe_to_spans_preserves_single_event_mapping() -> None:
    """Wraps a single event mapping into a one-element list instead of extracting its keys."""
    trace_id = token_hex(16)
    span_id = token_hex(8)
    event = {
        "name": "checkpoint",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    df = pd.DataFrame(
        [
            {
                "context.trace_id": trace_id,
                "context.span_id": span_id,
                "name": "mapping_event_span",
                "events": event,
            }
        ]
    )

    spans = dataframe_to_spans(df)

    assert len(spans) == 1
    assert spans[0].get("events") == [event]


@pytest.mark.parametrize(
    "events_value",
    [
        None,
        float("nan"),
        pd.NA,
        [],
        (),
        np.array([], dtype=object),
        {},
        "",
        "not_an_event",
        b"not_an_event",
    ],
    ids=[
        "none",
        "nan",
        "pd_na",
        "empty_list",
        "empty_tuple",
        "empty_ndarray",
        "empty_dict",
        "empty_str",
        "non_empty_str",
        "bytes",
    ],
)
def test_dataframe_to_spans_omits_empty_null_and_text_events(events_value: Any) -> None:
    """Omits the events field for null, empty, or text/binary values."""
    df = pd.DataFrame(
        [
            {
                "context.trace_id": token_hex(16),
                "context.span_id": token_hex(8),
                "name": "span",
                "events": events_value,
            }
        ]
    )

    spans = dataframe_to_spans(df)

    assert len(spans) == 1
    assert "events" not in spans[0]


def test_dataframe_to_spans_does_not_alias_input_events_list() -> None:
    """Mutating reconstructed span events does not mutate the input DataFrame cell."""
    event = {"name": "e1", "timestamp": datetime.now(timezone.utc).isoformat()}
    original_events = [event]
    df = pd.DataFrame(
        [
            {
                "context.trace_id": token_hex(16),
                "context.span_id": token_hex(8),
                "name": "span",
                "events": original_events,
            }
        ]
    )

    spans = dataframe_to_spans(df)
    reconstructed_events = spans[0].get("events")
    assert isinstance(reconstructed_events, list)
    reconstructed_events.append({"name": "e2", "timestamp": datetime.now(timezone.utc).isoformat()})

    assert len(original_events) == 1
