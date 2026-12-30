from datetime import datetime, timezone
from typing import Any, Literal, NamedTuple, Optional

import pytest
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.types import DbSessionFactory
from tests.unit.graphql import AsyncGraphQLClient

_START_TIME = datetime(2021, 1, 1, tzinfo=timezone.utc)
_EVALUATOR_TRACE_ID = "0123456789abcdef0123456789abcdef"


class _Subjects(NamedTuple):
    span_rowid: int
    trace_rowid: int
    project_session_rowid: int


@pytest.fixture
async def subjects(db: DbSessionFactory) -> _Subjects:
    """A project with a session, trace and span to annotate."""
    async with db() as session:
        app_project = models.Project(name="app-project")
        session.add(app_project)
        await session.flush()
        project_session = models.ProjectSession(
            session_id="session-1",
            project_id=app_project.id,
            start_time=_START_TIME,
            end_time=_START_TIME,
        )
        session.add(project_session)
        await session.flush()
        app_trace = models.Trace(
            trace_id="app-trace",
            project_rowid=app_project.id,
            project_session_rowid=project_session.id,
            start_time=_START_TIME,
            end_time=_START_TIME,
        )
        session.add(app_trace)
        await session.flush()
        span = models.Span(
            trace_rowid=app_trace.id,
            span_id="app-span",
            parent_id=None,
            name="chain span",
            span_kind="CHAIN",
            start_time=_START_TIME,
            end_time=_START_TIME,
            attributes={},
            events=[],
            status_code="OK",
            status_message="",
            cumulative_error_count=0,
            cumulative_llm_token_count_prompt=0,
            cumulative_llm_token_count_completion=0,
        )
        session.add(span)
        await session.flush()
        return _Subjects(
            span_rowid=span.id,
            trace_rowid=app_trace.id,
            project_session_rowid=project_session.id,
        )


async def _insert_annotation(
    *,
    db: DbSessionFactory,
    subjects: _Subjects,
    target: Literal["SPAN", "TRACE", "SESSION"],
    metadata: dict[str, Any],
) -> GlobalID:
    common_values: dict[str, Any] = dict(
        name="correctness",
        label="correct",
        score=1.0,
        explanation=None,
        metadata_=metadata,
        annotator_kind="LLM",
        identifier="online:0123456789abcdef",
        source="API",
        user_id=None,
    )
    async with db() as session:
        annotation: models.SpanAnnotation | models.TraceAnnotation | models.ProjectSessionAnnotation
        if target == "SPAN":
            annotation = models.SpanAnnotation(span_rowid=subjects.span_rowid, **common_values)
            type_name = "SpanAnnotation"
        elif target == "TRACE":
            annotation = models.TraceAnnotation(trace_rowid=subjects.trace_rowid, **common_values)
            type_name = "TraceAnnotation"
        else:
            annotation = models.ProjectSessionAnnotation(
                project_session_id=subjects.project_session_rowid, **common_values
            )
            type_name = "ProjectSessionAnnotation"
        session.add(annotation)
        await session.flush()
        return GlobalID(type_name, str(annotation.id))


_EVALUATOR_TRACE_ID_FIELD = "evaluatorTraceId"

_ANNOTATION_NODE_QUERY = f"""
    query ($id: ID!) {{
        node(id: $id) {{
            ... on SpanAnnotation {{ {_EVALUATOR_TRACE_ID_FIELD} }}
            ... on TraceAnnotation {{ {_EVALUATOR_TRACE_ID_FIELD} }}
        }}
    }}
"""

# Session annotations are not node-addressable, so they are read through their session.
_SESSION_ANNOTATIONS_QUERY = f"""
    query ($id: ID!) {{
        node(id: $id) {{
            ... on ProjectSession {{
                sessionAnnotations {{ {_EVALUATOR_TRACE_ID_FIELD} }}
            }}
        }}
    }}
"""


async def _query_evaluator_trace_id(
    *,
    gql_client: AsyncGraphQLClient,
    subjects: _Subjects,
    annotation_id: GlobalID,
) -> Optional[str]:
    is_session_annotation = annotation_id.type_name == "ProjectSessionAnnotation"
    response = await gql_client.execute(
        query=_SESSION_ANNOTATIONS_QUERY if is_session_annotation else _ANNOTATION_NODE_QUERY,
        variables={
            "id": str(GlobalID("ProjectSession", str(subjects.project_session_rowid)))
            if is_session_annotation
            else str(annotation_id)
        },
    )
    assert not response.errors
    assert response.data is not None
    node = response.data["node"]
    annotation = node["sessionAnnotations"][0] if is_session_annotation else node
    evaluator_trace_id: Optional[str] = annotation["evaluatorTraceId"]
    return evaluator_trace_id


@pytest.mark.parametrize("target", ["SPAN", "TRACE", "SESSION"])
async def test_evaluator_trace_id_is_read_from_metadata(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    subjects: _Subjects,
    target: Literal["SPAN", "TRACE", "SESSION"],
) -> None:
    annotation_id = await _insert_annotation(
        db=db,
        subjects=subjects,
        target=target,
        metadata={"phoenix.evaluator_trace_id": _EVALUATOR_TRACE_ID},
    )
    assert (
        await _query_evaluator_trace_id(
            gql_client=gql_client, subjects=subjects, annotation_id=annotation_id
        )
        == _EVALUATOR_TRACE_ID
    )


@pytest.mark.parametrize(
    "metadata",
    [
        pytest.param({}, id="no-key"),
        pytest.param({"phoenix.evaluator_trace_id": 123}, id="not-a-string"),
    ],
)
async def test_evaluator_trace_id_is_null_without_a_trace_id_string(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    subjects: _Subjects,
    metadata: dict[str, Any],
) -> None:
    annotation_id = await _insert_annotation(
        db=db, subjects=subjects, target="SPAN", metadata=metadata
    )
    assert (
        await _query_evaluator_trace_id(
            gql_client=gql_client, subjects=subjects, annotation_id=annotation_id
        )
        is None
    )
