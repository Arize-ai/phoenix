import gzip
import zlib
from asyncio import sleep
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import httpx2
import opentelemetry.proto.trace.v1.trace_pb2 as otlp
import pytest
from faker import Faker
from google.protobuf import json_format
from openinference.semconv.resource import ResourceAttributes
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
    ExportTraceServiceResponse,
)
from opentelemetry.proto.common.v1.common_pb2 import AnyValue, ArrayValue, KeyValue
from opentelemetry.proto.resource.v1.resource_pb2 import Resource
from opentelemetry.proto.trace.v1.trace_pb2 import ResourceSpans, ScopeSpans, Status
from sqlalchemy import delete, func, insert, select, update
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.exceptions import Conflict, NotFound
from phoenix.server.api.routers.v1 import traces as traces_router
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import (
    _add_live_session_work_unit,
    _add_project,
    _add_project_session,
    _add_span,
    _add_trace,
    _bind_evaluator_trace_project,
)


@pytest.fixture
async def project_with_a_single_trace_and_span(
    db: DbSessionFactory,
) -> None:
    """
    Contains a project with a single trace and a single span.
    """
    async with db() as session:
        project_row_id = await session.scalar(
            insert(models.Project).values(name="project-name").returning(models.Project.id)
        )
        trace_id = await session.scalar(
            insert(models.Trace)
            .values(
                trace_id="82c6c9c33ccc586e0d3bdf46b20db309",
                project_rowid=project_row_id,
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:01:00.000+00:00"),
            )
            .returning(models.Trace.id)
        )
        await session.execute(
            insert(models.Span)
            .values(
                trace_rowid=trace_id,
                span_id="f0d808aedd5591b6",
                parent_id=None,
                name="chain span",
                span_kind="CHAIN",
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:00:30.000+00:00"),
                attributes={
                    "input": {"value": "chain-span-input-value", "mime_type": "text/plain"},
                    "output": {"value": "chain-span-output-value", "mime_type": "text/plain"},
                },
                events=[],
                status_code="OK",
                status_message="okay",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )
            .returning(models.Span.id)
        )


@pytest.mark.parametrize("sync", [False, True])
async def test_rest_trace_annotation(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: Any,
    sync: bool,
    fake: Faker,
) -> None:
    name = fake.pystr()
    request_body = {
        "data": [
            {
                "trace_id": "82c6c9c33ccc586e0d3bdf46b20db309",
                "name": name,
                "annotator_kind": "HUMAN",
                "result": {
                    "label": "True",
                    "score": 0.95,
                    "explanation": "This is a test annotation.",
                },
                "metadata": {},
                "identifier": "identifier-name",
            }
        ]
    }

    response = await httpx_client.post(f"v1/trace_annotations?sync={sync}", json=request_body)
    assert response.status_code == 200
    if not sync:
        await sleep(0.1)
    async with db() as session:
        orm_annotation = await session.scalar(
            select(models.TraceAnnotation).where(models.TraceAnnotation.name == name)
        )

    assert orm_annotation is not None
    assert orm_annotation.name == name
    assert orm_annotation.annotator_kind == "HUMAN"
    assert orm_annotation.label == "True"
    assert orm_annotation.score == 0.95
    assert orm_annotation.explanation == "This is a test annotation."
    assert orm_annotation.metadata_ == dict()
    assert orm_annotation.identifier == "identifier-name"
    assert orm_annotation.source == "API"
    assert orm_annotation.user_id is None


async def test_rest_trace_annotation_rejects_note_name(
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: Any,
) -> None:
    request_body = {
        "data": [
            {
                "trace_id": "82c6c9c33ccc586e0d3bdf46b20db309",
                "name": "note",
                "annotator_kind": "HUMAN",
                "result": {
                    "explanation": "This should fail",
                },
                "metadata": {},
            }
        ]
    }

    response = await httpx_client.post("v1/trace_annotations?sync=true", json=request_body)
    assert response.status_code == 400
    assert (
        "The name 'note' is reserved for trace and span notes. Use POST /v1/trace_notes instead."
    ) in response.text


async def test_rest_create_trace_note(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: Any,
    fake: Faker,
) -> None:
    note_text = fake.pystr()
    request_body = {
        "data": {
            "trace_id": "82c6c9c33ccc586e0d3bdf46b20db309",
            "note": note_text,
        }
    }

    response = await httpx_client.post("v1/trace_notes", json=request_body)
    assert response.status_code == 200

    response_data = response.json()
    assert "data" in response_data
    assert "id" in response_data["data"]

    async with db() as session:
        orm_annotation = await session.scalar(
            select(models.TraceAnnotation).where(
                models.TraceAnnotation.name == "note",
                models.TraceAnnotation.explanation == note_text,
            )
        )

    assert orm_annotation is not None
    assert orm_annotation.name == "note"
    assert orm_annotation.annotator_kind == "HUMAN"
    assert orm_annotation.explanation == note_text
    assert orm_annotation.source == "API"
    assert orm_annotation.identifier.startswith("px-trace-note:")
    assert UUID(orm_annotation.identifier.removeprefix("px-trace-note:")).version == 4
    assert orm_annotation.label is None
    assert orm_annotation.score is None
    assert orm_annotation.metadata_ == dict()


async def test_rest_create_trace_note_not_found(
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: Any,
) -> None:
    request_body = {
        "data": {
            "trace_id": "nonexistent-trace-id",
            "note": "This should fail",
        }
    }

    response = await httpx_client.post("v1/trace_notes", json=request_body)
    assert response.status_code == 404
    assert "not found" in response.text.lower()


async def test_rest_create_multiple_trace_notes(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: Any,
    fake: Faker,
) -> None:
    note_texts = [fake.pystr() for _ in range(3)]

    for note_text in note_texts:
        request_body = {
            "data": {
                "trace_id": "82c6c9c33ccc586e0d3bdf46b20db309",
                "note": note_text,
            }
        }
        response = await httpx_client.post("v1/trace_notes", json=request_body)
        assert response.status_code == 200

    async with db() as session:
        result = await session.execute(
            select(models.TraceAnnotation).where(models.TraceAnnotation.name == "note")
        )
        annotations = list(result.scalars().all())

    assert len(annotations) == 3
    explanations = {annotation.explanation for annotation in annotations}
    assert explanations == set(note_texts)

    identifiers = [annotation.identifier for annotation in annotations]
    assert len(identifiers) == len(set(identifiers))
    assert all(
        UUID(identifier.removeprefix("px-trace-note:")).version == 4 for identifier in identifiers
    )


async def test_rest_create_trace_note_blank_text_rejected(
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: Any,
) -> None:
    request_body = {
        "data": {
            "trace_id": "82c6c9c33ccc586e0d3bdf46b20db309",
            "note": "   ",
        }
    }

    response = await httpx_client.post("v1/trace_notes", json=request_body)
    assert response.status_code == 422


async def test_rest_create_trace_note_with_identifier_upserts(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: Any,
    fake: Faker,
) -> None:
    identifier = "px-coding-session:test-upsert"
    first_note, second_note = fake.pystr(), fake.pystr()

    for note_text in (first_note, second_note):
        response = await httpx_client.post(
            "v1/trace_notes",
            json={
                "data": {
                    "trace_id": "82c6c9c33ccc586e0d3bdf46b20db309",
                    "note": note_text,
                    "identifier": identifier,
                }
            },
        )
        assert response.status_code == 200

    async with db() as session:
        annotations = list(
            (
                await session.scalars(
                    select(models.TraceAnnotation).where(models.TraceAnnotation.name == "note")
                )
            ).all()
        )

    assert len(annotations) == 1
    assert annotations[0].identifier == identifier
    assert annotations[0].explanation == second_note


async def test_traces_endpoint_otlp_compliance(
    httpx_client: httpx2.AsyncClient,
) -> None:
    """Test that /traces endpoint returns protobuf response when protobuf request is sent"""
    request = ExportTraceServiceRequest()
    request_data = request.SerializeToString()

    response = await httpx_client.post(
        "v1/traces",
        content=request_data,
        headers={"Content-Type": "application/x-protobuf"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/x-protobuf"

    response_message = ExportTraceServiceResponse()
    response_message.ParseFromString(response.content)


async def test_delete_trace_by_trace_id(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
    project_with_a_single_trace_and_span: None,
) -> None:
    """
    Test deleting a trace by trace_id.

    This test verifies that:
    1. The DELETE /traces/{trace_id} endpoint returns a 204 status code
    2. The trace and all its spans are successfully removed from the database
    3. Database CASCADE deletion works correctly
    """
    # Get the trace and span data from the test fixture
    async with db() as session:
        # Get the trace that was created by the fixture
        trace_result = await session.execute(
            select(models.Trace).join(models.Project).where(models.Project.name == "project-name")
        )
        trace = trace_result.scalar_one()
        trace_id = trace.trace_id
        trace_row_id = trace.id

    # Delete the trace via the API
    url = f"v1/traces/{trace_id}"
    response = await httpx_client.delete(url)

    # Should return 204 No Content
    assert response.status_code == 204, (
        f"DELETE /traces/{trace_id} should return 204 status code, got {response.status_code}"
    )
    assert response.text == ""  # No content in response body

    # Verify the trace was actually deleted from the database
    async with db() as session:
        deleted_trace = await session.get(models.Trace, trace_row_id)
        assert deleted_trace is None, f"Trace {trace_row_id} should be deleted from database"


async def test_delete_trace_preserves_the_sessions_evaluations(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session)
        project_session = await _add_project_session(session, project)
        trace = await _add_trace(session, project, project_session)
        await _add_span(session, trace)
        await _add_trace(session, project, project_session)
        work_unit_id = (await _add_live_session_work_unit(session, project_session)).id
        project_session_id = project_session.id
        trace_id = trace.trace_id

    response = await httpx_client.delete(f"v1/traces/{trace_id}")
    assert response.status_code == 204

    async with db() as session:
        remaining_session = await session.get(models.ProjectSession, project_session_id)
        assert remaining_session is not None
        work_unit = await session.get(models.EvalSessionWorkUnit, work_unit_id)
        assert work_unit is not None
        assert work_unit.status == "RUNNING"
        assert work_unit.error is None
        assert work_unit.claimed_by == "consumer"


async def test_delete_trace_not_found(
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: None,
) -> None:
    """
    Test deleting a non-existent trace.

    This test verifies that:
    1. The DELETE endpoint returns a 404 status code for non-existent traces
    2. The error message is descriptive
    """
    non_existent_trace_id = "nonexistent123456789abcdef"
    url = f"v1/traces/{non_existent_trace_id}"

    response = await httpx_client.delete(url)
    assert response.status_code == 404
    assert f"Trace with trace_id '{non_existent_trace_id}' not found" in response.text


async def test_delete_trace_with_multiple_spans(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
) -> None:
    """
    Test deleting a trace that contains multiple spans.

    This test verifies that:
    1. All spans in the trace are deleted via CASCADE
    2. Parent-child span relationships don't prevent deletion
    """
    # Create a trace with multiple spans (parent and child)
    async with db() as session:
        project_row_id = await session.scalar(
            insert(models.Project).values(name="multi-span-project").returning(models.Project.id)
        )
        trace_row_id = await session.scalar(
            insert(models.Trace)
            .values(
                trace_id="multispantrace123456789abcdef",
                project_rowid=project_row_id,
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:01:00.000+00:00"),
            )
            .returning(models.Trace.id)
        )

        # Create parent span
        parent_span_id = await session.scalar(
            insert(models.Span)
            .values(
                trace_rowid=trace_row_id,
                span_id="parentspan123456",
                parent_id=None,
                name="parent span",
                span_kind="CHAIN",
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:00:30.000+00:00"),
                attributes={"type": "parent"},
                events=[],
                status_code="OK",
                status_message="okay",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )
            .returning(models.Span.id)
        )

        # Create child span
        child_span_id = await session.scalar(
            insert(models.Span)
            .values(
                trace_rowid=trace_row_id,
                span_id="childspan1234567",
                parent_id="parentspan123456",
                name="child span",
                span_kind="LLM",
                start_time=datetime.fromisoformat("2021-01-01T00:00:05.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:00:25.000+00:00"),
                attributes={"type": "child"},
                events=[],
                status_code="OK",
                status_message="okay",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )
            .returning(models.Span.id)
        )

        await session.commit()

    # Delete the trace
    url = "v1/traces/multispantrace123456789abcdef"
    response = await httpx_client.delete(url)
    assert response.status_code == 204

    # Verify trace and all spans are deleted
    async with db() as session:
        deleted_trace = await session.get(models.Trace, trace_row_id)
        assert deleted_trace is None, "Trace should be deleted"

        deleted_parent = await session.get(models.Span, parent_span_id)
        assert deleted_parent is None, "Parent span should be deleted via CASCADE"

        deleted_child = await session.get(models.Span, child_span_id)
        assert deleted_child is None, "Child span should be deleted via CASCADE"


async def test_delete_trace_by_relay_global_id(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
    project_with_a_single_trace_and_span: None,
) -> None:
    """
    Test deleting a trace by relay GlobalID.

    This test verifies that:
    1. The DELETE /traces/{relay_id} endpoint returns a 204 status code
    2. The trace and all its spans are successfully removed from the database
    3. Relay GlobalID identifier type is handled correctly
    """
    # Get the trace and span data from the test fixture
    async with db() as session:
        # Get the trace that was created by the fixture
        trace_result = await session.execute(
            select(models.Trace).join(models.Project).where(models.Project.name == "project-name")
        )
        trace = trace_result.scalar_one()
        trace_row_id = trace.id

        # Get the spans in this trace
        span_result = await session.execute(
            select(models.Span).where(models.Span.trace_rowid == trace_row_id)
        )
        spans = span_result.scalars().all()
        span_row_ids = [span.id for span in spans]

    # Create relay GlobalID for the trace
    trace_global_id = GlobalID(type_name="Trace", node_id=str(trace_row_id))

    # Delete the trace via the API using relay GlobalID
    url = f"v1/traces/{trace_global_id}"
    response = await httpx_client.delete(url)

    # Should return 204 No Content
    assert response.status_code == 204, (
        f"DELETE /traces/{trace_global_id} should return 204 status code, got {response.status_code}"
    )
    assert response.text == ""  # No content in response body

    # Verify the trace was actually deleted from the database
    async with db() as session:
        deleted_trace = await session.get(models.Trace, trace_row_id)
        assert deleted_trace is None, f"Trace {trace_row_id} should be deleted from database"

        # Verify all spans in the trace were also deleted via CASCADE
        for span_row_id in span_row_ids:
            deleted_span = await session.get(models.Span, span_row_id)
            assert deleted_span is None, f"Span {span_row_id} should be deleted via CASCADE"


async def test_delete_trace_by_relay_id_not_found(
    httpx_client: httpx2.AsyncClient,
    project_with_a_single_trace_and_span: None,
) -> None:
    """
    Test deleting a non-existent trace by relay GlobalID.

    This test verifies that:
    1. The DELETE endpoint returns a 404 status code for non-existent relay IDs
    2. The error message mentions relay ID
    """
    # Create a relay GlobalID for a non-existent trace
    non_existent_global_id = GlobalID(type_name="Trace", node_id="999999")
    url = f"v1/traces/{non_existent_global_id}"

    response = await httpx_client.delete(url)
    assert response.status_code == 404
    assert f"Trace with relay ID '{non_existent_global_id}' not found" in response.text


def _make_otlp_request(
    *,
    project_resource_attr: str | None = None,
) -> ExportTraceServiceRequest:
    """Build a minimal OTLP ExportTraceServiceRequest with one span.

    Args:
        project_resource_attr: If provided, sets the ``openinference.project.name``
            resource attribute on the ResourceSpans.
    """
    resource_attrs: list[KeyValue] = []
    if project_resource_attr is not None:
        resource_attrs.append(
            KeyValue(
                key=ResourceAttributes.PROJECT_NAME,
                value=AnyValue(string_value=project_resource_attr),
            )
        )

    span = otlp.Span(
        trace_id=bytes.fromhex("a" * 32),
        span_id=bytes.fromhex("b" * 16),
        name="test-span",
        start_time_unix_nano=1_000_000_000,
        end_time_unix_nano=2_000_000_000,
    )
    resource_spans = ResourceSpans(
        resource=Resource(attributes=resource_attrs),
        scope_spans=[ScopeSpans(spans=[span])],
    )
    return ExportTraceServiceRequest(resource_spans=[resource_spans])


async def test_post_traces_project_header_overrides_resource_attribute(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
) -> None:
    """The x-project-name header takes precedence over the resource attribute."""
    req = _make_otlp_request(project_resource_attr="resource-project")

    response = await httpx_client.post(
        "v1/traces",
        content=req.SerializeToString(),
        headers={
            "Content-Type": "application/x-protobuf",
            "x-project-name": "header-project",
        },
    )
    assert response.status_code == 200

    # Allow the background task to complete
    await sleep(0.1)

    async with db() as session:
        header_project = await session.scalar(
            select(models.Project).where(models.Project.name == "header-project")
        )
        resource_project = await session.scalar(
            select(models.Project).where(models.Project.name == "resource-project")
        )

    assert header_project is not None, "Project named by the header should be created"
    assert resource_project is None, "Resource attribute project should NOT be created"


async def test_post_traces_resource_attribute_used_when_no_header(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
) -> None:
    """When no header is sent, the openinference.project.name resource attribute is used."""
    req = _make_otlp_request(project_resource_attr="attr-project")

    response = await httpx_client.post(
        "v1/traces",
        content=req.SerializeToString(),
        headers={"Content-Type": "application/x-protobuf"},
    )
    assert response.status_code == 200

    await sleep(0.1)

    async with db() as session:
        project = await session.scalar(
            select(models.Project).where(models.Project.name == "attr-project")
        )

    assert project is not None, "Project from resource attribute should be created"


# ---------------------------------------------------------------------------
# POST /v1/traces with OTLP/JSON
# ---------------------------------------------------------------------------

# The body an OTLP/HTTP exporter sends with Content-Type application/json: camelCase keys,
# hex IDs (one in upper case), enums as integers, 64-bit integers as strings or numbers, and a
# field this server does not know, which it must ignore.
_OTLP_JSON_BODY = """
{"resourceSpans": [{
  "resource": {"attributes": [
    {"key": "openinference.project.name", "value": {"stringValue": "otlp-json"}}
  ]},
  "scopeSpans": [{"spans": [
    {
      "traceId": "5B8EFFF798038103D269B633813FC60C",
      "spanId": "eee19b7ec3c1b174",
      "name": "agent",
      "kind": 1,
      "startTimeUnixNano": "1700000000123456000",
      "endTimeUnixNano": "1700000002000000000",
      "attributes": [
        {"key": "openinference.span.kind", "value": {"stringValue": "CHAIN"}},
        {"key": "tag.tags", "value": {"arrayValue": {"values": [{"stringValue": "demo"}]}}}
      ],
      "status": {"code": 1}
    },
    {
      "traceId": "5b8efff798038103d269b633813fc60c",
      "spanId": "eee19b7ec3c1b175",
      "parentSpanId": "eee19b7ec3c1b174",
      "name": "ChatCompletion",
      "kind": 3,
      "startTimeUnixNano": "1700000000500000000",
      "endTimeUnixNano": 1700000001500000000,
      "attributes": [
        {"key": "openinference.span.kind", "value": {"stringValue": "LLM"}},
        {"key": "llm.token_count.prompt", "value": {"intValue": "12"}},
        {"key": "llm.token_count.completion", "value": {"intValue": 7}},
        {"key": "llm.invocation_parameters.temperature", "value": {"doubleValue": 0.5}}
      ],
      "events": [{
        "timeUnixNano": "1700000001000000000",
        "name": "exception",
        "attributes": [
          {"key": "exception.message", "value": {"stringValue": "upstream timed out"}}
        ]
      }],
      "links": [{"traceId": "0af7651916cd43dd8448eb211c80319c", "spanId": "b7ad6b7169203331"}],
      "status": {"code": 2, "message": "upstream timed out"},
      "notAnOtlpField": true
    }
  ]}]
}]}
"""


def _kv(key: str, **value: Any) -> KeyValue:
    return KeyValue(key=key, value=AnyValue(**value))


def _make_protobuf_equivalent_of_otlp_json_body() -> ExportTraceServiceRequest:
    trace_id = bytes.fromhex("5b8efff798038103d269b633813fc60c")
    agent_span = otlp.Span(
        trace_id=trace_id,
        span_id=bytes.fromhex("eee19b7ec3c1b174"),
        name="agent",
        kind=otlp.Span.SPAN_KIND_INTERNAL,
        start_time_unix_nano=1700000000123456000,
        end_time_unix_nano=1700000002000000000,
        attributes=[
            _kv("openinference.span.kind", string_value="CHAIN"),
            _kv("tag.tags", array_value=ArrayValue(values=[AnyValue(string_value="demo")])),
        ],
        status=Status(code=Status.STATUS_CODE_OK),
    )
    llm_span = otlp.Span(
        trace_id=trace_id,
        span_id=bytes.fromhex("eee19b7ec3c1b175"),
        parent_span_id=bytes.fromhex("eee19b7ec3c1b174"),
        name="ChatCompletion",
        kind=otlp.Span.SPAN_KIND_CLIENT,
        start_time_unix_nano=1700000000500000000,
        end_time_unix_nano=1700000001500000000,
        attributes=[
            _kv("openinference.span.kind", string_value="LLM"),
            _kv("llm.token_count.prompt", int_value=12),
            _kv("llm.token_count.completion", int_value=7),
            _kv("llm.invocation_parameters.temperature", double_value=0.5),
        ],
        events=[
            otlp.Span.Event(
                time_unix_nano=1700000001000000000,
                name="exception",
                attributes=[_kv("exception.message", string_value="upstream timed out")],
            )
        ],
        links=[
            otlp.Span.Link(
                trace_id=bytes.fromhex("0af7651916cd43dd8448eb211c80319c"),
                span_id=bytes.fromhex("b7ad6b7169203331"),
            )
        ],
        status=Status(code=Status.STATUS_CODE_ERROR, message="upstream timed out"),
    )
    resource = Resource(attributes=[_kv(ResourceAttributes.PROJECT_NAME, string_value="otlp-json")])
    return ExportTraceServiceRequest(
        resource_spans=[
            ResourceSpans(resource=resource, scope_spans=[ScopeSpans(spans=[agent_span, llm_span])])
        ]
    )


async def _read_stored_spans(db: DbSessionFactory) -> dict[str, dict[str, Any]]:
    """Every stored span by span ID, with its trace and project, without row IDs."""
    async with db() as session:
        rows = (
            await session.execute(
                select(models.Span, models.Trace, models.Project.name)
                .join(models.Trace, models.Span.trace_rowid == models.Trace.id)
                .join(models.Project, models.Trace.project_rowid == models.Project.id)
            )
        ).all()
    return {
        span.span_id: {
            "project_name": project_name,
            "trace_id": trace.trace_id,
            "trace_start_time": trace.start_time,
            "trace_end_time": trace.end_time,
            "parent_id": span.parent_id,
            "name": span.name,
            "span_kind": span.span_kind,
            "start_time": span.start_time,
            "end_time": span.end_time,
            "attributes": span.attributes,
            "events": span.events,
            "status_code": span.status_code,
            "status_message": span.status_message,
            "llm_token_count_prompt": span.llm_token_count_prompt,
            "llm_token_count_completion": span.llm_token_count_completion,
            "cumulative_error_count": span.cumulative_error_count,
        }
        for span, trace, project_name in rows
    }


async def _delete_all_traces(db: DbSessionFactory) -> None:
    async with db() as session:
        await session.execute(delete(models.Trace))


@pytest.mark.parametrize("content_encoding", [None, "gzip", "deflate"])
async def test_post_traces_otlp_json_stores_the_same_spans_as_protobuf(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
    content_encoding: str | None,
) -> None:
    response = await httpx_client.post(
        "v1/traces",
        content=_make_protobuf_equivalent_of_otlp_json_body().SerializeToString(),
        headers={"Content-Type": "application/x-protobuf"},
    )
    assert response.status_code == 200
    spans_from_protobuf = await _read_stored_spans(db)
    await _delete_all_traces(db)
    assert await _read_stored_spans(db) == {}

    json_body = _OTLP_JSON_BODY.encode()
    headers = {"Content-Type": "application/json"}
    if content_encoding == "gzip":
        json_body = gzip.compress(json_body)
        headers["Content-Encoding"] = "gzip"
    elif content_encoding == "deflate":
        json_body = zlib.compress(json_body)
        headers["Content-Encoding"] = "deflate"
    response = await httpx_client.post("v1/traces", content=json_body, headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    json_format.Parse(response.text, ExportTraceServiceResponse())

    spans_from_json = await _read_stored_spans(db)
    assert spans_from_json == spans_from_protobuf
    llm_span = spans_from_json["eee19b7ec3c1b175"]
    assert llm_span["project_name"] == "otlp-json"
    assert llm_span["trace_id"] == "5b8efff798038103d269b633813fc60c"
    assert llm_span["parent_id"] == "eee19b7ec3c1b174"
    assert llm_span["span_kind"] == "LLM"
    assert llm_span["llm_token_count_prompt"] == 12
    assert llm_span["llm_token_count_completion"] == 7
    assert llm_span["status_code"] == "ERROR"
    assert llm_span["events"][0]["name"] == "exception"
    assert spans_from_json["eee19b7ec3c1b174"]["attributes"]["tag"]["tags"] == ["demo"]


async def test_post_traces_otlp_json_reimports_the_otlpv1_span_export(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
) -> None:
    response = await httpx_client.post(
        "v1/traces",
        content=_make_protobuf_equivalent_of_otlp_json_body().SerializeToString(),
        headers={"Content-Type": "application/x-protobuf"},
    )
    assert response.status_code == 200
    spans_before_export = await _read_stored_spans(db)
    assert len(spans_before_export) == 2

    response = await httpx_client.get("v1/projects/otlp-json/spans/otlpv1")
    assert response.status_code == 200
    exported_spans = response.json()["data"]
    assert len(exported_spans) == 2
    await _delete_all_traces(db)

    response = await httpx_client.post(
        "v1/traces",
        json={"resourceSpans": [{"scopeSpans": [{"spans": exported_spans}]}]},
        headers={"x-project-name": "otlp-json"},
    )
    assert response.status_code == 200
    assert await _read_stored_spans(db) == spans_before_export


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"{", id="not-json"),
        pytest.param(b"[]", id="not-an-object"),
        pytest.param(b'{"resourceSpans": {}}', id="wrong-type"),
        pytest.param(
            b'{"resourceSpans": [{"scopeSpans": [{"spans": [{"traceId": "not-hex"}]}]}]}',
            id="non-hex-trace-id",
        ),
        pytest.param(b"[" * 100_000 + b"]" * 100_000, id="deeply-nested"),
    ],
)
async def test_post_traces_rejects_invalid_otlp_json(
    httpx_client: httpx2.AsyncClient,
    db: DbSessionFactory,
    body: bytes,
) -> None:
    response = await httpx_client.post(
        "v1/traces",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert await _read_stored_spans(db) == {}


async def test_post_traces_rejects_other_content_types(
    httpx_client: httpx2.AsyncClient,
) -> None:
    response = await httpx_client.post(
        "v1/traces",
        content=_OTLP_JSON_BODY.encode(),
        headers={"Content-Type": "text/plain"},
    )
    assert response.status_code == 415


# ---------------------------------------------------------------------------
# POST /v1/traces/transfer
# ---------------------------------------------------------------------------


async def _project_with_traces(
    db: DbSessionFactory,
    project_name: str,
    num_traces: int,
    trace_id_prefix: str,
) -> tuple[int, list[int]]:
    """Create a project with `num_traces` traces; return (project_rowid, trace_rowids)."""
    async with db() as session:
        project_rowid = await session.scalar(
            insert(models.Project).values(name=project_name).returning(models.Project.id)
        )
        trace_rowids: list[int] = []
        for i in range(num_traces):
            trace_rowid = await session.scalar(
                insert(models.Trace)
                .values(
                    trace_id=f"{trace_id_prefix}{i:04d}",
                    project_rowid=project_rowid,
                    start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                    end_time=datetime.fromisoformat("2021-01-01T00:01:00.000+00:00"),
                )
                .returning(models.Trace.id)
            )
            assert trace_rowid is not None
            trace_rowids.append(trace_rowid)
    assert project_rowid is not None
    return project_rowid, trace_rowids


async def test_transfer_traces_moves_traces_to_destination(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    source_rowid, trace_rowids = await _project_with_traces(db, "src-proj", 2, "aaaa")
    dest_rowid, _ = await _project_with_traces(db, "dst-proj", 1, "bbbb")

    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [str(GlobalID("Trace", str(rowid))) for rowid in trace_rowids],
            "destination_project_identifier": "dst-proj",
        },
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["transferred_trace_count"] == 2
    assert data["destination_project_id"] == str(GlobalID("Project", str(dest_rowid)))

    async with db() as session:
        moved = (
            await session.scalars(
                select(models.Trace.project_rowid).where(models.Trace.id.in_(trace_rowids))
            )
        ).all()
    assert set(moved) == {dest_rowid}, "traces should be re-parented to the destination"
    assert source_rowid not in set(moved)


async def test_transfer_traces_rejects_deleted_source_project(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    source_rowid, trace_rowids = await _project_with_traces(db, "dead-src-proj", 1, "cccc")
    await _project_with_traces(db, "live-dst-proj", 1, "dddd")
    async with db() as session:
        await session.execute(
            update(models.Project)
            .where(models.Project.id == source_rowid)
            .values(deleted_at=datetime.fromisoformat("2021-01-02T00:00:00.000+00:00"))
        )

    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [str(GlobalID("Trace", str(rowid))) for rowid in trace_rowids],
            "destination_project_identifier": "live-dst-proj",
        },
    )
    assert response.status_code == 404
    assert response.text == "One or more traces not found"
    async with db() as session:
        remaining_project_rowids = set(
            await session.scalars(
                select(models.Trace.project_rowid).where(models.Trace.id.in_(trace_rowids))
            )
        )
    assert remaining_project_rowids == {source_rowid}


async def test_transfer_traces_accepts_project_global_id(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    _, trace_rowids = await _project_with_traces(db, "src-gid", 1, "cccc")
    dest_rowid, _ = await _project_with_traces(db, "dst-gid", 1, "dddd")

    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [str(GlobalID("Trace", str(trace_rowids[0])))],
            "destination_project_identifier": str(GlobalID("Project", str(dest_rowid))),
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["transferred_trace_count"] == 1


async def test_transfer_traces_deduplicates_repeated_ids(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    _, trace_rowids = await _project_with_traces(db, "src-dupe", 1, "eeee")
    await _project_with_traces(db, "dst-dupe", 1, "ffff")
    trace_gid = str(GlobalID("Trace", str(trace_rowids[0])))

    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [trace_gid, trace_gid],
            "destination_project_identifier": "dst-dupe",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["transferred_trace_count"] == 1


async def test_transfer_traces_rejects_traces_attached_to_a_session(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    async with db() as session:
        source = await _add_project(session, name="session-src")
        await _add_project(session, name="session-dst")
        project_session = await _add_project_session(session, source)
        trace = await _add_trace(session, source, project_session)
        source_rowid, trace_rowid = source.id, trace.id

    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [str(GlobalID("Trace", str(trace_rowid)))],
            "destination_project_identifier": "session-dst",
        },
    )
    assert response.status_code == 422
    assert response.text == (
        "Cannot transfer traces attached to a session; remove the session association "
        "before transferring them"
    )
    async with db() as session:
        project_rowid = await session.scalar(
            select(models.Trace.project_rowid).where(models.Trace.id == trace_rowid)
        )
    assert project_rowid == source_rowid


async def test_transfer_traces_rejects_multiple_source_projects(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    _, traces_a = await _project_with_traces(db, "multi-a", 1, "1111")
    _, traces_b = await _project_with_traces(db, "multi-b", 1, "2222")
    await _project_with_traces(db, "multi-dst", 1, "3333")

    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [
                str(GlobalID("Trace", str(traces_a[0]))),
                str(GlobalID("Trace", str(traces_b[0]))),
            ],
            "destination_project_identifier": "multi-dst",
        },
    )
    assert response.status_code == 422


async def test_transfer_traces_empty_trace_identifiers(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    await _project_with_traces(db, "empty-dst", 1, "4444")
    response = await httpx_client.post(
        "v1/traces/transfer",
        json={"trace_identifiers": [], "destination_project_identifier": "empty-dst"},
    )
    assert response.status_code == 422


async def test_transfer_traces_unknown_trace(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    await _project_with_traces(db, "unknown-dst", 1, "5555")
    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [str(GlobalID("Trace", "99999"))],
            "destination_project_identifier": "unknown-dst",
        },
    )
    assert response.status_code == 404


async def test_transfer_traces_unknown_destination_project(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    _, trace_rowids = await _project_with_traces(db, "src-nodst", 1, "6666")
    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": [str(GlobalID("Trace", str(trace_rowids[0])))],
            "destination_project_identifier": "does-not-exist",
        },
    )
    assert response.status_code == 404


async def test_transfer_traces_accepts_otel_trace_ids(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    source_rowid, trace_rowids = await _project_with_traces(db, "src-otel", 2, "abcd")
    dest_rowid, _ = await _project_with_traces(db, "dst-otel", 1, "beef")

    # Mix an OpenTelemetry trace_id with a GlobalID in a single request.
    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": ["abcd0000", str(GlobalID("Trace", str(trace_rowids[1])))],
            "destination_project_identifier": "dst-otel",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["transferred_trace_count"] == 2

    async with db() as session:
        moved = (
            await session.scalars(
                select(models.Trace.project_rowid).where(models.Trace.id.in_(trace_rowids))
            )
        ).all()
    assert set(moved) == {dest_rowid}


async def test_transfer_traces_unparseable_identifier(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    await _project_with_traces(db, "malformed-dst", 1, "7777")
    # An identifier that is not a GlobalID is treated as an OpenTelemetry trace_id;
    # when no trace has it, the request is a 404.
    response = await httpx_client.post(
        "v1/traces/transfer",
        json={
            "trace_identifiers": ["not-a-global-id"],
            "destination_project_identifier": "malformed-dst",
        },
    )
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /v1/projects/{project_identifier}/traces
# ---------------------------------------------------------------------------


async def test_delete_project_traces_returns_conflict_when_the_clear_gives_up(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _give_up(*args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        raise Conflict("Some traces are in use by another operation; run the clear again.")
        yield

    monkeypatch.setattr(traces_router, "clear_project_traces_in_batches", _give_up)
    project_rowid, _ = await _project_with_traces(db, "busy-proj", 1, "eeee")

    response = await httpx_client.delete(
        f"v1/projects/{GlobalID('Project', str(project_rowid))}/traces",
        params={"start_time": "2021-01-01T00:00:00Z", "end_time": "2021-01-02T00:00:00Z"},
    )
    assert response.status_code == 409
    assert response.text == "Some traces are in use by another operation; run the clear again."


async def test_delete_project_traces_names_the_requested_project_when_it_disappears(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _project_vanished(*args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        raise NotFound("Project 12345 not found")
        yield

    monkeypatch.setattr(traces_router, "clear_project_traces_in_batches", _project_vanished)
    project_rowid, _ = await _project_with_traces(db, "vanishing-proj", 1, "ffff")
    project_identifier = str(GlobalID("Project", str(project_rowid)))

    response = await httpx_client.delete(
        f"v1/projects/{project_identifier}/traces",
        params={"start_time": "2021-01-01T00:00:00Z", "end_time": "2021-01-02T00:00:00Z"},
    )
    assert response.status_code == 404
    assert response.text == f"Project {project_identifier} not found"


async def test_delete_project_traces_clears_evaluator_trace_project(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
) -> None:
    async with db() as session:
        trace_project = models.Project(name="eval-trace-proj")
        session.add(trace_project)
        await session.flush()
        await _bind_evaluator_trace_project(session, trace_project)
        project_rowid = trace_project.id
        trace_rowid = await session.scalar(
            insert(models.Trace)
            .values(
                trace_id="91010000",
                project_rowid=project_rowid,
                start_time=datetime(2021, 1, 1, tzinfo=timezone.utc),
                end_time=datetime(2021, 1, 1, 0, 1, tzinfo=timezone.utc),
            )
            .returning(models.Trace.id)
        )
        assert trace_rowid is not None

    project_global_id = str(GlobalID("Project", str(project_rowid)))
    response = await httpx_client.delete(
        f"v1/projects/{project_global_id}/traces",
        params={
            "start_time": "2021-01-01T00:00:00Z",
            "end_time": "2021-01-02T00:00:00Z",
        },
    )
    assert response.status_code == 204

    async with db() as session:
        assert await session.get(models.Trace, trace_rowid) is None
        remaining_project = await session.get(models.Project, project_rowid)
        assert remaining_project is not None and remaining_project.deleted_at is None
        num_live_bindings = await session.scalar(
            select(func.count())
            .select_from(models.ProjectEvaluator)
            .where(
                models.ProjectEvaluator.trace_project_id == project_rowid,
                models.ProjectEvaluator.deleted_at.is_(None),
            )
        )
        assert num_live_bindings == 1
