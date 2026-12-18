from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import pandas as pd
import pytest

from phoenix.client import AsyncClient, Client
from phoenix.client.__generated__ import v1
from phoenix.client.resources.traces import AsyncTraces, Traces


def _make_trace(
    *,
    trace_id: str = "abc123",
    project_id: str = "UHJvamVjdDox",
) -> v1.TraceData:
    return v1.TraceData(
        id="VHJhY2U6MQ==",
        trace_id=trace_id,
        project_id=project_id,
        start_time="2024-01-01T00:00:00Z",
        end_time="2024-01-01T00:01:00Z",
    )


def _make_handler(
    expected_params: dict[str, list[str]] | None = None,
    pages: int = 1,
) -> httpx.MockTransport:
    call_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        assert "/v1/projects/" in str(request.url)
        assert "/traces" in str(request.url)

        if expected_params:
            query_string = parse_qs(urlparse(str(request.url)).query)
            for key, values in expected_params.items():
                assert key in query_string, (
                    f"Expected query param '{key}' not found in {query_string}"
                )
                assert sorted(query_string[key]) == sorted(values)

        call_count += 1
        next_cursor = "VHJhY2U6Mg==" if call_count < pages else None
        return httpx.Response(
            200,
            json={"data": [_make_trace()], "next_cursor": next_cursor},
        )

    return httpx.MockTransport(handler)


class TestGetTraces:
    def test_basic_get_traces(self) -> None:
        transport = _make_handler()
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(project_identifier="my-project")
        assert len(traces) == 1
        assert traces[0]["trace_id"] == "abc123"

    def test_time_range_params(self) -> None:
        start_time = datetime(2024, 1, 1)
        end_time = datetime(2024, 1, 2)
        transport = _make_handler(
            expected_params={
                "start_time": [start_time.astimezone(timezone.utc).isoformat()],
                "end_time": [end_time.astimezone(timezone.utc).isoformat()],
            }
        )
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            start_time=start_time,
            end_time=end_time,
        )
        assert len(traces) == 1

    def test_sort_and_order_params(self) -> None:
        transport = _make_handler(expected_params={"sort": ["latency_ms"], "order": ["asc"]})
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            sort="latency_ms",
            order="asc",
        )
        assert len(traces) == 1

    def test_include_spans_param(self) -> None:
        transport = _make_handler(expected_params={"include_spans": ["true"]})
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            include_spans=True,
        )
        assert len(traces) == 1

    def test_session_id_multiple(self) -> None:
        transport = _make_handler(expected_params={"session_identifier": ["sess-1", "sess-2"]})
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            session_id=["sess-1", "sess-2"],
        )
        assert len(traces) == 1

    def test_session_id_single_string(self) -> None:
        transport = _make_handler(expected_params={"session_identifier": ["sess-1"]})
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            session_id="sess-1",
        )
        assert len(traces) == 1

    def test_error_true_param(self) -> None:
        transport = _make_handler(expected_params={"error": ["true"]})
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            error=True,
        )
        assert len(traces) == 1

    def test_error_false_is_sent(self) -> None:
        # `error=False` selects traces with no errored spans, so it must reach the
        # server rather than being dropped as a falsy value.
        transport = _make_handler(expected_params={"error": ["false"]})
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            error=False,
        )
        assert len(traces) == 1

    def test_error_omitted_by_default(self) -> None:
        received: dict[str, list[str]] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            received.update(parse_qs(urlparse(str(request.url)).query))
            return httpx.Response(200, json={"data": [_make_trace()], "next_cursor": None})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        Traces(client).get_traces(project_identifier="my-project")
        assert "error" not in received
        assert "min_latency_ms" not in received
        assert "max_latency_ms" not in received

    def test_latency_params(self) -> None:
        transport = _make_handler(
            expected_params={"min_latency_ms": ["100.0"], "max_latency_ms": ["5000.0"]}
        )
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            min_latency_ms=100.0,
            max_latency_ms=5000.0,
        )
        assert len(traces) == 1

    def test_zero_min_latency_is_sent(self) -> None:
        transport = _make_handler(expected_params={"min_latency_ms": ["0.0"]})
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            min_latency_ms=0.0,
        )
        assert len(traces) == 1

    @pytest.mark.parametrize(
        "min_latency_ms,max_latency_ms",
        [
            pytest.param(-1.0, None, id="negative-min"),
            pytest.param(None, -1.0, id="negative-max"),
            pytest.param(500.0, 100.0, id="min-exceeds-max"),
        ],
    )
    def test_invalid_latency_bounds_rejected(
        self,
        min_latency_ms: float | None,
        max_latency_ms: float | None,
    ) -> None:
        transport = _make_handler()
        client = httpx.Client(transport=transport, base_url="http://test")
        with pytest.raises(ValueError):
            Traces(client).get_traces(
                project_identifier="my-project",
                min_latency_ms=min_latency_ms,
                max_latency_ms=max_latency_ms,
            )

    def test_filters_persist_across_pages(self) -> None:
        transport = _make_handler(
            expected_params={"error": ["true"], "min_latency_ms": ["100.0"]},
            pages=3,
        )
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            error=True,
            min_latency_ms=100.0,
            limit=300,
        )
        assert len(traces) == 3

    def test_pagination(self) -> None:
        transport = _make_handler(pages=3)
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            limit=300,
        )
        assert len(traces) == 3

    def test_limit_respected(self) -> None:
        transport = _make_handler(pages=5)
        client = httpx.Client(transport=transport, base_url="http://test")
        traces = Traces(client).get_traces(
            project_identifier="my-project",
            limit=2,
        )
        assert len(traces) == 2


class TestAsyncGetTraces:
    @pytest.mark.anyio
    async def test_basic_get_traces(self) -> None:
        transport = _make_handler()
        client = httpx.AsyncClient(transport=transport, base_url="http://test")
        traces = await AsyncTraces(client).get_traces(project_identifier="my-project")
        assert len(traces) == 1
        assert traces[0]["trace_id"] == "abc123"

    @pytest.mark.anyio
    async def test_pagination(self) -> None:
        transport = _make_handler(pages=3)
        client = httpx.AsyncClient(transport=transport, base_url="http://test")
        traces = await AsyncTraces(client).get_traces(
            project_identifier="my-project",
            limit=300,
        )
        assert len(traces) == 3

    @pytest.mark.anyio
    async def test_error_and_latency_params(self) -> None:
        transport = _make_handler(
            expected_params={
                "error": ["false"],
                "min_latency_ms": ["100.0"],
                "max_latency_ms": ["5000.0"],
            }
        )
        client = httpx.AsyncClient(transport=transport, base_url="http://test")
        traces = await AsyncTraces(client).get_traces(
            project_identifier="my-project",
            error=False,
            min_latency_ms=100.0,
            max_latency_ms=5000.0,
        )
        assert len(traces) == 1

    @pytest.mark.anyio
    async def test_invalid_latency_bounds_rejected(self) -> None:
        transport = _make_handler()
        client = httpx.AsyncClient(transport=transport, base_url="http://test")
        with pytest.raises(ValueError):
            await AsyncTraces(client).get_traces(
                project_identifier="my-project",
                min_latency_ms=500.0,
                max_latency_ms=100.0,
            )


_TRACE_TIME_RANGE_CASES = [
    pytest.param(
        "Asia/Kolkata",
        datetime(2026, 12, 7, 11, 0),
        datetime(2026, 12, 7, 12, 0),
        "2026-12-07T05:30:00+00:00",
        "2026-12-07T06:30:00+00:00",
        id="naive-half-hour-offset",
    ),
    pytest.param(
        "America/Los_Angeles",
        datetime(2026, 1, 15, 12, 0),
        datetime(2026, 1, 15, 13, 0),
        "2026-01-15T20:00:00+00:00",
        "2026-01-15T21:00:00+00:00",
        id="naive-standard-time",
    ),
    pytest.param(
        "America/Los_Angeles",
        datetime(2026, 7, 15, 12, 0),
        datetime(2026, 7, 15, 13, 0),
        "2026-07-15T19:00:00+00:00",
        "2026-07-15T20:00:00+00:00",
        id="naive-daylight-time",
    ),
    pytest.param(
        "America/Los_Angeles",
        datetime(2026, 12, 7, 11, 0, tzinfo=timezone(timedelta(hours=5, minutes=30))),
        datetime(2026, 12, 7, 6, 30, tzinfo=timezone.utc),
        "2026-12-07T05:30:00+00:00",
        "2026-12-07T06:30:00+00:00",
        id="aware-datetimes-normalized-to-utc",
    ),
]


class TestGetTracesTimeRange:
    @pytest.mark.parametrize(
        ("local_time_zone", "start_time", "end_time", "expected_start", "expected_end"),
        _TRACE_TIME_RANGE_CASES,
        indirect=["local_time_zone"],
    )
    @pytest.mark.usefixtures("local_time_zone")
    def test_get_traces_normalizes_time_bounds_to_utc(
        self,
        start_time: datetime,
        end_time: datetime,
        expected_start: str,
        expected_end: str,
    ) -> None:
        transport = _make_handler(
            expected_params={
                "start_time": [expected_start],
                "end_time": [expected_end],
            },
            pages=2,
        )
        with httpx.Client(transport=transport, base_url="http://test") as client:
            traces = Traces(client).get_traces(
                project_identifier="my-project",
                start_time=start_time,
                end_time=end_time,
                limit=150,
            )
        assert len(traces) == 2

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        ("local_time_zone", "start_time", "end_time", "expected_start", "expected_end"),
        _TRACE_TIME_RANGE_CASES,
        indirect=["local_time_zone"],
    )
    @pytest.mark.usefixtures("local_time_zone")
    async def test_async_get_traces_normalizes_time_bounds_to_utc(
        self,
        start_time: datetime,
        end_time: datetime,
        expected_start: str,
        expected_end: str,
    ) -> None:
        transport = _make_handler(
            expected_params={
                "start_time": [expected_start],
                "end_time": [expected_end],
            },
            pages=2,
        )
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            traces = await AsyncTraces(client).get_traces(
                project_identifier="my-project",
                start_time=start_time,
                end_time=end_time,
                limit=150,
            )
        assert len(traces) == 2


@pytest.mark.parametrize(
    ("columns", "expected_message"),
    [
        pytest.param(
            {"name": ["quality"]},
            r"DataFrame must contain columns: \{'annotator_kind'\}",
            id="missing-annotator-kind",
        ),
        pytest.param(
            {"annotator_kind": ["HUMAN"]},
            "DataFrame must contain either 'name' or 'annotation_name' column",
            id="missing-name",
        ),
    ],
)
def test_log_trace_annotations_dataframe_requires_name_and_annotator_kind(
    columns: dict[str, list[str]],
    expected_message: str,
) -> None:
    dataframe = pd.DataFrame({"trace_id": ["trace1"], "label": ["good"], **columns})
    transport = httpx.MockTransport(lambda request: pytest.fail("request must not be sent"))
    with httpx.Client(transport=transport, base_url="http://test") as http_client:
        client = Client(http_client=http_client)
        with pytest.raises(ValueError, match=expected_message):
            client.traces.log_trace_annotations_dataframe(dataframe=dataframe)


@pytest.mark.parametrize(
    ("columns", "expected_message"),
    [
        pytest.param(
            {"name": ["quality"]},
            r"DataFrame must contain columns: \{'annotator_kind'\}",
            id="missing-annotator-kind",
        ),
        pytest.param(
            {"annotator_kind": ["HUMAN"]},
            "DataFrame must contain either 'name' or 'annotation_name' column",
            id="missing-name",
        ),
    ],
)
async def test_async_log_trace_annotations_dataframe_requires_name_and_annotator_kind(
    columns: dict[str, list[str]],
    expected_message: str,
) -> None:
    dataframe = pd.DataFrame({"trace_id": ["trace1"], "label": ["good"], **columns})
    transport = httpx.MockTransport(lambda request: pytest.fail("request must not be sent"))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        client = AsyncClient(http_client=http_client)
        with pytest.raises(ValueError, match=expected_message):
            await client.traces.log_trace_annotations_dataframe(dataframe=dataframe)
