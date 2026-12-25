import json
from collections import defaultdict
from datetime import datetime, timezone
from random import choice, randint, random
from secrets import token_hex
from typing import Any, Mapping, NamedTuple, Optional

import pytest
from faker import Faker
from openinference.semconv.trace import OpenInferenceMimeTypeValues, OpenInferenceSpanKindValues
from sqlalchemy import insert
from strawberry.relay import GlobalID
from typing_extensions import TypeAlias

from phoenix.db import models
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Project import Project
from phoenix.server.api.types.Span import _MAX_METADATA_CHARS, Span
from phoenix.server.api.types.Trace import Trace
from phoenix.server.online_eval.executor import span_eval_context
from phoenix.server.types import DbSessionFactory
from phoenix.trace.attributes import get_attribute_value
from tests.unit.graphql import AsyncGraphQLClient

_TraceRowId: TypeAlias = int
_SpanRowId: TypeAlias = int
_SpanId: TypeAlias = str

fake = Faker()


def _as_stored(value: Any) -> Any:
    """The shape a JSON column reads back as: the ORM re-encodes it, so an event
    timestamp arrives as a string rather than the datetime it was written from."""
    return json.loads(json.dumps(value, default=lambda item: item.isoformat()))


class _SpanCostDetailsTree(NamedTuple):
    root: models.Span
    child: models.Span
    grandchild: models.Span
    sibling: models.Span
    costless_leaf: models.Span


async def test_project_resolver_returns_correct_project(
    gql_client: AsyncGraphQLClient,
    project_with_a_single_trace_and_span: _SpanRowId,
) -> None:
    query = """
      query ($spanId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            project {
              id
              name
            }
          }
        }
      }
    """
    span_id = str(GlobalID(Span.__name__, str(project_with_a_single_trace_and_span)))
    response = await gql_client.execute(
        query=query,
        variables={"spanId": span_id},
    )
    assert not response.errors
    assert response.data == {
        "span": {
            "project": {
                "id": str(GlobalID(Project.__name__, str(1))),
                "name": "project-name",
            }
        }
    }


async def test_querying_spans_contained_in_datasets(
    gql_client: AsyncGraphQLClient,
    project_with_a_single_trace_and_span: _SpanRowId,
    simple_dataset: None,
) -> None:
    query = """
      query ($spanId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            containedInDataset
          }
        }
      }
    """
    span_id = str(GlobalID(Span.__name__, str(project_with_a_single_trace_and_span)))
    response = await gql_client.execute(
        query=query,
        variables={
            "spanId": span_id,
        },
    )
    assert not response.errors
    assert (data := response.data) is not None
    actual_contained_in_dataset = data["span"]["containedInDataset"]
    assert actual_contained_in_dataset is True


async def test_querying_spans_not_contained_in_datasets(
    gql_client: AsyncGraphQLClient, project_with_a_single_trace_and_span: _SpanRowId
) -> None:
    query = """
      query ($spanId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            containedInDataset
          }
        }
      }
    """
    span_id = str(GlobalID(Span.__name__, str(project_with_a_single_trace_and_span)))
    response = await gql_client.execute(
        query=query,
        variables={
            "spanId": span_id,
        },
    )
    assert not response.errors
    assert (data := response.data) is not None
    actual_contained_in_dataset = data["span"]["containedInDataset"]
    assert actual_contained_in_dataset is False


async def test_span_fields(
    gql_client: AsyncGraphQLClient,
    _span_data: tuple[models.Project, Mapping[int, models.Trace], Mapping[int, models.Span]],
) -> None:
    query = """
      query SpanBySpanNodeId($id: ID!) {
        node(id: $id) {
          ... on Span {
            ...SpanFragment
          }
        }
      }
      query SpansByTraceNodeId($traceId: ID!) {
        node(id: $traceId) {
          ... on Trace {
            spans(first: 1000) {
              edges {
                node {
                  ...SpanFragment
                }
              }
            }
          }
        }
      }
      query SpansByProjectNodeId($projectId: ID!) {
        node(id: $projectId) {
          ... on Project {
            spans(first: 1000) {
              edges {
                node {
                  ...SpanFragment
                }
              }
            }
          }
        }
      }
      fragment SpanFragment on Span {
        id
        name
        statusCode
        statusMessage
        startTime
        endTime
        latencyMs
        parentId
        spanKind
        context {
          spanId
          traceId
        }
        evaluationContext
        trace {
          id
          numSpans
        }
        attributes
        tokenCountTotal
        tokenCountPrompt
        tokenCountCompletion
        cumulativeTokenCountTotal
        cumulativeTokenCountPrompt
        cumulativeTokenCountCompletion
        propagatedStatusCode
        input {
          mimeType
          value
        }
        output {
          mimeType
          value
        }
        events {
          name
          message
          timestamp
        }
        metadata
        userId
        modelName
        numDocuments
        numChildSpans
        descendants(first: 50, maxDepth: 3) {
          edges {
            node {
              id
            }
          }
        }
      }
    """
    db_project, db_traces, db_spans = _span_data
    db_num_spans_per_trace = _get_num_spans_per_trace(db_spans)
    db_descendent_rowids = _get_descendant_rowids(db_spans, 3)
    db_num_child_spans = _get_num_child_spans(db_spans)
    project_id = str(GlobalID(Project.__name__, str(db_project.id)))
    response = await gql_client.execute(
        query=query,
        variables={"projectId": project_id},
        operation_name="SpansByProjectNodeId",
    )
    assert not response.errors
    assert (data := response.data) is not None
    spans = [e["node"] for e in data["node"]["spans"]["edges"]]
    assert len(spans) == len(db_spans)
    for db_trace in db_traces.values():
        trace_gid = str(GlobalID(Trace.__name__, str(db_trace.id)))
        response = await gql_client.execute(
            query=query,
            variables={"traceId": trace_gid},
            operation_name="SpansByTraceNodeId",
        )
        assert not response.errors
        assert (data := response.data) is not None
        spans.extend(e["node"] for e in data["node"]["spans"]["edges"])
    assert len(spans) == len(db_spans) * 2
    for db_span in db_spans.values():
        id_ = str(GlobalID(Span.__name__, str(db_span.id)))
        response = await gql_client.execute(
            query=query,
            variables={"id": id_},
            operation_name="SpanBySpanNodeId",
        )
        assert not response.errors
        assert (data := response.data) is not None
        spans.append(data["node"])
    assert len(spans) == len(db_spans) * 3
    for span in spans:
        span_rowid = from_global_id_with_expected_type(GlobalID.from_id(span["id"]), Span.__name__)
        db_span = db_spans[span_rowid]
        assert span["id"] == str(GlobalID(Span.__name__, str(db_span.id)))
        assert span["name"] == db_span.name
        assert span["statusCode"] == db_span.status_code
        assert span["statusMessage"] == db_span.status_message
        assert span["startTime"] == db_span.start_time.isoformat()
        assert span["endTime"] == db_span.end_time.isoformat()
        assert span["parentId"] == db_span.parent_id
        assert span["spanKind"] == db_span.span_kind.lower()
        assert span["context"]["spanId"] == db_span.span_id
        assert span["context"]["traceId"] == db_traces[db_span.trace_rowid].trace_id
        expected_context = span_eval_context(
            db_span,
            trace_id=db_traces[db_span.trace_rowid].trace_id,
            annotations=[],
        )
        assert set(span["evaluationContext"]) == {"input", "output", "metadata"}
        assert span["evaluationContext"] == _as_stored(expected_context)
        assert isinstance(span["attributes"], str) and span["attributes"]
        assert json.loads(span["attributes"]) == db_span.attributes
        assert span["tokenCountPrompt"] == db_span.llm_token_count_prompt
        assert span["tokenCountCompletion"] == db_span.llm_token_count_completion
        assert span["tokenCountTotal"] == (db_span.llm_token_count_completion or 0) + (
            db_span.llm_token_count_prompt or 0
        )
        assert span["cumulativeTokenCountPrompt"] == (
            db_span.cumulative_llm_token_count_prompt or 0
        )
        assert span["cumulativeTokenCountCompletion"] == (
            db_span.cumulative_llm_token_count_completion or 0
        )
        assert span["cumulativeTokenCountTotal"] == (
            db_span.cumulative_llm_token_count_completion or 0
        ) + (db_span.cumulative_llm_token_count_prompt or 0)
        assert span["propagatedStatusCode"] == "ERROR" if db_span.cumulative_error_count else "OK"
        if db_span.input_value:
            assert span["input"]["value"] == db_span.input_value
            if db_span.input_mime_type:
                assert span["input"]["mimeType"] in db_span.input_mime_type
            else:
                assert span["input"]["mimeType"] == "text"
        else:
            assert not span["input"]
        if db_span.output_value:
            assert span["output"]["value"] == db_span.output_value
            if db_span.output_mime_type:
                assert span["output"]["mimeType"] in db_span.output_mime_type
            else:
                assert span["output"]["mimeType"] == "text"
        else:
            assert not span["output"]
        if db_span.events:
            for event, db_event in zip(span["events"], db_span.events):
                assert event["name"] == db_event["name"]
                assert event["timestamp"] == db_event["timestamp"].isoformat()
        else:
            assert not span["events"]
        if db_span.metadata_:
            assert isinstance(span["metadata"], str) and span["metadata"]
            assert json.loads(span["metadata"]) == db_span.metadata_
        else:
            assert not span["metadata"]
        assert span["userId"] == db_span.user_id
        assert span["modelName"] == db_span.attributes.get("llm", {}).get("model_name")
        assert span["numDocuments"] == db_span.num_documents
        if num_child_spans := db_num_child_spans.get(span_rowid):
            assert span["numChildSpans"] == num_child_spans
        else:
            assert not span["numChildSpans"]
        if descendants := db_descendent_rowids.get(db_span.id):
            assert {e["node"]["id"] for e in span["descendants"]["edges"]} == {
                str(GlobalID(Span.__name__, str(id_))) for id_ in descendants
            }
        else:
            assert not span["descendants"]["edges"]
        assert span["trace"]["id"] == str(GlobalID(Trace.__name__, str(db_span.trace_rowid)))
        assert span["trace"]["numSpans"] == db_num_spans_per_trace[db_span.trace_rowid]


def _get_num_child_spans(
    spans: Mapping[_SpanRowId, models.Span],
) -> dict[_SpanRowId, int]:
    span_id_to_rowids: Mapping[_SpanId, _SpanRowId] = {
        span.span_id: span_rowid for span_rowid, span in spans.items()
    }
    ans: defaultdict[_SpanRowId, int] = defaultdict(int)
    for span in spans.values():
        if not (parent_id := span.parent_id):
            continue
        if (parent_rowid := span_id_to_rowids.get(parent_id)) is not None:
            ans[parent_rowid] += 1
    return ans


def _get_descendant_rowids(
    spans: Mapping[_SpanRowId, models.Span],
    max_depth: Optional[int] = None,
) -> dict[_SpanRowId, set[_SpanRowId]]:
    span_id_to_rowids: Mapping[_SpanId, _SpanRowId] = {
        span.span_id: span_rowid for span_rowid, span in spans.items()
    }
    descendant_rowids: defaultdict[_SpanRowId, set[_SpanRowId]] = defaultdict(set)
    for span in spans.values():
        child_span = span
        level = max_depth or -1
        while level and (parent_id := child_span.parent_id):
            parent_span_rowid = span_id_to_rowids[parent_id]
            descendant_rowids[parent_span_rowid].add(span.id)
            child_span = spans[parent_span_rowid]
            level -= 1
    return descendant_rowids


def _get_num_spans_per_trace(
    spans: Mapping[_SpanRowId, models.Span],
) -> dict[_TraceRowId, int]:
    ans: defaultdict[_TraceRowId, int] = defaultdict(int)
    for span in spans.values():
        ans[span.trace_rowid] += 1
    return ans


@pytest.fixture
async def _span_data(
    db: DbSessionFactory,
) -> tuple[models.Project, dict[_TraceRowId, models.Trace], dict[_SpanRowId, models.Span]]:
    traces: dict[_TraceRowId, models.Trace] = {}
    spans: dict[_SpanRowId, models.Span] = {}
    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()
        for _ in range(5):
            trace = models.Trace(
                trace_id=token_hex(16),
                project_rowid=project.id,
                start_time=fake.past_datetime(tzinfo=timezone.utc),
                end_time=fake.future_datetime(tzinfo=timezone.utc),
            )
            session.add(trace)
            await session.flush()
            traces[trace.id] = trace
            trace_spans: list[models.Span] = []
            for _ in range(25):
                attributes: dict[str, Any] = fake.pydict(allowed_types=(str, int, float, bool))
                if random() < 0.5:
                    attributes["llm"] = {
                        "token_count": {
                            "prompt": randint(1, 1000),
                            "completion": randint(1, 1000),
                        }
                    }
                    if random() < 0.5:
                        attributes["llm"]["model_name"] = choice(
                            ["gpt-4o", "claude-sonnet-4-5", "gemini-2.5-pro"]
                        )
                if random() < 0.5:
                    attributes["input"] = {
                        "value": json.dumps(fake.pydict(allowed_types=(str, int, float, bool))),
                    }
                    if random() < 0.5:
                        attributes["input"]["mime_type"] = choice(
                            list(OpenInferenceMimeTypeValues)
                        ).value
                if random() < 0.5:
                    attributes["output"] = {
                        "value": json.dumps(fake.pydict(allowed_types=(str, int, float, bool))),
                    }
                    if random() < 0.5:
                        attributes["output"]["mime_type"] = choice(
                            list(OpenInferenceMimeTypeValues)
                        ).value
                if random() < 0.5:
                    attributes["metadata"] = fake.pydict(allowed_types=(str, int, float, bool))
                if random() < 0.5:
                    attributes["user"] = {"id": token_hex(8)}
                if random() < 0.5:
                    attributes["retrieval"] = {"documents": []}
                    for _ in range(randint(1, 10)):
                        attributes["retrieval"]["documents"].append(
                            {
                                "document": {
                                    "id": token_hex(8),
                                    "score": random(),
                                    "content": token_hex(8),
                                }
                            }
                        )
                events = []
                if random() < 0.5:
                    for _ in range(randint(1, 10)):
                        event = {
                            "name": token_hex(8),
                            "timestamp": fake.past_datetime(tzinfo=timezone.utc),
                            "attributes": fake.pydict(allowed_types=(str, int, float, bool)),
                        }
                        events.append(event)
                cumulative_llm_token_count_prompt = randint(1, 1000)
                cumulative_llm_token_count_completion = randint(1, 1000)
                cumulative_error_count = randint(0, 1)
                start_time = fake.past_datetime(tzinfo=timezone.utc)
                end_time = fake.future_datetime(tzinfo=timezone.utc)
                parent_id: Optional[str] = None
                if trace_spans and random() < 0.5:
                    parent_id = choice(trace_spans[len(trace_spans) // 2 :]).span_id
                span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=parent_id,
                    name=token_hex(8),
                    span_kind=choice(list(OpenInferenceSpanKindValues)).value,
                    start_time=start_time,
                    end_time=end_time,
                    attributes=attributes,
                    events=events,
                    status_code=choice(["OK", "ERROR", "UNSET"]),
                    status_message=token_hex(8),
                    cumulative_error_count=cumulative_error_count,
                    cumulative_llm_token_count_prompt=cumulative_llm_token_count_prompt,
                    cumulative_llm_token_count_completion=cumulative_llm_token_count_completion,
                    llm_token_count_prompt=get_attribute_value(
                        attributes, "llm.token_count.prompt"
                    ),
                    llm_token_count_completion=get_attribute_value(
                        attributes, "llm.token_count.completion"
                    ),
                )
                session.add(span)
                trace_spans.append(span)
            await session.flush()
            for span in trace_spans:
                spans[span.id] = span
    return project, traces, spans


@pytest.fixture
async def project_with_a_single_trace_and_span(
    db: DbSessionFactory,
) -> _SpanRowId:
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
                trace_id="1",
                project_rowid=project_row_id,
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:01:00.000+00:00"),
            )
            .returning(models.Trace.id)
        )
        span_rowid: int | None = await session.scalar(
            insert(models.Span)
            .values(
                trace_rowid=trace_id,
                span_id="1",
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
    assert span_rowid is not None
    return span_rowid


@pytest.fixture
async def simple_dataset(
    db: DbSessionFactory,
    project_with_a_single_trace_and_span: _SpanRowId,
) -> None:
    """
    A dataset with one example added in one version
    """
    async with db() as session:
        dataset = models.Dataset(
            id=0,
            name="simple dataset",
            description=None,
            metadata_={"info": "a test dataset"},
        )
        session.add(dataset)
        await session.flush()

        dataset_version_0 = models.DatasetVersion(
            id=0,
            dataset_id=0,
            description="the first version",
            metadata_={"info": "gotta get some test data somewhere"},
        )
        session.add(dataset_version_0)
        await session.flush()

        example_0 = models.DatasetExample(
            id=0,
            dataset_id=0,
            span_rowid=project_with_a_single_trace_and_span,
        )
        session.add(example_0)
        await session.flush()

        example_0_revision_0 = models.DatasetExampleRevision(
            id=0,
            dataset_example_id=0,
            dataset_version_id=0,
            input={"in": "foo"},
            output={"out": "bar"},
            metadata_={"info": "the first reivision"},
            revision_kind="CREATE",
        )
        session.add(example_0_revision_0)
        await session.flush()


@pytest.mark.parametrize(
    "filter_config,expected_summary_count,expected_summary_name,expected_mean_score,expected_label_fractions",
    [
        # Test case 1: No filter
        pytest.param(
            None,  # No filter
            2,  # Expect both Hallucination and Relevance summaries
            "Hallucination",  # Check the Hallucination summary
            0.55,  # Mean score: (0.0 + 1.0 + 0.5 + 0.7) / 4 = 0.55
            [
                {"label": "factual", "fraction": 0.75},  # 3 out of 4 annotations with labels
                {"label": "hallucinated", "fraction": 0.25},  # 1 out of 4 annotations with labels
            ],
            id="no-filter",
        ),
        # Test case 2: Filter by name (include)
        pytest.param(
            {"include": {"names": ["Hallucination"]}},  # Only include Hallucination annotations
            1,  # Expect only Hallucination summary
            "Hallucination",  # Check the Hallucination summary
            0.55,  # Mean score: (0.0 + 1.0 + 0.5 + 0.7) / 4 = 0.55
            [
                {"label": "factual", "fraction": 0.75},  # 3 out of 4 annotations with labels
                {"label": "hallucinated", "fraction": 0.25},  # 1 out of 4 annotations with labels
            ],
            id="filter-by-name-include",
        ),
        # Test case 3: Filter by name (exclude)
        pytest.param(
            {"exclude": {"names": ["Relevance"]}},  # Exclude Relevance annotations
            1,  # Expect only Hallucination summary
            "Hallucination",  # Check the Hallucination summary
            0.55,  # Mean score: (0.0 + 1.0 + 0.5 + 0.7) / 4 = 0.55
            [
                {"label": "factual", "fraction": 0.75},  # 3 out of 4 annotations with labels
                {"label": "hallucinated", "fraction": 0.25},  # 1 out of 4 annotations with labels
            ],
            id="filter-by-name-exclude",
        ),
        # Test case 4: Check Relevance summary
        pytest.param(
            None,  # No filter
            2,  # Expect both summaries
            "Relevance",  # Check the Relevance summary
            0.8,  # Mean score: (0.8 + 0.7 + 0.9) / 3 = 0.8
            [
                {"label": "high", "fraction": 1 / 3},  # 1 out of 3 annotations with labels
                {"label": "low", "fraction": 1 / 3},  # 1 out of 3 annotations with labels
                {"label": "medium", "fraction": 1 / 3},  # 1 out of 3 annotations with labels
            ],
            id="check-relevance-summary",
        ),
    ],
)
async def test_span_annotation_summaries(
    gql_client: AsyncGraphQLClient,
    spans_with_annotations: _SpanRowId,
    filter_config: Optional[dict[str, Any]],
    expected_summary_count: int,
    expected_summary_name: str,
    expected_mean_score: float,
    expected_label_fractions: list[dict[str, Any]],
) -> None:
    """
    Test the span_annotation_summaries field with various filter configurations.

    This test verifies that the span_annotation_summaries field correctly:
    1. Returns the expected number of summaries based on the filter
    2. Calculates mean scores correctly, handling null scores
    3. Calculates label fractions correctly, handling null labels

    The test uses a fixture that creates a span with multiple annotations:
    - 5 Hallucination annotations (3 factual, 1 hallucinated, 1 with null label)
    - 4 Relevance annotations (1 high, 1 low, 1 medium, 1 with null label)

    Args:
        gql_client: The GraphQL client for making queries
        spans_with_annotations: Fixture that creates test data
        filter_config: Optional filter configuration for the query
        expected_summary_count: Expected number of summaries returned
        expected_summary_name: Name of the summary to check
        expected_mean_score: Expected mean score for the summary
        expected_label_fractions: Expected label fractions for the summary
    """
    # Build the filter part of the query if a filter config is provided
    filter_arg = ""
    if filter_config:
        filter_parts = []
        if "include" in filter_config:
            include = filter_config["include"]
            if "names" in include:
                filter_parts.append(f"include: {{ names: {json.dumps(include['names'])} }}")
        if "exclude" in filter_config:
            exclude = filter_config["exclude"]
            if "names" in exclude:
                filter_parts.append(f"exclude: {{ names: {json.dumps(exclude['names'])} }}")
        if filter_parts:
            filter_arg = f"(filter: {{ {', '.join(filter_parts)} }})"

    query = f"""
      query ($spanId: ID!) {{
        span: node(id: $spanId) {{
          ... on Span {{
            spanAnnotationSummaries{filter_arg} {{
              name
              meanScore
              labelFractions {{
                label
                fraction
              }}
            }}
          }}
        }}
      }}
    """
    span_id = str(GlobalID(Span.__name__, str(spans_with_annotations)))
    response = await gql_client.execute(
        query,
        variables={"spanId": span_id},
    )
    assert not response.errors, f"GraphQL query returned errors: {response.errors}"
    data = response.data
    assert data is not None, "GraphQL response data is None"
    span = data["span"]
    assert span is not None, "GraphQL response span is None"
    summaries = span["spanAnnotationSummaries"]
    assert len(summaries) == expected_summary_count, (
        f"Expected {expected_summary_count} summaries, got {len(summaries)}"
    )

    # Find the summary with the expected name
    summary = next((s for s in summaries if s["name"] == expected_summary_name), None)
    assert summary is not None, f"Summary with name {expected_summary_name} not found"

    # Use a small tolerance for floating-point comparison
    assert abs(summary["meanScore"] - expected_mean_score) < 1e-10, (
        f"Expected mean score {expected_mean_score}, got {summary['meanScore']}"
    )

    # Check label fractions
    label_fractions = summary["labelFractions"]
    assert len(label_fractions) == len(expected_label_fractions), (
        f"Expected {len(expected_label_fractions)} label fractions, got {len(label_fractions)}"
    )

    # Sort both lists by label to ensure consistent comparison
    label_fractions.sort(key=lambda x: x["label"])
    expected_label_fractions.sort(key=lambda x: x["label"])

    for actual, expected in zip(label_fractions, expected_label_fractions):
        assert actual["label"] == expected["label"], (
            f"Expected label {expected['label']}, got {actual['label']}"
        )
        assert abs(actual["fraction"] - expected["fraction"]) < 1e-10, (
            f"Expected fraction {expected['fraction']} for label {actual['label']}, "
            f"got {actual['fraction']}"
        )


async def test_span_annotation_summaries_are_ordered_by_name(
    gql_client: AsyncGraphQLClient,
    spans_with_annotations: _SpanRowId,
) -> None:
    """Summaries have no id, so clients cache them by position (see the resolver)."""
    response = await gql_client.execute(
        """
        query ($spanId: ID!) {
          span: node(id: $spanId) {
            ... on Span {
              spanAnnotationSummaries {
                name
              }
            }
          }
        }
        """,
        variables={"spanId": str(GlobalID(Span.__name__, str(spans_with_annotations)))},
    )
    assert not response.errors
    assert response.data is not None
    names = [summary["name"] for summary in response.data["span"]["spanAnnotationSummaries"]]
    assert names == ["Hallucination", "Relevance"]


@pytest.fixture
async def spans_with_annotations(
    db: DbSessionFactory,
) -> _SpanRowId:
    """
    Creates a project with a trace and a span, and adds annotations to the span.

    This fixture sets up test data with the following structure:
    1. Creates a project named "test-project"
    2. Creates a trace with ID "test-trace-id"
    3. Creates a span with ID "test-span-id"
    4. Adds 5 Hallucination annotations to the span:
       - 3 with label="factual" and scores 0.0, 1.0, and None
       - 1 with label="hallucinated" and score 0.5
       - 1 with label=None and score 0.7
    5. Adds 4 Relevance annotations to the span:
       - 1 with label="high" and score 0.8
       - 1 with label="low" and score 0.7
       - 1 with label="medium" and score None
       - 1 with label=None and score 0.9

    This data is used to test various aspects of the span_annotation_summaries field,
    including filtering, mean score calculation, and label fraction calculation.

    Args:
        db: Database session factory

    Returns:
        The span's id
    """
    async with db() as session:
        # Create project
        project = models.Project(name="test-project")
        session.add(project)
        await session.flush()

        # Create trace
        trace = models.Trace(
            trace_id="test-trace-id",
            project_rowid=project.id,
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
        )
        session.add(trace)
        await session.flush()

        # Create span
        span = models.Span(
            trace_rowid=trace.id,
            span_id="test-span-id",
            name="test-span",
            span_kind="LLM",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc),
            attributes={},
            events=[],
            status_code="OK",
            status_message="OK",
            cumulative_error_count=0,
            cumulative_llm_token_count_prompt=0,
            cumulative_llm_token_count_completion=0,
        )
        session.add(span)
        await session.flush()

        # Create annotations for the span
        # Hallucination annotations
        hallucination_annotations = [
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Hallucination",
                label="factual",
                score=0.0,
                explanation="This is factual",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Hallucination",
                label="factual",
                score=1.0,
                explanation="This is factual",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Hallucination",
                label="hallucinated",
                score=0.5,
                explanation="This is hallucinated",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
            # Add an annotation with score=None
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Hallucination",
                label="factual",
                score=None,
                explanation="This is factual but no score provided",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
            # Add an annotation with label=None
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Hallucination",
                label=None,
                score=0.7,
                explanation="This has a score but no label",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
        ]

        # Relevance annotations
        relevance_annotations = [
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Relevance",
                label="high",
                score=0.8,
                explanation="This is highly relevant",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Relevance",
                label="low",
                score=0.7,
                explanation="This is less relevant",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
            # Add an annotation with label=None
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Relevance",
                label=None,
                score=0.9,
                explanation="This is relevant but no label provided",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
            # Add an annotation with score=None
            models.SpanAnnotation(
                span_rowid=span.id,
                name="Relevance",
                label="medium",
                score=None,
                explanation="This is relevant but no score provided",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
                identifier=token_hex(8),
            ),
        ]

        # Add all annotations to the session. Relevance goes in first so the
        # summaries' order cannot fall out of insertion order by accident.
        session.add_all(relevance_annotations + hallucination_annotations)
    return span.id


@pytest.fixture
async def _span_with_invalid_mime_type(db: DbSessionFactory) -> int:
    """A span whose stored input/output mime types are invalid ("plain/text")."""
    async with db() as session:
        project_rowid = await session.scalar(
            insert(models.Project).values(name=token_hex(8)).returning(models.Project.id)
        )
        trace_rowid = await session.scalar(
            insert(models.Trace)
            .values(
                trace_id=token_hex(16),
                project_rowid=project_rowid,
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:01:00.000+00:00"),
            )
            .returning(models.Trace.id)
        )
        span_rowid: int | None = await session.scalar(
            insert(models.Span)
            .values(
                trace_rowid=trace_rowid,
                span_id=token_hex(8),
                parent_id=None,
                name="span-with-bad-mime-type",
                span_kind="CHAIN",
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:00:30.000+00:00"),
                attributes={
                    "input": {"value": "the-input-value", "mime_type": "plain/text"},
                    "output": {"value": "the-output-value", "mime_type": "plain/text"},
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
    assert span_rowid is not None
    return span_rowid


async def test_span_with_invalid_mime_type_does_not_crash(
    gql_client: AsyncGraphQLClient,
    _span_with_invalid_mime_type: int,
) -> None:
    """Regression for #14762: an invalid stored mime type must not crash the resolver."""
    query = """
      query ($spanId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            input { mimeType value }
            output { mimeType value }
          }
        }
      }
    """
    span_id = str(GlobalID(Span.__name__, str(_span_with_invalid_mime_type)))
    response = await gql_client.execute(query=query, variables={"spanId": span_id})
    assert not response.errors
    assert (data := response.data) is not None
    span = data["span"]
    assert span["input"]["mimeType"] == "text"
    assert span["input"]["value"] == "the-input-value"
    assert span["output"]["mimeType"] == "text"
    assert span["output"]["value"] == "the-output-value"


async def test_large_span_attributes_are_bounded_in_table_previews(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Regression for #19160: large span attributes must not blank or bloat the traces table."""
    large_value = "a" * 1_500_000
    async with db() as session:
        project_rowid = await session.scalar(
            insert(models.Project).values(name=token_hex(8)).returning(models.Project.id)
        )
        trace_rowid = await session.scalar(
            insert(models.Trace)
            .values(
                trace_id=token_hex(16),
                project_rowid=project_rowid,
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:01:00.000+00:00"),
            )
            .returning(models.Trace.id)
        )
        span_rowid = await session.scalar(
            insert(models.Span)
            .values(
                trace_rowid=trace_rowid,
                span_id=token_hex(8),
                parent_id=None,
                name="span-with-large-attributes",
                span_kind="CHAIN",
                start_time=datetime.fromisoformat("2021-01-01T00:00:00.000+00:00"),
                end_time=datetime.fromisoformat("2021-01-01T00:00:30.000+00:00"),
                attributes={
                    "input": {"value": large_value},
                    "output": {"value": large_value},
                    "metadata": {"blob": large_value},
                },
                events=[],
                status_code="OK",
                status_message="",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )
            .returning(models.Span.id)
        )
    assert project_rowid is not None and span_rowid is not None

    query = """
      query ($spanId: ID!, $projectId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            input { value truncatedValue }
            output { value truncatedValue }
            metadata
          }
        }
        project: node(id: $projectId) {
          ... on Project {
            spans(first: 30, filterCondition: "parent_span is None") {
              edges {
                node {
                  id
                  input { value: truncatedValue }
                  output { value: truncatedValue }
                  metadata
                }
              }
            }
          }
        }
      }
    """
    response = await gql_client.execute(
        query=query,
        variables={
            "spanId": str(GlobalID(Span.__name__, str(span_rowid))),
            "projectId": str(GlobalID(Project.__name__, str(project_rowid))),
        },
    )
    assert not response.errors, response.errors
    assert (data := response.data) is not None
    span = data["span"]
    assert span["input"]["value"] == large_value
    assert span["input"]["truncatedValue"] == "a" * 97 + "..."
    assert span["output"]["truncatedValue"] == "a" * 97 + "..."
    assert len(span["metadata"]) == _MAX_METADATA_CHARS
    assert span["metadata"].endswith("...")

    edges = data["project"]["spans"]["edges"]
    assert len(edges) == 1
    node = edges[0]["node"]
    assert node["input"]["value"] == "a" * 97 + "..."
    assert node["output"]["value"] == "a" * 97 + "..."
    assert len(node["metadata"]) == _MAX_METADATA_CHARS


async def test_as_example_revision_with_annotations(
    gql_client: AsyncGraphQLClient,
    spans_with_annotations: _SpanRowId,
) -> None:
    """
    Test the asExampleRevision field returns span data with annotations.

    This test verifies that:
    1. The asExampleRevision field returns the expected input, output, and metadata
    2. Annotations are correctly grouped by name as lists (to handle duplicates)
    3. ORM attributes are accessed correctly (not strawberry field methods)
    """
    query = """
      query ($spanId: ID!) {
        span: node(id: $spanId) {
          ... on Span {
            revision: asExampleRevision {
              input
              output
              metadata
            }
          }
        }
      }
    """
    span_id = str(GlobalID(Span.__name__, str(spans_with_annotations)))
    response = await gql_client.execute(
        query=query,
        variables={"spanId": span_id},
    )
    assert not response.errors, f"GraphQL query returned errors: {response.errors}"
    assert response.data is not None

    revision = response.data["span"]["revision"]
    assert revision is not None

    # Check that metadata contains annotations
    metadata = revision["metadata"]
    assert metadata is not None
    assert "span_kind" in metadata
    assert metadata["span_kind"] == "LLM"
    # The preview shares the converter's metadata builder wholesale.
    assert "trace_id" in metadata
    assert "attributes" in metadata
    assert "events" in metadata
    assert "latency_ms" in metadata

    # Check annotations are present and structured as lists
    annotations = metadata.get("annotations")
    assert annotations is not None, "Expected annotations in metadata"

    # Verify Hallucination annotations (5 total in fixture)
    assert "Hallucination" in annotations
    hallucination_list = annotations["Hallucination"]
    assert isinstance(hallucination_list, list)
    assert len(hallucination_list) == 5

    # Verify Relevance annotations (4 total in fixture)
    assert "Relevance" in annotations
    relevance_list = annotations["Relevance"]
    assert isinstance(relevance_list, list)
    assert len(relevance_list) == 4

    # Verify annotation structure (each should have these fields)
    for annotation in hallucination_list + relevance_list:
        assert "label" in annotation
        assert "score" in annotation
        assert "explanation" in annotation
        assert "metadata" in annotation
        assert "annotator_kind" in annotation
        # annotator_kind should be a string, not a function or enum
        assert annotation["annotator_kind"] in ("HUMAN", "LLM", "CODE")


@pytest.fixture
async def _span_cost_details_tree(
    db: DbSessionFactory,
) -> _SpanCostDetailsTree:
    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()
        now = datetime.now(timezone.utc)
        trace = models.Trace(
            trace_id=token_hex(16),
            project_rowid=project.id,
            start_time=now,
            end_time=now,
        )
        session.add(trace)
        await session.flush()

        def _new_span(parent: Optional[models.Span]) -> models.Span:
            return models.Span(
                trace_rowid=trace.id,
                span_id=token_hex(8),
                parent_id=None if parent is None else parent.span_id,
                name=token_hex(8),
                span_kind="LLM",
                start_time=now,
                end_time=now,
                attributes={},
                events=[],
                status_code="OK",
                status_message="",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )

        root = _new_span(None)
        session.add(root)
        await session.flush()
        child = _new_span(root)
        session.add(child)
        await session.flush()
        grandchild = _new_span(child)
        session.add(grandchild)
        await session.flush()
        sibling = _new_span(root)
        session.add(sibling)
        await session.flush()
        costless_leaf = _new_span(sibling)
        session.add(costless_leaf)
        await session.flush()

        async def _add_cost_details(
            span: models.Span,
            entries: list[tuple[str, bool, float, float]],
        ) -> None:
            span_cost = models.SpanCost(
                span_rowid=span.id,
                trace_rowid=trace.id,
                span_start_time=span.start_time,
                model_id=None,
            )
            session.add(span_cost)
            await session.flush()
            for token_type, is_prompt, tokens, cost in entries:
                session.add(
                    models.SpanCostDetail(
                        span_cost_id=span_cost.id,
                        token_type=token_type,
                        is_prompt=is_prompt,
                        tokens=tokens,
                        cost=cost,
                        cost_per_token=None,
                    )
                )
            await session.flush()

        await _add_cost_details(
            root,
            [("input", True, 10, 0.1), ("cache_read", True, 5, 0.01)],
        )
        await _add_cost_details(
            child,
            [("input", True, 20, 0.2), ("output", False, 8, 0.08)],
        )
        await _add_cost_details(
            grandchild,
            [("cache_read", True, 3, 0.003), ("output", False, 2, 0.02)],
        )
        await _add_cost_details(
            sibling,
            [("input", True, 7, 0.07)],
        )

        await session.commit()
    return _SpanCostDetailsTree(
        root=root,
        child=child,
        grandchild=grandchild,
        sibling=sibling,
        costless_leaf=costless_leaf,
    )


_CUMULATIVE_COST_DETAIL_QUERY = """
  query ($spanId: ID!) {
    span: node(id: $spanId) {
      ... on Span {
        cumulativeCostDetailSummaryEntries {
          tokenType
          isPrompt
          value {
            tokens
            cost
          }
        }
      }
    }
  }
"""

_Entries: TypeAlias = dict[tuple[str, bool], tuple[Any, Any]]


def _entries_by_key(entries: list[dict[str, Any]]) -> _Entries:
    return {
        (entry["tokenType"], entry["isPrompt"]): (
            entry["value"]["tokens"],
            entry["value"]["cost"],
        )
        for entry in entries
    }


async def _cumulative_entries(gql_client: AsyncGraphQLClient, span_rowid: int) -> _Entries:
    response = await gql_client.execute(
        query=_CUMULATIVE_COST_DETAIL_QUERY,
        variables={"spanId": str(GlobalID(Span.__name__, str(span_rowid)))},
    )
    assert not response.errors
    assert (data := response.data) is not None
    return _entries_by_key(data["span"]["cumulativeCostDetailSummaryEntries"])


async def test_cumulative_cost_detail_summary_entries_aggregates_self_and_descendants(
    _span_cost_details_tree: _SpanCostDetailsTree,
    gql_client: AsyncGraphQLClient,
) -> None:
    grandchild_entries = await _cumulative_entries(
        gql_client, _span_cost_details_tree.grandchild.id
    )
    assert grandchild_entries == {
        ("cache_read", True): (3, pytest.approx(0.003)),
        ("output", False): (2, pytest.approx(0.02)),
    }

    child_entries = await _cumulative_entries(gql_client, _span_cost_details_tree.child.id)
    assert child_entries == {
        ("input", True): (20, pytest.approx(0.2)),
        ("cache_read", True): (3, pytest.approx(0.003)),
        ("output", False): (2 + 8, pytest.approx(0.02 + 0.08)),
    }

    root_entries = await _cumulative_entries(gql_client, _span_cost_details_tree.root.id)
    assert root_entries == {
        ("input", True): (10 + 20 + 7, pytest.approx(0.1 + 0.2 + 0.07)),
        ("cache_read", True): (5 + 3, pytest.approx(0.01 + 0.003)),
        ("output", False): (2 + 8, pytest.approx(0.02 + 0.08)),
    }


async def test_cumulative_cost_detail_summary_entries_excludes_sibling_subtree(
    _span_cost_details_tree: _SpanCostDetailsTree,
    gql_client: AsyncGraphQLClient,
) -> None:
    sibling_entries = await _cumulative_entries(gql_client, _span_cost_details_tree.sibling.id)
    assert sibling_entries == {("input", True): (7, pytest.approx(0.07))}


async def test_cumulative_cost_detail_summary_entries_is_empty_without_costs(
    _span_cost_details_tree: _SpanCostDetailsTree,
    gql_client: AsyncGraphQLClient,
) -> None:
    leaf_entries = await _cumulative_entries(gql_client, _span_cost_details_tree.costless_leaf.id)
    assert leaf_entries == {}


async def test_cumulative_cost_detail_summary_entries_batches_overlapping_roots(
    _span_cost_details_tree: _SpanCostDetailsTree,
    gql_client: AsyncGraphQLClient,
) -> None:
    query = """
      query ($rootId: ID!, $childId: ID!, $duplicateRootId: ID!) {
        root: node(id: $rootId) {
          ... on Span {
            cumulativeCostDetailSummaryEntries {
              tokenType
              isPrompt
              value { tokens cost }
            }
          }
        }
        child: node(id: $childId) {
          ... on Span {
            cumulativeCostDetailSummaryEntries {
              tokenType
              isPrompt
              value { tokens cost }
            }
          }
        }
        duplicateRoot: node(id: $duplicateRootId) {
          ... on Span {
            cumulativeCostDetailSummaryEntries {
              tokenType
              isPrompt
              value { tokens cost }
            }
          }
        }
      }
    """
    root_gid = str(GlobalID(Span.__name__, str(_span_cost_details_tree.root.id)))
    child_gid = str(GlobalID(Span.__name__, str(_span_cost_details_tree.child.id)))
    response = await gql_client.execute(
        query=query,
        variables={"rootId": root_gid, "childId": child_gid, "duplicateRootId": root_gid},
    )
    assert not response.errors
    assert (data := response.data) is not None

    expected_root = {
        ("input", True): (10 + 20 + 7, pytest.approx(0.1 + 0.2 + 0.07)),
        ("cache_read", True): (5 + 3, pytest.approx(0.01 + 0.003)),
        ("output", False): (2 + 8, pytest.approx(0.02 + 0.08)),
    }
    assert _entries_by_key(data["root"]["cumulativeCostDetailSummaryEntries"]) == expected_root
    assert (
        _entries_by_key(data["duplicateRoot"]["cumulativeCostDetailSummaryEntries"])
        == expected_root
    )
    assert _entries_by_key(data["child"]["cumulativeCostDetailSummaryEntries"]) == {
        ("input", True): (20, pytest.approx(0.2)),
        ("cache_read", True): (3, pytest.approx(0.003)),
        ("output", False): (2 + 8, pytest.approx(0.02 + 0.08)),
    }


async def test_cumulative_cost_detail_summary_entries_terminates_on_parent_cycle(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()
        now = datetime.now(timezone.utc)
        trace = models.Trace(
            trace_id=token_hex(16),
            project_rowid=project.id,
            start_time=now,
            end_time=now,
        )
        session.add(trace)
        await session.flush()

        first_span_id, second_span_id = token_hex(8), token_hex(8)

        def _new_span(span_id: str, parent_id: str) -> models.Span:
            return models.Span(
                trace_rowid=trace.id,
                span_id=span_id,
                parent_id=parent_id,
                name=token_hex(8),
                span_kind="LLM",
                start_time=now,
                end_time=now,
                attributes={},
                events=[],
                status_code="OK",
                status_message="",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )

        first = _new_span(first_span_id, parent_id=second_span_id)
        second = _new_span(second_span_id, parent_id=first_span_id)
        session.add_all([first, second])
        await session.flush()

        for span, tokens, cost in ((first, 4, 0.04), (second, 6, 0.06)):
            span_cost = models.SpanCost(
                span_rowid=span.id,
                trace_rowid=trace.id,
                span_start_time=span.start_time,
                model_id=None,
            )
            session.add(span_cost)
            await session.flush()
            session.add(
                models.SpanCostDetail(
                    span_cost_id=span_cost.id,
                    token_type="input",
                    is_prompt=True,
                    tokens=tokens,
                    cost=cost,
                    cost_per_token=None,
                )
            )
        await session.commit()

    entries = await _cumulative_entries(gql_client, first.id)
    assert entries == {("input", True): (4 + 6, pytest.approx(0.04 + 0.06))}
