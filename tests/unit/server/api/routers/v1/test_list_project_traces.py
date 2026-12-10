from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Any, Optional

import httpx2
import pytest
from sqlalchemy import insert
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.pagination import Cursor
from phoenix.server.api.types.Project import Project as ProjectNodeType
from phoenix.server.api.types.ProjectSession import ProjectSession as ProjectSessionNodeType
from phoenix.server.api.types.Span import Span as SpanNodeType
from phoenix.server.api.types.Trace import Trace as TraceNodeType
from phoenix.server.types import DbSessionFactory


async def _insert_project_with_traces(
    db: DbSessionFactory,
    num_traces: int = 3,
    num_spans_per_trace: int = 2,
    session_identifiers: Optional[list[str]] = None,
) -> tuple[models.Project, list[models.Trace], list[models.Span], list[models.ProjectSession]]:
    async with db() as session:
        project_row_id = await session.scalar(
            insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
        )
        assert project_row_id is not None

        # Create sessions if requested
        all_sessions: list[models.ProjectSession] = []
        if session_identifiers:
            base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
            for s_id in session_identifiers:
                session_row_id = await session.scalar(
                    insert(models.ProjectSession)
                    .values(
                        session_id=s_id,
                        project_id=project_row_id,
                        start_time=base_time,
                        end_time=base_time + timedelta(hours=10),
                    )
                    .returning(models.ProjectSession.id)
                )
                assert session_row_id is not None
                ps = await session.get(models.ProjectSession, session_row_id)
                assert ps is not None
                all_sessions.append(ps)

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        all_traces: list[models.Trace] = []
        all_spans: list[models.Span] = []

        for t_idx in range(num_traces):
            trace_start = base_time + timedelta(hours=t_idx)
            trace_end = trace_start + timedelta(minutes=30 + t_idx * 10)

            # Assign sessions round-robin if available
            project_session_rowid = None
            if all_sessions:
                project_session_rowid = all_sessions[t_idx % len(all_sessions)].id

            trace_row_id = await session.scalar(
                insert(models.Trace)
                .values(
                    trace_id=token_hex(16),
                    project_rowid=project_row_id,
                    project_session_rowid=project_session_rowid,
                    start_time=trace_start,
                    end_time=trace_end,
                )
                .returning(models.Trace.id)
            )
            assert trace_row_id is not None
            # Create a lightweight Trace object for assertions
            trace = models.Trace(
                id=trace_row_id,
                trace_id=(await session.get(models.Trace, trace_row_id)).trace_id,  # type: ignore[union-attr]
                project_rowid=project_row_id,
                project_session_rowid=project_session_rowid,
                start_time=trace_start,
                end_time=trace_end,
            )
            all_traces.append(trace)

            for s_idx in range(num_spans_per_trace):
                span_start = trace_start + timedelta(seconds=s_idx * 10)
                span_end = span_start + timedelta(seconds=5)
                span_row_id = await session.scalar(
                    insert(models.Span)
                    .values(
                        trace_rowid=trace_row_id,
                        span_id=token_hex(8),
                        parent_id=None if s_idx == 0 else token_hex(8),
                        name=f"span-{t_idx}-{s_idx}",
                        span_kind="LLM" if s_idx == 0 else "CHAIN",
                        start_time=span_start,
                        end_time=span_end,
                        attributes={},
                        events=[],
                        status_code="OK",
                        status_message="",
                        cumulative_error_count=0,
                        cumulative_llm_token_count_prompt=0,
                        cumulative_llm_token_count_completion=0,
                    )
                    .returning(models.Span.id)
                )
                span = models.Span(
                    id=span_row_id,
                    trace_rowid=trace_row_id,
                    span_id=(await session.get(models.Span, span_row_id)).span_id,  # type: ignore[union-attr]
                    name=f"span-{t_idx}-{s_idx}",
                    span_kind="LLM" if s_idx == 0 else "CHAIN",
                    start_time=span_start,
                    end_time=span_end,
                    status_code="OK",
                )
                all_spans.append(span)

        project = await session.get(models.Project, project_row_id)
        assert project is not None
    return project, all_traces, all_spans, all_sessions


class TestListProjectTraces:
    async def test_list_traces_basic(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=3)
        response = await httpx_client.get(f"v1/projects/{project.name}/traces")
        assert response.status_code == 200

        data = response.json()
        assert len(data["data"]) == 3
        assert data["next_cursor"] is None

    async def test_list_traces_by_project_global_id(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=2)
        project_global_id = str(GlobalID(ProjectNodeType.__name__, str(project.id)))

        response = await httpx_client.get(f"v1/projects/{project_global_id}/traces")
        assert response.status_code == 200

        data = response.json()
        assert len(data["data"]) == 2

    async def test_list_traces_response_fields(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=1)
        response = await httpx_client.get(f"v1/projects/{project.name}/traces")
        assert response.status_code == 200

        trace_data = response.json()["data"][0]
        # Verify trace GlobalID
        trace_rowid = from_global_id_with_expected_type(
            GlobalID.from_id(trace_data["id"]), TraceNodeType.__name__
        )
        assert trace_rowid == traces[0].id

        # Verify project GlobalID
        project_rowid = from_global_id_with_expected_type(
            GlobalID.from_id(trace_data["project_id"]), ProjectNodeType.__name__
        )
        assert project_rowid == project.id

        assert "trace_id" in trace_data
        assert "start_time" in trace_data
        assert "end_time" in trace_data

    async def test_list_traces_default_order_is_desc(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=3)

        response = await httpx_client.get(f"v1/projects/{project.name}/traces")
        assert response.status_code == 200

        data = response.json()
        returned_ids = [
            from_global_id_with_expected_type(GlobalID.from_id(t["id"]), TraceNodeType.__name__)
            for t in data["data"]
        ]
        assert returned_ids == sorted(returned_ids, reverse=True)

    async def test_list_traces_order_asc(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=3)

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"order": "asc"}
        )
        assert response.status_code == 200

        data = response.json()
        start_times = [t["start_time"] for t in data["data"]]
        assert start_times == sorted(start_times)

    async def test_list_traces_sort_by_latency(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=3)

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"sort": "latency_ms", "order": "desc"},
        )
        assert response.status_code == 200

        data = response.json()
        assert len(data["data"]) == 3

    async def test_list_traces_pagination(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=5)

        # First page
        response = await httpx_client.get(f"v1/projects/{project.name}/traces", params={"limit": 2})
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 2
        assert data["next_cursor"] is not None

        # Second page
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"limit": 2, "cursor": data["next_cursor"]},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 2
        assert data["next_cursor"] is not None

        # Third page (last)
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"limit": 2, "cursor": data["next_cursor"]},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 1
        assert data["next_cursor"] is None

    async def test_list_traces_time_range_filter(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, _ = await _insert_project_with_traces(db, num_traces=5)

        # Filter to only include the second and third traces (hours 1 and 2)
        start = "2024-01-01T01:00:00Z"
        end = "2024-01-01T03:00:00Z"

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"start_time": start, "end_time": end},
        )
        assert response.status_code == 200

        data = response.json()
        assert len(data["data"]) == 2

    async def test_list_traces_empty(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None

        response = await httpx_client.get(f"v1/projects/{project.name}/traces")
        assert response.status_code == 200

        data = response.json()
        assert data["data"] == []
        assert data["next_cursor"] is None

    async def test_list_traces_invalid_cursor(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"cursor": "invalid-cursor"}
        )
        assert response.status_code == 422
        assert "Invalid cursor" in response.text

    async def test_list_traces_project_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        response = await httpx_client.get(f"v1/projects/{token_hex(16)}/traces")
        assert response.status_code == 404

    async def test_list_traces_only_returns_traces_for_given_project(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project_a, _, _, _ = await _insert_project_with_traces(db, num_traces=2)
        project_b, _, _, _ = await _insert_project_with_traces(db, num_traces=3)

        response_a = await httpx_client.get(f"v1/projects/{project_a.name}/traces")
        assert response_a.status_code == 200
        assert len(response_a.json()["data"]) == 2

        response_b = await httpx_client.get(f"v1/projects/{project_b.name}/traces")
        assert response_b.status_code == 200
        assert len(response_b.json()["data"]) == 3

    async def test_list_traces_spans_excluded_by_default(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, _, _, _ = await _insert_project_with_traces(
            db, num_traces=1, num_spans_per_trace=3
        )

        response = await httpx_client.get(f"v1/projects/{project.name}/traces")
        assert response.status_code == 200

        trace_data = response.json()["data"][0]
        assert trace_data["spans"] is None

    async def test_list_traces_include_spans(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, _, _, _ = await _insert_project_with_traces(
            db, num_traces=2, num_spans_per_trace=3
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"include_spans": True}
        )
        assert response.status_code == 200

        data = response.json()
        for trace_data in data["data"]:
            assert len(trace_data["spans"]) == 3
            # Spans should be ordered by start_time ASC
            start_times = [s["start_time"] for s in trace_data["spans"]]
            assert start_times == sorted(start_times)

    async def test_list_traces_include_spans_fields(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, _, _, _ = await _insert_project_with_traces(
            db, num_traces=1, num_spans_per_trace=1
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"include_spans": True}
        )
        assert response.status_code == 200

        span_data = response.json()["data"][0]["spans"][0]
        assert "id" in span_data
        assert "span_id" in span_data
        assert "parent_id" in span_data
        assert "name" in span_data
        assert "span_kind" in span_data
        assert "status_code" in span_data
        assert "start_time" in span_data
        assert "end_time" in span_data

        # Verify the span GlobalID is valid
        span_rowid = from_global_id_with_expected_type(
            GlobalID.from_id(span_data["id"]), SpanNodeType.__name__
        )
        assert span_rowid > 0

    async def test_list_traces_filter_by_session_id_string(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        # 4 traces, 2 sessions: traces 0,2 -> sess-a, traces 1,3 -> sess-b
        project, traces, _, sessions = await _insert_project_with_traces(
            db, num_traces=4, session_identifiers=["sess-a", "sess-b"]
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"session_identifier": "sess-a"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 2
        returned_trace_ids = {t["trace_id"] for t in data["data"]}
        expected_trace_ids = {traces[0].trace_id, traces[2].trace_id}
        assert returned_trace_ids == expected_trace_ids

    async def test_list_traces_filter_by_session_global_id(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, traces, _, sessions = await _insert_project_with_traces(
            db, num_traces=4, session_identifiers=["sess-a", "sess-b"]
        )

        # Use GlobalID for sess-b (sessions[1])
        session_global_id = str(GlobalID(ProjectSessionNodeType.__name__, str(sessions[1].id)))
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"session_identifier": session_global_id},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 2
        returned_trace_ids = {t["trace_id"] for t in data["data"]}
        expected_trace_ids = {traces[1].trace_id, traces[3].trace_id}
        assert returned_trace_ids == expected_trace_ids

    async def test_list_traces_filter_by_multiple_session_identifier(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        # 6 traces, 3 sessions: traces round-robin across sess-x, sess-y, sess-z
        project, traces, _, sessions = await _insert_project_with_traces(
            db, num_traces=6, session_identifiers=["sess-x", "sess-y", "sess-z"]
        )

        # Mix: string for sess-x, GlobalID for sess-z
        session_z_gid = str(GlobalID(ProjectSessionNodeType.__name__, str(sessions[2].id)))
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"session_identifier": ["sess-x", session_z_gid]},
        )
        assert response.status_code == 200
        data = response.json()
        # sess-x -> traces 0,3; sess-z -> traces 2,5
        assert len(data["data"]) == 4
        returned_trace_ids = {t["trace_id"] for t in data["data"]}
        expected_trace_ids = {
            traces[0].trace_id,
            traces[3].trace_id,
            traces[2].trace_id,
            traces[5].trace_id,
        }
        assert returned_trace_ids == expected_trace_ids

    async def test_list_traces_filter_by_nonexistent_session_id(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, _, _, _ = await _insert_project_with_traces(
            db, num_traces=3, session_identifiers=["real-session"]
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"session_identifier": "nonexistent-session"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["data"] == []
        assert data["next_cursor"] is None

    async def test_list_traces_session_filter_combined_with_time_range(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        # 4 traces with sess-a: traces at hours 0,2 and sess-b: traces at hours 1,3
        project, traces, _, sessions = await _insert_project_with_traces(
            db, num_traces=4, session_identifiers=["sess-a", "sess-b"]
        )

        # Filter by sess-a AND time range that only includes hours 2-4
        # sess-a traces are at hours 0 and 2; only hour 2 is in range
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={
                "session_identifier": "sess-a",
                "start_time": "2024-01-01T02:00:00Z",
                "end_time": "2024-01-01T04:00:00Z",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 1
        assert data["data"][0]["trace_id"] == traces[2].trace_id

    async def test_token_counts_llm_active(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            trace_row_id = await session.scalar(
                insert(models.Trace)
                .values(
                    trace_id=token_hex(16),
                    project_rowid=project_row_id,
                    start_time=base_time,
                    end_time=base_time + timedelta(minutes=5),
                )
                .returning(models.Trace.id)
            )
            # Root span with a `span_costs` row, which is where token counts are read from.
            # The `spans` token columns hold other values to show they aren't the source.
            span_row_id = await session.scalar(
                insert(models.Span)
                .values(
                    trace_rowid=trace_row_id,
                    span_id=token_hex(8),
                    parent_id=None,
                    name="root",
                    span_kind="LLM",
                    start_time=base_time,
                    end_time=base_time + timedelta(seconds=5),
                    attributes={},
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=7,
                    cumulative_llm_token_count_completion=7,
                    llm_token_count_prompt=7,
                    llm_token_count_completion=7,
                )
                .returning(models.Span.id)
            )
            await session.execute(
                insert(models.SpanCost).values(
                    span_rowid=span_row_id,
                    trace_rowid=trace_row_id,
                    span_start_time=base_time,
                    prompt_tokens=100,
                    completion_tokens=50,
                    total_tokens=150,
                )
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None

        response = await httpx_client.get(f"v1/projects/{project.name}/traces")
        assert response.status_code == 200
        trace_data = response.json()["data"][0]
        assert trace_data["token_count_prompt"] == 100
        assert trace_data["token_count_completion"] == 50
        assert trace_data["token_count_total"] == 150


#: Trace durations in microseconds, one per inserted trace. The last two are
#: equal so the row id has to break the tie.
_DURATIONS_US = (60_234_567, 120_245_678, 180_267_900, 240_279_011, 300_279_040, 300_279_040)


async def _insert_traces_out_of_order(db: DbSessionFactory) -> models.Project:
    """Insert traces whose row ids ascend while their start times descend.

    Ingestion order is independent of event time, so row id and a time-based sort
    key need not agree. Durations vary per row so latency ordering differs again.
    """
    async with db() as session:
        project_rowid = await session.scalar(
            insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
        )
        assert project_rowid is not None
        base = datetime(2024, 1, 1, tzinfo=timezone.utc)
        for i, duration_us in enumerate(_DURATIONS_US):
            start = base + timedelta(hours=len(_DURATIONS_US) - i)
            await session.execute(
                insert(models.Trace).values(
                    trace_id=token_hex(16),
                    project_rowid=project_rowid,
                    start_time=start,
                    end_time=start + timedelta(microseconds=duration_us),
                )
            )
        project = await session.get(models.Project, project_rowid)
        assert project is not None
        return project


class TestListProjectTracesKeysetPagination:
    async def _page_all(
        self, client: httpx2.AsyncClient, project: models.Project, **params: str | int
    ) -> list[str]:
        seen: list[str] = []
        cursor: Optional[str] = None
        for _ in range(20):  # Bounded so a cursor that fails to advance fails the test.
            query: dict[str, str | int] = {"limit": 2, **params}
            if cursor:
                query["cursor"] = cursor
            response = await client.get(f"v1/projects/{project.name}/traces", params=query)
            assert response.status_code == 200, response.text
            body = response.json()
            seen.extend(t["id"] for t in body["data"])
            cursor = body["next_cursor"]
            if cursor is None:
                return seen
        raise AssertionError("pagination did not terminate")

    async def test_paged_order_matches_unpaged_order(
        self, httpx_client: httpx2.AsyncClient, db: DbSessionFactory
    ) -> None:
        project = await _insert_traces_out_of_order(db)
        for sort in ("start_time", "latency_ms"):
            for order in ("asc", "desc"):
                response = await httpx_client.get(
                    f"v1/projects/{project.name}/traces",
                    params={"limit": 100, "sort": sort, "order": order},
                )
                assert response.status_code == 200
                expected = [t["id"] for t in response.json()["data"]]
                assert (
                    await self._page_all(httpx_client, project, sort=sort, order=order, limit=1)
                    == expected
                )

    async def test_cursor_from_another_sort_field_is_rejected(
        self, httpx_client: httpx2.AsyncClient, db: DbSessionFactory
    ) -> None:
        project = await _insert_traces_out_of_order(db)
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"limit": 2, "sort": "start_time"}
        )
        cursor = response.json()["next_cursor"]
        assert cursor is not None
        # A timestamp cursor cannot be compared against a latency column.
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"limit": 2, "sort": "latency_ms", "cursor": cursor},
        )
        assert response.status_code == 422

    async def test_cursor_without_a_sort_value_is_rejected(
        self, httpx_client: httpx2.AsyncClient, db: DbSessionFactory
    ) -> None:
        project = await _insert_traces_out_of_order(db)
        # A rowid-only cursor cannot place a row in the sort order.
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"limit": 2, "cursor": str(Cursor(rowid=1))},
        )
        assert response.status_code == 422


async def _insert_trace(
    db: DbSessionFactory,
    project_row_id: int,
    *,
    start_time: datetime,
    latency_ms: float,
    span_status_codes: list[str],
) -> models.Trace:
    """Insert a single trace with a given latency and one span per status code."""
    end_time = start_time + timedelta(milliseconds=latency_ms)
    async with db() as session:
        trace_row_id = await session.scalar(
            insert(models.Trace)
            .values(
                trace_id=token_hex(16),
                project_rowid=project_row_id,
                start_time=start_time,
                end_time=end_time,
            )
            .returning(models.Trace.id)
        )
        assert trace_row_id is not None
        for i, status_code in enumerate(span_status_codes):
            await session.scalar(
                insert(models.Span)
                .values(
                    trace_rowid=trace_row_id,
                    span_id=token_hex(8),
                    parent_id=None if i == 0 else token_hex(8),
                    name=f"span-{i}",
                    span_kind="LLM" if i == 0 else "CHAIN",
                    start_time=start_time,
                    end_time=end_time,
                    attributes={},
                    events=[],
                    status_code=status_code,
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                .returning(models.Span.id)
            )
        trace = await session.get(models.Trace, trace_row_id)
        assert trace is not None
    return trace


class TestListProjectTracesErrorAndLatencyFilters:
    async def test_filter_error_true_returns_only_errored_traces(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None
        assert project_row_id is not None

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        ok_trace = await _insert_trace(
            db, project_row_id, start_time=base_time, latency_ms=100, span_status_codes=["OK", "OK"]
        )
        error_trace = await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=1),
            latency_ms=200,
            span_status_codes=["OK", "ERROR"],
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"error": "true"}
        )
        assert response.status_code == 200
        returned = {t["trace_id"] for t in response.json()["data"]}
        assert returned == {error_trace.trace_id}
        assert ok_trace.trace_id not in returned

    async def test_filter_error_false_returns_only_clean_traces(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None
        assert project_row_id is not None

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        ok_trace = await _insert_trace(
            db, project_row_id, start_time=base_time, latency_ms=100, span_status_codes=["OK", "OK"]
        )
        error_trace = await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=1),
            latency_ms=200,
            span_status_codes=["OK", "ERROR"],
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"error": "false"}
        )
        assert response.status_code == 200
        returned = {t["trace_id"] for t in response.json()["data"]}
        assert returned == {ok_trace.trace_id}
        assert error_trace.trace_id not in returned

    async def test_no_error_filter_returns_all_traces(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None
        assert project_row_id is not None

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        await _insert_trace(
            db, project_row_id, start_time=base_time, latency_ms=100, span_status_codes=["OK"]
        )
        await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=1),
            latency_ms=200,
            span_status_codes=["ERROR"],
        )

        response = await httpx_client.get(f"v1/projects/{project.name}/traces")
        assert response.status_code == 200
        assert len(response.json()["data"]) == 2

    async def test_filter_min_latency(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None
        assert project_row_id is not None

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        await _insert_trace(
            db, project_row_id, start_time=base_time, latency_ms=100, span_status_codes=["OK"]
        )
        slow_trace = await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=1),
            latency_ms=500,
            span_status_codes=["OK"],
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"min_latency_ms": 300}
        )
        assert response.status_code == 200
        returned = {t["trace_id"] for t in response.json()["data"]}
        assert returned == {slow_trace.trace_id}

    async def test_filter_max_latency(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None
        assert project_row_id is not None

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        fast_trace = await _insert_trace(
            db, project_row_id, start_time=base_time, latency_ms=100, span_status_codes=["OK"]
        )
        await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=1),
            latency_ms=500,
            span_status_codes=["OK"],
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"max_latency_ms": 300}
        )
        assert response.status_code == 200
        returned = {t["trace_id"] for t in response.json()["data"]}
        assert returned == {fast_trace.trace_id}

    async def test_filter_latency_range(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None
        assert project_row_id is not None

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        await _insert_trace(
            db, project_row_id, start_time=base_time, latency_ms=100, span_status_codes=["OK"]
        )
        mid_trace = await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=1),
            latency_ms=300,
            span_status_codes=["OK"],
        )
        await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=2),
            latency_ms=800,
            span_status_codes=["OK"],
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"min_latency_ms": 200, "max_latency_ms": 500},
        )
        assert response.status_code == 200
        returned = {t["trace_id"] for t in response.json()["data"]}
        assert returned == {mid_trace.trace_id}

    async def test_filter_error_and_latency_compose(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project_row_id = await session.scalar(
                insert(models.Project).values(name=token_hex(16)).returning(models.Project.id)
            )
            project = await session.get(models.Project, project_row_id)
            assert project is not None
        assert project_row_id is not None

        base_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        # errored but fast -> excluded by latency
        await _insert_trace(
            db, project_row_id, start_time=base_time, latency_ms=50, span_status_codes=["ERROR"]
        )
        # clean and slow -> excluded by error
        await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=1),
            latency_ms=500,
            span_status_codes=["OK"],
        )
        # errored and slow -> matches
        match_trace = await _insert_trace(
            db,
            project_row_id,
            start_time=base_time + timedelta(hours=2),
            latency_ms=500,
            span_status_codes=["ERROR"],
        )

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"error": "true", "min_latency_ms": 300},
        )
        assert response.status_code == 200
        returned = {t["trace_id"] for t in response.json()["data"]}
        assert returned == {match_trace.trace_id}

    async def test_negative_latency_rejected(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        project, _, _, _ = await _insert_project_with_traces(db, num_traces=1)
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"min_latency_ms": -1}
        )
        assert response.status_code == 422


@dataclass
class _AnnotatedProject:
    name: str
    trace_ids: list[str]
    session_ids: list[str]


async def _insert_project_with_annotated_traces(db: DbSessionFactory) -> _AnnotatedProject:
    """Four traces, each in its own session, where trace ``i`` starts ``i`` seconds after the
    first and lasts ``100 * (i + 1)`` ms. Even-indexed traces have an errored child span and
    two ``quality`` annotations so that joins would duplicate them without deduplication."""
    async with db() as session:
        project = models.Project(name=token_hex(16))
        session.add(project)
        await session.flush()
        trace_ids: list[str] = []
        session_ids: list[str] = []
        base = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for index in range(4):
            start = base + timedelta(seconds=index)
            end = start + timedelta(milliseconds=100 * (index + 1))
            has_error = index % 2 == 0
            project_session = models.ProjectSession(
                session_id=token_hex(8), project_id=project.id, start_time=start, end_time=end
            )
            session.add(project_session)
            await session.flush()
            trace = models.Trace(
                trace_id=token_hex(16),
                project_rowid=project.id,
                project_session_rowid=project_session.id,
                start_time=start,
                end_time=end,
            )
            session.add(trace)
            await session.flush()
            root_span_id = token_hex(8)
            for is_child in (False, True):
                session.add(
                    models.Span(
                        trace_rowid=trace.id,
                        span_id=token_hex(8) if is_child else root_span_id,
                        parent_id=root_span_id if is_child else None,
                        name="tool" if is_child else "root",
                        span_kind="TOOL" if is_child else "CHAIN",
                        start_time=start,
                        end_time=end,
                        attributes={},
                        events=[],
                        status_code="ERROR" if is_child and has_error else "OK",
                        status_message="",
                        cumulative_error_count=int(has_error),
                        cumulative_llm_token_count_prompt=0,
                        cumulative_llm_token_count_completion=0,
                    )
                )
            if has_error:
                for identifier in ("first", "second"):
                    session.add(
                        models.TraceAnnotation(
                            trace_rowid=trace.id,
                            name="quality",
                            score=0.2,
                            identifier=identifier,
                            annotator_kind="CODE",
                            source="API",
                            metadata_={},
                        )
                    )
            trace_ids.append(trace.trace_id)
            session_ids.append(project_session.session_id)
        await session.flush()
    return _AnnotatedProject(project.name, trace_ids, session_ids)


async def _paginate_trace_ids(
    httpx_client: httpx2.AsyncClient, project_name: str, **params: Any
) -> list[str]:
    trace_ids: list[str] = []
    for _ in range(10):
        response = await httpx_client.get(f"v1/projects/{project_name}/traces", params=params)
        assert response.status_code == 200
        body = response.json()
        trace_ids.extend(trace["trace_id"] for trace in body["data"])
        if body["next_cursor"] is None:
            return trace_ids
        params["cursor"] = body["next_cursor"]
    raise AssertionError("pagination did not terminate")


class TestListProjectTracesFilterExpressions:
    @pytest.mark.parametrize("order", ["asc", "desc"])
    @pytest.mark.parametrize(
        "condition",
        [
            'any(span.status_code == "ERROR" for span in spans)',
            'trace_annotations["quality"].score < 0.5',
        ],
    )
    async def test_filters_before_pagination_without_duplicates(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        order: str,
        condition: str,
    ) -> None:
        project = await _insert_project_with_annotated_traces(db)
        expected = project.trace_ids[::2]
        returned = await _paginate_trace_ids(
            httpx_client, project.name, filter=condition, order=order, limit=1
        )
        assert returned == (expected if order == "asc" else expected[::-1])

    @pytest.mark.parametrize(
        "condition,indices",
        [
            ("error_count > 0 and latency_ms >= 200", [2]),
            ("error_count == 0 or latency_ms <= 100", [0, 1, 3]),
            ("", [0, 1, 2, 3]),
        ],
    )
    async def test_filter_semantics(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        condition: str,
        indices: list[int],
    ) -> None:
        project = await _insert_project_with_annotated_traces(db)
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"filter": condition}
        )
        assert response.status_code == 200
        assert {trace["trace_id"] for trace in response.json()["data"]} == {
            project.trace_ids[index] for index in indices
        }

    @pytest.mark.parametrize("has_error", [True, False])
    async def test_filter_composes_with_legacy_filters(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        has_error: bool,
    ) -> None:
        project = await _insert_project_with_annotated_traces(db)
        params: dict[str, Any] = {
            "error": has_error,
            "min_latency_ms": 200,
            "max_latency_ms": 400,
            "start_time": "2026-01-01T00:00:01Z",
            "end_time": "2026-01-01T00:00:04Z",
            "sort": "latency_ms",
            "order": "desc",
            "include_spans": True,
        }
        legacy = await httpx_client.get(f"v1/projects/{project.name}/traces", params=params)
        assert legacy.status_code == 200
        assert {trace["trace_id"] for trace in legacy.json()["data"]} == {
            project.trace_ids[index] for index in ([2] if has_error else [1, 3])
        }

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={**params, "filter": "latency_ms <= 300"},
        )
        assert response.status_code == 200
        expected_index = 2 if has_error else 1
        assert [trace["trace_id"] for trace in response.json()["data"]] == [
            project.trace_ids[expected_index]
        ]
        assert len(response.json()["data"][0]["spans"]) == 2

        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces",
            params={"filter": "error_count > 0", "session_identifier": project.session_ids[1]},
        )
        assert response.status_code == 200
        assert response.json()["data"] == []

    @pytest.mark.parametrize("condition", ["(", "unknown_field > 0", "latency_ms.lower() == 'x'"])
    async def test_invalid_filters_return_client_errors(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        condition: str,
    ) -> None:
        project = await _insert_project_with_annotated_traces(db)
        response = await httpx_client.get(
            f"v1/projects/{project.name}/traces", params={"filter": condition}
        )
        assert response.status_code == 400
        assert response.text
