import base64
import json
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from itertools import cycle, product
from random import Random, random
from secrets import token_bytes, token_hex
from typing import Any, Literal, Optional, cast

import httpx2
import pandas as pd
import pytest
from faker import Faker
from opentelemetry.proto.common.v1.common_pb2 import AnyValue, KeyValue
from opentelemetry.proto.trace.v1.trace_pb2 import Span as OtlpSpan
from sqlalchemy import event, insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from strawberry.relay import GlobalID
from typing_extensions import assert_never

from phoenix.config import DEFAULT_PROJECT_NAME
from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.insertion.span import insert_span
from phoenix.db.types.annotation_configs import (
    AnnotationType,
    CategoricalAnnotationConfig,
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    ContinuousOutputConfig,
    OptimizationDirection,
)
from phoenix.db.types.identifier import Identifier as DbIdentifier
from phoenix.server.api.input_types.TimeBinConfig import TimeBinConfig, TimeBinScale
from phoenix.server.api.input_types.TimeRange import TimeRange
from phoenix.server.api.types.pagination import Cursor, CursorSortColumn, CursorSortColumnDataType
from phoenix.server.api.types.Project import Project
from phoenix.server.online_eval.derivation import ANNOTATION_IDENTIFIER_PREFIX
from phoenix.server.sandbox.sync import sync_languages
from phoenix.server.types import DbSessionFactory
from phoenix.trace.dsl import SpanFilter
from phoenix.trace.otel import decode_otlp_span
from tests.unit.graphql import AsyncGraphQLClient

from ...._helpers import _add_project, _add_project_session, _add_span, _add_trace, _gid, _node

fake = Faker()

PROJECT_ID = str(GlobalID(type_name="Project", node_id="1"))


class TestProjectEvaluatorAnnotationNameFilter:
    _QUERY = """query ($id: ID!, $first: Int = 100,
                      $after: String, $filter: ProjectEvaluatorFilter) {
        node(id: $id) {
            ... on Project {
                evaluators(first: $first, after: $after, filter: $filter) {
                    edges { node { name } }
                    pageInfo { hasNextPage endCursor }
                }
            }
        }
    }"""

    @pytest.fixture
    async def project_id(self, db: DbSessionFactory) -> str:
        async with db() as session:
            await sync_languages(session)
            project = models.Project(name=f"project-{token_hex(4)}")
            other_project = models.Project(name=f"other-project-{token_hex(4)}")
            session.add_all([project, other_project])
            await session.flush()
            for target_project, name, output_names in [
                (project, "aaa", ["verdict"]),
                (project, "correctness", ["verdict"]),
                (project, "quality", ["correctness", "toxicity"]),
                (project, "unconfigured", []),
                (other_project, "correctness", ["verdict"]),
            ]:
                evaluator = models.CodeEvaluator(
                    name=DbIdentifier(f"evaluator-{token_hex(4)}"),
                    metadata_={},
                    language="PYTHON",
                    output_configs=[
                        ContinuousOutputConfig(
                            type="CONTINUOUS",
                            name=output_name,
                            optimization_direction=OptimizationDirection.MAXIMIZE,
                        )
                        for output_name in output_names
                    ],
                )
                session.add(evaluator)
                await session.flush()
                session.add(
                    models.ProjectEvaluator(
                        trace_project=models.Project(name=f"runs-{token_hex(8)}"),
                        project_id=target_project.id,
                        evaluator_id=evaluator.id,
                        name=DbIdentifier(name),
                        filter_condition="",
                        sampling_rate=1.0,
                        evaluation_target="SPAN",
                        enabled=False,
                    )
                )
            await session.flush()
            return str(GlobalID("Project", str(project.id)))

    @pytest.mark.parametrize(
        "names, expected",
        [
            (["correctness"], ["correctness"]),
            (["quality.toxicity"], ["quality"]),
            (["quality.correctness", "quality.toxicity"], ["quality"]),
            (["correctness", "correctness"], ["correctness"]),
            (["unconfigured"], ["unconfigured"]),
            (["quality", "quality.unknown", "correctness.verdict", "unknown name"], []),
            ([], ["aaa", "correctness", "quality", "unconfigured"]),
            (None, ["aaa", "correctness", "quality", "unconfigured"]),
        ],
    )
    async def test_exact_names(
        self,
        project_id: str,
        gql_client: AsyncGraphQLClient,
        names: Optional[list[str]],
        expected: list[str],
    ) -> None:
        result = await gql_client.execute(
            self._QUERY, {"id": project_id, "filter": {"annotationNames": names}}
        )
        assert not result.errors and result.data
        connection = result.data["node"]["evaluators"]
        assert [edge["node"]["name"] for edge in connection["edges"]] == expected
        assert connection["pageInfo"]["hasNextPage"] is False

    async def test_filters_before_pagination(
        self, project_id: str, gql_client: AsyncGraphQLClient
    ) -> None:
        variables = {
            "id": project_id,
            "filter": {"annotationNames": ["correctness", "quality.toxicity"]},
            "first": 1,
        }
        result = await gql_client.execute(self._QUERY, variables)
        assert not result.errors and result.data
        connection = result.data["node"]["evaluators"]
        assert [edge["node"]["name"] for edge in connection["edges"]] == ["correctness"]
        assert connection["pageInfo"]["hasNextPage"] is True

        result = await gql_client.execute(
            self._QUERY, {**variables, "after": connection["pageInfo"]["endCursor"]}
        )
        assert not result.errors and result.data
        connection = result.data["node"]["evaluators"]
        assert [edge["node"]["name"] for edge in connection["edges"]] == ["quality"]
        assert connection["pageInfo"]["hasNextPage"] is False

    async def test_combines_with_name_search(
        self, project_id: str, gql_client: AsyncGraphQLClient
    ) -> None:
        result = await gql_client.execute(
            self._QUERY,
            {
                "id": project_id,
                "filter": {
                    "col": "name",
                    "value": "qual",
                    "annotationNames": ["correctness", "quality.toxicity"],
                },
            },
        )
        assert not result.errors and result.data
        assert [edge["node"]["name"] for edge in result.data["node"]["evaluators"]["edges"]] == [
            "quality"
        ]

    @pytest.mark.parametrize(
        "filter, expected",
        [
            ({"col": "name", "value": "  QUAL  "}, ["quality"]),
            ({}, ["aaa", "correctness", "quality", "unconfigured"]),
            (None, ["aaa", "correctness", "quality", "unconfigured"]),
            (
                {"col": "name", "value": None, "annotationNames": ["correctness"]},
                ["correctness"],
            ),
        ],
    )
    async def test_optional_filter_fields(
        self,
        project_id: str,
        gql_client: AsyncGraphQLClient,
        filter: Optional[dict[str, Any]],
        expected: list[str],
    ) -> None:
        result = await gql_client.execute(self._QUERY, {"id": project_id, "filter": filter})
        assert not result.errors and result.data
        assert [
            edge["node"]["name"] for edge in result.data["node"]["evaluators"]["edges"]
        ] == expected


async def test_evaluation_queue(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Every evaluator of the project counts, across span, trace, and session evaluations;
    another project's evaluations do not."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = await _add_project(session)
        other_project = await _add_project(session)
        idle_project = await _add_project(session)
        project_session = await _add_project_session(session, project)
        trace = await _add_trace(session, project, project_session)
        spans = [await _add_span(session, trace) for _ in range(3)]
        other_spans = [
            await _add_span(session, await _add_trace(session, other_project)) for _ in range(2)
        ]
        evaluator = models.BuiltinEvaluator(
            name=DbIdentifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add(evaluator)
        await session.flush()

        async def project_evaluator(
            project_id: int, evaluation_target: Literal["SPAN", "TRACE", "SESSION"]
        ) -> int:
            record = models.ProjectEvaluator(
                trace_project=models.Project(name=f"runs-{token_hex(8)}"),
                project_id=project_id,
                evaluator_id=evaluator.id,
                name=DbIdentifier(f"project-evaluator-{token_hex(4)}"),
                filter_condition="",
                sampling_rate=1.0,
                evaluation_target=evaluation_target,
            )
            session.add(record)
            await session.flush()
            return record.id

        span_evaluator = await project_evaluator(project.id, "SPAN")
        another_span_evaluator = await project_evaluator(project.id, "SPAN")
        trace_evaluator = await project_evaluator(project.id, "TRACE")
        session_evaluator = await project_evaluator(project.id, "SESSION")
        other_project_evaluator = await project_evaluator(other_project.id, "SPAN")

        def span_unit(
            span: models.Span,
            project_evaluator_id: int,
            status: str,
            *,
            queued_ago: timedelta,
            updated_ago: Optional[timedelta] = None,
        ) -> models.EvalWorkUnit:
            return models.EvalWorkUnit(
                span_rowid=span.id,
                project_evaluator_id=project_evaluator_id,
                status=status,
                attempts=1 if status == "ERROR" else 0,
                created_at=now - queued_ago,
                updated_at=now - (updated_ago or queued_ago),
            )

        session.add_all(
            [
                span_unit(spans[0], span_evaluator, "PENDING", queued_ago=timedelta(minutes=5)),
                # Running, and awaiting a retry: queued, but neither is waiting to start.
                span_unit(spans[1], span_evaluator, "RUNNING", queued_ago=timedelta(minutes=20)),
                span_unit(
                    spans[0], another_span_evaluator, "ERROR", queued_ago=timedelta(minutes=30)
                ),
                # Completed within the rate window: one queued within it, one before.
                span_unit(
                    spans[1],
                    another_span_evaluator,
                    "DONE",
                    queued_ago=timedelta(minutes=10),
                    updated_ago=timedelta(minutes=2),
                ),
                span_unit(
                    spans[2],
                    another_span_evaluator,
                    "DONE",
                    queued_ago=timedelta(minutes=90),
                    updated_ago=timedelta(minutes=30),
                ),
                models.EvalTraceWorkUnit(
                    trace_rowid=trace.id,
                    project_evaluator_id=trace_evaluator,
                    decided_through=now,
                    status="RUNNING",
                    created_at=now - timedelta(minutes=1),
                ),
                models.EvalSessionWorkUnit(
                    project_session_rowid=project_session.id,
                    project_evaluator_id=session_evaluator,
                    decided_through=now,
                    status="PENDING",
                    created_at=now - timedelta(minutes=2),
                ),
                span_unit(
                    other_spans[0],
                    other_project_evaluator,
                    "PENDING",
                    queued_ago=timedelta(minutes=40),
                ),
                span_unit(
                    other_spans[1],
                    other_project_evaluator,
                    "DONE",
                    queued_ago=timedelta(minutes=10),
                    updated_ago=timedelta(minutes=2),
                ),
            ]
        )

    response = await gql_client.execute(
        """query ($project: ID!, $idle: ID!) {
            project: node(id: $project) { ...EvaluationQueue }
            idle: node(id: $idle) { ...EvaluationQueue }
        }
        fragment EvaluationQueue on Project {
            evaluationQueue {
                queuedCount
                runningCount
                oldestWaitingAt
                addedPerMinute
                completedPerMinute
                targets { evaluationTarget queuedCount }
            }
        }""",
        variables={
            "project": str(GlobalID("Project", str(project.id))),
            "idle": str(GlobalID("Project", str(idle_project.id))),
        },
    )

    assert not response.errors and response.data
    queue = response.data["project"]["evaluationQueue"]
    assert datetime.fromisoformat(queue.pop("oldestWaitingAt")) == now - timedelta(minutes=5)
    assert queue == {
        "queuedCount": 5,
        "runningCount": 2,
        # Five queued evaluations and one completed were queued within the window.
        "addedPerMinute": pytest.approx(6 / 60),
        "completedPerMinute": pytest.approx(2 / 60),
        "targets": [
            {"evaluationTarget": "SPAN", "queuedCount": 3},
            {"evaluationTarget": "TRACE", "queuedCount": 1},
            {"evaluationTarget": "SESSION", "queuedCount": 1},
        ],
    }
    assert response.data["idle"]["evaluationQueue"] == {
        "queuedCount": 0,
        "runningCount": 0,
        "oldestWaitingAt": None,
        "addedPerMinute": 0,
        "completedPerMinute": 0,
        "targets": [
            {"evaluationTarget": "SPAN", "queuedCount": 0},
            {"evaluationTarget": "TRACE", "queuedCount": 0},
            {"evaluationTarget": "SESSION", "queuedCount": 0},
        ],
    }


async def test_queue_and_project_rates_agree_with_activity_over_the_last_hour(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """The queue's evaluations added, completed, and removed in the last hour are the sums of
    its projects', and what evaluation activity counts over the same hour."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        evaluator = models.BuiltinEvaluator(
            name=DbIdentifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        projects = [await _add_project(session) for _ in range(2)]
        project_evaluators = [
            models.ProjectEvaluator(
                trace_project=models.Project(name=f"runs-{token_hex(8)}"),
                project_id=project.id,
                evaluator=evaluator,
                name=DbIdentifier(f"project-evaluator-{token_hex(4)}"),
                filter_condition="",
                sampling_rate=1.0,
                evaluation_target="SPAN",
            )
            for project in projects
        ]
        session.add_all(project_evaluators)
        await session.flush()

        async def unit(
            project_index: int,
            status: str,
            *,
            queued_ago: timedelta,
            finished_ago: Optional[timedelta] = None,
        ) -> models.EvalWorkUnit:
            trace = await _add_trace(session, projects[project_index])
            return models.EvalWorkUnit(
                span_rowid=(await _add_span(session, trace)).id,
                project_evaluator_id=project_evaluators[project_index].id,
                status=status,
                claimed_by="consumer" if status == "RUNNING" else None,
                claimed_at=now - timedelta(minutes=1) if status == "RUNNING" else None,
                created_at=now - queued_ago,
                updated_at=now - (finished_ago or queued_ago),
            )

        session.add_all(
            [
                await unit(0, "PENDING", queued_ago=timedelta(minutes=5)),
                await unit(
                    0, "DONE", queued_ago=timedelta(minutes=10), finished_ago=timedelta(minutes=2)
                ),
                # Queued before the hour: completed in it, but not added.
                await unit(
                    0, "DONE", queued_ago=timedelta(minutes=90), finished_ago=timedelta(minutes=30)
                ),
                # Cleared: added in the hour and removed, not completed.
                await unit(
                    0, "DROPPED", queued_ago=timedelta(minutes=8), finished_ago=timedelta(minutes=3)
                ),
                await unit(
                    0, "DONE", queued_ago=timedelta(hours=3), finished_ago=timedelta(hours=2)
                ),
                await unit(1, "RUNNING", queued_ago=timedelta(minutes=15)),
                await unit(
                    1, "DONE", queued_ago=timedelta(minutes=30), finished_ago=timedelta(minutes=25)
                ),
            ]
        )

    response = await gql_client.execute(
        """query ($first: ID!, $second: ID!, $timeRange: TimeRange!) {
            evaluationQueue { addedPerMinute completedPerMinute removedPerMinute }
            first: node(id: $first) { ...ProjectRates }
            second: node(id: $second) { ...ProjectRates }
            evaluationActivity(timeRange: $timeRange) {
                evaluatedCount
                failedCount
                series { groups { addedCount removedCount } }
            }
        }
        fragment ProjectRates on Project {
            evaluationQueue { addedPerMinute completedPerMinute removedPerMinute }
        }""",
        variables={
            "first": str(GlobalID("Project", str(projects[0].id))),
            "second": str(GlobalID("Project", str(projects[1].id))),
            "timeRange": {"start": (now - timedelta(hours=1)).isoformat()},
        },
    )

    assert not response.errors and response.data

    def per_hour(rates: dict[str, float]) -> tuple[int, int, int]:
        return (
            round(rates["addedPerMinute"] * 60),
            round(rates["completedPerMinute"] * 60),
            round(rates["removedPerMinute"] * 60),
        )

    activity = response.data["evaluationActivity"]
    activity_groups = [group for bin_ in activity["series"] for group in bin_["groups"]]
    activity_counts = (
        sum(group["addedCount"] for group in activity_groups),
        activity["evaluatedCount"] + activity["failedCount"],
        sum(group["removedCount"] for group in activity_groups),
    )
    project_rates = [
        per_hour(response.data[name]["evaluationQueue"]) for name in ("first", "second")
    ]
    assert project_rates == [(3, 2, 1), (2, 1, 0)]
    assert per_hour(response.data["evaluationQueue"]) == activity_counts == (5, 3, 1)


async def _add_generative_model(
    session: AsyncSession,
    name: Optional[str] = None,
    provider: str = "openai",
    is_built_in: bool = False,
) -> models.GenerativeModel:
    """Helper function to create a GenerativeModel for testing."""
    name = name or f"test-model-{token_hex(4)}"
    model = models.GenerativeModel(
        name=name,
        provider=provider,
        name_pattern=re.compile(re.escape(name)),
        is_built_in=is_built_in,
    )
    session.add(model)
    await session.flush()
    return model


async def _add_span_cost(
    session: AsyncSession,
    span: models.Span,
    trace: models.Trace,
    model: models.GenerativeModel,
    total_cost: Optional[float] = None,
    total_tokens: Optional[float] = None,
    prompt_cost: Optional[float] = None,
    prompt_tokens: Optional[float] = None,
    completion_cost: Optional[float] = None,
    completion_tokens: Optional[float] = None,
    span_start_time: Optional[datetime] = None,
) -> models.SpanCost:
    """Helper function to create a SpanCost for testing."""
    span_cost = models.SpanCost(
        span_rowid=span.id,
        trace_rowid=trace.id,
        span_start_time=span_start_time or span.start_time,
        model_id=model.id,
        total_cost=total_cost,
        total_tokens=total_tokens,
        prompt_cost=prompt_cost,
        prompt_tokens=prompt_tokens,
        completion_cost=completion_cost,
        completion_tokens=completion_tokens,
    )
    session.add(span_cost)
    await session.flush()
    return span_cost


async def _add_span_cost_detail(
    session: AsyncSession,
    span_cost: models.SpanCost,
    token_type: str,
    is_prompt: bool,
    tokens: Optional[float],
    cost: Optional[float] = None,
) -> models.SpanCostDetail:
    span_cost_detail = models.SpanCostDetail(
        span_cost_id=span_cost.id,
        token_type=token_type,
        is_prompt=is_prompt,
        tokens=tokens,
        cost=cost,
        cost_per_token=None,
    )
    session.add(span_cost_detail)
    await session.flush()
    return span_cost_detail


@dataclass
class _CostTestData:
    project: models.Project
    generative_models: dict[str, models.GenerativeModel]
    spans: list[models.Span]
    traces: list[models.Trace]
    span_costs: list[models.SpanCost]
    base_time: datetime


@pytest.fixture
async def _cost_data(db: DbSessionFactory) -> _CostTestData:
    """Create comprehensive test data for cost and token testing.

    Creates:
    - 3 different models (gpt-4, gpt-3.5-turbo, claude)
    - Multiple spans with different costs and token counts
    - Data spread across different time periods for time range testing
    """
    async with db() as session:
        # Create project
        project = await _add_project(session, name="cost-test-project")

        # Create generative models with distinct characteristics
        # Model 1: High cost per token, moderate volume (gpt-4)
        gpt4 = await _add_generative_model(session, name="gpt-4", provider="openai")

        # Model 2: Lower cost per token, high volume (gpt-3.5-turbo)
        gpt35 = await _add_generative_model(session, name="gpt-3.5-turbo", provider="openai")

        # Model 3: Moderate cost and volume (claude)
        claude = await _add_generative_model(session, name="claude-3-sonnet", provider="anthropic")

        base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        spans = []
        traces = []
        span_costs = []

        # Time period 1: 2024-01-01 (Hour 0-1)
        # Create spans for gpt-4 - High cost, lower token count
        for i in range(3):
            trace = await _add_trace(
                session,
                project,
                start_time=base_time + timedelta(minutes=i * 10),
                end_time=base_time + timedelta(minutes=i * 10 + 5),
            )
            traces.append(trace)

            span = await _add_span(
                session,
                trace=trace,
                start_time=trace.start_time,
                end_time=trace.end_time,
            )
            spans.append(span)

            # GPT-4: High cost per token, moderate token count
            cost = await _add_span_cost(
                session,
                span=span,
                trace=trace,
                model=gpt4,
                total_cost=1.50 + (i * 0.30),  # $1.50, $1.80, $2.10
                total_tokens=1000 + (i * 200),  # 1000, 1200, 1400 tokens
                prompt_cost=(1.50 + (i * 0.30)) * 0.75,  # 75% prompt cost
                prompt_tokens=(1000 + (i * 200)) * 0.8,  # 80% prompt tokens
                completion_cost=(1.50 + (i * 0.30)) * 0.25,  # 25% completion cost
                completion_tokens=(1000 + (i * 200)) * 0.2,  # 20% completion tokens
                span_start_time=span.start_time,
            )
            span_costs.append(cost)

        # Time period 2: 2024-01-01 (Hour 2-3)
        # Create spans for gpt-3.5-turbo - Lower cost, higher token count
        for i in range(4):  # More spans = higher total
            trace = await _add_trace(
                session,
                project,
                start_time=base_time + timedelta(hours=2, minutes=i * 10),
                end_time=base_time + timedelta(hours=2, minutes=i * 10 + 5),
            )
            traces.append(trace)

            span = await _add_span(
                session,
                trace=trace,
                start_time=trace.start_time,
                end_time=trace.end_time,
            )
            spans.append(span)

            # GPT-3.5: Lower cost per token, higher token count
            cost = await _add_span_cost(
                session,
                span=span,
                trace=trace,
                model=gpt35,
                total_cost=0.40 + (i * 0.20),  # $0.40, $0.60, $0.80, $1.00
                total_tokens=2000 + (i * 500),  # 2000, 2500, 3000, 3500 tokens
                prompt_cost=(0.40 + (i * 0.20)) * 0.70,  # 70% prompt cost
                prompt_tokens=(2000 + (i * 500)) * 0.85,  # 85% prompt tokens
                completion_cost=(0.40 + (i * 0.20)) * 0.30,  # 30% completion cost
                completion_tokens=(2000 + (i * 500)) * 0.15,  # 15% completion tokens
                span_start_time=span.start_time,
            )
            span_costs.append(cost)

        # Time period 3: 2024-01-01 (Hour 4-5)
        # Create spans for claude - Balanced cost and tokens
        for i in range(2):
            trace = await _add_trace(
                session,
                project,
                start_time=base_time + timedelta(hours=4, minutes=i * 15),
                end_time=base_time + timedelta(hours=4, minutes=i * 15 + 8),
            )
            traces.append(trace)

            span = await _add_span(
                session,
                trace=trace,
                start_time=trace.start_time,
                end_time=trace.end_time,
            )
            spans.append(span)

            # Claude: Balanced cost and token count
            cost = await _add_span_cost(
                session,
                span=span,
                trace=trace,
                model=claude,
                total_cost=1.00 + (i * 0.50),  # $1.00, $1.50
                total_tokens=1500 + (i * 300),  # 1500, 1800 tokens
                prompt_cost=(1.00 + (i * 0.50)) * 0.80,  # 80% prompt cost
                prompt_tokens=(1500 + (i * 300)) * 0.75,  # 75% prompt tokens
                completion_cost=(1.00 + (i * 0.50)) * 0.20,  # 20% completion cost
                completion_tokens=(1500 + (i * 300)) * 0.25,  # 25% completion tokens
                span_start_time=span.start_time,
            )
            span_costs.append(cost)

        await session.commit()

        return _CostTestData(
            project=project,
            generative_models={
                "gpt4": gpt4,
                "gpt35": gpt35,
                "claude": claude,
            },
            spans=spans,
            traces=traces,
            span_costs=span_costs,
            base_time=base_time,
        )


class TestTopModels:
    """Comprehensive test suite for top_models_by_token_count and top_models_by_cost GraphQL fields."""

    async def test_top_models_comprehensive(
        self,
        _cost_data: _CostTestData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Comprehensive test for both top_models_by_token_count and top_models_by_cost fields."""
        project = _cost_data.project
        base_time = _cost_data.base_time
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

        # Full time range for comprehensive testing
        full_time_range = {
            "start": base_time.isoformat(),
            "end": (base_time + timedelta(days=1)).isoformat(),
        }

        # --- TEST 1: Basic ordering for both token count and cost ---

        token_query = """
            query ($projectId: ID!, $timeRange: TimeRange!) {
                node(id: $projectId) {
                    ... on Project {
                        topModelsByTokenCount(timeRange: $timeRange) {
                            name
                            costSummary(projectId: $projectId, timeRange: $timeRange) {
                                total { tokens cost }
                                prompt { tokens cost }
                                completion { tokens cost }
                            }
                        }
                    }
                }
            }
        """

        cost_query = """
            query ($projectId: ID!, $timeRange: TimeRange!) {
                node(id: $projectId) {
                    ... on Project {
                        topModelsByCost(timeRange: $timeRange) {
                            name
                            costSummary(projectId: $projectId, timeRange: $timeRange) {
                                total { tokens cost }
                                prompt { tokens cost }
                                completion { tokens cost }
                            }
                        }
                    }
                }
            }
        """

        # Test token-based ordering
        token_response = await gql_client.execute(
            query=token_query,
            variables={"projectId": project_gid, "timeRange": full_time_range},
        )
        assert not token_response.errors
        assert (token_data := token_response.data) is not None

        token_models = token_data["node"]["topModelsByTokenCount"]
        assert len(token_models) == 3

        # Expected token totals: gpt-3.5-turbo (11K), gpt-4 (3.6K), claude (3.3K)
        assert token_models[0]["name"] == "gpt-3.5-turbo"
        assert token_models[1]["name"] == "gpt-4"
        assert token_models[2]["name"] == "claude-3-sonnet"

        token_counts = [m["costSummary"]["total"]["tokens"] for m in token_models]
        assert token_counts == sorted(token_counts, reverse=True)
        assert token_counts[0] == 11000  # gpt-3.5-turbo
        assert token_counts[1] == 3600  # gpt-4
        assert token_counts[2] == 3300  # claude

        # Test cost-based ordering
        cost_response = await gql_client.execute(
            query=cost_query,
            variables={"projectId": project_gid, "timeRange": full_time_range},
        )
        assert not cost_response.errors
        assert (cost_data := cost_response.data) is not None

        cost_models = cost_data["node"]["topModelsByCost"]
        assert len(cost_models) == 3

        # Expected cost totals: gpt-4 ($5.40), gpt-3.5-turbo ($2.80), claude ($2.50)
        assert cost_models[0]["name"] == "gpt-4"
        assert cost_models[1]["name"] == "gpt-3.5-turbo"
        assert cost_models[2]["name"] == "claude-3-sonnet"

        costs = [m["costSummary"]["total"]["cost"] for m in cost_models]
        assert costs == sorted(costs, reverse=True)
        assert abs(costs[0] - 5.40) < 0.01  # gpt-4
        assert abs(costs[1] - 2.80) < 0.01  # gpt-3.5-turbo
        assert abs(costs[2] - 2.50) < 0.01  # claude

        # Verify ordering is different between token and cost
        token_order = [m["name"] for m in token_models]
        cost_order = [m["name"] for m in cost_models]
        assert token_order != cost_order

        # --- TEST 2: Cost summary calculations accuracy ---

        # Find gpt-4 model and verify its calculations
        gpt4_model = next(m for m in cost_models if m["name"] == "gpt-4")
        cost_summary = gpt4_model["costSummary"]

        # Verify totals match sum of prompt + completion
        total_cost = cost_summary["total"]["cost"]
        prompt_cost = cost_summary["prompt"]["cost"]
        completion_cost = cost_summary["completion"]["cost"]
        assert abs(total_cost - (prompt_cost + completion_cost)) < 0.01

        total_tokens = cost_summary["total"]["tokens"]
        prompt_tokens = cost_summary["prompt"]["tokens"]
        completion_tokens = cost_summary["completion"]["tokens"]
        assert abs(total_tokens - (prompt_tokens + completion_tokens)) < 1

        # --- TEST 3: Time range filtering ---

        # Test filtering to only hour 2-3 (gpt-3.5-turbo data only)
        filtered_time_range = {
            "start": (base_time + timedelta(hours=2)).isoformat(),
            "end": (base_time + timedelta(hours=4)).isoformat(),
        }

        token_filtered_response = await gql_client.execute(
            query=token_query,
            variables={"projectId": project_gid, "timeRange": filtered_time_range},
        )
        assert not token_filtered_response.errors
        assert (token_filtered_data := token_filtered_response.data) is not None

        filtered_models = token_filtered_data["node"]["topModelsByTokenCount"]
        assert len(filtered_models) == 1
        assert filtered_models[0]["name"] == "gpt-3.5-turbo"
        assert filtered_models[0]["costSummary"]["total"]["tokens"] == 11000

        # Test filtering to only hour 0-1 (gpt-4 data only)
        gpt4_time_range = {
            "start": base_time.isoformat(),
            "end": (base_time + timedelta(hours=2)).isoformat(),
        }

        cost_filtered_response = await gql_client.execute(
            query=cost_query,
            variables={"projectId": project_gid, "timeRange": gpt4_time_range},
        )
        assert not cost_filtered_response.errors
        assert (cost_filtered_data := cost_filtered_response.data) is not None

        gpt4_only_models = cost_filtered_data["node"]["topModelsByCost"]
        assert len(gpt4_only_models) == 1
        assert gpt4_only_models[0]["name"] == "gpt-4"
        assert abs(gpt4_only_models[0]["costSummary"]["total"]["cost"] - 5.40) < 0.01

        # --- TEST 4: Partial time ranges ---

        # Query that includes gpt-4 (hours 0-1) and gpt-3.5 (hours 2-3) but excludes claude (hours 4-5)
        partial_time_range = {
            "start": base_time.isoformat(),
            "end": (base_time + timedelta(hours=4)).isoformat(),
        }

        partial_response = await gql_client.execute(
            query=cost_query,
            variables={"projectId": project_gid, "timeRange": partial_time_range},
        )
        assert not partial_response.errors
        assert (partial_data := partial_response.data) is not None

        partial_models = partial_data["node"]["topModelsByCost"]
        assert len(partial_models) == 2  # Should include gpt-4 and gpt-3.5, exclude claude

        model_names = [m["name"] for m in partial_models]
        assert "gpt-4" in model_names
        assert "gpt-3.5-turbo" in model_names
        assert "claude-3-sonnet" not in model_names

        # gpt-4 should still rank higher by cost than gpt-3.5-turbo
        assert partial_models[0]["name"] == "gpt-4"
        assert partial_models[1]["name"] == "gpt-3.5-turbo"

        # --- TEST 5: No data scenarios ---

        empty_time_range = {
            "start": "2023-01-01T00:00:00+00:00",
            "end": "2024-01-01T00:00:00+00:00",
        }

        # Test token count with no data
        empty_token_response = await gql_client.execute(
            query=token_query,
            variables={"projectId": project_gid, "timeRange": empty_time_range},
        )
        assert not empty_token_response.errors
        assert (empty_token_data := empty_token_response.data) is not None
        assert len(empty_token_data["node"]["topModelsByTokenCount"]) == 0

        # Test cost with no data
        empty_cost_response = await gql_client.execute(
            query=cost_query,
            variables={"projectId": project_gid, "timeRange": empty_time_range},
        )
        assert not empty_cost_response.errors
        assert (empty_cost_data := empty_cost_response.data) is not None
        assert len(empty_cost_data["node"]["topModelsByCost"]) == 0

    @pytest.mark.parametrize(
        "bad_project_id",
        [
            pytest.param(
                str(GlobalID(type_name="Span", node_id="1")),
                id="wrong_type_numeric_payload",
            ),
            pytest.param(
                str(GlobalID(type_name="SandboxProvider", node_id="not-a-number")),
                id="wrong_type_non_numeric_payload",
            ),
        ],
    )
    async def test_token_details_reject_a_project_id_of_another_type(
        self,
        bad_project_id: str,
        _cost_data: _CostTestData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """A non-Project ID is a bad request, whether or not its payload parses as an int."""
        project_gid = str(GlobalID(type_name="Project", node_id=str(_cost_data.project.id)))
        query = """
            query ($projectId: ID!, $scopeProjectId: ID!, $timeRange: TimeRange!) {
                node(id: $projectId) {
                    ... on Project {
                        topModelsByCost(timeRange: $timeRange) {
                            costDetailSummaryEntries(
                                projectId: $scopeProjectId
                                timeRange: $timeRange
                            ) {
                                tokenType
                            }
                        }
                    }
                }
            }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "projectId": project_gid,
                "scopeProjectId": bad_project_id,
                "timeRange": {
                    "start": _cost_data.base_time.isoformat(),
                    "end": (_cost_data.base_time + timedelta(minutes=15)).isoformat(),
                },
            },
        )
        assert response.errors
        assert any("Invalid Project ID" in error.message for error in response.errors)

    async def test_token_details_are_aggregated_by_model_project_and_time_range(
        self,
        _cost_data: _CostTestData,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        project = _cost_data.project
        base_time = _cost_data.base_time
        gpt4 = _cost_data.generative_models["gpt4"]
        gpt4_span_costs = _cost_data.span_costs[:3]

        async with db() as session:
            for span_cost, input_tokens, cache_read_tokens, output_tokens, cost in (
                (gpt4_span_costs[0], 700, 100, 200, 1.5),
                (gpt4_span_costs[1], 800, 160, 240, 1.8),
                (gpt4_span_costs[2], 900, 220, 280, 2.1),
            ):
                await _add_span_cost_detail(
                    session,
                    span_cost,
                    token_type="input",
                    is_prompt=True,
                    tokens=input_tokens,
                    cost=cost * 0.55,
                )
                await _add_span_cost_detail(
                    session,
                    span_cost,
                    token_type="cache_read",
                    is_prompt=True,
                    tokens=cache_read_tokens,
                    cost=cost * 0.20,
                )
                await _add_span_cost_detail(
                    session,
                    span_cost,
                    token_type="output",
                    is_prompt=False,
                    tokens=output_tokens,
                    cost=cost * 0.25,
                )

            other_project = await _add_project(session, name="other-cost-detail-project")
            other_trace = await _add_trace(
                session,
                other_project,
                start_time=base_time,
                end_time=base_time + timedelta(minutes=1),
            )
            other_span = await _add_span(
                session,
                trace=other_trace,
                start_time=other_trace.start_time,
                end_time=other_trace.end_time,
            )
            other_span_cost = await _add_span_cost(
                session,
                span=other_span,
                trace=other_trace,
                model=gpt4,
                total_cost=100,
                total_tokens=100_000,
                prompt_cost=100,
                prompt_tokens=100_000,
                completion_cost=0,
                completion_tokens=0,
            )
            await _add_span_cost_detail(
                session,
                other_span_cost,
                token_type="cache_read",
                is_prompt=True,
                tokens=100_000,
                cost=100,
            )
            await session.commit()

        query = """
            query ($projectId: ID!, $timeRange: TimeRange!) {
                node(id: $projectId) {
                    ... on Project {
                        topModelsByTokenCount(timeRange: $timeRange) {
                            name
                            costDetailSummaryEntries(
                                projectId: $projectId
                                timeRange: $timeRange
                            ) {
                                tokenType
                                isPrompt
                                value { tokens cost }
                            }
                        }
                        topModelsByCost(timeRange: $timeRange) {
                            name
                            costDetailSummaryEntries(
                                projectId: $projectId
                                timeRange: $timeRange
                            ) {
                                tokenType
                                isPrompt
                                value { tokens cost }
                            }
                        }
                    }
                }
            }
        """
        project_id = str(GlobalID(type_name="Project", node_id=str(project.id)))
        response = await gql_client.execute(
            query=query,
            variables={
                "projectId": project_id,
                "timeRange": {
                    "start": base_time.isoformat(),
                    "end": (base_time + timedelta(minutes=15)).isoformat(),
                },
            },
        )
        assert response.data is not None
        assert not response.errors

        for field_name in ("topModelsByTokenCount", "topModelsByCost"):
            model = next(
                model for model in response.data["node"][field_name] if model["name"] == "gpt-4"
            )
            details = {
                (entry["isPrompt"], entry["tokenType"]): entry["value"]
                for entry in model["costDetailSummaryEntries"]
            }
            assert details == {
                (True, "cache_read"): {"tokens": 260, "cost": pytest.approx(0.66)},
                (True, "input"): {"tokens": 1500, "cost": pytest.approx(1.815)},
                (False, "output"): {"tokens": 440, "cost": pytest.approx(0.825)},
            }


class TestTraceTokenCountTimeSeries:
    _QUERY = """
        query ($projectId: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig!) {
            node(id: $projectId) {
                ... on Project {
                    traceTokenCountTimeSeries(
                        timeRange: $timeRange
                        timeBinConfig: $timeBinConfig
                    ) {
                        data {
                            timestamp
                            promptTokenCount
                            completionTokenCount
                            totalTokenCount
                            promptTokenCountDetails {
                                tokenType
                                tokenCount
                            }
                            completionTokenCountDetails {
                                tokenType
                                tokenCount
                            }
                        }
                    }
                }
            }
        }
    """

    async def test_token_detail_breakdowns_match_prompt_and_completion_totals(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        async with db() as session:
            project = await _add_project(session, name="token-detail-time-series-project")
            model = await _add_generative_model(session, name="gpt-4o-mini", provider="openai")

            trace_with_details = await _add_trace(
                session,
                project,
                start_time=base_time + timedelta(minutes=10),
                end_time=base_time + timedelta(minutes=12),
            )
            span_with_details = await _add_span(
                session,
                trace=trace_with_details,
                start_time=trace_with_details.start_time,
                end_time=trace_with_details.end_time,
            )
            span_cost_with_details = await _add_span_cost(
                session,
                span=span_with_details,
                trace=trace_with_details,
                model=model,
                total_tokens=170,
                prompt_tokens=120,
                completion_tokens=50,
                span_start_time=span_with_details.start_time,
            )
            await _add_span_cost_detail(
                session,
                span_cost=span_cost_with_details,
                token_type="input",
                is_prompt=True,
                tokens=50,
            )
            await _add_span_cost_detail(
                session,
                span_cost=span_cost_with_details,
                token_type="cache_read",
                is_prompt=True,
                tokens=40,
            )
            await _add_span_cost_detail(
                session,
                span_cost=span_cost_with_details,
                token_type="cache_write",
                is_prompt=True,
                tokens=30,
            )
            await _add_span_cost_detail(
                session,
                span_cost=span_cost_with_details,
                token_type="output",
                is_prompt=False,
                tokens=45,
            )
            await _add_span_cost_detail(
                session,
                span_cost=span_cost_with_details,
                token_type="reasoning",
                is_prompt=False,
                tokens=5,
            )

            trace_without_details = await _add_trace(
                session,
                project,
                start_time=base_time + timedelta(minutes=35),
                end_time=base_time + timedelta(minutes=37),
            )
            span_without_details = await _add_span(
                session,
                trace=trace_without_details,
                start_time=trace_without_details.start_time,
                end_time=trace_without_details.end_time,
            )
            await _add_span_cost(
                session,
                span=span_without_details,
                trace=trace_without_details,
                model=model,
                total_tokens=80,
                prompt_tokens=60,
                completion_tokens=20,
                span_start_time=span_without_details.start_time,
            )
            await session.commit()

        response = await gql_client.execute(
            query=self._QUERY,
            variables={
                "projectId": str(GlobalID(type_name="Project", node_id=str(project.id))),
                "timeRange": {
                    "start": base_time.isoformat(),
                    "end": (base_time + timedelta(hours=2)).isoformat(),
                },
                "timeBinConfig": {"scale": "HOUR", "utcOffsetMinutes": 0},
            },
        )
        assert not response.errors
        assert response.data is not None

        data = response.data["node"]["traceTokenCountTimeSeries"]["data"]
        bucket = next(data_point for data_point in data if data_point["totalTokenCount"] == 250)
        assert bucket["promptTokenCount"] == 180
        assert bucket["completionTokenCount"] == 70

        prompt_details = {
            detail["tokenType"]: detail["tokenCount"]
            for detail in bucket["promptTokenCountDetails"]
        }
        completion_details = {
            detail["tokenType"]: detail["tokenCount"]
            for detail in bucket["completionTokenCountDetails"]
        }
        assert prompt_details == {
            "input": 110,
            "cache_read": 40,
            "cache_write": 30,
        }
        assert completion_details == {
            "output": 65,
            "reasoning": 5,
        }
        assert sum(prompt_details.values()) == bucket["promptTokenCount"]
        assert sum(completion_details.values()) == bucket["completionTokenCount"]
        assert (
            bucket["promptTokenCount"] + bucket["completionTokenCount"] == bucket["totalTokenCount"]
        )


@pytest.mark.parametrize(
    "variables, start_cursor, end_cursor, has_next_page",
    [
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "first": 2,
            },
            Cursor(rowid=1),
            Cursor(rowid=2),
            True,
            id="basic-query",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "after": str(Cursor(rowid=13)),
                "first": 2,
            },
            Cursor(rowid=14),
            Cursor(rowid=15),
            False,
            id="page-ends-exactly-on-last-record",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "after": str(Cursor(14)),
                "first": 2,
            },
            Cursor(rowid=15),
            Cursor(rowid=15),
            False,
            id="page-ends-before-it-reaches-limit",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "first": 2,
                "filterCondition": "span_kind == 'LLM'",
            },
            Cursor(rowid=5),
            Cursor(rowid=10),
            True,
            id="filter-condition",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "first": 2,
                "after": str(Cursor(5)),  # skip the first span satisfying the filter condition
                "filterCondition": "span_kind == 'LLM'",
            },
            Cursor(rowid=10),
            Cursor(rowid=15),
            False,
            id="filter-condition-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "startTime", "dir": "desc"},
                "first": 2,
            },
            Cursor(
                rowid=15,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:26.706204+00:00"),
                ),
            ),
            Cursor(
                rowid=14,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:26.704532+00:00"),
                ),
            ),
            True,
            id="sort-by-descending-start-time",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "startTime", "dir": "asc"},
                "first": 2,
            },
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:23.306838+00:00"),
                ),
            ),
            Cursor(
                rowid=2,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:23.306945+00:00"),
                ),
            ),
            True,
            id="sort-by-ascending-start-time",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "cumulativeTokenCountTotal", "dir": "desc"},
                "first": 2,
            },
            Cursor(
                rowid=15,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=382,
                ),
            ),
            Cursor(
                rowid=14,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=382,
                ),
            ),
            True,
            id="sort-by-descending-cumulative-prompt-token-count-total",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "cumulativeTokenCountTotal", "dir": "asc"},
                "first": 2,
            },
            Cursor(
                rowid=2,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=0,
                ),
            ),
            Cursor(
                rowid=3,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=0,
                ),
            ),
            True,
            id="sort-by-ascending-cumulative-prompt-token-count-total",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "startTime", "dir": "desc"},
                "first": 2,
                "after": str(
                    Cursor(
                        3,
                        sort_column=CursorSortColumn.from_string(
                            type=CursorSortColumnDataType.DATETIME,
                            cursor_string="2023-12-11T17:43:23.307166+00:00",
                        ),
                    )
                ),
            },
            Cursor(
                rowid=2,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:23.306945+00:00"),
                ),
            ),
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:23.306838+00:00"),
                ),
            ),
            False,
            id="sort-by-descending-start-time-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "startTime", "dir": "asc"},
                "first": 2,
                "after": str(
                    Cursor(
                        3,
                        sort_column=CursorSortColumn.from_string(
                            type=CursorSortColumnDataType.DATETIME,
                            cursor_string="2023-12-11T17:43:23.307166+00:00",
                        ),
                    )
                ),
            },
            Cursor(
                rowid=4,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:23.710148+00:00"),
                ),
            ),
            Cursor(
                rowid=5,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.DATETIME,
                    value=datetime.fromisoformat("2023-12-11T17:43:23.712144+00:00"),
                ),
            ),
            True,
            id="sort-by-ascending-start-time-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "cumulativeTokenCountTotal", "dir": "desc"},
                "first": 2,
                "after": str(
                    Cursor(
                        rowid=4,  # row 4 is in between rows 1 and 5, which also have 296 cumulative prompt tokens
                        sort_column=CursorSortColumn(
                            type=CursorSortColumnDataType.FLOAT, value=296
                        ),
                    )
                ),
            },
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=296,
                ),
            ),
            Cursor(
                rowid=13,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=0,
                ),
            ),
            True,
            id="sort-by-descending-cumulative-prompt-token-count-total-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {"col": "cumulativeTokenCountTotal", "dir": "asc"},
                "first": 2,
                "after": str(
                    Cursor(
                        rowid=4,  # row 4 is in between rows 1 and 5, which also have 296 cumulative prompt tokens
                        sort_column=CursorSortColumn(
                            type=CursorSortColumnDataType.FLOAT, value=296
                        ),
                    )
                ),
            },
            Cursor(
                rowid=5,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=296,
                ),
            ),
            Cursor(
                rowid=6,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.INT,
                    value=336,
                ),
            ),
            True,
            id="sort-by-ascending-cumulative-prompt-token-count-total-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {
                    "evalResultKey": {"name": "Hallucination", "attr": "label"},
                    "dir": "desc",
                },
                "first": 2,
            },
            Cursor(
                rowid=11,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="hallucinated",
                ),
            ),
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="hallucinated",
                ),
            ),
            True,
            id="sort-by-descending-hallucination-eval-label",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {
                    "evalResultKey": {"name": "Hallucination", "attr": "label"},
                    "dir": "asc",
                },
                "first": 2,
            },
            Cursor(
                rowid=6,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="factual",
                ),
            ),
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="hallucinated",
                ),
            ),
            True,
            id="sort-by-ascending-hallucination-eval-label",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {
                    "evalResultKey": {"name": "Hallucination", "attr": "label"},
                    "dir": "desc",
                },
                "first": 2,
                "after": str(
                    Cursor(
                        rowid=11,
                        sort_column=CursorSortColumn(
                            type=CursorSortColumnDataType.STRING, value="hallucinated"
                        ),
                    )
                ),
            },
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="hallucinated",
                ),
            ),
            Cursor(
                rowid=6,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="factual",
                ),
            ),
            False,
            id="sort-by-descending-hallucination-eval-label-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {
                    "evalResultKey": {"name": "Hallucination", "attr": "label"},
                    "dir": "asc",
                },
                "first": 2,
                "after": str(
                    Cursor(
                        rowid=6,
                        sort_column=CursorSortColumn(
                            type=CursorSortColumnDataType.STRING, value="factual"
                        ),
                    )
                ),
            },
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="hallucinated",
                ),
            ),
            Cursor(
                rowid=11,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.STRING,
                    value="hallucinated",
                ),
            ),
            False,
            id="sort-by-ascending-hallucination-eval-label-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {
                    "evalResultKey": {"name": "Hallucination", "attr": "score"},
                    "dir": "desc",
                },
                "first": 2,
                "after": str(
                    Cursor(
                        rowid=11,
                        sort_column=CursorSortColumn(type=CursorSortColumnDataType.FLOAT, value=0),
                    )
                ),
            },
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.FLOAT,
                    value=0.0,
                ),
            ),
            Cursor(
                rowid=1,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.FLOAT,
                    value=0.0,
                ),
            ),
            False,
            id="sort-by-descending-hallucination-eval-score-with-cursor",
        ),
        pytest.param(
            {
                "projectId": PROJECT_ID,
                "sort": {
                    "evalResultKey": {"name": "Hallucination", "attr": "score"},
                    "dir": "asc",
                },
                "first": 5,
                "after": str(
                    Cursor(
                        rowid=1,
                        sort_column=CursorSortColumn(type=CursorSortColumnDataType.FLOAT, value=0),
                    )
                ),
            },
            Cursor(
                rowid=11,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.FLOAT,
                    value=0.0,
                ),
            ),
            Cursor(
                rowid=6,
                sort_column=CursorSortColumn(
                    type=CursorSortColumnDataType.FLOAT,
                    value=1.0,
                ),
            ),
            False,
            id="sort-by-ascending-hallucination-eval-score-with-cursor",
        ),
    ],
)
async def test_project_spans(
    variables: dict[str, Any],
    start_cursor: Cursor,
    end_cursor: Cursor,
    has_next_page: bool,
    gql_client: AsyncGraphQLClient,
    llama_index_rag_spans: list[int],
) -> None:
    def cursor_at_span_position(cursor: Cursor) -> Cursor:
        return replace(cursor, rowid=llama_index_rag_spans[cursor.rowid - 1])

    if "after" in variables:
        after = cursor_at_span_position(Cursor.from_string(variables["after"]))
        variables = {**variables, "after": str(after)}
    start_cursor = cursor_at_span_position(start_cursor)
    end_cursor = cursor_at_span_position(end_cursor)
    query = """
      query ($projectId: ID!, $after: String = null, $before: String = null, $filterCondition: String = null, $first: Int!, $last: Int = null, $sort: SpanSort = null) {
        node(id: $projectId) {
          ... on Project {
            spans(
              after: $after
              before: $before
              filterCondition: $filterCondition
              first: $first
              last: $last
              sort: $sort
            ) {
              edges {
                cursor
              }
              pageInfo {
                hasNextPage
                startCursor
                endCursor
              }
            }
          }
        }
      }
    """
    response = await gql_client.execute(query=query, variables=variables)
    assert not response.errors
    assert (data := response.data) is not None
    spans = data["node"]["spans"]
    page_info = spans["pageInfo"]
    assert Cursor.from_string(page_info["startCursor"]) == start_cursor
    assert Cursor.from_string(page_info["endCursor"]) == end_cursor
    assert page_info["hasNextPage"] == has_next_page
    edges = spans["edges"]
    assert Cursor.from_string(edges[0]["cursor"]) == start_cursor
    assert Cursor.from_string(edges[-1]["cursor"]) == end_cursor


async def test_project_spans_require_first(
    monkeypatch: pytest.MonkeyPatch,
    gql_client: AsyncGraphQLClient,
    llama_index_rag_spans: Any,
) -> None:
    monkeypatch.setenv("PHOENIX_MASK_INTERNAL_SERVER_ERRORS", "false")
    query = """
      query ($projectId: ID!) {
        node(id: $projectId) {
          ... on Project {
            spans {
              edges {
                node {
                  id
                }
              }
            }
          }
        }
      }
    """
    response = await gql_client.execute(query=query, variables={"projectId": PROJECT_ID})
    assert response.errors
    assert len(response.errors) == 1
    assert (
        response.errors[0].message
        == "Argument 'Project.spans(first:)' of type 'Int!' is required, but it was not provided."
    )


async def test_project_spans_limit_first_page_size(
    monkeypatch: pytest.MonkeyPatch,
    gql_client: AsyncGraphQLClient,
    llama_index_rag_spans: Any,
) -> None:
    monkeypatch.setenv("PHOENIX_MASK_INTERNAL_SERVER_ERRORS", "false")
    query = """
      query ($projectId: ID!, $first: Int!) {
        node(id: $projectId) {
          ... on Project {
            spans(first: $first) {
              edges {
                node {
                  id
                }
              }
            }
          }
        }
      }
    """
    response = await gql_client.execute(
        query=query,
        variables={"projectId": PROJECT_ID, "first": 1001},
    )
    assert response.errors
    assert len(response.errors) == 1
    assert response.errors[0].message == "`first` must be less than or equal to 1000"


@pytest.fixture
async def llama_index_rag_spans(db: DbSessionFactory) -> list[int]:
    # Inserts the first three traces from the llama-index-rag trace fixture
    # (minus embeddings) along with associated span evaluations.
    async with db() as session:
        project_row_id = await session.scalar(
            insert(models.Project).values(name=DEFAULT_PROJECT_NAME).returning(models.Project.id)
        )
        trace_rowids = (
            await session.scalars(
                insert(models.Trace).returning(models.Trace.id),
                [
                    {
                        "trace_id": "0f5bb2e69a0640de87b9d424622b9f13",
                        "project_rowid": project_row_id,
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:23.306838+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:25.534589+00:00"),
                    },
                    {
                        "trace_id": "a4083327f7d0400a9e99906242e71aa4",
                        "project_rowid": project_row_id,
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:25.540371+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:26.492242+00:00"),
                    },
                    {
                        "trace_id": "17f383d1c85648899368bde24b566411",
                        "project_rowid": project_row_id,
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:26.495969+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:27.336284+00:00"),
                    },
                ],
            )
        ).all()
        span_rowids = (
            await session.scalars(
                insert(models.Span).returning(models.Span.id),
                [
                    {
                        "trace_rowid": trace_rowids[0],
                        "span_id": "c0055a08295841ab946f2a16e5089fad",
                        "parent_id": None,
                        "name": "query",
                        "span_kind": "CHAIN",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:23.306838+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:25.534589+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "CHAIN"}},
                            "output": {
                                "value": "To use the SDK to upload a ranking model, you can follow the documentation provided by the SDK. The documentation will guide you through the necessary steps to upload the model and integrate it into your system. Make sure to carefully follow the instructions to ensure a successful upload and integration process."
                            },
                            "input": {"value": "How do I use the SDK to upload a ranking model?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 240,
                        "cumulative_llm_token_count_completion": 56,
                    },
                    {
                        "trace_rowid": trace_rowids[0],
                        "span_id": "edcd8a83c7b34fd2b83e946f58e9a9c0",
                        "parent_id": "c0055a08295841ab946f2a16e5089fad",
                        "name": "retrieve",
                        "span_kind": "RETRIEVER",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:23.306945+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:23.710062+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "RETRIEVER"}},
                            "retrieval": {
                                "documents": [
                                    {
                                        "document": {
                                            "content": "\nRanking models are used by search engines to display query results ranked in the order of the highest relevance. These predictions seek to maximize user actions that are then used to evaluate model performance.&#x20;\n\nThe complexity within a ranking model makes failures challenging to pinpoint as a model\u2019s dimensions expand per recommendation. Notable challenges within ranking models include upstream data quality issues, poor-performing segments, the cold start problem, and more. &#x20;\n\n\n\n",
                                            "id": "ad17eeea-e339-4195-991b-8eef54b1db65",
                                            "score": 0.8022561073303223,
                                        }
                                    },
                                    {
                                        "document": {
                                            "content": "\n**Use the 'arize-demo-hotel-ranking' model, available in all free accounts, to follow along.**&#x20;\n\n",
                                            "id": "0ce66871-4a50-4d2f-94d2-1531924bf48a",
                                            "score": 0.7964192032814026,
                                        }
                                    },
                                ]
                            },
                            "input": {"value": "How do I use the SDK to upload a ranking model?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 0,
                        "cumulative_llm_token_count_completion": 0,
                    },
                    {
                        "trace_rowid": trace_rowids[0],
                        "span_id": "a91ad81bb187489093afeb8f3f5816b5",
                        "parent_id": "edcd8a83c7b34fd2b83e946f58e9a9c0",
                        "name": "embedding",
                        "span_kind": "EMBEDDING",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:23.307166+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:23.638792+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "EMBEDDING"}},
                            "embedding": {
                                "model_name": "text-embedding-ada-002",
                                "embeddings": [
                                    {
                                        "embedding": {
                                            "vector": [1.0],
                                            "text": "How do I use the SDK to upload a ranking model?",
                                        }
                                    }
                                ],
                            },
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 0,
                        "cumulative_llm_token_count_completion": 0,
                    },
                    {
                        "trace_rowid": trace_rowids[0],
                        "span_id": "78742859b73e427f90b43ec6cc8c42ba",
                        "parent_id": "c0055a08295841ab946f2a16e5089fad",
                        "name": "synthesize",
                        "span_kind": "CHAIN",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:23.710148+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:25.534461+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "CHAIN"}},
                            "output": {
                                "value": "To use the SDK to upload a ranking model, you can follow the documentation provided by the SDK. The documentation will guide you through the necessary steps to upload the model and integrate it into your system. Make sure to carefully follow the instructions to ensure a successful upload and integration process."
                            },
                            "input": {"value": "How do I use the SDK to upload a ranking model?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 240,
                        "cumulative_llm_token_count_completion": 56,
                    },
                    {
                        "trace_rowid": trace_rowids[0],
                        "span_id": "258bef0a3e384bcaaa5a388065af0d8f",
                        "parent_id": "78742859b73e427f90b43ec6cc8c42ba",
                        "name": "llm",
                        "span_kind": "LLM",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:23.712144+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:25.532714+00:00"),
                        "attributes": {
                            "llm": {
                                "invocation_parameters": '{"model": "gpt-3.5-turbo", "temperature": 0.0, "max_tokens": None}',
                                "input_messages": [
                                    {
                                        "message": {
                                            "role": "system",
                                        }
                                    },
                                    {
                                        "message": {
                                            "content": "Context information is below.\n---------------------\nRanking models are used by search engines to display query results ranked in the order of the highest relevance. These predictions seek to maximize user actions that are then used to evaluate model performance.&#x20;\n\nThe complexity within a ranking model makes failures challenging to pinpoint as a model\u2019s dimensions expand per recommendation. Notable challenges within ranking models include upstream data quality issues, poor-performing segments, the cold start problem, and more. &#x20;\n\n**Use the 'arize-demo-hotel-ranking' model, available in all free accounts, to follow along.**&#x20;\n---------------------\nGiven the context information and not prior knowledge, answer the query.\nQuery: How do I use the SDK to upload a ranking model?\nAnswer: ",
                                            "role": "user",
                                        }
                                    },
                                ],
                                "model_name": "gpt-3.5-turbo",
                                "output_messages": [
                                    {
                                        "message": {
                                            "content": "To use the SDK to upload a ranking model, you can follow the documentation provided by the SDK. The documentation will guide you through the necessary steps to upload the model and integrate it into your system. Make sure to carefully follow the instructions to ensure a successful upload and integration process.",
                                            "role": "assistant",
                                        }
                                    }
                                ],
                                "prompt_template": {
                                    "template": "system: You are an expert Q&A system that is trusted around the world.\nAlways answer the query using the provided context information, and not prior knowledge.\nSome rules to follow:\n1. Never directly reference the given context in your answer.\n2. Avoid statements like 'Based on the context, ...' or 'The context information ...' or anything along those lines.\nuser: Context information is below.\n---------------------\n{context_str}\n---------------------\nGiven the context information and not prior knowledge, answer the query.\nQuery: {query_str}\nAnswer: \nassistant: ",
                                    "variables": {
                                        "context_str": "Ranking models are used by search engines to display query results ranked in the order of the highest relevance. These predictions seek to maximize user actions that are then used to evaluate model performance.&#x20;\n\nThe complexity within a ranking model makes failures challenging to pinpoint as a model\u2019s dimensions expand per recommendation. Notable challenges within ranking models include upstream data quality issues, poor-performing segments, the cold start problem, and more. &#x20;\n\n**Use the 'arize-demo-hotel-ranking' model, available in all free accounts, to follow along.**&#x20;",
                                        "query_str": "How do I use the SDK to upload a ranking model?",
                                    },
                                },
                                "token_count": {
                                    "prompt": 240.0,
                                    "total": 296.0,
                                    "completion": 56.0,
                                },
                            },
                            "output": {
                                "value": "To use the SDK to upload a ranking model, you can follow the documentation provided by the SDK. The documentation will guide you through the necessary steps to upload the model and integrate it into your system. Make sure to carefully follow the instructions to ensure a successful upload and integration process."
                            },
                            "openinference": {"span": {"kind": "LLM"}},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 240,
                        "cumulative_llm_token_count_completion": 56,
                    },
                    {
                        "trace_rowid": trace_rowids[1],
                        "span_id": "094ae70b0e9c4dec83601b0f0b89e551",
                        "parent_id": None,
                        "name": "query",
                        "span_kind": "CHAIN",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:25.540371+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:26.492242+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "CHAIN"}},
                            "output": {
                                "value": "Arize supports drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance."
                            },
                            "input": {"value": "What drift metrics are supported in Arize?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 315,
                        "cumulative_llm_token_count_completion": 21,
                    },
                    {
                        "trace_rowid": trace_rowids[1],
                        "span_id": "fc7f4cb067124f0abed01e5749a6aead",
                        "parent_id": "094ae70b0e9c4dec83601b0f0b89e551",
                        "name": "retrieve",
                        "span_kind": "RETRIEVER",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:25.540449+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:25.842912+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "RETRIEVER"}},
                            "retrieval": {
                                "documents": [
                                    {
                                        "document": {
                                            "content": "\nDrift monitors measure distribution drift, which is the difference between two statistical distributions.&#x20;\n\nArize offers various distributional drift metrics to choose from when setting up a monitor. Each metric is tailored to a specific use case; refer to this guide to help choose the appropriate metric for various ML use cases.\n\n",
                                            "id": "60f3c900-dcee-43ef-816e-ae8f5289a544",
                                            "score": 0.8768844604492188,
                                        }
                                    },
                                    {
                                        "document": {
                                            "content": "\nArize calculates drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance. Arize computes drift by measuring distribution changes between the model\u2019s production values and a baseline (reference dataset). Users can configure a baseline to be any time window of a:\n\n1. Pre-production dataset (training, test, validation) or\n2. Fixed or moving time period from production (e.g. last 30 days, last 60 days).&#x20;\n\nBaselines are saved in Arize so that users can compare several versions and/or environments against each other across moving or fixed time windows. For more details on baselines, visit here.\n\n",
                                            "id": "2e468875-ee22-4b5d-a7f4-57074eb5adfa",
                                            "score": 0.873500406742096,
                                        }
                                    },
                                ]
                            },
                            "input": {"value": "What drift metrics are supported in Arize?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 0,
                        "cumulative_llm_token_count_completion": 0,
                    },
                    {
                        "trace_rowid": trace_rowids[1],
                        "span_id": "70252f342dcc496dac93404dcfbaa211",
                        "parent_id": "fc7f4cb067124f0abed01e5749a6aead",
                        "name": "embedding",
                        "span_kind": "EMBEDDING",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:25.540677+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:25.768612+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "EMBEDDING"}},
                            "embedding": {
                                "model_name": "text-embedding-ada-002",
                                "embeddings": [
                                    {
                                        "embedding": {
                                            "vector": [1.0],
                                            "text": "What drift metrics are supported in Arize?",
                                        }
                                    }
                                ],
                            },
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 0,
                        "cumulative_llm_token_count_completion": 0,
                    },
                    {
                        "trace_rowid": trace_rowids[1],
                        "span_id": "c5ff03a4cf534b07a5ad6a00836acb1e",
                        "parent_id": "094ae70b0e9c4dec83601b0f0b89e551",
                        "name": "synthesize",
                        "span_kind": "CHAIN",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:25.842986+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:26.492192+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "CHAIN"}},
                            "output": {
                                "value": "Arize supports drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance."
                            },
                            "input": {"value": "What drift metrics are supported in Arize?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 315,
                        "cumulative_llm_token_count_completion": 21,
                    },
                    {
                        "trace_rowid": trace_rowids[1],
                        "span_id": "0890b8716c4943c18b3ad45c6d9aaf5d",
                        "parent_id": "c5ff03a4cf534b07a5ad6a00836acb1e",
                        "name": "llm",
                        "span_kind": "LLM",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:25.844758+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:26.491989+00:00"),
                        "attributes": {
                            "llm": {
                                "invocation_parameters": '{"model": "gpt-3.5-turbo", "temperature": 0.0, "max_tokens": None}',
                                "input_messages": [
                                    {
                                        "message": {
                                            "content": "You are an expert Q&A system that is trusted around the world.\nAlways answer the query using the provided context information, and not prior knowledge.\nSome rules to follow:\n1. Never directly reference the given context in your answer.\n2. Avoid statements like 'Based on the context, ...' or 'The context information ...' or anything along those lines.",
                                            "role": "system",
                                        }
                                    },
                                    {
                                        "message": {
                                            "content": "Context information is below.\n---------------------\nDrift monitors measure distribution drift, which is the difference between two statistical distributions.&#x20;\n\nArize offers various distributional drift metrics to choose from when setting up a monitor. Each metric is tailored to a specific use case; refer to this guide to help choose the appropriate metric for various ML use cases.\n\nArize calculates drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance. Arize computes drift by measuring distribution changes between the model\u2019s production values and a baseline (reference dataset). Users can configure a baseline to be any time window of a:\n\n1. Pre-production dataset (training, test, validation) or\n2. Fixed or moving time period from production (e.g. last 30 days, last 60 days).&#x20;\n\nBaselines are saved in Arize so that users can compare several versions and/or environments against each other across moving or fixed time windows. For more details on baselines, visit here.\n---------------------\nGiven the context information and not prior knowledge, answer the query.\nQuery: What drift metrics are supported in Arize?\nAnswer: ",
                                            "role": "user",
                                        }
                                    },
                                ],
                                "model_name": "gpt-3.5-turbo",
                                "output_messages": [
                                    {
                                        "message": {
                                            "content": "Arize supports drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance.",
                                            "role": "assistant",
                                        }
                                    }
                                ],
                                "prompt_template": {
                                    "template": "system: You are an expert Q&A system that is trusted around the world.\nAlways answer the query using the provided context information, and not prior knowledge.\nSome rules to follow:\n1. Never directly reference the given context in your answer.\n2. Avoid statements like 'Based on the context, ...' or 'The context information ...' or anything along those lines.\nuser: Context information is below.\n---------------------\n{context_str}\n---------------------\nGiven the context information and not prior knowledge, answer the query.\nQuery: {query_str}\nAnswer: \nassistant: ",
                                    "variables": {
                                        "context_str": "Drift monitors measure distribution drift, which is the difference between two statistical distributions.&#x20;\n\nArize offers various distributional drift metrics to choose from when setting up a monitor. Each metric is tailored to a specific use case; refer to this guide to help choose the appropriate metric for various ML use cases.\n\nArize calculates drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance. Arize computes drift by measuring distribution changes between the model\u2019s production values and a baseline (reference dataset). Users can configure a baseline to be any time window of a:\n\n1. Pre-production dataset (training, test, validation) or\n2. Fixed or moving time period from production (e.g. last 30 days, last 60 days).&#x20;\n\nBaselines are saved in Arize so that users can compare several versions and/or environments against each other across moving or fixed time windows. For more details on baselines, visit here.",
                                        "query_str": "What drift metrics are supported in Arize?",
                                    },
                                },
                                "token_count": {
                                    "prompt": 315.0,
                                    "total": 336.0,
                                    "completion": 21.0,
                                },
                            },
                            "output": {
                                "value": "Arize supports drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance."
                            },
                            "openinference": {"span": {"kind": "LLM"}},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 315,
                        "cumulative_llm_token_count_completion": 21,
                    },
                    {
                        "trace_rowid": trace_rowids[2],
                        "span_id": "63b60ed12a61418ab9bd3757bd7eb09f",
                        "parent_id": None,
                        "name": "query",
                        "span_kind": "CHAIN",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:26.495969+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:27.336284+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "CHAIN"}},
                            "output": {"value": "Yes, Arize supports batch models."},
                            "input": {"value": "Does Arize support batch models?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 374,
                        "cumulative_llm_token_count_completion": 8,
                    },
                    {
                        "trace_rowid": trace_rowids[2],
                        "span_id": "2a3744dfdb954d6ea6a1dc0acb1e81d3",
                        "parent_id": "63b60ed12a61418ab9bd3757bd7eb09f",
                        "name": "retrieve",
                        "span_kind": "RETRIEVER",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:26.496043+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:26.704469+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "RETRIEVER"}},
                            "retrieval": {
                                "documents": [
                                    {
                                        "document": {
                                            "content": "\nArize supports many model types - check out our various Model Types to learn more.&#x20;\n\n",
                                            "id": "b18c5cbd-ab0b-43d2-b0d3-55e755ee3561",
                                            "score": 0.8502153754234314,
                                        }
                                    },
                                    {
                                        "document": {
                                            "content": 'developers to create, train, and deploy machine-learning models in the cloud. Monitor and observe models deployed on SageMaker with Arize for data quality issues, performance checks, and drift.&#x20;\n\n{% content-ref url="spell.md" %}\nspell.md\n{% endcontent-ref %}\n\n> Spell is an end-to-end ML platform that provides infrastructure for company to deploy and train models. Visualize your model\'s performance, understand drift & data quality issues, and share insights learned from your models deployed on Spell.\n\n{% content-ref url="ubiops.md" %}\nubiops.md\n{% endcontent-ref %}\n\n> UbiOps is an MLOps platform with APIs to deploy and serve models. The Arize platform can easily integrate with UbiOps to enable model observability, explainability, and monitoring.\n\n{% content-ref url="weights-and-biases.md" %}\nweights-and-biases.md\n{% endcontent-ref %}\n\n> Weights and Biases helps you build better model by logging metrics and visualize your experiments before production. Arize helps you visualize your model performance, understand drift & data quality issues, and share insights learned from your models.\n\n\n\n',
                                            "id": "a975f095-94b3-4164-9483-dcf94864ee40",
                                            "score": 0.8405197262763977,
                                        }
                                    },
                                ]
                            },
                            "input": {"value": "Does Arize support batch models?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 0,
                        "cumulative_llm_token_count_completion": 0,
                    },
                    {
                        "trace_rowid": trace_rowids[2],
                        "span_id": "11d1530f518c4f8cb8154d27a90c7023",
                        "parent_id": "2a3744dfdb954d6ea6a1dc0acb1e81d3",
                        "name": "embedding",
                        "span_kind": "EMBEDDING",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:26.496177+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:26.644424+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "EMBEDDING"}},
                            "embedding": {
                                "model_name": "text-embedding-ada-002",
                                "embeddings": [
                                    {
                                        "embedding": {
                                            "vector": [1.0],
                                            "text": "Does Arize support batch models?",
                                        }
                                    }
                                ],
                            },
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 0,
                        "cumulative_llm_token_count_completion": 0,
                    },
                    {
                        "trace_rowid": trace_rowids[2],
                        "span_id": "5f763ad643f2458181062f5a815004e6",
                        "parent_id": "63b60ed12a61418ab9bd3757bd7eb09f",
                        "name": "synthesize",
                        "span_kind": "CHAIN",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:26.704532+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:27.336235+00:00"),
                        "attributes": {
                            "openinference": {"span": {"kind": "CHAIN"}},
                            "output": {"value": "Yes, Arize supports batch models."},
                            "input": {"value": "Does Arize support batch models?"},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 374,
                        "cumulative_llm_token_count_completion": 8,
                    },
                    {
                        "trace_rowid": trace_rowids[2],
                        "span_id": "d0c8e22b54f1499db8d2b006d4425508",
                        "parent_id": "5f763ad643f2458181062f5a815004e6",
                        "name": "llm",
                        "span_kind": "LLM",
                        "start_time": datetime.fromisoformat("2023-12-11T17:43:26.706204+00:00"),
                        "end_time": datetime.fromisoformat("2023-12-11T17:43:27.336029+00:00"),
                        "attributes": {
                            "llm": {
                                "invocation_parameters": '{"model": "gpt-3.5-turbo", "temperature": 0.0, "max_tokens": None}',
                                "input_messages": [
                                    {
                                        "message": {
                                            "content": "You are an expert Q&A system that is trusted around the world.\nAlways answer the query using the provided context information, and not prior knowledge.\nSome rules to follow:\n1. Never directly reference the given context in your answer.\n2. Avoid statements like 'Based on the context, ...' or 'The context information ...' or anything along those lines.",
                                            "role": "system",
                                        }
                                    },
                                    {
                                        "message": {
                                            "content": 'Context information is below.\n---------------------\nArize supports many model types - check out our various Model Types to learn more.&#x20;\n\ndevelopers to create, train, and deploy machine-learning models in the cloud. Monitor and observe models deployed on SageMaker with Arize for data quality issues, performance checks, and drift.&#x20;\n\n{% content-ref url="spell.md" %}\nspell.md\n{% endcontent-ref %}\n\n> Spell is an end-to-end ML platform that provides infrastructure for company to deploy and train models. Visualize your model\'s performance, understand drift & data quality issues, and share insights learned from your models deployed on Spell.\n\n{% content-ref url="ubiops.md" %}\nubiops.md\n{% endcontent-ref %}\n\n> UbiOps is an MLOps platform with APIs to deploy and serve models. The Arize platform can easily integrate with UbiOps to enable model observability, explainability, and monitoring.\n\n{% content-ref url="weights-and-biases.md" %}\nweights-and-biases.md\n{% endcontent-ref %}\n\n> Weights and Biases helps you build better model by logging metrics and visualize your experiments before production. Arize helps you visualize your model performance, understand drift & data quality issues, and share insights learned from your models.\n---------------------\nGiven the context information and not prior knowledge, answer the query.\nQuery: Does Arize support batch models?\nAnswer: ',
                                            "role": "user",
                                        }
                                    },
                                ],
                                "model_name": "gpt-3.5-turbo",
                                "output_messages": [
                                    {
                                        "message": {
                                            "content": "Yes, Arize supports batch models.",
                                            "role": "assistant",
                                        }
                                    }
                                ],
                                "prompt_template": {
                                    "template": "system: You are an expert Q&A system that is trusted around the world.\nAlways answer the query using the provided context information, and not prior knowledge.\nSome rules to follow:\n1. Never directly reference the given context in your answer.\n2. Avoid statements like 'Based on the context, ...' or 'The context information ...' or anything along those lines.\nuser: Context information is below.\n---------------------\n{context_str}\n---------------------\nGiven the context information and not prior knowledge, answer the query.\nQuery: {query_str}\nAnswer: \nassistant: ",
                                    "variables": {
                                        "context_str": 'Arize supports many model types - check out our various Model Types to learn more.&#x20;\n\ndevelopers to create, train, and deploy machine-learning models in the cloud. Monitor and observe models deployed on SageMaker with Arize for data quality issues, performance checks, and drift.&#x20;\n\n{% content-ref url="spell.md" %}\nspell.md\n{% endcontent-ref %}\n\n> Spell is an end-to-end ML platform that provides infrastructure for company to deploy and train models. Visualize your model\'s performance, understand drift & data quality issues, and share insights learned from your models deployed on Spell.\n\n{% content-ref url="ubiops.md" %}\nubiops.md\n{% endcontent-ref %}\n\n> UbiOps is an MLOps platform with APIs to deploy and serve models. The Arize platform can easily integrate with UbiOps to enable model observability, explainability, and monitoring.\n\n{% content-ref url="weights-and-biases.md" %}\nweights-and-biases.md\n{% endcontent-ref %}\n\n> Weights and Biases helps you build better model by logging metrics and visualize your experiments before production. Arize helps you visualize your model performance, understand drift & data quality issues, and share insights learned from your models.',
                                        "query_str": "Does Arize support batch models?",
                                    },
                                },
                                "token_count": {"prompt": 374.0, "total": 382.0, "completion": 8.0},
                            },
                            "output": {"value": "Yes, Arize supports batch models."},
                            "openinference": {"span": {"kind": "LLM"}},
                        },
                        "events": [],
                        "status_code": "OK",
                        "status_message": "",
                        "cumulative_error_count": 0,
                        "cumulative_llm_token_count_prompt": 374,
                        "cumulative_llm_token_count_completion": 8,
                    },
                ],
            )
        ).all()
        await session.execute(
            insert(models.SpanAnnotation),
            [
                {
                    "span_rowid": span_rowids[0],
                    "name": "Hallucination",
                    "label": "hallucinated",
                    "score": 0,
                    "explanation": "The query asks about how to use the SDK to upload a ranking model. The reference text provides information about ranking models and their challenges, and mentions a specific model 'arize-demo-hotel-ranking'. However, it does not provide any information about how to use an SDK to upload a ranking model. The answer talks about following the documentation provided by the SDK to upload the model, which is not mentioned or suggested in the reference text. Therefore, the answer is not based on the reference text.",
                    "metadata_": {},
                    "annotator_kind": "LLM",
                    "created_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "updated_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "identifier": "",
                    "source": "APP",
                    "user_id": None,
                },
                {
                    "span_rowid": span_rowids[5],
                    "name": "Hallucination",
                    "label": "factual",
                    "score": 1,
                    "explanation": "The query asks about the drift metrics supported in Arize. The reference text mentions that Arize calculates drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance. The answer states the same information, that Arize supports drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance. Therefore, the answer is based on the information provided in the reference text.",
                    "metadata_": {},
                    "annotator_kind": "LLM",
                    "created_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "updated_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "identifier": "",
                    "source": "APP",
                    "user_id": None,
                },
                {
                    "span_rowid": span_rowids[10],
                    "name": "Hallucination",
                    "label": "hallucinated",
                    "score": 0,
                    "explanation": "The query asks if Arize supports batch models. The reference text mentions that Arize supports many model types, but it does not specify if batch models are among those supported. Therefore, the answer assumes information that is not available in the reference text.",
                    "metadata_": {},
                    "annotator_kind": "LLM",
                    "created_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "updated_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "identifier": "",
                    "source": "APP",
                    "user_id": None,
                },
                {
                    "span_rowid": span_rowids[0],
                    "name": "Q&A Correctness",
                    "label": "incorrect",
                    "score": 0,
                    "explanation": "The reference text does not provide any information on how to use the SDK to upload a ranking model. It only mentions the use of a specific model 'arize-demo-hotel-ranking' and some challenges associated with ranking models. The answer, on the other hand, talks about following the documentation provided by the SDK to upload a ranking model. However, since the reference text does not mention anything about an SDK or its documentation, the answer does not correctly answer the question based on the reference text.",
                    "metadata_": {},
                    "annotator_kind": "LLM",
                    "created_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "updated_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "identifier": "",
                    "source": "APP",
                    "user_id": None,
                },
                {
                    "span_rowid": span_rowids[5],
                    "name": "Q&A Correctness",
                    "label": "correct",
                    "score": 1,
                    "explanation": "The reference text clearly states that Arize calculates drift metrics such as Population Stability Index, KL Divergence, and Wasserstein Distance. This directly matches the given answer, which states that Arize supports these same drift metrics. Therefore, the answer is correct.",
                    "metadata_": {},
                    "annotator_kind": "LLM",
                    "created_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "updated_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "identifier": "",
                    "source": "APP",
                    "user_id": None,
                },
                {
                    "span_rowid": span_rowids[10],
                    "name": "Q&A Correctness",
                    "label": "incorrect",
                    "score": 0,
                    "explanation": "The reference text mentions that Arize supports many model types and provides infrastructure for developers to create, train, and deploy machine-learning models in the cloud. However, it does not specifically mention that Arize supports batch models. Therefore, the answer is not supported by the reference text.",
                    "metadata_": {},
                    "annotator_kind": "LLM",
                    "created_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "updated_at": datetime.fromisoformat("2024-05-20T01:42:11+00:00"),
                    "identifier": "",
                    "source": "APP",
                    "user_id": None,
                },
            ],
        )
    return list(span_rowids)


@dataclass
class _Data:
    spans: list[models.Span] = field(default_factory=list)
    traces: list[models.Trace] = field(default_factory=list)
    project_sessions: list[models.ProjectSession] = field(default_factory=list)
    projects: list[models.Project] = field(default_factory=list)


def _representative_root_spans(
    spans: list[models.Span],
    orphan_span_as_root_span: bool,
) -> list[models.Span]:
    spans_by_trace: dict[int, list[models.Span]] = {}
    for span in spans:
        spans_by_trace.setdefault(span.trace_rowid, []).append(span)

    representatives = []
    for trace_spans in spans_by_trace.values():
        span_ids = {span.span_id for span in trace_spans}
        candidates = [
            span
            for span in trace_spans
            if span.parent_id is None
            or (orphan_span_as_root_span and span.parent_id not in span_ids)
        ]
        if candidates:
            representatives.append(min(candidates, key=lambda span: (span.start_time, -span.id)))
    return representatives


# The `_data` fixture's sessions 1 and 3 are the two whose root-span input/output carry this
# fragment; the sort tests use it to exercise sorting and cursor paging under a filter.
_IO_CONDITION_ARG = "\"'\\\"\\\\'f' in any_input or '\\\"\\\\'f' in any_output\""


class TestProject:
    @staticmethod
    async def _node(
        field: str,
        project: models.Project,
        httpx_client: httpx2.AsyncClient,
    ) -> Any:
        return await _node(field, Project.__name__, project.id, httpx_client)

    async def test_annotation_name_counts(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """Span/trace/session annotation name counts reflect the number of annotations per name."""
        async with db() as session:
            project = await _add_project(session, name="annotation-name-counts-test")
            project_session = await _add_project_session(session, project)
            trace = await _add_trace(session, project, project_session)
            span = await _add_span(session, trace)

            # 2 span annotations named "correctness", 1 named "relevance"
            for name in ("correctness", "correctness", "relevance"):
                session.add(
                    models.SpanAnnotation(
                        span_rowid=span.id,
                        name=name,
                        annotator_kind="HUMAN",
                        source="APP",
                        metadata_={},
                        identifier=token_hex(4),
                    )
                )
            # 3 trace annotations named "quality"
            for _ in range(3):
                session.add(
                    models.TraceAnnotation(
                        trace_rowid=trace.id,
                        name="quality",
                        annotator_kind="HUMAN",
                        source="APP",
                        metadata_={},
                        identifier=token_hex(4),
                    )
                )
            # 1 session annotation named "helpfulness"
            session.add(
                models.ProjectSessionAnnotation(
                    project_session_id=project_session.id,
                    name="helpfulness",
                    annotator_kind="HUMAN",
                    source="APP",
                    metadata_={},
                    identifier=token_hex(4),
                )
            )

        span_counts = await self._node(
            "spanAnnotationNameCounts{name count}", project, httpx_client
        )
        assert span_counts == [
            {"name": "correctness", "count": 2},
            {"name": "relevance", "count": 1},
        ]

        trace_counts = await self._node(
            "traceAnnotationNameCounts{name count}", project, httpx_client
        )
        assert trace_counts == [{"name": "quality", "count": 3}]

        session_counts = await self._node(
            "sessionAnnotationNameCounts{name count}", project, httpx_client
        )
        assert session_counts == [{"name": "helpfulness", "count": 1}]

    async def test_annotation_name_counts_empty(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """Projects without annotations return empty lists for each level."""
        async with db() as session:
            project = await _add_project(session, name="annotation-name-counts-empty")
        assert await self._node("spanAnnotationNameCounts{name count}", project, httpx_client) == []
        assert (
            await self._node("traceAnnotationNameCounts{name count}", project, httpx_client) == []
        )
        assert (
            await self._node("sessionAnnotationNameCounts{name count}", project, httpx_client) == []
        )

    async def test_annotation_configs_filter_by_name_and_project(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        async with db() as session:
            project = await _add_project(session, name="annotation-config-filter-test")
            other_project = await _add_project(
                session, name="annotation-config-filter-other-project"
            )
            configs = [
                models.AnnotationConfig(
                    name=name,
                    config=CategoricalAnnotationConfig(
                        type=AnnotationType.CATEGORICAL.value,
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[CategoricalAnnotationValue(label="Good", score=1.0)],
                    ),
                )
                for name in ("correctness", "relevance", "other-project-only")
            ]
            session.add_all(configs)
            await session.flush()
            session.add_all(
                [
                    models.ProjectAnnotationConfig(
                        project_id=project.id,
                        annotation_config_id=configs[0].id,
                    ),
                    models.ProjectAnnotationConfig(
                        project_id=project.id,
                        annotation_config_id=configs[1].id,
                    ),
                    models.ProjectAnnotationConfig(
                        project_id=other_project.id,
                        annotation_config_id=configs[2].id,
                    ),
                ]
            )

        annotation_configs = await self._node(
            'annotationConfigs(names: ["relevance", "other-project-only"]) '
            "{edges{node{... on AnnotationConfigBase{name}}}}",
            project,
            httpx_client,
        )

        assert annotation_configs == {"edges": [{"node": {"name": "relevance"}}]}

    @pytest.fixture
    async def _data(
        self,
        db: DbSessionFactory,
    ) -> _Data:
        projects, project_sessions, traces, spans = [], [], [], []
        async with db() as session:
            projects.append(await _add_project(session))

            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"input": {"value": "a\"'b"}, "output": {"value": "c\"'d"}}
            spans.append(await _add_span(session, traces[-1], attributes=attributes))

            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"input": {"value": "e\"'f"}, "output": {"value": "g\"'h"}}
            spans.append(
                await _add_span(
                    session,
                    traces[-1],
                    attributes=attributes,
                    cumulative_llm_token_count_prompt=1,
                    llm_token_count_prompt=1,
                )
            )
            attributes = {"input": {"value": "i\"'j"}, "output": {"value": "k\"'l"}}
            spans.append(await _add_span(session, parent_span=spans[-1], attributes=attributes))

            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            spans.append(
                await _add_span(
                    session,
                    traces[-1],
                    cumulative_llm_token_count_completion=2,
                    llm_token_count_completion=2,
                )
            )
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            spans.append(await _add_span(session, traces[-1]))

            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"input": {"value": "g\"'h"}, "output": {"value": "e\"'f"}}
            spans.append(
                await _add_span(
                    session,
                    traces[-1],
                    attributes=attributes,
                    cumulative_llm_token_count_completion=1,
                    llm_token_count_completion=1,
                )
            )
            spans.append(await _add_span(session, traces[-1]))

        return _Data(
            spans=spans,
            traces=traces,
            project_sessions=project_sessions,
            projects=projects,
        )

    @pytest.fixture
    async def _orphan_spans(
        self,
        db: DbSessionFactory,
    ) -> _Data:
        """Creates spans with missing parent references to test orphan span handling.

        This fixture creates a test dataset with spans that have various parent-child relationships:
        - Some spans have no parent (parent_id=None) - these are true root spans
        - Some spans have parent_ids that don't exist - these are orphan spans
        - Some spans have valid parent references

        The fixture is used to test how the API handles orphan spans in different configurations.
        """
        projects, traces = [], []
        spans: list[models.Span] = []
        async with db() as session:
            # Create a test project
            projects.append(models.Project(name=token_hex(8)))
            session.add(projects[-1])
            await session.flush()

            start_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
            for i in range(2):
                # Create two traces with different start times
                trace_start_time = start_time + timedelta(seconds=i)
                traces.append(
                    models.Trace(
                        trace_id=token_hex(16),
                        project_rowid=projects[-1].id,
                        start_time=trace_start_time,
                        end_time=trace_start_time + timedelta(seconds=1),
                    )
                )
                session.add(traces[-1])
                await session.flush()

                n = 7
                for j in range(n):
                    # Create spans with different parent relationships:
                    if j % 2:
                        # Odd-indexed spans have non-existent parent IDs (orphan spans)
                        parent_id = token_hex(8)
                    elif j and j == n - 1:
                        # The last span (when j is even and non-zero) references the previous span
                        parent_id = spans[-1].span_id
                    else:
                        # Even-indexed spans (except the last) have no parent (root spans)
                        parent_id = None

                    span_start_time = trace_start_time + timedelta(seconds=j)
                    spans.append(
                        models.Span(
                            trace_rowid=traces[-1].id,
                            span_id=token_hex(8),
                            parent_id=parent_id,
                            name=token_hex(8),
                            span_kind="CHAIN",
                            start_time=span_start_time,
                            end_time=span_start_time + timedelta(seconds=1),
                            # Input value contains sequential digits (0, 01, 012, etc.)
                            # This is used for filtering in tests
                            attributes={"input": {"value": "".join(map(str, range(j)))}},
                            events=[],
                            status_code="OK",
                            status_message="",
                            cumulative_error_count=0,
                            cumulative_llm_token_count_prompt=0,
                            cumulative_llm_token_count_completion=0,
                        )
                    )
            session.add_all(spans)
            await session.flush()

        return _Data(
            spans=spans,
            traces=traces,
            projects=projects,
        )

    async def test_unsorted_sessions_pagination_advances(
        self,
        _data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        project = _data.projects[0]
        unpaged = await self._node("sessions(first:50){edges{node{id}}}", project, httpx_client)
        expected = [edge["node"]["id"] for edge in unpaged["edges"]]

        seen: list[str] = []
        cursor = ""
        while True:
            field = f'sessions(first:2,after:"{cursor}"){{edges{{node{{id}}cursor}}}}'
            result = await self._node(field, project, httpx_client)
            edges = result["edges"]
            if not edges:
                break
            seen.extend(edge["node"]["id"] for edge in edges)
            cursor = edges[-1]["cursor"]
            assert len(seen) <= len(expected), "pagination did not advance"
        assert seen == expected

    async def test_sessions_sort_token_count_total(
        self,
        _data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        column = "tokenCountTotal"
        project = _data.projects[0]
        result: list[str] = [
            _gid(_data.project_sessions[2]),
            _gid(_data.project_sessions[3]),
            _gid(_data.project_sessions[1]),
            _gid(_data.project_sessions[0]),
        ]

        for direction, expected in {"desc": result, "asc": result[::-1]}.items():
            field = (
                "sessions(first:50,sort:{col:"
                + column
                + ",dir:"
                + direction
                + "}){edges{node{id}}}"
            )
            res = await self._node(field, project, httpx_client)
            assert [e["node"]["id"] for e in res["edges"]] == expected

        # Test pagination
        first = 2
        cursors = [
            f"{_data.project_sessions[2].id}:INT:2".encode(),
            f"{_data.project_sessions[3].id}:INT:1".encode(),
            f"{_data.project_sessions[1].id}:INT:1".encode(),
            f"{_data.project_sessions[0].id}:INT:0".encode(),
        ]
        for direction, (afters, ids) in {
            "desc": ([b""] + cursors, result),
            "asc": ([b""] + cursors[::-1], result[::-1]),
        }.items():
            for i, after in enumerate(afters):
                expected = ids[i : i + first]
                field = (
                    "sessions(sort:{col:"
                    + column
                    + ",dir:"
                    + direction
                    + "},first:"
                    + str(first)
                    + ',after:"'
                    + base64.b64encode(after).decode()
                    + '"){edges{node{id}}}'
                )
                res = await self._node(field, project, httpx_client)
                assert [e["node"]["id"] for e in res["edges"]] == expected

    async def test_sessions_sort_token_count_total_plus_session_filter_condition(
        self,
        _data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        column = "tokenCountTotal"
        project = _data.projects[0]
        result: list[str] = [
            _gid(_data.project_sessions[3]),
            _gid(_data.project_sessions[1]),
        ]

        for direction, expected in {"desc": result, "asc": result[::-1]}.items():
            field = (
                "sessions(first:50,sort:{col:"
                + column
                + ",dir:"
                + direction
                + "},sessionFilterCondition:"
                + _IO_CONDITION_ARG
                + "){edges{node{id}}}"
            )
            res = await self._node(field, project, httpx_client)
            assert [e["node"]["id"] for e in res["edges"]] == expected

        # Test pagination
        first = 2
        cursors = [
            f"{_data.project_sessions[3].id}:INT:1".encode(),
            f"{_data.project_sessions[1].id}:INT:1".encode(),
        ]
        for direction, (afters, ids) in {
            "desc": ([b""] + cursors, result),
            "asc": ([b""] + cursors[::-1], result[::-1]),
        }.items():
            for i, after in enumerate(afters):
                expected = ids[i : i + first]
                field = (
                    "sessions(sort:{col:"
                    + column
                    + ",dir:"
                    + direction
                    + "},sessionFilterCondition:"
                    + _IO_CONDITION_ARG
                    + ",first:"
                    + str(first)
                    + ',after:"'
                    + base64.b64encode(after).decode()
                    + '"){edges{node{id}}}'
                )
                res = await self._node(field, project, httpx_client)
                assert [e["node"]["id"] for e in res["edges"]] == expected

    async def test_sessions_sort_num_traces(
        self,
        _data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        column = "numTraces"
        project = _data.projects[0]
        result: list[str] = [
            _gid(_data.project_sessions[2]),
            _gid(_data.project_sessions[3]),
            _gid(_data.project_sessions[1]),
            _gid(_data.project_sessions[0]),
        ]

        for direction, expected in {"desc": result, "asc": result[::-1]}.items():
            field = (
                "sessions(first:50,sort:{col:"
                + column
                + ",dir:"
                + direction
                + "}){edges{node{id}}}"
            )
            res = await self._node(field, project, httpx_client)
            assert [e["node"]["id"] for e in res["edges"]] == expected

        # Test pagination
        first = 2
        cursors = [
            f"{_data.project_sessions[2].id}:INT:2".encode(),
            f"{_data.project_sessions[3].id}:INT:1".encode(),
            f"{_data.project_sessions[1].id}:INT:1".encode(),
            f"{_data.project_sessions[0].id}:INT:1".encode(),
        ]
        for direction, (afters, ids) in {
            "desc": ([b""] + cursors, result),
            "asc": ([b""] + cursors[::-1], result[::-1]),
        }.items():
            for i, after in enumerate(afters):
                expected = ids[i : i + first]
                field = (
                    "sessions(sort:{col:"
                    + column
                    + ",dir:"
                    + direction
                    + "},first:"
                    + str(first)
                    + ',after:"'
                    + base64.b64encode(after).decode()
                    + '"){edges{node{id}}}'
                )
                res = await self._node(field, project, httpx_client)
                assert [e["node"]["id"] for e in res["edges"]] == expected

    async def test_sessions_sort_num_traces_plus_session_filter_condition(
        self,
        _data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        column = "numTraces"
        project = _data.projects[0]
        result: list[str] = [
            _gid(_data.project_sessions[3]),
            _gid(_data.project_sessions[1]),
        ]

        for direction, expected in {"desc": result, "asc": result[::-1]}.items():
            field = (
                "sessions(first:50,sort:{col:"
                + column
                + ",dir:"
                + direction
                + "},sessionFilterCondition:"
                + _IO_CONDITION_ARG
                + "){edges{node{id}}}"
            )
            res = await self._node(field, project, httpx_client)
            assert [e["node"]["id"] for e in res["edges"]] == expected

        # Test pagination
        first = 2
        cursors = [
            f"{_data.project_sessions[3].id}:INT:1".encode(),
            f"{_data.project_sessions[1].id}:INT:1".encode(),
        ]
        for direction, (afters, ids) in {
            "desc": ([b""] + cursors, result),
            "asc": ([b""] + cursors[::-1], result[::-1]),
        }.items():
            for i, after in enumerate(afters):
                expected = ids[i : i + first]
                field = (
                    "sessions(sort:{col:"
                    + column
                    + ",dir:"
                    + direction
                    + "},sessionFilterCondition:"
                    + _IO_CONDITION_ARG
                    + ",first:"
                    + str(first)
                    + ',after:"'
                    + base64.b64encode(after).decode()
                    + '"){edges{node{id}}}'
                )
                res = await self._node(field, project, httpx_client)
                assert [e["node"]["id"] for e in res["edges"]] == expected

    async def test_sessions_sort_start_time(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """Test sorting project sessions by start time."""
        async with db() as session:
            project = await _add_project(session, name="start-time-sort-test")

            # Create 5 sessions with different start times
            sessions = []
            base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
            time_deltas = [
                timedelta(hours=3),
                timedelta(hours=1),
                timedelta(hours=5),
                timedelta(hours=2),
                timedelta(hours=4),
            ]

            for i, delta in enumerate(time_deltas):
                start_time = base_time + delta
                end_time = start_time + timedelta(minutes=30)
                ps = await _add_project_session(session, project, start_time=start_time)
                sessions.append(ps)
                trace = await _add_trace(
                    session, project, ps, start_time=start_time, end_time=end_time
                )
                await _add_span(session, trace, start_time=start_time, end_time=end_time)

        column = "startTime"
        # Expected order desc: sessions[2] (5h), sessions[4] (4h), sessions[0] (3h), sessions[3] (2h), sessions[1] (1h)
        result_desc = [
            _gid(sessions[2]),  # 5h
            _gid(sessions[4]),  # 4h
            _gid(sessions[0]),  # 3h
            _gid(sessions[3]),  # 2h
            _gid(sessions[1]),  # 1h
        ]

        # Test descending order
        field = f"sessions(first:50,sort:{{col:{column},dir:desc}}){{edges{{node{{id}}}}}}"
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == result_desc

        # Test ascending order
        field = f"sessions(first:50,sort:{{col:{column},dir:asc}}){{edges{{node{{id}}}}}}"
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == result_desc[::-1]

        # Test pagination
        first = 2
        field = f"sessions(sort:{{col:{column},dir:desc}},first:{first}){{edges{{node{{id}}}}pageInfo{{hasNextPage}}}}"
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == result_desc[:2]
        assert res["pageInfo"]["hasNextPage"] is True

    async def test_sessions_sort_cost_total(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """Test sorting project sessions by total cost."""
        async with db() as session:
            project = await _add_project(session, name="cost-sort-test")
            model = await _add_generative_model(session, name="gpt-4", provider="openai")

            # Create 5 sessions: 4 with costs, 1 without
            sessions = []
            costs = [100.0, 50.0, 200.0, 75.0, None]

            for i, cost in enumerate(costs):
                ps = await _add_project_session(session, project)
                sessions.append(ps)
                trace = await _add_trace(session, project, ps)
                span = await _add_span(session, trace)

                # Only add span cost if cost is not None
                if cost is not None:
                    await _add_span_cost(
                        session,
                        span=span,
                        trace=trace,
                        model=model,
                        total_cost=cost,
                        total_tokens=1000,
                        prompt_cost=cost * 0.75,
                        prompt_tokens=800,
                        completion_cost=cost * 0.25,
                        completion_tokens=200,
                        span_start_time=span.start_time,
                    )

        column = "costTotal"
        # Expected order desc: 200, 100, 75, 50, 0
        result_desc = [
            _gid(sessions[2]),  # 200.0
            _gid(sessions[0]),  # 100.0
            _gid(sessions[3]),  # 75.0
            _gid(sessions[1]),  # 50.0
            _gid(sessions[4]),  # 0.0 (no cost data)
        ]

        # Test descending order
        field = f"sessions(first:50,sort:{{col:{column},dir:desc}}){{edges{{node{{id}}}}}}"
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == result_desc

        # Test ascending order: 0, 50, 75, 100, 200
        field = f"sessions(first:50,sort:{{col:{column},dir:asc}}){{edges{{node{{id}}}}}}"
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == result_desc[::-1]

        # Test pagination
        first = 2
        field = f"sessions(sort:{{col:{column},dir:desc}},first:{first}){{edges{{node{{id}}}}pageInfo{{hasNextPage}}}}"
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == result_desc[:2]
        assert res["pageInfo"]["hasNextPage"] is True

    async def test_sessions_sort_by_annotation_score(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """Test sorting project sessions by annotation score with pagination and multiple NULLs."""
        async with db() as session:
            project = await _add_project(session, name="annotation-sort-test")

            # Create 8 sessions: 5 with scores, 3 with NULL scores (interspersed)
            sessions = []
            # Scores: 0.9, NULL, 0.5, 0.7, NULL, 0.3, 0.8, NULL
            scores = [0.9, None, 0.5, 0.7, None, 0.3, 0.8, None]

            for i, score in enumerate(scores):
                ps = await _add_project_session(session, project)
                sessions.append(ps)
                trace = await _add_trace(session, project, ps)
                await _add_span(session, trace)

                annotation = models.ProjectSessionAnnotation(
                    project_session_id=ps.id,
                    name="Quality",
                    label="good" if score is None else None,
                    score=score,
                    explanation=f"Quality annotation {i}",
                    metadata_={},
                    annotator_kind="LLM",
                    source="APP",
                )
                session.add(annotation)

        # Test descending order: 0.9, 0.8, 0.7, 0.5, 0.3, NULL (desc by ID: 8,5,2)
        field = 'sessions(first:50,sort:{annoResultKey:{name:"Quality",attr:score},dir:desc}){edges{node{id}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[0]),  # 0.9
            _gid(sessions[6]),  # 0.8
            _gid(sessions[3]),  # 0.7
            _gid(sessions[2]),  # 0.5
            _gid(sessions[5]),  # 0.3
            _gid(sessions[7]),  # NULL (ID 8)
            _gid(sessions[4]),  # NULL (ID 5)
            _gid(sessions[1]),  # NULL (ID 2)
        ]

        # Test ascending order: 0.3, 0.5, 0.7, 0.8, 0.9, NULL (asc by ID: 2,5,8)
        field = 'sessions(first:50,sort:{annoResultKey:{name:"Quality",attr:score},dir:asc}){edges{node{id}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[5]),  # 0.3
            _gid(sessions[2]),  # 0.5
            _gid(sessions[3]),  # 0.7
            _gid(sessions[6]),  # 0.8
            _gid(sessions[0]),  # 0.9
            _gid(sessions[1]),  # NULL (ID 2)
            _gid(sessions[4]),  # NULL (ID 5)
            _gid(sessions[7]),  # NULL (ID 8)
        ]

        # Test pagination with desc order - get first 3, ensuring we paginate through NULLs
        first = 3
        field = f'sessions(sort:{{annoResultKey:{{name:"Quality",attr:score}},dir:desc}},first:{first}){{edges{{node{{id}}}}pageInfo{{hasNextPage}}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[0]),  # 0.9
            _gid(sessions[6]),  # 0.8
            _gid(sessions[3]),  # 0.7
        ]
        assert res["pageInfo"]["hasNextPage"] is True

        # Test pagination into NULL territory - page that includes first NULL
        first = 6
        field = f'sessions(sort:{{annoResultKey:{{name:"Quality",attr:score}},dir:asc}},first:{first}){{edges{{node{{id}}cursor}}pageInfo{{endCursor hasNextPage}}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[5]),  # 0.3
            _gid(sessions[2]),  # 0.5
            _gid(sessions[3]),  # 0.7
            _gid(sessions[6]),  # 0.8
            _gid(sessions[0]),  # 0.9
            _gid(sessions[1]),  # NULL (ID 2 - first NULL)
        ]
        assert res["pageInfo"]["hasNextPage"] is True

        # Fetch next page AFTER first NULL - should get remaining NULLs
        end_cursor = res["pageInfo"]["endCursor"]
        field = f'sessions(sort:{{annoResultKey:{{name:"Quality",attr:score}},dir:asc}},first:3,after:"{end_cursor}"){{edges{{node{{id}}}}pageInfo{{hasNextPage}}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[4]),  # NULL (ID 5)
            _gid(sessions[7]),  # NULL (ID 8)
        ]
        assert res["pageInfo"]["hasNextPage"] is False

    async def test_sessions_sort_by_annotation_label(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """Test sorting project sessions by annotation label with pagination and multiple NULLs."""
        async with db() as session:
            project = await _add_project(session, name="label-sort-test")

            # Create 8 sessions: 5 with labels, 3 with NULL labels (interspersed)
            sessions = []
            # Labels: zebra, NULL, alpha, delta, NULL, beta, charlie, NULL
            labels = ["zebra", None, "alpha", "delta", None, "beta", "charlie", None]

            for i, label in enumerate(labels):
                ps = await _add_project_session(session, project)
                sessions.append(ps)
                trace = await _add_trace(session, project, ps)
                await _add_span(session, trace)

                annotation = models.ProjectSessionAnnotation(
                    project_session_id=ps.id,
                    name="Quality",
                    label=label,
                    score=0.5 if label is None else None,
                    explanation=f"Quality annotation {i}",
                    metadata_={},
                    annotator_kind="LLM",
                    source="APP",
                )
                session.add(annotation)

        # Test descending order: zebra, delta, charlie, beta, alpha, NULL (desc by ID: 8,5,2)
        field = 'sessions(first:50,sort:{annoResultKey:{name:"Quality",attr:label},dir:desc}){edges{node{id}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[0]),  # "zebra"
            _gid(sessions[3]),  # "delta"
            _gid(sessions[6]),  # "charlie"
            _gid(sessions[5]),  # "beta"
            _gid(sessions[2]),  # "alpha"
            _gid(sessions[7]),  # NULL (ID 8)
            _gid(sessions[4]),  # NULL (ID 5)
            _gid(sessions[1]),  # NULL (ID 2)
        ]

        # Test ascending order: alpha, beta, charlie, delta, zebra, NULL (asc by ID: 2,5,8)
        field = 'sessions(first:50,sort:{annoResultKey:{name:"Quality",attr:label},dir:asc}){edges{node{id}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[2]),  # "alpha"
            _gid(sessions[5]),  # "beta"
            _gid(sessions[6]),  # "charlie"
            _gid(sessions[3]),  # "delta"
            _gid(sessions[0]),  # "zebra"
            _gid(sessions[1]),  # NULL (ID 2)
            _gid(sessions[4]),  # NULL (ID 5)
            _gid(sessions[7]),  # NULL (ID 8)
        ]

        # Test pagination with asc order - get first 3, ensuring we paginate through NULLs
        first = 3
        field = f'sessions(sort:{{annoResultKey:{{name:"Quality",attr:label}},dir:asc}},first:{first}){{edges{{node{{id}}}}pageInfo{{hasNextPage}}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[2]),  # "alpha"
            _gid(sessions[5]),  # "beta"
            _gid(sessions[6]),  # "charlie"
        ]
        assert res["pageInfo"]["hasNextPage"] is True

        # Test pagination into NULL territory - page that includes first NULL
        first = 6
        field = f'sessions(sort:{{annoResultKey:{{name:"Quality",attr:label}},dir:desc}},first:{first}){{edges{{node{{id}}cursor}}pageInfo{{endCursor hasNextPage}}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[0]),  # "zebra"
            _gid(sessions[3]),  # "delta"
            _gid(sessions[6]),  # "charlie"
            _gid(sessions[5]),  # "beta"
            _gid(sessions[2]),  # "alpha"
            _gid(sessions[7]),  # NULL (ID 8 - first NULL in desc order)
        ]
        assert res["pageInfo"]["hasNextPage"] is True

        # Fetch next page AFTER first NULL - should get remaining NULLs
        end_cursor = res["pageInfo"]["endCursor"]
        field = f'sessions(sort:{{annoResultKey:{{name:"Quality",attr:label}},dir:desc}},first:3,after:"{end_cursor}"){{edges{{node{{id}}}}pageInfo{{hasNextPage}}}}'
        res = await self._node(field, project, httpx_client)
        assert [e["node"]["id"] for e in res["edges"]] == [
            _gid(sessions[4]),  # NULL (ID 5)
            _gid(sessions[1]),  # NULL (ID 2)
        ]
        assert res["pageInfo"]["hasNextPage"] is False

    @pytest.fixture
    async def _case_insensitive_data(
        self,
        db: DbSessionFactory,
    ) -> _Data:
        """Create test data for case-insensitive filtering"""
        projects, project_sessions, traces, spans = [], [], [], []
        async with db() as session:
            projects.append(await _add_project(session))

            # Session 0: matches "\\'\"hello" and "WÖRLD'\""
            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"input": {"value": "\\'\"Hello Wörld'\""}}
            spans.append(await _add_span(session, traces[-1], attributes=attributes))

            # Session 1: matches "\\'\"hello" and "WÖRLD'\""
            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"output": {"value": "\\'\"HELLO wörld'\""}}
            spans.append(await _add_span(session, traces[-1], attributes=attributes))

            # Session 2: matches "%"
            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"input": {"value": "test%data"}}
            spans.append(await _add_span(session, traces[-1], attributes=attributes))

            # Session 3: matches "_"
            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"output": {"value": "query_pattern"}}
            spans.append(await _add_span(session, traces[-1], attributes=attributes))

            # Session 4: matches "\\'\"hello"
            project_sessions.append(await _add_project_session(session, projects[-1]))
            traces.append(await _add_trace(session, projects[-1], project_sessions[-1]))
            attributes = {"input": {"value": "\\'\"Hello 世界"}}
            spans.append(await _add_span(session, traces[-1], attributes=attributes))

        return _Data(
            spans=spans,
            traces=traces,
            project_sessions=project_sessions,
            projects=projects,
        )

    async def test_session_dsl_containment_ignores_case(
        self,
        _case_insensitive_data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """The DSL reaches every session the retired text search did: casing, non-ASCII, and
        SQL wildcard characters carried literally."""
        project = _case_insensitive_data.projects[0]
        sessions = _case_insensitive_data.project_sessions

        async def _matched(condition: str) -> set[str]:
            result = await self._node(
                f"sessions(first:50,sessionFilterCondition:{json.dumps(condition)}){{edges{{node{{id}}}}}}",
                project,
                httpx_client,
            )
            return {e["node"]["id"] for e in result["edges"]}

        # Sessions 0 and 4 spell it "Hello" on the input side; either casing finds both.
        hello_sessions = {_gid(sessions[0]), _gid(sessions[4])}
        assert await _matched("'Hello' in any_input") == hello_sessions
        assert await _matched("'hello' in any_input") == hello_sessions
        # Session 1 spells it "HELLO" on the output side.
        assert await _matched("'hello' in any_output") == {_gid(sessions[1])}
        # Non-ASCII case folding, in both directions.
        assert await _matched("'wörld' in any_input") == {_gid(sessions[0])}
        assert await _matched("'WÖRLD' in any_output") == {_gid(sessions[1])}
        # LIKE wildcards are literal text, not patterns.
        assert await _matched("'%' in any_input") == {_gid(sessions[2])}
        assert await _matched("'_' in any_output") == {_gid(sessions[3])}

    async def test_root_span_clause_paginates_by_start_time(
        self,
        _orphan_spans: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """``parent_span is None`` lists every root candidate (no parent, or a parent that was
        never received), newest first, and pages by cursor alongside a trace filter."""
        project = _orphan_spans.projects[0]
        existing_span_ids = {s.span_id for s in _orphan_spans.spans}
        roots = [
            s
            for s in _orphan_spans.spans
            if s.parent_id is None or s.parent_id not in existing_span_ids
        ]
        roots.sort(key=lambda s: (s.start_time, s.id), reverse=True)
        gids = list(map(_gid, roots))
        n = len(gids)
        first = n // 2 + 1

        cursor = ""
        for i in range(n):
            expected = gids[i : i + first]
            field = (
                "spans("
                'filterCondition:"parent_span is None",'
                'traceFilterCondition:"num_spans > 0",'
                "sort:{col:startTime,dir:desc},"
                f"first:{first},"
                f'after:"{cursor}"'
                "){edges{node{id}cursor}}"
            )
            res = await self._node(field, project, httpx_client)
            assert [e["node"]["id"] for e in res["edges"]] == expected
            cursor = res["edges"][0]["cursor"]

    async def test_parent_span_is_none_matches_orphan_aware_roots(
        self,
        _orphan_spans: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """``parent_span is None`` selects every orphan-aware root candidate: a span with no
        parent, or one whose parent id references no span in the table.
        """
        project = _orphan_spans.projects[0]

        # Orphan-aware roots computed directly from the fixture: a NULL parent, or a
        # parent_id that references no span in the table.
        existing_span_ids = {s.span_id for s in _orphan_spans.spans}
        expected = {
            _gid(s)
            for s in _orphan_spans.spans
            if s.parent_id is None or s.parent_id not in existing_span_ids
        }
        # The fixture must exercise both kinds of root, or the test proves nothing.
        assert any(s.parent_id is None for s in _orphan_spans.spans)
        assert any(
            s.parent_id is not None and s.parent_id not in existing_span_ids
            for s in _orphan_spans.spans
        )

        dsl_res = await self._node(
            'spans(filterCondition:"parent_span is None",first:100){edges{node{id}}}',
            project,
            httpx_client,
        )
        dsl_ids = {e["node"]["id"] for e in dsl_res["edges"]}
        assert dsl_ids == expected

    async def test_analyze_span_filter_condition_tracks_actual_query_scope(
        self,
        _orphan_spans: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """``analyzeSpanFilterCondition`` tells a client whether a filtered view is
        root-scoped, which is what decides between cumulative and per-span metric
        columns. Its answer has to match what the query actually returns, so this
        checks the verdict against the rows for both a scoped and an unscoped
        condition.
        """
        project = _orphan_spans.projects[0]
        user_condition = "'2' in input.value"
        root_scoped = f"parent_span is None and {user_condition}"

        async def analyze(condition: str) -> bool:
            result = await self._node(
                f'analyzeSpanFilterCondition(condition:"{condition}"){{selectsRootSpansOnly}}',
                project,
                httpx_client,
            )
            return bool(result["selectsRootSpansOnly"])

        async def span_ids(condition: str) -> set[str]:
            result = await self._node(
                f'spans(filterCondition:"{condition}",first:100){{edges{{node{{id}}}}}}',
                project,
                httpx_client,
            )
            return {e["node"]["id"] for e in result["edges"]}

        assert await analyze(user_condition) is False
        assert await analyze(root_scoped) is True

        scoped_ids = await span_ids(root_scoped)
        unscoped_ids = await span_ids(user_condition)
        # The verdict is only meaningful if the predicate actually narrowed the
        # result; a silently dropped predicate would make these equal.
        assert scoped_ids < unscoped_ids

    @pytest.fixture
    async def _time_series_data(
        self,
        db: DbSessionFactory,
    ) -> _Data:
        """Creates a dataset for testing span_count_time_series using random timestamps.

        Creates spans with random timestamps distributed across different time periods
        to test time series grouping and filtering functionality. The spans are created
        within the last day to ensure they fall within reasonable time buckets.

        Returns:
            _Data object containing:
            - projects: List of test projects
            - traces: List of test traces
            - spans: List of test spans with random timestamps
        """
        projects: list[models.Project] = []
        traces: list[models.Trace] = []
        spans: list[models.Span] = []

        async with db() as session:
            # Create a test project
            projects.append(models.Project(name=token_hex(8)))
            session.add(projects[-1])
            await session.flush()

            # Create multiple traces with spans at different times
            for _ in range(10):
                # Generate random trace start time within the test time range (2024-01-01)
                trace_start = fake.date_time_between(
                    start_date=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end_date=datetime.fromisoformat("2024-01-01T23:59:59+00:00"),
                    tzinfo=timezone.utc,
                )
                trace_start = trace_start.replace(microsecond=0)
                trace_end = trace_start + timedelta(seconds=30)

                # Create trace
                trace = models.Trace(
                    trace_id=token_hex(16),
                    project_rowid=projects[-1].id,
                    start_time=trace_start,
                    end_time=trace_end,
                )
                session.add(trace)
                await session.flush()
                traces.append(trace)

                # Create span for this trace
                span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=None,
                    name=token_hex(8),
                    span_kind="LLM",
                    start_time=trace_start,
                    end_time=trace_end,
                    attributes={},
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                spans.append(span)
            session.add_all(spans)

        return _Data(
            spans=spans,
            traces=traces,
            projects=projects,
        )

    @staticmethod
    def _count_rows(
        df: pd.DataFrame,
        field: Literal["minute", "hour", "day", "week", "month", "year"],
        utc_offset_minutes: int,
    ) -> pd.DataFrame:
        offset_tz = timezone(timedelta(minutes=utc_offset_minutes))
        t = df.loc[:, "timestamp"].dt.tz_convert(offset_tz)
        if field == "minute":
            t = t.dt.floor("min")
        elif field == "hour":
            t = t.dt.floor("h")
        elif field == "day":
            t = t.dt.floor("D")
        elif field == "week":
            t = t.dt.to_period("W").dt.start_time.dt.tz_localize(offset_tz)
        elif field == "month":
            t = t.dt.to_period("M").dt.start_time.dt.tz_localize(offset_tz)
        elif field == "year":
            t = t.dt.to_period("Y").dt.start_time.dt.tz_localize(offset_tz)
        else:
            assert_never(field)
        t = t.dt.tz_convert(timezone.utc)
        return df.groupby(t).size().reset_index(name="count")

    @pytest.mark.parametrize(
        "time_range, time_bin_config",
        [
            # === BASIC HOURLY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                None,
                id="default-hourly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T03:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="hourly-no-offset",
            ),
            # === MINUTE GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T01:30:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="minute-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=60),
                id="minute-with-positive-offset",
            ),
            # === DAILY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.DAY, utc_offset_minutes=0),
                id="daily-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.DAY, utc_offset_minutes=-480),  # PST offset
                id="daily-with-negative-offset",
            ),
            # === WEEKLY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-08T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.WEEK, utc_offset_minutes=0),
                id="weekly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-08T00:00:00+00:00"),
                ),
                TimeBinConfig(
                    scale=TimeBinScale.WEEK, utc_offset_minutes=330
                ),  # India Standard Time
                id="weekly-with-positive-offset",
            ),
            # === MONTHLY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-02-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MONTH, utc_offset_minutes=0),
                id="monthly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-03-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MONTH, utc_offset_minutes=-300),  # EST offset
                id="monthly-with-negative-offset",
            ),
            # === YEARLY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2025-01-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.YEAR, utc_offset_minutes=0),
                id="yearly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2023-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2025-01-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.YEAR, utc_offset_minutes=540),  # JST offset
                id="yearly-with-positive-offset",
            ),
            # === EDGE CASES ===
            # Empty result set (time range with no data)
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2023-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2023-01-01T01:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="empty-result-set",
            ),
            # Very narrow time range
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T12:00:01+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="narrow-time-range",
            ),
            # Limited data points
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T00:30:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="limited-data-points",
            ),
            # Boundary condition: Start equals end
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="zero-duration-range",
            ),
            # === PARTIAL TIME RANGE TESTS ===
            # Only start time specified
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                    end=None,
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="only-start-time",
            ),
            # === LARGE UTC OFFSET TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=780),  # +13 hours
                id="large-positive-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=-720),  # -12 hours
                id="large-negative-offset",
            ),
            # === BOUNDARY CONDITION TESTS ===
            # Cross-day boundary with offset
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T22:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=480),  # +8 hours
                id="cross-day-boundary",
            ),
            # Test with fractional hour offset
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T06:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=90),  # +1.5 hours
                id="fractional-hour-offset",
            ),
            # Test with leap year boundaries
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-02-28T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-03-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.DAY, utc_offset_minutes=0),
                id="leap-year-boundary",
            ),
            # Test with month boundary at different scales
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-31T22:00:00+00:00"),
                    end=datetime.fromisoformat("2024-02-01T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="month-boundary-hourly",
            ),
            # Test with daylight saving time-like offset changes
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T06:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=-480),  # PST
                id="dst-like-offset",
            ),
            # Test with extreme small time range at minute level
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:30:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T12:31:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="single-minute-range",
            ),
            # Test with year-end boundary
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-12-31T22:00:00+00:00"),
                    end=datetime.fromisoformat("2025-01-01T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="year-end-boundary",
            ),
            # Test with maximum reasonable offset (UTC+14)
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(
                    scale=TimeBinScale.HOUR, utc_offset_minutes=840
                ),  # +14 hours (Line Islands)
                id="maximum-positive-offset",
            ),
            # Test with minimum reasonable offset (UTC-12)
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(
                    scale=TimeBinScale.HOUR, utc_offset_minutes=-720
                ),  # -12 hours (Baker Island)
                id="minimum-negative-offset",
            ),
        ],
    )
    async def test_span_count_time_series(
        self,
        time_range: TimeRange,
        time_bin_config: TimeBinConfig,
        _time_series_data: _Data,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test the span_count_time_series field using pandas validation.

        This comprehensive test verifies that the SQL-based time series calculation matches
        pandas-based calculations using the same logic. It covers:

        **Time Granularities:**
        - Minute-level aggregation
        - Hourly aggregation (default)
        - Daily aggregation
        - Weekly aggregation
        - Monthly aggregation
        - Yearly aggregation

        **UTC Offset Scenarios:**
        - No offset (UTC+0)
        - Positive offsets (UTC+1, UTC+5.5, UTC+8, UTC+9, UTC+13, UTC+14)
        - Negative offsets (UTC-5, UTC-8, UTC-12)
        - Fractional hour offsets (UTC+1.5)

        **Time Range Edge Cases:**
        - Empty result sets (no data in range)
        - Very narrow time ranges (1 second, 1 minute)
        - Limited data points
        - Boundary conditions (start == end)
        - Partial range specifications (start-only, end-only)
        - No time range specified (all data)

        **Boundary Conditions:**
        - Cross-day boundaries with offsets
        - Month boundaries (including leap year)
        - Year-end boundaries
        - Leap year date boundaries

        **Real-world Timezone Examples:**
        - PST (UTC-8)
        - EST (UTC-5)
        - IST (UTC+5.5)
        - JST (UTC+9)
        - Line Islands (UTC+14)
        - Baker Island (UTC-12)

        Each test case validates both span and trace count time series.
        """
        project = _time_series_data.projects[0]

        # Calculate expected results using pandas (same logic as SQL)
        records = _time_series_data.spans
        data_df = pd.DataFrame([{"timestamp": s.start_time} for s in records]).sort_values(
            "timestamp"
        )

        # Apply time range filtering if specified
        if time_range and time_range.start:
            data_df = data_df[data_df["timestamp"] >= time_range.start]
        if time_range and time_range.end:
            data_df = data_df[data_df["timestamp"] < time_range.end]

        if data_df.empty:
            expected_summary = pd.DataFrame(columns=["timestamp", "count"])
        else:
            expected_summary = self._count_rows(
                data_df,
                field=time_bin_config.scale.value if time_bin_config else "hour",
                utc_offset_minutes=time_bin_config.utc_offset_minutes if time_bin_config else 0,
            )

        # Execute GraphQL query
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
        variables: dict[str, Any] = {"id": project_gid}

        query = """
            query($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                    ... on Project {
                        spanCountTimeSeries(timeRange: $timeRange, timeBinConfig: $timeBinConfig) {
                            data {
                                timestamp
                                totalCount
                            }
                        }
                    }
                }
            }
        """

        if time_range:
            time_range_vars = {}
            if time_range.start:
                time_range_vars["start"] = time_range.start.isoformat()
            if time_range.end:
                time_range_vars["end"] = time_range.end.isoformat()
            if time_range_vars:
                variables["timeRange"] = time_range_vars
        if time_bin_config:
            variables["timeBinConfig"] = {
                "scale": time_bin_config.scale.value.upper(),
                "utcOffsetMinutes": time_bin_config.utc_offset_minutes,
            }

        # Execute GraphQL query
        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert (data := response.data) is not None
        res = data["node"]["spanCountTimeSeries"]

        # Verify the structure of the response
        assert "data" in res
        assert isinstance(res["data"], list)

        # Convert response to DataFrame for comparison
        if not res["data"]:
            actual_summary = pd.DataFrame(columns=["timestamp", "count"])
        else:
            actual_data = []
            for data_point in res["data"]:
                timestamp = datetime.fromisoformat(data_point["timestamp"])
                if (value := data_point["totalCount"]) is not None:
                    actual_data.append({"timestamp": timestamp, "count": value})
            actual_summary = pd.DataFrame(
                actual_data,
                columns=["timestamp", "count"],
            ).sort_values("timestamp")

        # Handle empty results
        if expected_summary.empty:
            assert actual_summary.empty, "Expected empty summary for span"
            return

        actual_summary["timestamp"] = pd.to_datetime(actual_summary["timestamp"])

        # Verify SQL results match pandas calculation
        pd.testing.assert_frame_equal(actual_summary, expected_summary, check_dtype=False)

    @pytest.mark.parametrize(
        "time_range, time_bin_config",
        [
            # === BASIC HOURLY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                None,
                id="default-hourly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T03:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="hourly-no-offset",
            ),
            # === MINUTE GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T01:30:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="minute-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T01:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=60),
                id="minute-with-positive-offset",
            ),
            # === DAILY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.DAY, utc_offset_minutes=0),
                id="daily-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.DAY, utc_offset_minutes=-480),  # PST offset
                id="daily-with-negative-offset",
            ),
            # === WEEKLY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-08T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.WEEK, utc_offset_minutes=0),
                id="weekly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-08T00:00:00+00:00"),
                ),
                TimeBinConfig(
                    scale=TimeBinScale.WEEK, utc_offset_minutes=330
                ),  # India Standard Time
                id="weekly-with-positive-offset",
            ),
            # === MONTHLY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-02-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MONTH, utc_offset_minutes=0),
                id="monthly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-03-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MONTH, utc_offset_minutes=-300),  # EST offset
                id="monthly-with-negative-offset",
            ),
            # === YEARLY GRANULARITY TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2025-01-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.YEAR, utc_offset_minutes=0),
                id="yearly-no-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2023-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2025-01-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.YEAR, utc_offset_minutes=540),  # JST offset
                id="yearly-with-positive-offset",
            ),
            # === EDGE CASES ===
            # Empty result set (time range with no data)
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2023-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2023-01-01T01:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="empty-result-set",
            ),
            # Very narrow time range
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T12:00:01+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="narrow-time-range",
            ),
            # Limited data points
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T00:30:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="limited-data-points",
            ),
            # Boundary condition: Start equals end
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="zero-duration-range",
            ),
            # === PARTIAL TIME RANGE TESTS ===
            # Only start time specified
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:00:00+00:00"),
                    end=None,
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="only-start-time",
            ),
            # === LARGE UTC OFFSET TESTS ===
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=780),  # +13 hours
                id="large-positive-offset",
            ),
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=-720),  # -12 hours
                id="large-negative-offset",
            ),
            # === BOUNDARY CONDITION TESTS ===
            # Cross-day boundary with offset
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T22:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=480),  # +8 hours
                id="cross-day-boundary",
            ),
            # Test with fractional hour offset
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T06:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=90),  # +1.5 hours
                id="fractional-hour-offset",
            ),
            # Test with leap year boundaries
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-02-28T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-03-01T00:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.DAY, utc_offset_minutes=0),
                id="leap-year-boundary",
            ),
            # Test with month boundary at different scales
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-31T22:00:00+00:00"),
                    end=datetime.fromisoformat("2024-02-01T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="month-boundary-hourly",
            ),
            # Test with daylight saving time-like offset changes
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T06:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=-480),  # PST
                id="dst-like-offset",
            ),
            # Test with extreme small time range at minute level
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T12:30:00+00:00"),
                    end=datetime.fromisoformat("2024-01-01T12:31:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.MINUTE, utc_offset_minutes=0),
                id="single-minute-range",
            ),
            # Test with year-end boundary
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-12-31T22:00:00+00:00"),
                    end=datetime.fromisoformat("2025-01-01T02:00:00+00:00"),
                ),
                TimeBinConfig(scale=TimeBinScale.HOUR, utc_offset_minutes=0),
                id="year-end-boundary",
            ),
            # Test with maximum reasonable offset (UTC+14)
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(
                    scale=TimeBinScale.HOUR, utc_offset_minutes=840
                ),  # +14 hours (Line Islands)
                id="maximum-positive-offset",
            ),
            # Test with minimum reasonable offset (UTC-12)
            pytest.param(
                TimeRange(
                    start=datetime.fromisoformat("2024-01-01T00:00:00+00:00"),
                    end=datetime.fromisoformat("2024-01-02T00:00:00+00:00"),
                ),
                TimeBinConfig(
                    scale=TimeBinScale.HOUR, utc_offset_minutes=-720
                ),  # -12 hours (Baker Island)
                id="minimum-negative-offset",
            ),
        ],
    )
    async def test_trace_count_time_series(
        self,
        time_range: TimeRange,
        time_bin_config: TimeBinConfig,
        _time_series_data: _Data,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test the trace_count_time_series field using pandas validation.

        This comprehensive test verifies that the SQL-based time series calculation matches
        pandas-based calculations using the same logic. It covers:

        **Time Granularities:**
        - Minute-level aggregation
        - Hourly aggregation (default)
        - Daily aggregation
        - Weekly aggregation
        - Monthly aggregation
        - Yearly aggregation

        **UTC Offset Scenarios:**
        - No offset (UTC+0)
        - Positive offsets (UTC+1, UTC+5.5, UTC+8, UTC+9, UTC+13, UTC+14)
        - Negative offsets (UTC-5, UTC-8, UTC-12)
        - Fractional hour offsets (UTC+1.5)

        **Time Range Edge Cases:**
        - Empty result sets (no data in range)
        - Very narrow time ranges (1 second, 1 minute)
        - Limited data points
        - Boundary conditions (start == end)
        - Partial range specifications (start-only, end-only)
        - No time range specified (all data)

        **Boundary Conditions:**
        - Cross-day boundaries with offsets
        - Month boundaries (including leap year)
        - Year-end boundaries
        - Leap year date boundaries

        **Real-world Timezone Examples:**
        - PST (UTC-8)
        - EST (UTC-5)
        - IST (UTC+5.5)
        - JST (UTC+9)
        - Line Islands (UTC+14)
        - Baker Island (UTC-12)

        Each test case validates trace count time series.
        """
        project = _time_series_data.projects[0]

        # Calculate expected results using pandas (same logic as SQL)
        records = _time_series_data.traces
        data_df = pd.DataFrame([{"timestamp": t.start_time} for t in records]).sort_values(
            "timestamp"
        )

        # Apply time range filtering if specified
        if time_range and time_range.start:
            data_df = data_df[data_df["timestamp"] >= time_range.start]
        if time_range and time_range.end:
            data_df = data_df[data_df["timestamp"] < time_range.end]

        if data_df.empty:
            expected_summary = pd.DataFrame(columns=["timestamp", "count"])
        else:
            expected_summary = self._count_rows(
                data_df,
                field=time_bin_config.scale.value if time_bin_config else "hour",
                utc_offset_minutes=time_bin_config.utc_offset_minutes if time_bin_config else 0,
            )

        # Execute GraphQL query
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
        variables: dict[str, Any] = {"id": project_gid}

        query = """
            query($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                    ... on Project {
                        traceCountTimeSeries(timeRange: $timeRange, timeBinConfig: $timeBinConfig) {
                            data {
                                timestamp
                                value
                            }
                        }
                    }
                }
            }
        """

        if time_range:
            time_range_vars = {}
            if time_range.start:
                time_range_vars["start"] = time_range.start.isoformat()
            if time_range.end:
                time_range_vars["end"] = time_range.end.isoformat()
            if time_range_vars:
                variables["timeRange"] = time_range_vars
        if time_bin_config:
            variables["timeBinConfig"] = {
                "scale": time_bin_config.scale.value.upper(),
                "utcOffsetMinutes": time_bin_config.utc_offset_minutes,
            }

        # Execute GraphQL query
        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert (data := response.data) is not None
        res = data["node"]["traceCountTimeSeries"]

        # Verify the structure of the response
        assert "data" in res
        assert isinstance(res["data"], list)

        # Convert response to DataFrame for comparison
        if not res["data"]:
            actual_summary = pd.DataFrame(columns=["timestamp", "count"])
        else:
            actual_data = []
            for data_point in res["data"]:
                timestamp = datetime.fromisoformat(data_point["timestamp"])
                if (value := data_point["value"]) is not None:
                    actual_data.append({"timestamp": timestamp, "count": value})
            actual_summary = pd.DataFrame(
                actual_data,
                columns=["timestamp", "count"],
            ).sort_values("timestamp")

        # Handle empty results
        if expected_summary.empty:
            assert actual_summary.empty, "Expected empty summary for trace count time series"
            return

        actual_summary["timestamp"] = pd.to_datetime(actual_summary["timestamp"])

        # Verify SQL results match pandas calculation
        try:
            pd.testing.assert_frame_equal(actual_summary, expected_summary, check_dtype=False)
        except AssertionError as e:
            raise AssertionError("Test failed for trace count time series") from e

    @pytest.mark.parametrize(
        "expectation,condition,error_message",
        [
            (True, "span_kind == 'LLM'", None),
            (False, "span_kind == 'LLM' and ", None),
            (False, "span_kind == 'LLM' and ''", None),
            (
                False,
                "annotations['rate_limit_type'].label is True",
                "cannot compare string and boolean",
            ),
        ],
    )
    async def test_validate_span_filter_condition(
        self,
        condition: str,
        expectation: bool,
        error_message: Optional[str],
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project = models.Project(name=token_hex(8))
            session.add(project)
        query = """
            query($id: ID!, $condition: String!) {
              node(id: $id) {
                ... on Project {
                  validateSpanFilterCondition(
                    condition: $condition
                  ) {
                    isValid
                    errorMessage
                  }
                }
              }
            }
        """
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
        response = await gql_client.execute(
            query=query,
            variables={"id": project_gid, "condition": condition},
        )
        assert not response.errors
        assert (data := response.data) is not None
        result = data["node"]["validateSpanFilterCondition"]
        assert result["isValid"] == expectation
        if error_message is not None:
            assert error_message in result["errorMessage"]

    async def test_invalid_span_filter_returns_actionable_execution_error(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project = models.Project(name=token_hex(8))
            session.add(project)

        query = """
            query($id: ID!, $condition: String!) {
              node(id: $id) {
                ... on Project {
                  spans(first: 1, filterCondition: $condition) {
                    edges { node { id } }
                  }
                }
              }
            }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "id": str(GlobalID(type_name="Project", node_id=str(project.id))),
                "condition": "annotations['rate_limit_type'].label is True",
            },
        )

        assert response.errors
        assert "cannot compare string and boolean" in response.errors[0].message

    @pytest.mark.parametrize(
        "expectation,condition",
        [
            (True, "num_traces >= 5"),
            (False, "num_traces >= "),
            (False, "nonexistent_field == 1"),
        ],
    )
    async def test_validate_session_filter_condition(
        self,
        condition: str,
        expectation: bool,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project = models.Project(name=token_hex(8))
            session.add(project)
        query = """
            query($id: ID!, $condition: String!) {
              node(id: $id) {
                ... on Project {
                  validateSessionFilterCondition(condition: $condition) {
                    isValid
                    errorMessage
                  }
                }
              }
            }
        """
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
        response = await gql_client.execute(
            query=query,
            variables={"id": project_gid, "condition": condition},
        )
        assert not response.errors
        assert (data := response.data) is not None
        result = data["node"]["validateSessionFilterCondition"]
        assert result["isValid"] == expectation
        if not expectation:
            assert result["errorMessage"]

    async def test_session_filter_vocabulary(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        from phoenix.trace.dsl.session_filter import SESSION_BINDINGS

        base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            project_session = await _add_project_session(session, project, start_time=base_time)
            trace = await _add_trace(
                session,
                project,
                project_session,
                start_time=base_time,
                end_time=base_time + timedelta(seconds=10),
            )
            root_span = await _add_span(
                session,
                trace,
                attributes={
                    "custom": {"leaf": "alpha"},
                    "duplicate": {"leaf": "first"},
                    "input": {"value": "hello"},
                    "metadata": {"tenant": "acme"},
                    "user": {"id": "user-1"},
                },
                start_time=base_time,
                end_time=base_time + timedelta(seconds=10),
            )
            child_tool_span = await _add_span(
                session,
                parent_span=root_span,
                span_kind="TOOL",
                attributes={"child_only": "not cataloged"},
                start_time=base_time + timedelta(seconds=1),
                end_time=base_time + timedelta(seconds=2),
            )
            child_tool_span.name = "search"
            later_trace = await _add_trace(
                session,
                project,
                project_session,
                start_time=base_time + timedelta(minutes=1),
                end_time=base_time + timedelta(minutes=1, seconds=10),
            )
            llm_span = await _add_span(
                session,
                later_trace,
                attributes={"later_only": "not cataloged"},
                start_time=base_time + timedelta(minutes=1),
                end_time=base_time + timedelta(minutes=1, seconds=10),
            )
            llm_span.name = "llm_not_cataloged"
            second_project_session = await _add_project_session(
                session, project, start_time=base_time + timedelta(minutes=2)
            )
            second_trace = await _add_trace(
                session,
                project,
                second_project_session,
                start_time=base_time + timedelta(minutes=2),
                end_time=base_time + timedelta(minutes=2, seconds=10),
            )
            second_tool_span = await _add_span(
                session,
                second_trace,
                span_kind="TOOL",
                attributes={
                    "duplicate": {"leaf": "second"},
                    "flat": "cataloged",
                    # Whole-literal storage of the key the first session stores
                    # nested — the same OTel wire key, so one vocabulary term.
                    "custom.leaf": "whole-literal",
                },
                start_time=base_time + timedelta(minutes=2),
                end_time=base_time + timedelta(minutes=2, seconds=10),
            )
            second_tool_span.name = "lookup"
            other_project = await _add_project(session)
            other_project_session = await _add_project_session(session, other_project)
            other_trace = await _add_trace(session, other_project, other_project_session)
            other_tool_span = await _add_span(
                session,
                other_trace,
                span_kind="TOOL",
                attributes={"other_project": "not cataloged"},
            )
            other_tool_span.name = "other_tool"
            session.add(
                models.ProjectSessionAnnotation(
                    project_session_id=project_session.id,
                    name="quality",
                    label="good",
                    score=1.0,
                    explanation=None,
                    metadata_={},
                    annotator_kind="HUMAN",
                    source="APP",
                )
            )
            await session.flush()
        query = """
            query($id: ID!) {
              node(id: $id) {
                ... on Project {
                  sessionFilterVocabulary {
                    name
                    type
                    description
                    category
                    iterableName
                  }
                }
              }
            }
        """
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
        response = await gql_client.execute(query=query, variables={"id": project_gid})
        assert not response.errors
        assert (data := response.data) is not None
        terms = data["node"]["sessionFilterVocabulary"]
        # Element-field names repeat across iterables and collide with top-level ones, so the
        # top-level view keys only on unscoped terms; scoped terms are keyed by (iterable, name).
        top_level_terms = [t for t in terms if t["iterableName"] is None]
        term_names = {t["name"] for t in top_level_terms}
        terms_by_name = {term["name"]: term for term in top_level_terms}
        # Drift-proof: static session + aggregate terms are exactly the compiler's binding keys.
        static_names = {
            t["name"] for t in top_level_terms if t["name"] in SESSION_BINDINGS.binding_names
        }
        assert static_names == set(SESSION_BINDINGS.binding_names)
        assert {"any_input", "any_output"}.issubset(static_names)
        # The `in`-only IO terms are typed apart from plain strings so the UI doesn't
        # offer them as equality comparands.
        assert terms_by_name["any_input"]["type"] == "containment"
        assert terms_by_name["any_output"]["type"] == "containment"
        # Every served term carries a non-empty gloss.
        assert all(t["description"] for t in terms)
        # The turn model is an unenforced ingestion convention, so the served gloss leads
        # with the mechanic and labels the metaphor as the approximation it is.
        num_traces_term = next(t for t in terms if t["name"] == "num_traces")
        assert num_traces_term["description"].startswith("Number of traces in the session")
        assert "approximate conversation-turn count" in num_traces_term["description"]
        assert "does not enforce" in num_traces_term["description"]
        assert "earliest root span" in terms_by_name["attributes[...]"]["description"]
        assert 'attributes["user.id"]' in terms_by_name["user.id"]["description"]
        assert 'attributes["metadata.key"]' in terms_by_name['metadata["key"]']["description"]
        # Observed attributes are served in the canonical wire-key spelling,
        # regardless of how ingestion decomposed each key into nested JSON.
        observed_attribute_terms = {
            'attributes["custom.leaf"]',
            'attributes["duplicate.leaf"]',
            'attributes["flat"]',
            'attributes["input.value"]',
            'attributes["metadata.tenant"]',
            'attributes["user.id"]',
        }
        for term_name in observed_attribute_terms:
            assert terms_by_name[term_name]["type"] == "string"
            assert terms_by_name[term_name]["category"] == "attribute"
            assert "earliest root span" in terms_by_name[term_name]["description"]
        # One term per wire key: observed twice nested, and observed nested in
        # one session but whole-literal in another, both collapse.
        served_names = [term["name"] for term in terms]
        assert served_names.count('attributes["duplicate.leaf"]') == 1
        assert served_names.count('attributes["custom.leaf"]') == 1
        # The nested storage-path spelling stays an accepted compiler synonym
        # but is not served as its own term.
        assert 'attributes["custom"]["leaf"]' not in terms_by_name
        absent_attribute_terms = {
            'attributes["child_only"]',
            'attributes["later_only"]',
            'attributes["other_project"]',
        }
        assert absent_attribute_terms.isdisjoint(terms_by_name)
        # Per-project session-annotation names are folded in as fully-typed terms.
        assert 'session_annotations["quality"].score' in term_names
        assert 'session_annotations["quality"].label' in term_names
        # Span counts are session totals only — no per-tool-name terms are served.
        assert not any(name.startswith("tool_span_count[") for name in term_names)
        # The comprehension surface is served from the compiler's own catalog, so the iterables
        # and their element fields cannot drift from what actually compiles.
        iterable_terms = {t["name"]: t for t in terms if t["category"] == "iterable"}
        assert iterable_terms.keys() == set(SESSION_BINDINGS.iterables)
        assert all(
            t["type"] == "iterable" and t["iterableName"] is None for t in iterable_terms.values()
        )
        element_fields: dict[str, dict[str, str]] = {}
        for term in terms:
            if term["iterableName"] is not None:
                assert term["category"] == "element"
                element_fields.setdefault(term["iterableName"], {})[term["name"]] = term["type"]
        for iterable_name, grammar in SESSION_BINDINGS.iterables.items():
            element_bindings = grammar.element_bindings
            assert element_fields[iterable_name] == {
                **{n: "string" for n in element_bindings.string_names},
                **{n: "number" for n in element_bindings.float_names},
                **{n: "datetime" for n in element_bindings.datetime_names},
                **{n: "boolean" for n in element_bindings.boolean_names},
            }
        # A scoped name may repeat across iterables and shadow a top-level one; each is its
        # own term, distinguished only by iterableName.
        assert element_fields["spans"]["latency_ms"] == "number"
        assert element_fields["traces"]["latency_ms"] == "number"
        assert element_fields["traces"]["start_time"] == "datetime"
        assert "start_time" in term_names
        assert element_fields["span_cost_details"]["is_prompt"] == "boolean"

    async def test_session_count_shares_dsl_path_with_sessions_and_record_count(
        self,
        _data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        project = _data.projects[0]
        condition = "num_traces >= 2"
        # Only session index 2 has two traces; the rest have one.
        expected_session_gid = _gid(_data.project_sessions[2])

        sessions_result = await self._node(
            f'sessions(first:50,sessionFilterCondition:"{condition}"){{edges{{node{{id}}}}}}',
            project,
            httpx_client,
        )
        assert [e["node"]["id"] for e in sessions_result["edges"]] == [expected_session_gid]

        session_count = await self._node(
            f'sessionCount(sessionFilterCondition:"{condition}")', project, httpx_client
        )
        assert session_count == len(sessions_result["edges"]) == 1

        # A non-primary fan-out call site (record_counts) filtered by the same DSL condition:
        # session index 2 owns two spans, versus seven spans project-wide.
        assert await self._node("recordCount", project, httpx_client) == 7
        assert (
            await self._node(
                f'recordCount(sessionFilterCondition:"{condition}")', project, httpx_client
            )
            == 2
        )

    async def test_aside_statistics_follow_the_active_session_filter(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Every statistic the sessions aside renders is scoped to the filtered table's rows."""
        base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        async with db() as session:
            project = await _add_project(session, name="aside-filtered-statistics")
            expected_gids = []
            # (traces, duration, label): two traces puts a session past the filter below.
            for trace_count, duration, label in (
                (2, timedelta(seconds=10), "good"),
                (2, timedelta(seconds=20), "bad"),
                (1, timedelta(seconds=100), "good"),
            ):
                project_session = await _add_project_session(
                    session, project, start_time=base_time, end_time=base_time + duration
                )
                for _ in range(trace_count):
                    await _add_trace(session, project, project_session, start_time=base_time)
                session.add(
                    models.ProjectSessionAnnotation(
                        project_session_id=project_session.id,
                        name="quality",
                        label=label,
                        score=1.0,
                        explanation=None,
                        metadata_={},
                        annotator_kind="HUMAN",
                        source="APP",
                    )
                )
                if trace_count >= 2:
                    expected_gids.append(_gid(project_session))
            await session.flush()

        query = """
          query ($id: ID!, $condition: String!) {
            node(id: $id) {
              ... on Project {
                sessions(first: 50, sessionFilterCondition: $condition) { edges { node { id } } }
                sessionCount(sessionFilterCondition: $condition)
                averageSessionDurationMs(sessionFilterCondition: $condition)
                averageTracesPerSession(sessionFilterCondition: $condition)
                sessionDurationMsQuantile(
                  probability: 0.5, sessionFilterCondition: $condition
                )
                sessionAnnotationSummary(
                  annotationName: "quality", sessionFilterCondition: $condition
                ) { count labelFractions { label fraction } }
              }
            }
          }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "id": str(GlobalID(type_name="Project", node_id=str(project.id))),
                "condition": "num_traces >= 2",
            },
        )
        assert not response.errors
        assert (data := response.data) is not None
        aside = data["node"]
        assert sorted(e["node"]["id"] for e in aside["sessions"]["edges"]) == sorted(expected_gids)
        assert aside["sessionCount"] == 2
        assert aside["averageSessionDurationMs"] == pytest.approx(15_000)
        assert aside["averageTracesPerSession"] == pytest.approx(2.0)
        assert 10_000 <= aside["sessionDurationMsQuantile"] <= 20_000
        summary = aside["sessionAnnotationSummary"]
        assert summary["count"] == 2
        assert {lf["label"]: lf["fraction"] for lf in summary["labelFractions"]} == {
            "good": pytest.approx(0.5),
            "bad": pytest.approx(0.5),
        }

    async def test_sessions_lookup_by_exact_session_id_via_dsl(
        self,
        _data: _Data,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """`session_id == '...'` is how the DSL expresses a single-session lookup."""
        project = _data.projects[0]
        session = _data.project_sessions[0]

        async def _list_ids(condition: str) -> list[str]:
            result = await self._node(
                f"sessions(first:50,sessionFilterCondition:{json.dumps(condition)}){{edges{{node{{id}}}}}}",
                project,
                httpx_client,
            )
            return [e["node"]["id"] for e in result["edges"]]

        assert await _list_ids(f"session_id == {session.session_id!r}") == [_gid(session)]
        assert await _list_ids(f"session_id == {token_hex(16)!r}") == []

    async def test_sessions_filtered_by_annotation_return_each_session_once(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """A session carrying several annotations under one name is one row on a filtered page.

        Session annotations are unique on `(name, project_session_id, identifier)`, so the join a
        filter on `session_annotations[...]` makes can match a session more than once.
        """
        async with db() as session:
            project = await _add_project(session, name="annotation-fan-out-page")
            project_session = await _add_project_session(session, project)
            trace = await _add_trace(session, project, project_session)
            await _add_span(session, trace)
            for identifier in ("first", "second"):
                session.add(
                    models.ProjectSessionAnnotation(
                        project_session_id=project_session.id,
                        name="Quality",
                        label="good",
                        score=0.9,
                        metadata_={},
                        annotator_kind="HUMAN",
                        source="APP",
                        identifier=identifier,
                    )
                )

        condition = 'session_annotations["Quality"].score > 0.5'
        page = await self._node(
            f"sessions(first:50,sessionFilterCondition:{json.dumps(condition)}){{edges{{node{{id}}}}}}",
            project,
            httpx_client,
        )
        assert [e["node"]["id"] for e in page["edges"]] == [_gid(project_session)]

    @pytest.mark.parametrize("sort_column", ("tokenCountTotal", "costTotal"))
    async def test_sessions_sorted_page_and_count_agree_over_comprehension_condition(
        self,
        db: DbSessionFactory,
        httpx_client: httpx2.AsyncClient,
        sort_column: str,
    ) -> None:
        """The page and the count select the same sessions, though they compile differently."""
        async with db() as session:
            project = await _add_project(session, name="comprehension-page-count-agreement")
            expected = []
            for span_count in (1, 3, 4):
                project_session = await _add_project_session(session, project)
                trace = await _add_trace(session, project, project_session)
                for _ in range(span_count):
                    await _add_span(session, trace, span_kind="CHAIN")
                if span_count > 2:
                    expected.append(_gid(project_session))

        condition = "len([s for s in spans]) > 2"
        page = await self._node(
            f"sessions(first:50,sort:{{col:{sort_column},dir:desc}},"
            f"sessionFilterCondition:{json.dumps(condition)}){{edges{{node{{id}}}}}}",
            project,
            httpx_client,
        )
        count = await self._node(
            f"sessionCount(sessionFilterCondition:{json.dumps(condition)})", project, httpx_client
        )
        assert sorted(e["node"]["id"] for e in page["edges"]) == sorted(expected)
        assert count == len(expected)

    @staticmethod
    async def _validate_session_filter(
        project: models.Project,
        condition: str,
        gql_client: AsyncGraphQLClient,
    ) -> dict[str, Any]:
        query = """
            query($id: ID!, $condition: String!) {
              node(id: $id) {
                ... on Project {
                  validateSessionFilterCondition(condition: $condition) {
                    isValid
                    errorMessage
                    warnings
                  }
                }
              }
            }
        """
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
        response = await gql_client.execute(
            query=query,
            variables={"id": project_gid, "condition": condition},
        )
        assert not response.errors
        assert (data := response.data) is not None
        result: dict[str, Any] = data["node"]["validateSessionFilterCondition"]
        return result

    async def test_validate_session_filter_condition_warns_on_unknown_dynamic_names(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        """Typo'd names in string-literal subscripts compile but warn against observed names."""
        base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            project_session = await _add_project_session(session, project, start_time=base_time)
            trace = await _add_trace(
                session,
                project,
                project_session,
                start_time=base_time,
                end_time=base_time + timedelta(seconds=10),
            )
            tool_span = await _add_span(
                session,
                trace,
                span_kind="TOOL",
                start_time=base_time,
                end_time=base_time + timedelta(seconds=1),
            )
            tool_span.name = "search"
            session.add(
                models.ProjectSessionAnnotation(
                    project_session_id=project_session.id,
                    name="quality",
                    label="good",
                    score=1.0,
                    explanation=None,
                    metadata_={},
                    annotator_kind="HUMAN",
                    source="APP",
                )
            )
            await session.flush()

        # Typo'd annotation name: valid (compiles) but warns, naming the unknown + the observed set.
        result = await self._validate_session_filter(
            project, "session_annotations['typoo'].score > 0.5", gql_client
        )
        assert result["isValid"] is True
        assert result["errorMessage"] is None
        assert any(
            w.startswith("unknown annotation name 'typoo'") and "quality" in w
            for w in result["warnings"]
        )

        # An observed annotation name produces no warnings.
        result = await self._validate_session_filter(
            project,
            "session_annotations['quality'].score > 0.5 and tool_span_count > 0",
            gql_client,
        )
        assert result["isValid"] is True
        assert result["warnings"] == []

    async def test_session_filter_vocabulary_bounds_attribute_scan_to_recent_sessions(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Byte truncation preserves the newest session's root-span attribute names."""
        from phoenix.server.api.types import Project as project_module

        monkeypatch.setattr(project_module, "_VOCABULARY_ATTRIBUTE_SCAN_LIMIT", 2)
        monkeypatch.setattr(project_module, "_VOCABULARY_ATTRIBUTE_SCAN_BYTE_LIMIT", 64)
        base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            older_session = await _add_project_session(session, project, start_time=base_time)
            older_trace = await _add_trace(
                session,
                project,
                older_session,
                start_time=base_time,
                end_time=base_time + timedelta(seconds=10),
            )
            await _add_span(
                session,
                older_trace,
                attributes={"old_only": "x" * 128},
                start_time=base_time,
                end_time=base_time + timedelta(seconds=10),
            )
            newer_session = await _add_project_session(
                session, project, start_time=base_time + timedelta(minutes=5)
            )
            newer_trace = await _add_trace(
                session,
                project,
                newer_session,
                start_time=base_time + timedelta(minutes=5),
                end_time=base_time + timedelta(minutes=5, seconds=10),
            )
            await _add_span(
                session,
                newer_trace,
                attributes={"new_only": "y" * 128},
                start_time=base_time + timedelta(minutes=5),
                end_time=base_time + timedelta(minutes=5, seconds=10),
            )
            await session.flush()
        query = """
            query($id: ID!) {
              node(id: $id) {
                ... on Project {
                  sessionFilterVocabulary { name }
                }
              }
            }
        """
        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
        response = await gql_client.execute(query=query, variables={"id": project_gid})
        assert not response.errors
        assert (data := response.data) is not None
        term_names = {t["name"] for t in data["node"]["sessionFilterVocabulary"]}
        assert 'attributes["new_only"]' in term_names
        assert 'attributes["old_only"]' not in term_names


@pytest.mark.parametrize(
    "sort_col, sort_dir, expected_order",
    [
        pytest.param(
            "name",
            "asc",
            ["project1", "project2", "project3"],
            id="sort-by-name-asc",
        ),
        pytest.param(
            "name",
            "desc",
            ["project3", "project2", "project1"],
            id="sort-by-name-desc",
        ),
        pytest.param(
            "endTime",
            "asc",
            ["project1", "project2", "project3"],
            id="sort-by-end-time-asc",
        ),
        pytest.param(
            "endTime",
            "desc",
            ["project3", "project2", "project1"],
            id="sort-by-end-time-desc",
        ),
    ],
)
async def test_project_sort(
    sort_col: str,
    sort_dir: str,
    expected_order: list[str],
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """Test project sorting capabilities."""
    # Create test projects with controlled timestamps
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    projects: list[models.Project] = []
    async with db() as session:
        # Create projects first
        for i, name in enumerate(["project1", "project2", "project3"]):
            project = models.Project(
                name=name,
                created_at=base_time + timedelta(hours=i),
                updated_at=base_time + timedelta(hours=i),
            )
            session.add(project)
            await session.flush()
            projects.append(project)

        # Now create traces for each project with different end times
        # Each project will have 3 traces with different end times
        # The max end time for each project will be different and match the expected sort order
        for i, project in enumerate(projects):
            for j in range(3):
                trace = models.Trace(
                    trace_id=token_hex(16),
                    project_rowid=project.id,
                    start_time=base_time + timedelta(hours=i),
                    # The max end time for each project will be base_time + (i+1) days
                    # This ensures project1 has max end time of day 1
                    # project2 has max end time of day 2
                    # project3 has max end time of day 3
                    end_time=base_time + timedelta(days=i + 1, hours=j),
                )
                session.add(trace)
        await session.commit()

    query = """
        query ($sort: ProjectSort) {
            projects(sort: $sort) {
                edges {
                    node {
                        name
                    }
                }
            }
        }
    """

    variables = {"sort": {"col": sort_col, "dir": sort_dir}}
    response = await gql_client.execute(query=query, variables=variables)
    assert not response.errors
    assert (data := response.data) is not None
    projects = data["projects"]
    project_names = [edge["node"]["name"] for edge in projects["edges"]]  # type: ignore
    assert project_names == expected_order


@pytest.mark.parametrize(
    "filter_value, expected_names",
    [
        pytest.param(
            "project",
            ["test_project", "project_test"],
            id="filter-matches-all",
        ),
        pytest.param(
            "test",
            ["test_project", "project_test"],
            id="filter-matches-partial",
        ),
        pytest.param(
            "TEST",
            ["test_project", "project_test"],
            id="filter-case-insensitive",
        ),
        pytest.param(
            "nomatch",
            [],
            id="filter-no-matches",
        ),
    ],
)
async def test_project_filter(
    filter_value: str,
    expected_names: list[str],
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """Test project filtering capabilities."""
    # Create test projects
    async with db() as session:
        for name in ["test_project", "project_test", "other_name"]:
            project = models.Project(name=name)
            session.add(project)
        await session.commit()

    query = """
        query ($filter: ProjectFilter) {
            projects(filter: $filter) {
                edges {
                    node {
                        name
                    }
                }
            }
        }
    """

    variables = {"filter": {"col": "name", "value": filter_value}}
    response = await gql_client.execute(query=query, variables=variables)
    assert not response.errors
    assert (data := response.data) is not None
    projects = data["projects"]
    project_names = [edge["node"]["name"] for edge in projects["edges"]]
    assert sorted(project_names) == sorted(expected_names)


@pytest.mark.parametrize(
    "sort, filter_value, expected_names",
    [
        pytest.param(
            {"col": "name", "dir": "asc"},
            "test",
            ["project_test", "test_project"],
            id="filter-and-sort-asc",
        ),
        pytest.param(
            {"col": "name", "dir": "desc"},
            "test",
            ["test_project", "project_test"],
            id="filter-and-sort-desc",
        ),
    ],
)
async def test_project_filter_and_sort(
    sort: dict[str, str],
    filter_value: str,
    expected_names: list[str],
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """Test combining project filtering and sorting."""
    # Create test projects
    async with db() as session:
        for name in ["test_project", "project_test", "other_name"]:
            project = models.Project(name=name)
            session.add(project)
        await session.commit()

    query = """
        query ($sort: ProjectSort, $filter: ProjectFilter) {
            projects(sort: $sort, filter: $filter) {
                edges {
                    node {
                        name
                    }
                }
            }
        }
    """

    variables = {
        "sort": sort,
        "filter": {"col": "name", "value": filter_value},
    }
    response = await gql_client.execute(query=query, variables=variables)
    assert not response.errors
    assert (data := response.data) is not None
    projects = data["projects"]
    project_names = [edge["node"]["name"] for edge in projects["edges"]]
    assert project_names == expected_names


async def test_root_span_clause_pages_every_root_candidate(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """``spans(filterCondition: "parent_span is None")`` is how the traces table lists roots.

    Key behaviors tested:
    - Every root candidate is returned: spans with no parent, and orphans whose parent was
      never received. Child spans are not.
    - Ordering and time-range filtering are by span start time
    - Cursors page without skipping or repeating

    Test Data Setup:
    ================
    Creates 5 traces with start times at hours 1, 2, 3, 4, 5. Each trace holds two root
    candidates (a root or orphan at +10 min and a second one at +30 min); even traces also
    hold a child span under the first root.

    Trace Index | Hour | Root candidates
    ------------|------|-----------------------------------------------
    0 (even)    |  1   | root-span-1, second-root-span-1 (+ child-span-1)
    1 (odd)     |  2   | orphan-span-2, second-orphan-span-2
    2 (even)    |  3   | root-span-3, second-root-span-3 (+ child-span-3)
    3 (odd)     |  4   | orphan-span-4, second-orphan-span-4
    4 (even)    |  5   | root-span-5, second-root-span-5 (+ child-span-5)
    """
    # ========================================
    # SETUP: Create test data
    # ========================================
    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()

        # Create 5 traces with start times at hours 1, 2, 3, 4, 5
        base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
        traces = []
        spans = []

        for i in range(5):
            # Trace start times: 01:00, 02:00, 03:00, 04:00, 05:00
            trace = models.Trace(
                trace_id=token_hex(16),
                project_rowid=project.id,
                start_time=base_time + timedelta(hours=i + 1),
                end_time=base_time + timedelta(hours=i + 2),
            )
            session.add(trace)
            await session.flush()
            traces.append(trace)

            if i % 2 == 0:
                # EVEN indices (0, 2, 4) → traces at hours 1, 3, 5 → CREATE REAL ROOT SPANS
                # These spans have parent_id=None (true root spans)
                root_span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=None,  # ← This makes it a real root span
                    name=f"root-span-{i + 1}",
                    span_kind="CHAIN",
                    start_time=trace.start_time + timedelta(minutes=10),
                    end_time=trace.start_time + timedelta(minutes=20),
                    attributes={},
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                session.add(root_span)
                spans.append(root_span)

                # Also create a child span to verify only root span is returned per trace
                child_span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=root_span.span_id,  # ← Child of the root span
                    name=f"child-span-{i + 1}",
                    span_kind="CHAIN",
                    start_time=trace.start_time + timedelta(minutes=15),
                    end_time=trace.start_time + timedelta(minutes=25),
                    attributes={},
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                session.add(child_span)

                # Add a SECOND root span with later start time to test "earliest span" selection
                # This span should NOT be returned (only the earliest root span per trace)
                second_root_span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=None,  # ← Also a root span
                    name=f"second-root-span-{i + 1}",
                    span_kind="CHAIN",
                    start_time=trace.start_time + timedelta(minutes=30),  # ← Later start time
                    end_time=trace.start_time + timedelta(minutes=40),
                    attributes={},
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                session.add(second_root_span)
            else:
                # ODD indices (1, 3) → traces at hours 2, 4 → CREATE ORPHAN SPANS
                # These spans have parent_id pointing to non-existent spans (orphans)
                orphan_span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=token_hex(8),  # ← Points to non-existent span (orphan)
                    name=f"orphan-span-{i + 1}",
                    span_kind="CHAIN",
                    start_time=trace.start_time + timedelta(minutes=10),
                    end_time=trace.start_time + timedelta(minutes=20),
                    attributes={},
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                session.add(orphan_span)
                spans.append(orphan_span)

                # Add a SECOND orphan span with later start time to test "earliest span" selection
                # This span should NOT be returned (only the earliest orphan span per trace)
                second_orphan_span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=token_hex(8),  # ← Also an orphan span (different parent_id)
                    name=f"second-orphan-span-{i + 1}",
                    span_kind="CHAIN",
                    start_time=trace.start_time + timedelta(minutes=30),  # ← Later start time
                    end_time=trace.start_time + timedelta(minutes=40),
                    attributes={},
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
                session.add(second_orphan_span)

        project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

    query = """
        query ($projectId: ID!, $first: Int!, $after: String, $timeRange: TimeRange) {
            node(id: $projectId) {
                ... on Project {
                    spans(
                        filterCondition: "parent_span is None",
                        sort: {col: startTime, dir: desc},
                        first: $first,
                        after: $after,
                        timeRange: $timeRange
                    ) {
                        edges {
                            node {
                                name
                            }
                            cursor
                        }
                        pageInfo {
                            hasNextPage
                            endCursor
                        }
                    }
                }
            }
        }
    """

    async def fetch(**variables: Any) -> dict[str, Any]:
        response = await gql_client.execute(
            query=variables.pop("query", query),
            variables={"projectId": project_gid, **variables},
        )
        assert not response.errors
        assert (data := response.data) is not None
        return cast(dict[str, Any], data["node"]["spans"])

    def names(page: dict[str, Any]) -> list[str]:
        return [edge["node"]["name"] for edge in page["edges"]]

    newest_first = [
        "second-root-span-5",
        "root-span-5",
        "second-orphan-span-4",
        "orphan-span-4",
        "second-root-span-3",
        "root-span-3",
        "second-orphan-span-2",
        "orphan-span-2",
        "second-root-span-1",
        "root-span-1",
    ]

    # Bulk: every root candidate, no child spans.
    page = await fetch(first=100)
    assert names(page) == newest_first
    assert page["pageInfo"]["hasNextPage"] is False

    # Cursor pagination, three at a time, covers the same list once.
    seen: list[str] = []
    after = None
    while True:
        page = await fetch(first=3, after=after)
        seen.extend(names(page))
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    assert seen == newest_first

    # Ascending order.
    page = await fetch(first=3, query=query.replace("dir: desc", "dir: asc"))
    assert names(page) == ["root-span-1", "second-root-span-1", "orphan-span-2"]
    assert page["pageInfo"]["hasNextPage"] is True

    # Time range on span start time: [02:00, 04:00) keeps the roots of traces 2 and 3.
    page = await fetch(
        first=100,
        timeRange={
            "start": (base_time + timedelta(hours=2)).isoformat(),
            "end": (base_time + timedelta(hours=4)).isoformat(),
        },
    )
    assert names(page) == [
        "second-root-span-3",
        "root-span-3",
        "second-orphan-span-2",
        "orphan-span-2",
    ]


def _span(
    trace: models.Trace,
    start_time: datetime,
    parent_id: Optional[str] = None,
    span_kind: str = "CHAIN",
) -> models.Span:
    return models.Span(
        trace_rowid=trace.id,
        span_id=token_hex(8),
        parent_id=parent_id,
        name=token_hex(4),
        span_kind=span_kind,
        start_time=start_time,
        end_time=start_time + timedelta(seconds=1),
        attributes={},
        events=[],
        status_code="OK",
        status_message="",
        cumulative_error_count=0,
        cumulative_llm_token_count_prompt=0,
        cumulative_llm_token_count_completion=0,
    )


_SPANS_BY_START_TIME_QUERY = """
    query (
        $projectId: ID!
        $first: Int!
        $after: String
        $dir: SortDir!
        $filterCondition: String
        $traceFilterCondition: String
        $projectEvaluatorId: ID
        $timeRange: TimeRange
    ) {
        node(id: $projectId) {
            ... on Project {
                spans(
                    first: $first
                    after: $after
                    sort: {col: startTime, dir: $dir}
                    filterCondition: $filterCondition
                    traceFilterCondition: $traceFilterCondition
                    projectEvaluatorId: $projectEvaluatorId
                    timeRange: $timeRange
                ) {
                    edges {
                        node {
                            id
                        }
                    }
                    pageInfo {
                        hasNextPage
                        endCursor
                    }
                }
            }
        }
    }
"""


async def test_spans_sorted_by_start_time_page_through_the_unpaged_list(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pages of a list sorted by start time add up to what one unpaged statement returns,
    whatever the filter, time range, direction and page size. The statement is sorted by span
    start time, or, for the newest root spans with no other filter and no short time range,
    by trace start time and then span start time."""
    rng = Random(0)
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    async with db() as session:
        projects = [models.Project(name=token_hex(8)) for _ in range(3)]
        session.add_all(projects)
        await session.flush()
        traces = []
        for project in projects:
            for _ in range(25):
                trace_start_time = base_time + timedelta(minutes=rng.randrange(60))
                traces.append(
                    models.Trace(
                        trace_id=token_hex(16),
                        project_rowid=project.id,
                        start_time=trace_start_time,
                        end_time=trace_start_time + timedelta(minutes=20),
                    )
                )
        rng.shuffle(traces)
        session.add_all(traces)
        await session.flush()
        spans = []
        for trace in traces:
            root = _span(trace, trace.start_time)
            spans.append(root)
            spans.append(
                _span(
                    trace,
                    trace.start_time + timedelta(minutes=rng.randrange(4)),
                    parent_id=root.span_id,
                    span_kind="LLM",
                )
            )
            if rng.random() < 0.5:
                spans.append(
                    _span(
                        trace,
                        trace.start_time + timedelta(minutes=rng.randrange(1, 20)),
                        parent_id=rng.choice([None, token_hex(8)]),
                        span_kind=rng.choice(["CHAIN", "LLM"]),
                    )
                )
        rng.shuffle(spans)
        session.add_all(spans)
        await session.flush()
        session.add_all(
            models.SpanAnnotation(
                span_rowid=span.id,
                name="quality",
                score=rng.random(),
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
            )
            for span in spans
        )
        project_rowid = projects[0].id
    start, end = base_time + timedelta(minutes=20), base_time + timedelta(minutes=45)

    async def unpaged(
        condition: Optional[str], time_range: dict[str, datetime], by_trace: bool = False
    ) -> list[int]:
        stmt = (
            select(models.Span.id)
            .join(models.Trace)
            .where(models.Trace.project_rowid == project_rowid)
        )
        if "start" in time_range:
            stmt = stmt.where(time_range["start"] <= models.Span.start_time)
        if "end" in time_range:
            stmt = stmt.where(models.Span.start_time < time_range["end"])
        if condition:
            stmt = SpanFilter(condition=condition)(stmt)
        if by_trace:
            stmt = stmt.order_by(models.Trace.start_time.desc(), models.Trace.id.desc())
        stmt = stmt.order_by(models.Span.start_time.desc(), models.Span.id.desc())
        async with db() as session:
            return list(await session.scalars(stmt))

    async def paged(first: int, **variables: Any) -> list[int]:
        rowids: list[int] = []
        after = None
        while True:
            response = await gql_client.execute(
                query=_SPANS_BY_START_TIME_QUERY,
                variables={
                    "projectId": str(GlobalID("Project", str(project_rowid))),
                    "first": first,
                    "after": after,
                    **variables,
                },
            )
            assert not response.errors
            assert response.data is not None
            connection = response.data["node"]["spans"]
            page = [
                int(GlobalID.from_id(edge["node"]["id"]).node_id) for edge in connection["edges"]
            ]
            rowids.extend(page)
            if not connection["pageInfo"]["hasNextPage"]:
                return rowids
            assert len(page) == first
            assert len(rowids) < 1000, "the list does not end"
            after = connection["pageInfo"]["endCursor"]

    cases = product(
        [
            None,
            "span_kind == 'LLM'",
            "parent_id is None",
            "parent_span is None",
            "parent_span is None and annotations['quality'].score > 0.3",
        ],
        [{}, {"start": start}, {"start": start, "end": end}],
        [True, False],
    )
    page_sizes_and_looks = cycle(product([1, 4, 30], [(1,), (2, 20), (500, 5000)]))
    for (condition, time_range, descending), (first, looks) in zip(cases, page_sizes_and_looks):
        by_trace = (
            descending
            and condition in ("parent_id is None", "parent_span is None")
            # The range with an end is 25 minutes long.
            and "end" not in time_range
        )
        expected = await unpaged(condition, time_range, by_trace)
        if by_trace:
            assert expected != await unpaged(condition, time_range)
        monkeypatch.setattr("phoenix.server.api.types.Project._NEWEST_SPANS_LOOKS", looks)
        for first, walk in product([1, 4, 30], [1, 3, 5000]) if by_trace else [(first, 5000)]:
            monkeypatch.setattr("phoenix.server.api.types.Project._NEWEST_TRACES_WALK", walk)
            actual = await paged(
                first,
                dir="desc" if descending else "asc",
                filterCondition=condition,
                timeRange={key: value.isoformat() for key, value in time_range.items()} or None,
            )
            assert actual == (expected if descending else expected[::-1]), (
                condition,
                time_range,
                descending,
                first,
                looks,
                walk,
            )


@pytest.mark.parametrize(
    "project_name, filter_condition, falls_back",
    [
        pytest.param("busy", None, False, id="busy-project-range-only"),
        pytest.param("quiet", None, False, id="quiet-project-range-only"),
        pytest.param(
            "stale",
            "parent_span is None and span_kind == 'CHAIN'",
            True,
            id="stale-project-root-spans-of-one-kind",
        ),
    ],
)
async def test_first_page_of_newest_spans_reads_few_spans_on_postgresql(
    project_name: str,
    filter_condition: Optional[str],
    falls_back: bool,
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The first page of a project's newest spans reads a handful of span rows, not every
    span the project has in the time range, whether the project receives most of the recent
    spans or a small share of them. A list of root spans with another filter that finds none
    in its first look skips the wider look and falls back to one more statement, which reads
    that project's spans and none of the newer spans of other projects."""
    if db.dialect is not SupportedSQLDialect.POSTGRESQL:
        pytest.skip("counts the rows PostgreSQL reads")
    engine: AsyncEngine = request.getfixturevalue("postgresql_engine")
    first_look = 20
    monkeypatch.setattr("phoenix.server.api.types.Project._NEWEST_SPANS_LOOKS", (first_look, 400))
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    async with db() as session:
        projects = {name: models.Project(name=name) for name in ("busy", "quiet", "stale")}
        session.add_all(projects.values())
        await session.flush()
        traces = [
            models.Trace(
                trace_id=token_hex(16),
                project_rowid=projects["busy" if i % 4 else "quiet"].id,
                start_time=base_time + timedelta(seconds=i),
                end_time=base_time + timedelta(seconds=i + 1),
            )
            for i in range(400)
        ]
        stale_traces = [
            models.Trace(
                trace_id=token_hex(16),
                project_rowid=projects["stale"].id,
                start_time=base_time - timedelta(seconds=i + 1),
                end_time=base_time - timedelta(seconds=i),
            )
            for i in range(2)
        ]
        traces.extend(stale_traces)
        session.add_all(traces)
        await session.flush()
        for trace in traces:
            root = _span(trace, trace.start_time)
            session.add_all([root, _span(trace, trace.start_time, parent_id=root.span_id)])
        await session.flush()
        project_rowid = projects[project_name].id
    async with engine.begin() as conn:
        # Without statistics the planner expects one trace in the project, and PostgreSQL 14
        # then sorts every trace's spans instead of stopping at the page.
        await conn.exec_driver_sql("ANALYZE traces, spans")
    statements: list[tuple[str, Any]] = []
    streamed: list[bool] = []

    def capture(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        if "FROM spans" in statement:
            statements.append((statement, parameters))
            streamed.append(bool(context.execution_options.get("stream_results")))

    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        response = await gql_client.execute(
            query=_SPANS_BY_START_TIME_QUERY,
            variables={
                "projectId": str(GlobalID("Project", str(project_rowid))),
                "first": 2,
                "dir": "desc",
                "filterCondition": filter_condition,
                "timeRange": {"start": (base_time - timedelta(hours=1)).isoformat()},
            },
        )
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)
    assert not response.errors
    assert response.data is not None
    assert len(response.data["node"]["spans"]["edges"]) == 2
    assert len(statements) == (2 if falls_back else 1)
    assert ("NULLS LAST" in statements[-1][0]) is falls_back
    # PostgreSQL gives a statement read through a cursor no parallel workers.
    assert streamed[-1] is falls_back
    async with engine.connect() as conn:
        # The tables are small enough that reading them whole is the cheapest plan, which
        # hides whether a statement stops once the page is full.
        for setting in ("enable_seqscan", "enable_bitmapscan"):
            await conn.exec_driver_sql(f"SET LOCAL {setting} = off")
        # The view also counts what this connection read in transactions before this one.
        spans_read_so_far = (
            "SELECT seq_tup_read + idx_tup_fetch FROM pg_stat_xact_user_tables "
            "WHERE relname = 'spans'"
        )
        read_before = (await conn.exec_driver_sql(spans_read_so_far)).scalar_one()
        for statement, parameters in statements:
            await conn.exec_driver_sql(statement, parameters)
        spans_read = (await conn.exec_driver_sql(spans_read_so_far)).scalar_one() - read_before
    assert spans_read <= 4 * first_look + (2 * len(stale_traces) if falls_back else 0)


@pytest.mark.parametrize("filter_condition", ["parent_id is None", "parent_span is None"])
async def test_first_page_of_newest_root_spans_reads_few_spans_when_other_projects_are_newer(
    filter_condition: str,
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    request: pytest.FixtureRequest,
) -> None:
    """The first page of a project's newest root spans is found though none of the project's
    spans is among the newest spans across all projects, where a list of spans otherwise
    looks first. On PostgreSQL it reads the spans of the traces on the page, however many
    newer spans other projects have and however many older traces the project has."""
    from phoenix.server.api.types import Project as project_module

    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    first = 2
    # Two spans a trace: the other project has more newer spans than the widest look at the
    # newest spans across all projects takes in.
    newer_traces = max(project_module._NEWEST_SPANS_LOOKS) // 2 + 1
    async with db() as session:
        projects = {name: models.Project(name=name) for name in ("busy", "stale")}
        session.add_all(projects.values())
        await session.flush()
        traces = [
            models.Trace(
                trace_id=token_hex(16),
                project_rowid=projects["busy" if i >= 0 else "stale"].id,
                start_time=base_time + timedelta(seconds=i),
                end_time=base_time + timedelta(seconds=i + 1),
            )
            for i in range(-100, newer_traces)
        ]
        session.add_all(traces)
        await session.flush()
        roots = [_span(trace, trace.start_time) for trace in traces]
        session.add_all(roots)
        session.add_all(
            _span(trace, trace.start_time, parent_id=root.span_id)
            for trace, root in zip(traces, roots)
        )
        await session.flush()
        project_rowid = projects["stale"].id
        # The stale project's traces are the first hundred, oldest first.
        expected = [root.id for root in roots[99 : 99 - first : -1]]
    engine: Optional[AsyncEngine] = None
    if db.dialect is SupportedSQLDialect.POSTGRESQL:
        engine = request.getfixturevalue("postgresql_engine")
        async with engine.begin() as conn:
            await conn.exec_driver_sql("ANALYZE traces, spans")
    statements: list[tuple[str, Any]] = []

    def capture(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        if "FROM spans" in statement:
            statements.append((statement, parameters))

    if engine is not None:
        event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        response = await gql_client.execute(
            query=_SPANS_BY_START_TIME_QUERY,
            variables={
                "projectId": str(GlobalID("Project", str(project_rowid))),
                "first": first,
                "dir": "desc",
                "filterCondition": filter_condition,
                "timeRange": {"start": (base_time - timedelta(hours=1)).isoformat()},
            },
        )
    finally:
        if engine is not None:
            event.remove(engine.sync_engine, "before_cursor_execute", capture)
    assert not response.errors
    assert response.data is not None
    assert [
        int(GlobalID.from_id(edge["node"]["id"]).node_id)
        for edge in response.data["node"]["spans"]["edges"]
    ] == expected
    if engine is None:
        # The rows read are counted on PostgreSQL.
        return
    assert len(statements) == 1
    async with engine.connect() as conn:
        # The tables are small enough that reading them whole is the cheapest plan, which
        # hides whether a statement stops once the page is full.
        for setting in ("enable_seqscan", "enable_bitmapscan"):
            await conn.exec_driver_sql(f"SET LOCAL {setting} = off")
        # The view also counts what this connection read in transactions before this one.
        spans_read_so_far = (
            "SELECT seq_tup_read + idx_tup_fetch FROM pg_stat_xact_user_tables "
            "WHERE relname = 'spans'"
        )
        read_before = (await conn.exec_driver_sql(spans_read_so_far)).scalar_one()
        for statement, parameters in statements:
            await conn.exec_driver_sql(statement, parameters)
        spans_read = (await conn.exec_driver_sql(spans_read_so_far)).scalar_one() - read_before
    # PostgreSQL sorts the rows it reads in batches of at least 32, so it reads up to that
    # many traces past the page: two spans each, and the parent of one when orphans count.
    assert spans_read <= 3 * 32


async def _page_through_spans_by_start_time(
    gql_client: AsyncGraphQLClient,
    project_rowid: int,
    first: int,
    after: Optional[str] = None,
    **variables: Any,
) -> list[int]:
    rowids: list[int] = []
    while True:
        response = await gql_client.execute(
            query=_SPANS_BY_START_TIME_QUERY,
            variables={
                "projectId": str(GlobalID("Project", str(project_rowid))),
                "first": first,
                "after": after,
                "dir": "desc",
                **variables,
            },
        )
        assert not response.errors
        assert response.data is not None
        connection = response.data["node"]["spans"]
        page = [int(GlobalID.from_id(edge["node"]["id"]).node_id) for edge in connection["edges"]]
        rowids.extend(page)
        if not connection["pageInfo"]["hasNextPage"]:
            return rowids
        assert len(page) == first
        assert len(rowids) < 1000, "the list does not end"
        after = connection["pageInfo"]["endCursor"]


@pytest.mark.parametrize("filter_condition", ["parent_id is None", "parent_span is None"])
async def test_newest_root_spans_that_start_their_traces_are_listed_by_span_start_time(
    filter_condition: str,
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When every root span is the earliest span of its trace and no two traces start
    together, the newest root spans come in the order of their own start times, the order of
    every other list of spans."""
    rng = Random(0)
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    async with db() as session:
        projects = [models.Project(name=token_hex(8)) for _ in range(2)]
        session.add_all(projects)
        await session.flush()
        traces = [
            models.Trace(
                trace_id=token_hex(16),
                project_rowid=projects[i % 2].id,
                start_time=base_time + timedelta(seconds=second),
                end_time=base_time + timedelta(seconds=second + 60),
            )
            for i, second in enumerate(rng.sample(range(3600), 80))
        ]
        session.add_all(traces)
        await session.flush()
        spans = []
        for trace in traces:
            root = _span(trace, trace.start_time)
            spans.append(root)
            spans.extend(
                _span(trace, trace.start_time + timedelta(seconds=rng.randrange(60)), root.span_id)
                for _ in range(rng.randrange(3))
            )
        rng.shuffle(spans)
        session.add_all(spans)
        await session.flush()
        project_rowid = projects[0].id
        expected = list(
            await session.scalars(
                SpanFilter(condition=filter_condition)(
                    select(models.Span.id)
                    .join(models.Trace)
                    .where(models.Trace.project_rowid == project_rowid)
                ).order_by(models.Span.start_time.desc(), models.Span.id.desc())
            )
        )
    assert len(expected) == 40
    for first, walk in product([1, 7, 30], [1, 3, 5000]):
        monkeypatch.setattr("phoenix.server.api.types.Project._NEWEST_TRACES_WALK", walk)
        actual = await _page_through_spans_by_start_time(
            gql_client, project_rowid, first, filterCondition=filter_condition
        )
        assert actual == expected, (first, walk)


_ROOT_SPANS_BASE_TIME = datetime.fromisoformat("2024-01-01T00:00:00+00:00")


async def _add_traces_whose_root_spans_do_not_start_them(
    session: AsyncSession,
) -> tuple[int, dict[str, int]]:
    """Adds a project in which a root span does not always start when its trace is recorded
    as starting, and returns the project's id and each root span's id under a name that gives
    its trace and the hour it starts: a root that starts after its child (L), a trace with
    two roots (W), a trace with a root and a later span whose parent never arrived (O), a
    trace whose earliest span was deleted, which leaves the trace's start time as it was (K),
    two traces that start in the same instant (S and T), and one ordinary trace (P)."""
    project = models.Project(name=token_hex(8))
    session.add(project)
    await session.flush()

    async def add_trace(*hours: float) -> models.Trace:
        start_time = _ROOT_SPANS_BASE_TIME + timedelta(hours=min(hours))
        trace = models.Trace(
            trace_id=token_hex(16),
            project_rowid=project.id,
            start_time=start_time,
            end_time=_ROOT_SPANS_BASE_TIME + timedelta(hours=max(hours) + 1),
        )
        session.add(trace)
        await session.flush()
        return trace

    rowids: dict[str, int] = {}

    async def add_span(
        name: Optional[str], trace: models.Trace, hour: float, parent_id: Optional[str] = None
    ) -> models.Span:
        span = _span(trace, _ROOT_SPANS_BASE_TIME + timedelta(hours=hour), parent_id)
        session.add(span)
        await session.flush()
        if name:
            rowids[name] = span.id
        return span

    late_root = await add_trace(0, 5)
    root = await add_span("L5", late_root, 5)
    await add_span(None, late_root, 0, parent_id=root.span_id)
    two_roots = await add_trace(1, 10)
    await add_span("W10", two_roots, 10)
    await add_span("W1", two_roots, 1)
    with_orphan = await add_trace(2, 8)
    await add_span("O2", with_orphan, 2)
    await add_span("O8 orphan", with_orphan, 8, parent_id=token_hex(8))
    same_start, same_start_too = await add_trace(4), await add_trace(4)
    await add_span("T4", same_start_too, 4)
    await add_span("S4", same_start, 4)
    await add_span("P3", await add_trace(3), 3)
    earliest_span_deleted = await add_trace(3.5, 9)
    await add_span("K9", earliest_span_deleted, 9)
    await session.delete(await add_span(None, earliest_span_deleted, 3.5))
    await session.flush()
    return project.id, rowids


@pytest.mark.parametrize(
    "filter_condition, trace_filter_condition, of_evaluator, expected",
    [
        pytest.param(
            "parent_id is None",
            None,
            False,
            ["T4", "S4", "K9", "P3", "O2", "W10", "W1", "L5"],
            id="roots",
        ),
        pytest.param(
            "parent_span is None",
            None,
            False,
            ["T4", "S4", "K9", "P3", "O8 orphan", "O2", "W10", "W1", "L5"],
            id="roots-and-orphans",
        ),
        pytest.param(
            "parent_id is None and span_kind == 'CHAIN'",
            None,
            False,
            ["W10", "K9", "L5", "S4", "T4", "P3", "O2", "W1"],
            id="roots-with-another-clause-stay-in-span-order",
        ),
        pytest.param(
            "parent_id is None",
            "num_spans > 0",
            False,
            ["W10", "K9", "L5", "S4", "T4", "P3", "O2", "W1"],
            id="roots-with-a-trace-filter-stay-in-span-order",
        ),
        pytest.param(
            "parent_id is None",
            None,
            True,
            ["W10", "L5", "W1"],
            id="roots-of-one-evaluator-stay-in-span-order",
        ),
    ],
)
async def test_newest_root_spans_are_listed_by_trace_then_by_span(
    filter_condition: str,
    trace_filter_condition: Optional[str],
    of_evaluator: bool,
    expected: list[str],
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A newest-first list of root spans with no other filter is ordered by the recorded
    start time and the id of each span's trace, and by span start time and id within a trace.
    A root span that starts after its trace's recorded start therefore sits where the trace
    starts, a trace's root spans sit together, and of two traces that start together the one
    added later comes first. A list with any other filter is ordered by span start time and
    id alone."""
    evaluator_id = str(GlobalID("ProjectEvaluator", "1"))
    async with db() as session:
        project_rowid, rowids = await _add_traces_whose_root_spans_do_not_start_them(session)
        await session.execute(
            update(models.Span)
            .where(models.Span.id.in_([rowids[name] for name in ("W10", "L5", "W1")]))
            .values(attributes={"phoenix": {"project_evaluator_id": evaluator_id}})
        )
    for first, walk in product([1, 2, 30], [1, 2, 5000]):
        monkeypatch.setattr("phoenix.server.api.types.Project._NEWEST_TRACES_WALK", walk)
        actual = await _page_through_spans_by_start_time(
            gql_client,
            project_rowid,
            first,
            filterCondition=filter_condition,
            traceFilterCondition=trace_filter_condition,
            projectEvaluatorId=evaluator_id if of_evaluator else None,
        )
        assert actual == [rowids[name] for name in expected], (first, walk)


@pytest.mark.parametrize(
    "filter_condition, start, end, expected",
    [
        pytest.param("parent_id is None", 2, 6, ["T4", "S4", "P3", "O2", "L5"], id="roots"),
        pytest.param(
            "parent_span is None", 2, 6, ["T4", "S4", "P3", "O2", "L5"], id="roots-and-orphans"
        ),
        pytest.param(
            "parent_span is None",
            5,
            None,
            ["K9", "O8 orphan", "W10", "L5"],
            id="every-trace-starts-before-the-range",
        ),
        pytest.param(
            "parent_id is None",
            2.5,
            4.25,
            ["S4", "T4", "P3"],
            id="a-range-shorter-than-two-hours-stays-in-span-order",
        ),
        pytest.param(
            "parent_id is None",
            2.5,
            4.5,
            ["T4", "S4", "P3"],
            id="a-range-of-exactly-two-hours-is-in-trace-order",
        ),
    ],
)
async def test_newest_root_spans_in_a_time_range_are_those_that_start_in_it(
    filter_condition: str,
    start: float,
    end: Optional[float],
    expected: list[str],
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A time range keeps the root spans that start in it, as it does for any list of spans.
    One whose trace started before the range comes after those whose trace started in it, and
    one that starts after the range is left out though its trace started in it. A range
    shorter than two hours is listed in span order, as any other list of spans is, and one of
    two hours or more in trace order."""
    async with db() as session:
        project_rowid, rowids = await _add_traces_whose_root_spans_do_not_start_them(session)
    time_range = {"start": (_ROOT_SPANS_BASE_TIME + timedelta(hours=start)).isoformat()}
    if end is not None:
        time_range["end"] = (_ROOT_SPANS_BASE_TIME + timedelta(hours=end)).isoformat()
    for first, walk in product([1, 2, 30], [1, 2, 5000]):
        monkeypatch.setattr("phoenix.server.api.types.Project._NEWEST_TRACES_WALK", walk)
        actual = await _page_through_spans_by_start_time(
            gql_client, project_rowid, first, filterCondition=filter_condition, timeRange=time_range
        )
        assert actual == [rowids[name] for name in expected], (first, walk)


@pytest.mark.parametrize(
    "hours, expected",
    [
        pytest.param(
            1.5, ["second", "first"], id="in-span-order-when-it-began-under-two-hours-ago"
        ),
        pytest.param(3, ["first", "second"], id="in-trace-order-when-it-began-earlier"),
    ],
)
async def test_newest_root_spans_in_a_time_range_with_no_end_are_listed_by_how_long_it_is(
    hours: float,
    expected: list[str],
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A time range with no end runs to the present. One that began less than two hours ago is
    listed in span order, and one that began earlier in trace order."""
    started = datetime.now(timezone.utc) - timedelta(minutes=30)
    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()
        traces = [
            models.Trace(
                trace_id=token_hex(16),
                project_rowid=project.id,
                start_time=started,
                end_time=started + timedelta(seconds=1),
            )
            for _ in range(2)
        ]
        session.add_all(traces)
        await session.flush()
        rowids = {}
        # The later trace gets its root span first, so the two orders disagree.
        for name, trace in (("first", traces[1]), ("second", traces[0])):
            span = _span(trace, started)
            session.add(span)
            await session.flush()
            rowids[name] = span.id
        project_rowid = project.id
    actual = await _page_through_spans_by_start_time(
        gql_client,
        project_rowid,
        1,
        filterCondition="parent_id is None",
        timeRange={"start": (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()},
    )
    assert actual == [rowids[name] for name in expected]


async def test_newest_root_spans_in_a_short_time_range_read_nothing_from_before_it(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    request: pytest.FixtureRequest,
) -> None:
    """A short time range that holds less than a page of a project's root spans is read
    within the range: the rows read are counted in the spans the range holds, however many
    earlier traces the project has."""
    if db.dialect is not SupportedSQLDialect.POSTGRESQL:
        pytest.skip("counts the rows PostgreSQL reads")
    engine: AsyncEngine = request.getfixturevalue("postgresql_engine")
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    in_range = {"old": range(0, 400, 100), "other": range(300)}
    async with db() as session:
        projects = {name: models.Project(name=name) for name in ("old", "other")}
        session.add_all(projects.values())
        await session.flush()
        traces = [
            models.Trace(
                trace_id=token_hex(16),
                project_rowid=projects[name].id,
                start_time=base_time + timedelta(seconds=second),
                end_time=base_time + timedelta(seconds=second + 1),
            )
            for name, seconds in (("old", range(-2000, 0)), *in_range.items())
            for second in seconds
        ]
        session.add_all(traces)
        await session.flush()
        for trace in traces:
            root = _span(trace, trace.start_time)
            session.add_all([root, _span(trace, trace.start_time, parent_id=root.span_id)])
        await session.flush()
        project_rowid = projects["old"].id
    async with engine.begin() as conn:
        await conn.exec_driver_sql("ANALYZE traces, spans")
    statements: list[tuple[str, Any]] = []

    def capture(
        conn: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        if "FROM spans" in statement:
            statements.append((statement, parameters))

    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        response = await gql_client.execute(
            query=_SPANS_BY_START_TIME_QUERY,
            variables={
                "projectId": str(GlobalID("Project", str(project_rowid))),
                "first": 5,
                "dir": "desc",
                "filterCondition": "parent_id is None",
                "timeRange": {
                    "start": base_time.isoformat(),
                    "end": (base_time + timedelta(hours=1)).isoformat(),
                },
            },
        )
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)
    assert not response.errors
    assert response.data is not None
    assert len(response.data["node"]["spans"]["edges"]) == len(in_range["old"])
    async with engine.connect() as conn:
        # The tables are small enough that reading them whole is the cheapest plan, which
        # hides what a statement has to read.
        for setting in ("enable_seqscan", "enable_bitmapscan"):
            await conn.exec_driver_sql(f"SET LOCAL {setting} = off")
        # The view also counts what this connection read in transactions before this one.
        rows_read_so_far = text(
            "SELECT relname, seq_tup_read + idx_tup_fetch AS rows_read "
            "FROM pg_stat_xact_user_tables WHERE relname IN ('spans', 'traces')"
        )
        read_before = {row.relname: row.rows_read for row in await conn.execute(rows_read_so_far)}
        for statement, parameters in statements:
            await conn.exec_driver_sql(statement, parameters)
        read = {
            row.relname: row.rows_read - read_before[row.relname]
            for row in await conn.execute(rows_read_so_far)
        }
    spans_in_range = 2 * sum(len(seconds) for seconds in in_range.values())
    # Each statement reads the range's spans at most twice, and a trace for each.
    assert read["spans"] <= len(statements) * 2 * spans_in_range
    assert read["traces"] <= len(statements) * spans_in_range


async def test_newest_root_spans_of_a_trace_with_more_than_a_page_of_them_are_all_listed(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A trace with more root spans than a page holds gives each page its newest root spans
    not yet listed, and the next trace follows the last of them."""
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()
        traces = [
            models.Trace(
                trace_id=token_hex(16),
                project_rowid=project.id,
                start_time=base_time + timedelta(minutes=minute),
                end_time=base_time + timedelta(minutes=minute + 10),
            )
            for minute in (20, 10)
        ]
        session.add_all(traces)
        await session.flush()
        spans = [_span(traces[0], traces[0].start_time + timedelta(seconds=n)) for n in range(7)]
        spans.append(_span(traces[1], traces[1].start_time))
        for span in spans:
            session.add(span)
            await session.flush()
        expected = [span.id for span in reversed(spans[:7])] + [spans[7].id]
        project_rowid = project.id
    for first in (1, 2, 3, 30):
        actual = await _page_through_spans_by_start_time(
            gql_client, project_rowid, first, filterCondition="parent_id is None"
        )
        assert actual == expected, first


@pytest.mark.parametrize(
    "arrives",
    ["newer-traces", "newer-root-spans", "an-earlier-span-of-a-trace-already-read"],
)
async def test_a_page_of_newest_root_spans_never_holds_a_span_twice(
    arrives: str,
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A page that its first statement does not fill is completed by a second, which goes on
    from the last span the first found. Whatever is committed between the two, newer traces,
    with or without root spans, or a span that moves the start of a trace already read back
    past the others, no span is on the page twice, none is left out and none comes after a
    span it is newer than."""
    if db.dialect is not SupportedSQLDialect.POSTGRESQL:
        pytest.skip("commits on a second connection, which the SQLite fixture does not have")
    monkeypatch.setattr("phoenix.server.api.types.Project._NEWEST_TRACES_WALK", 3)
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")

    async def add_trace(second: int, root: bool) -> models.Span:
        async with db() as session:
            trace = models.Trace(
                trace_id=token_hex(16),
                project_rowid=project_rowid,
                start_time=base_time + timedelta(seconds=second),
                end_time=base_time + timedelta(seconds=second + 1),
            )
            session.add(trace)
            await session.flush()
            span = _span(trace, trace.start_time, parent_id=None if root else token_hex(8))
            session.add(span)
            await session.flush()
            return span

    async with db() as session:
        project = models.Project(name=token_hex(8))
        session.add(project)
        await session.flush()
        project_rowid = project.id
    # Of ten traces the newest three and the oldest have a root span, so the three traces
    # the first statement reads cannot fill a page of five.
    roots = [(await add_trace(100 - i, root=i < 3 or i == 9)) for i in range(10)]
    expected = [roots[i].id for i in (0, 1, 2, 9)]
    statements = 0
    execute = AsyncSession.execute

    async def execute_then_commit(
        self: AsyncSession, statement: Any, *args: Any, **kwargs: Any
    ) -> Any:
        nonlocal statements
        result = await execute(self, statement, *args, **kwargs)
        if "spans" in str(statement) and "traces" in str(statement):
            statements += 1
            if statements == 1 and arrives in ("newer-traces", "newer-root-spans"):
                await add_trace(200, root=arrives == "newer-root-spans")
                await add_trace(201, root=arrives == "newer-root-spans")
            elif statements == 1:
                async with db() as session:
                    await session.execute(
                        update(models.Trace)
                        .where(models.Trace.id == roots[0].trace_rowid)
                        .values(start_time=base_time)
                    )
        return result

    monkeypatch.setattr(AsyncSession, "execute", execute_then_commit)
    response = await gql_client.execute(
        query=_SPANS_BY_START_TIME_QUERY,
        variables={
            "projectId": str(GlobalID("Project", str(project_rowid))),
            "first": 5,
            "dir": "desc",
            "filterCondition": "parent_id is None",
        },
    )
    assert not response.errors
    assert response.data is not None
    assert statements == 1
    assert [
        int(GlobalID.from_id(edge["node"]["id"]).node_id)
        for edge in response.data["node"]["spans"]["edges"]
    ] == expected


@pytest.mark.parametrize(
    "moves_back, expected",
    [
        pytest.param("a0", ["a40", "b35", "b30", "c20", "d10", "a40"], id="a-trace-already-listed"),
        pytest.param("b25", ["a40", "b35", "b30", "c20", "d10"], id="the-trace-of-the-cursor"),
    ],
)
async def test_newest_root_spans_are_not_skipped_when_a_trace_start_moves_back_between_pages(
    moves_back: str,
    expected: list[str],
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A trace's start time moves back when an earlier span of it arrives. When that happens
    between two pages, the later pages still list every span after the cursor. A trace the
    list had passed is listed again where it now sorts. The trace the cursor points into goes
    on with the spans the list had not reached, and does not repeat the others."""
    base_time = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=1)
    trace_ids = {name: token_bytes(16) for name in "abcd"}

    def otlp_span(name: str, second: int, parent_span_id: bytes = b"") -> OtlpSpan:
        start = int((base_time + timedelta(seconds=second)).timestamp() * 1e9)
        return OtlpSpan(
            trace_id=trace_ids[name[0]],
            span_id=token_bytes(8),
            parent_span_id=parent_span_id,
            name=name,
            start_time_unix_nano=start,
            end_time_unix_nano=start + 1,
            attributes=[
                KeyValue(key="openinference.span.kind", value=AnyValue(string_value="CHAIN"))
            ],
        )

    roots = {name: otlp_span(name, int(name[1:])) for name in ("a40", "b35", "b30", "c20", "d10")}
    project_name = token_hex(8)
    async with db() as session:
        for root in roots.values():
            await insert_span(session, decode_otlp_span(root), project_name)
    async with db() as session:
        project_rowid = await session.scalar(
            select(models.Project.id).where(models.Project.name == project_name)
        )
        names = dict((await session.execute(select(models.Span.id, models.Span.name))).all())
    assert project_rowid is not None

    async def page(after: Optional[str]) -> tuple[list[str], Optional[str]]:
        response = await gql_client.execute(
            query=_SPANS_BY_START_TIME_QUERY,
            variables={
                "projectId": str(GlobalID("Project", str(project_rowid))),
                "first": 2,
                "after": after,
                "dir": "desc",
                "filterCondition": "parent_id is None",
            },
        )
        assert not response.errors
        assert response.data is not None
        connection = response.data["node"]["spans"]
        listed = [
            names[int(GlobalID.from_id(edge["node"]["id"]).node_id)] for edge in connection["edges"]
        ]
        page_info = connection["pageInfo"]
        return listed, page_info["endCursor"] if page_info["hasNextPage"] else None

    listed, after = await page(None)
    assert listed == ["a40", "b35"]
    root = roots["a40" if moves_back == "a0" else "b30"]
    earlier_child = otlp_span(moves_back, int(moves_back[1:]), parent_span_id=root.span_id)
    async with db() as session:
        await insert_span(session, decode_otlp_span(earlier_child), project_name)
    while after and len(listed) < 20:
        more, after = await page(after)
        listed.extend(more)
    assert listed == expected


async def test_a_cursor_continues_a_list_of_spans_in_the_order_the_list_has(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A cursor that carries a span's position alone, as every cursor of a list in span order
    does, continues a list of root spans in span order, and its pages hand out cursors of the
    same kind. A cursor of a list in trace order continues a list in span order from the span
    it points at, and a list of root spans in trace order whatever its time range."""
    async with db() as session:
        project_rowid, rowids = await _add_traces_whose_root_spans_do_not_start_them(session)
        start_time = await session.scalar(
            select(models.Span.start_time).where(models.Span.id == rowids["W10"])
        )
    by_span = ["W10", "K9", "L5", "S4", "T4", "P3", "O2", "W1"]
    in_span_order = str(
        Cursor(
            rowid=rowids["W10"],
            sort_column=CursorSortColumn(type=CursorSortColumnDataType.DATETIME, value=start_time),
        )
    )
    for first in (1, 2, 30):
        actual = await _page_through_spans_by_start_time(
            gql_client,
            project_rowid,
            first,
            after=in_span_order,
            filterCondition="parent_id is None",
        )
        assert actual == [rowids[name] for name in by_span[1:]], first
    response = await gql_client.execute(
        query=_SPANS_BY_START_TIME_QUERY,
        variables={
            "projectId": str(GlobalID("Project", str(project_rowid))),
            "first": 2,
            "dir": "desc",
            "filterCondition": "parent_id is None",
        },
    )
    assert not response.errors
    assert response.data is not None
    connection = response.data["node"]["spans"]
    assert [int(GlobalID.from_id(edge["node"]["id"]).node_id) for edge in connection["edges"]] == [
        rowids["T4"],
        rowids["S4"],
    ]
    actual = await _page_through_spans_by_start_time(
        gql_client,
        project_rowid,
        2,
        after=connection["pageInfo"]["endCursor"],
        filterCondition="parent_id is None and span_kind == 'CHAIN'",
    )
    assert actual == [rowids[name] for name in ("T4", "P3", "O2", "W1")]
    # A range shorter than two hours would begin a list in span order, but does not change
    # the order of one already begun.
    actual = await _page_through_spans_by_start_time(
        gql_client,
        project_rowid,
        2,
        after=connection["pageInfo"]["endCursor"],
        filterCondition="parent_id is None",
        timeRange={
            "start": (_ROOT_SPANS_BASE_TIME + timedelta(hours=2.5)).isoformat(),
            "end": (_ROOT_SPANS_BASE_TIME + timedelta(hours=4.25)).isoformat(),
        },
    )
    assert actual == [rowids["P3"]]


async def test_cost_summary_returns_expected_results(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session, name="span-cost-filter-test")
        session1 = await _add_project_session(session, project)
        trace1 = await _add_trace(session, project, session1)
        llm_span_costing_100_dollars = await _add_span(
            session, trace1, span_kind="LLM", attributes={"input": {"value": "llm query"}}
        )
        model = await _add_generative_model(session, "test-model")
        await _add_span_cost(session, llm_span_costing_100_dollars, trace1, model, total_cost=100.0)

        session2 = await _add_project_session(session, project, session_id="cost-session-2")
        trace2 = await _add_trace(session, project, session2)
        chain_span_costing_50_dollars = await _add_span(
            session, trace2, span_kind="CHAIN", attributes={"input": {"value": "chain query"}}
        )
        await _add_span_cost(session, chain_span_costing_50_dollars, trace2, model, total_cost=50.0)

        await session.commit()

    query = """
      query ($projectId: ID!, $filterCondition: String, $sessionFilterCondition: String) {
        node(id: $projectId) {
          ... on Project {
            costSummary(
              filterCondition: $filterCondition
              sessionFilterCondition: $sessionFilterCondition
            ) {
              total {
                cost
              }
              prompt {
                cost
              }
              completion {
                cost
              }
            }
          }
        }
      }
    """

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

    response_no_filter = await gql_client.execute(query=query, variables={"projectId": project_gid})
    assert not response_no_filter.errors
    assert response_no_filter.data is not None
    assert response_no_filter.data["node"]["costSummary"]["total"]["cost"] == 150.0

    response_llm_span_filter = await gql_client.execute(
        query=query, variables={"projectId": project_gid, "filterCondition": 'span_kind == "LLM"'}
    )
    assert not response_llm_span_filter.errors
    assert response_llm_span_filter.data is not None
    assert response_llm_span_filter.data["node"]["costSummary"]["total"]["cost"] == 100.0

    response_chain_session_filter = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'cost-session-2'",
        },
    )
    assert not response_chain_session_filter.errors
    assert response_chain_session_filter.data is not None
    assert response_chain_session_filter.data["node"]["costSummary"]["total"]["cost"] == 50.0


async def test_latency_quantile_with_filters_returns_accurate_percentiles(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session, name="latency-filter-test")
        llm_span_session = await _add_project_session(
            session, project, session_id="latency-llm-session"
        )
        start_time = datetime.now(timezone.utc).replace(microsecond=0)
        llm_span_latencies_ms = [100, 200, 300]
        for latency_ms in llm_span_latencies_ms:
            trace = await _add_trace(
                session,
                project,
                project_session=llm_span_session,
                start_time=start_time,
                end_time=start_time + timedelta(milliseconds=latency_ms),
            )
            await _add_span(
                session,
                trace,
                span_kind="LLM",
                start_time=trace.start_time,
                end_time=trace.end_time,
                attributes={"input": {"value": "llm span input"}},
            )

        chain_span_session = await _add_project_session(
            session, project, session_id="latency-chain-session"
        )
        chain_span_latencies_ms = [400, 500, 600]
        for latency_ms in chain_span_latencies_ms:
            trace = await _add_trace(
                session,
                project,
                project_session=chain_span_session,
                start_time=start_time,
                end_time=start_time + timedelta(milliseconds=latency_ms),
            )
            await _add_span(
                session,
                trace,
                span_kind="CHAIN",
                start_time=trace.start_time,
                end_time=trace.end_time,
                attributes={"input": {"value": "chain span input"}},
            )

    query = """
      query ($projectId: ID!, $filterCondition: String, $sessionFilterCondition: String) {
        project: node(id: $projectId) {
          ... on Project {
            latencyMsQuantile(
              probability: 0.5
              filterCondition: $filterCondition
              sessionFilterCondition: $sessionFilterCondition
            )
          }
        }
      }
    """

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

    response_llm_span_filter = await gql_client.execute(
        query=query, variables={"projectId": project_gid, "filterCondition": "span_kind == 'LLM'"}
    )
    assert not response_llm_span_filter.errors
    assert response_llm_span_filter.data is not None
    assert response_llm_span_filter.data["project"]["latencyMsQuantile"] == 200.0

    response_chain_span_filter = await gql_client.execute(
        query=query, variables={"projectId": project_gid, "filterCondition": "span_kind == 'CHAIN'"}
    )
    assert not response_chain_span_filter.errors
    assert response_chain_span_filter.data is not None
    assert response_chain_span_filter.data["project"]["latencyMsQuantile"] == 500.0

    response_llm_session_filter = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'latency-llm-session'",
        },
    )
    assert not response_llm_session_filter.errors
    assert response_llm_session_filter.data is not None
    assert response_llm_session_filter.data["project"]["latencyMsQuantile"] == 200.0

    response_chain_session_filter = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'latency-chain-session'",
        },
    )
    assert not response_chain_session_filter.errors
    assert response_chain_session_filter.data is not None
    assert response_chain_session_filter.data["project"]["latencyMsQuantile"] == 500.0


async def test_span_annotation_summary_with_session_filter_returns_expected_results(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session, name="annotation-session-test")
        session1 = await _add_project_session(session, project, session_id="priority-session")
        trace1 = await _add_trace(session, project, session1)
        span1 = await _add_span(session, trace1, attributes={"input": {"value": "priority task"}})
        annotation = models.SpanAnnotation(
            span_rowid=span1.id,
            name="test-annotation",
            label="important",
            score=1.0,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation)

        session2 = await _add_project_session(session, project)
        trace2 = await _add_trace(session, project, session2)
        span2 = await _add_span(session, trace2, attributes={"input": {"value": "normal task"}})
        annotation2 = models.SpanAnnotation(
            span_rowid=span2.id,
            name="test-annotation",
            label="normal",
            score=0.5,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation2)

    query = """
        query ($projectId: ID!, $sessionFilterCondition: String!) {
            node(id: $projectId) {
                ... on Project {
                    spanAnnotationSummary(annotationName: "test-annotation", sessionFilterCondition: $sessionFilterCondition) {
                        labelFractions {
                            label
                            fraction
                        }
                    }
                }
            }
        }
    """

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'priority-session'",
        },
    )

    assert not response.errors
    assert response.data is not None
    summary = response.data["node"]["spanAnnotationSummary"]
    assert summary is not None

    label_fractions = summary["labelFractions"]
    assert len(label_fractions) == 1
    assert label_fractions[0]["label"] == "important"
    assert label_fractions[0]["fraction"] == 1.0


async def test_trace_annotation_summary_with_session_filter_returns_expected_results(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session, name="annotation-session-test")
        session1 = await _add_project_session(session, project, session_id="priority-session")
        trace1 = await _add_trace(session, project, session1)
        await _add_span(session, trace1, attributes={"input": {"value": "priority task"}})
        annotation = models.TraceAnnotation(
            trace_rowid=trace1.id,
            name="test-annotation",
            label="important",
            score=1.0,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation)

        session2 = await _add_project_session(session, project)
        trace2 = await _add_trace(session, project, session2)
        await _add_span(session, trace2, attributes={"input": {"value": "normal task"}})
        annotation2 = models.TraceAnnotation(
            trace_rowid=trace2.id,
            name="test-annotation",
            label="normal",
            score=0.5,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation2)

    query = """
        query ($projectId: ID!, $sessionFilterCondition: String) {
            node(id: $projectId) {
                ... on Project {
                    traceAnnotationSummary(annotationName: "test-annotation", sessionFilterCondition: $sessionFilterCondition) {
                        labelFractions {
                            label
                            fraction
                        }
                    }
                }
            }
        }
    """

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'priority-session'",
        },
    )

    assert not response.errors
    assert response.data is not None
    summary = response.data["node"]["traceAnnotationSummary"]
    assert summary is not None

    label_fractions = summary["labelFractions"]
    assert len(label_fractions) == 1
    assert label_fractions[0]["label"] == "important"
    assert label_fractions[0]["fraction"] == 1.0


async def test_record_count_returns_expected_count(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session, name="annotation-session-test")
        session1 = await _add_project_session(session, project, session_id="priority-session")
        trace1 = await _add_trace(session, project, session1)
        await _add_span(session, trace1, attributes={"input": {"value": "priority task"}})
        annotation = models.TraceAnnotation(
            trace_rowid=trace1.id,
            name="test-annotation",
            label="important",
            score=1.0,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation)

        session2 = await _add_project_session(session, project)
        trace2 = await _add_trace(session, project, session2)
        await _add_span(session, trace2, attributes={"input": {"value": "normal task"}})
        annotation2 = models.TraceAnnotation(
            trace_rowid=trace2.id,
            name="test-annotation",
            label="normal",
            score=0.5,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation2)

    query = """
      query ($projectId: ID!, $filterCondition: String, $sessionFilterCondition: String) {
        project: node(id: $projectId) {
          ... on Project {
            recordCount(
              filterCondition: $filterCondition
              sessionFilterCondition: $sessionFilterCondition
            )
          }
        }
      }
    """

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["recordCount"] == 2

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'priority-session'",
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["recordCount"] == 1

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "filterCondition": "input.value == 'normal task'",
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["recordCount"] == 1


async def test_pagination_spans_by_annotation_score(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """Test pagination of spans sorted by annotation score.

    Creates 3 spans:
    - First span has annotation scores
    - Last two spans have annotation labels but no scores
    Tests that pagination works correctly with score-based sorting.
    """
    spans = []
    traces = []
    score = random()
    base_time = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    async with db() as session:
        project = await _add_project(session, name="annotation-score-test")

        for i in range(3):
            trace = await _add_trace(
                session,
                project,
                start_time=base_time + timedelta(minutes=i * 10),
                end_time=base_time + timedelta(minutes=i * 10 + 5),
            )
            traces.append(trace)

            span = await _add_span(
                session,
                trace=trace,
                start_time=trace.start_time,
                end_time=trace.end_time,
                span_kind="LLM",
            )
            spans.append(span)

            if i < 1:
                annotation = models.SpanAnnotation(
                    span_rowid=span.id,
                    name="Quality",
                    label=None,
                    score=score,
                    explanation=f"Quality annotation for span {i + 1}",
                    metadata_={},
                    annotator_kind="LLM",
                    source="APP",
                )
            else:
                annotation = models.SpanAnnotation(
                    span_rowid=span.id,
                    name="Quality",
                    label="good",
                    score=None,  # No score
                    explanation=f"Quality annotation for span {i + 1}",
                    metadata_={},
                    annotator_kind="LLM",
                    source="APP",
                )
            session.add(annotation)

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

    query = """
        query ($projectId: ID!, $first: Int!, $after: String, $sort: SpanSort) {
            node(id: $projectId) {
                ... on Project {
                    spans(
                        first: $first,
                        after: $after,
                        sort: $sort
                    ) {
                        edges {
                            node {
                                id
                                name
                            }
                            cursor
                        }
                        pageInfo {
                            hasNextPage
                            hasPreviousPage
                            startCursor
                            endCursor
                        }
                    }
                }
            }
        }
    """

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "first": 2,
            "sort": {"evalResultKey": {"name": "Quality", "attr": "score"}, "dir": "desc"},
        },
    )

    assert not response.errors
    assert (data := response.data) is not None

    page = data["node"]["spans"]
    edges = page["edges"]
    page_info = page["pageInfo"]

    assert len(edges) == 2
    assert edges[0]["node"]["name"] == spans[0].name
    assert edges[1]["node"]["name"] == spans[2].name
    assert page_info["hasNextPage"] is True
    assert page_info["hasPreviousPage"] is False

    start_cursor = Cursor.from_string(page_info["startCursor"])
    assert start_cursor.sort_column is not None
    assert start_cursor.sort_column.type == CursorSortColumnDataType.FLOAT
    assert start_cursor.sort_column.value == score

    end_cursor = Cursor.from_string(page_info["endCursor"])
    assert end_cursor.sort_column is not None
    assert end_cursor.sort_column.type == CursorSortColumnDataType.NULL
    assert end_cursor.sort_column.value is None

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "first": 2,
            "after": page_info["endCursor"],
            "sort": {"evalResultKey": {"name": "Quality", "attr": "score"}, "dir": "desc"},
        },
    )

    assert not response.errors
    assert (data := response.data) is not None

    page = data["node"]["spans"]
    edges = page["edges"]
    page_info = page["pageInfo"]

    assert len(edges) == 1
    assert edges[0]["node"]["name"] == spans[1].name
    assert page_info["hasNextPage"] is False

    start_cursor = Cursor.from_string(page_info["startCursor"])
    assert start_cursor.sort_column is not None
    assert start_cursor.sort_column.type == CursorSortColumnDataType.NULL
    assert start_cursor.sort_column.value is None


async def test_trace_count_returns_expected_count(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session, name="annotation-session-test")
        session1 = await _add_project_session(session, project, session_id="priority-session")
        trace1 = await _add_trace(session, project, session1)
        await _add_span(session, trace1, attributes={"input": {"value": "priority task"}})
        annotation = models.TraceAnnotation(
            trace_rowid=trace1.id,
            name="test-annotation",
            label="important",
            score=1.0,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation)

        session2 = await _add_project_session(session, project)
        trace2 = await _add_trace(session, project, session2)
        await _add_span(session, trace2, attributes={"input": {"value": "normal task"}})
        await _add_span(session, trace2, attributes={"input": {"value": "normal task"}})
        annotation2 = models.TraceAnnotation(
            trace_rowid=trace2.id,
            name="test-annotation",
            label="normal",
            score=0.5,
            explanation="Test annotation",
            metadata_={},
            annotator_kind="HUMAN",
            source="APP",
        )
        session.add(annotation2)

    query = """
      query ($projectId: ID!, $filterCondition: String, $sessionFilterCondition: String) {
        project: node(id: $projectId) {
          ... on Project {
            traceCount(
              filterCondition: $filterCondition
              sessionFilterCondition: $sessionFilterCondition
            )
          }
        }
      }
    """

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["traceCount"] == 2

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'priority-session'",
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["traceCount"] == 1

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "filterCondition": "input.value == 'normal task'",
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["traceCount"] == 1


async def test_trace_count_by_status_time_series_is_scoped_to_project_and_time_range(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    day1 = datetime(2024, 1, 2, 12, tzinfo=timezone.utc)
    day2 = datetime(2024, 1, 3, 12, tzinfo=timezone.utc)
    outside = datetime(2024, 1, 10, 12, tzinfo=timezone.utc)
    async with db() as session:
        project = await _add_project(session)
        other = await _add_project(session)
        # in range, error root span
        t = await _add_trace(session, project, start_time=day1)
        await _add_span(session, t, start_time=day1, cumulative_error_count=1)
        # in range, ok root span
        t = await _add_trace(session, project, start_time=day1)
        await _add_span(session, t, start_time=day1)
        # in range, two root spans (one error): must be counted once
        t = await _add_trace(session, project, start_time=day1)
        await _add_span(session, t, start_time=day1, cumulative_error_count=2)
        await _add_span(session, t, start_time=day1, cumulative_error_count=1)
        # in range, trace without spans counts as non-error
        await _add_trace(session, project, start_time=day2)
        # in range, error only in a child span's trace-level root is ok
        t = await _add_trace(session, project, start_time=day2)
        root = await _add_span(session, t, start_time=day2)
        await _add_span(session, parent_span=root, start_time=day2, cumulative_error_count=1)
        # out of range, error
        t = await _add_trace(session, project, start_time=outside)
        await _add_span(session, t, start_time=outside, cumulative_error_count=1)
        # other project, in range, error
        t = await _add_trace(session, other, start_time=day1)
        await _add_span(session, t, start_time=day1, cumulative_error_count=1)

    query = """
      query ($projectId: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
        project: node(id: $projectId) {
          ... on Project {
            traceCountByStatusTimeSeries(timeRange: $timeRange, timeBinConfig: $timeBinConfig) {
              data { timestamp totalCount errorCount okCount }
            }
          }
        }
      }
    """
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": str(GlobalID("Project", str(project.id))),
            "timeRange": {
                "start": datetime(2024, 1, 2, tzinfo=timezone.utc).isoformat(),
                "end": datetime(2024, 1, 4, tzinfo=timezone.utc).isoformat(),
            },
            "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
        },
    )
    assert not response.errors
    assert response.data is not None
    points = response.data["project"]["traceCountByStatusTimeSeries"]["data"]
    counts = {
        datetime.fromisoformat(p["timestamp"]): (p["totalCount"], p["errorCount"], p["okCount"])
        for p in points
    }
    assert counts == {
        datetime(2024, 1, 2, tzinfo=timezone.utc): (3, 2, 1),
        datetime(2024, 1, 3, tzinfo=timezone.utc): (2, 0, 2),
    }


async def test_session_count_returns_expected_count(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    early = datetime.fromisoformat("2021-01-01T00:00:00.000+00:00")
    late = datetime.fromisoformat("2021-06-01T00:00:00.000+00:00")
    async with db() as session:
        project = await _add_project(session, name="session-count-test")
        await _add_project_session(session, project, start_time=early)
        await _add_project_session(session, project, session_id="target-session", start_time=late)

    query = """
      query ($projectId: ID!, $timeRange: TimeRange, $sessionFilterCondition: String) {
        project: node(id: $projectId) {
          ... on Project {
            sessionCount(
              timeRange: $timeRange
              sessionFilterCondition: $sessionFilterCondition
            )
          }
        }
      }
    """

    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

    # Unfiltered: batched through the record_counts dataloader.
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["sessionCount"] == 2

    # Time-range filter still routes through the dataloader.
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "timeRange": {
                "start": late.isoformat(),
                "end": (late + timedelta(days=1)).isoformat(),
            },
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["sessionCount"] == 1

    # An expression filter leaves the dataloader path for a direct count query.
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "sessionFilterCondition": "session_id == 'target-session'",
        },
    )

    assert not response.errors
    assert response.data is not None
    assert response.data["project"]["sessionCount"] == 1


class TestAnnotationScoreTimeSeries:
    @pytest.fixture
    async def _annotation_score_data(self, db: DbSessionFactory) -> models.Project:
        """Creates a project with annotated traces and sessions in two hourly buckets.

        Hour one (01:00) has a trace with two "quality" trace annotations (scores 0.2
        and 0.4) and a session with one "satisfaction" annotation (score 0.5). Hour two
        (02:00) has a trace with "quality" (0.8) and "toxicity" (1.0) trace annotations
        and a session with one "satisfaction" annotation (score 0.9). Annotations named
        "incomplete" have null scores and must be excluded from the results.
        """
        hour_one = datetime.fromisoformat("2024-01-01T01:15:00+00:00")
        hour_two = datetime.fromisoformat("2024-01-01T02:20:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            session_one = await _add_project_session(session, project, start_time=hour_one)
            session_two = await _add_project_session(session, project, start_time=hour_two)
            trace_one = await _add_trace(session, project, session_one, start_time=hour_one)
            trace_two = await _add_trace(session, project, session_two, start_time=hour_two)

            def trace_annotation(
                trace: models.Trace,
                name: str,
                score: Optional[float],
                identifier: str = "",
            ) -> models.TraceAnnotation:
                return models.TraceAnnotation(
                    trace_rowid=trace.id,
                    name=name,
                    label=None,
                    score=score,
                    explanation=None,
                    metadata_={},
                    annotator_kind="HUMAN",
                    identifier=identifier,
                    source="APP",
                    user_id=None,
                )

            def session_annotation(
                project_session: models.ProjectSession,
                name: str,
                score: Optional[float],
            ) -> models.ProjectSessionAnnotation:
                return models.ProjectSessionAnnotation(
                    project_session_id=project_session.id,
                    name=name,
                    label=None,
                    score=score,
                    explanation=None,
                    metadata_={},
                    annotator_kind="HUMAN",
                    identifier="",
                    source="APP",
                    user_id=None,
                )

            session.add_all(
                [
                    trace_annotation(trace_one, "quality", 0.2, identifier="a"),
                    trace_annotation(trace_one, "quality", 0.4, identifier="b"),
                    trace_annotation(trace_one, "incomplete", None),
                    trace_annotation(trace_two, "quality", 0.8),
                    trace_annotation(trace_two, "toxicity", 1.0),
                    session_annotation(session_one, "satisfaction", 0.5),
                    session_annotation(session_one, "incomplete", None),
                    session_annotation(session_two, "satisfaction", 0.9),
                ]
            )
        return project

    @staticmethod
    def _variables(project: models.Project) -> dict[str, Any]:
        return {
            "id": str(GlobalID(type_name="Project", node_id=str(project.id))),
            "timeRange": {
                "start": "2024-01-01T01:00:00+00:00",
                "end": "2024-01-01T03:00:00+00:00",
            },
            "timeBinConfig": {"scale": "HOUR", "utcOffsetMinutes": 0},
        }

    @staticmethod
    def _scores_by_timestamp(
        data: list[dict[str, Any]],
    ) -> dict[datetime, dict[str, float]]:
        return {
            datetime.fromisoformat(point["timestamp"]): {
                score_with_label["label"]: score_with_label["score"]
                for score_with_label in point["scoresWithLabels"]
            }
            for point in data
            if point["scoresWithLabels"]
        }

    async def test_trace_annotation_score_time_series(
        self,
        _annotation_score_data: models.Project,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        query = """
            query($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                    ... on Project {
                        traceAnnotationScoreTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) {
                            data {
                                timestamp
                                scoresWithLabels {
                                    label
                                    score
                                }
                            }
                            names
                        }
                    }
                }
            }
        """
        response = await gql_client.execute(
            query=query, variables=self._variables(_annotation_score_data)
        )
        assert not response.errors
        assert (data := response.data) is not None
        res = data["node"]["traceAnnotationScoreTimeSeries"]
        assert res["names"] == ["quality", "toxicity"]
        assert self._scores_by_timestamp(res["data"]) == {
            datetime.fromisoformat("2024-01-01T01:00:00+00:00"): {
                "quality": pytest.approx(0.3),
            },
            datetime.fromisoformat("2024-01-01T02:00:00+00:00"): {
                "quality": pytest.approx(0.8),
                "toxicity": pytest.approx(1.0),
            },
        }

    async def test_session_annotation_score_time_series(
        self,
        _annotation_score_data: models.Project,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        query = """
            query($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                    ... on Project {
                        sessionAnnotationScoreTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) {
                            data {
                                timestamp
                                scoresWithLabels {
                                    label
                                    score
                                }
                            }
                            names
                        }
                    }
                }
            }
        """
        response = await gql_client.execute(
            query=query, variables=self._variables(_annotation_score_data)
        )
        assert not response.errors
        assert (data := response.data) is not None
        res = data["node"]["sessionAnnotationScoreTimeSeries"]
        assert res["names"] == ["satisfaction"]
        assert self._scores_by_timestamp(res["data"]) == {
            datetime.fromisoformat("2024-01-01T01:00:00+00:00"): {
                "satisfaction": pytest.approx(0.5),
            },
            datetime.fromisoformat("2024-01-01T02:00:00+00:00"): {
                "satisfaction": pytest.approx(0.9),
            },
        }


class TestAnnotationMetricsTimeSeries:
    @pytest.fixture
    async def _annotation_metrics_data(self, db: DbSessionFactory) -> models.Project:
        hour_one = datetime.fromisoformat("2024-01-01T01:15:00+00:00")
        hour_two = datetime.fromisoformat("2024-01-01T02:20:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            session_one = await _add_project_session(session, project, start_time=hour_one)
            session_two = await _add_project_session(session, project, start_time=hour_two)
            trace_one = await _add_trace(session, project, session_one, start_time=hour_one)
            trace_two = await _add_trace(session, project, session_two, start_time=hour_two)
            span_one = await _add_span(session, trace_one, start_time=hour_one)
            span_two = await _add_span(session, trace_two, start_time=hour_two)

            annotation_values = [
                ("mixed", "pass", 0.2, None),
                ("mixed", "fail", 0.4, None),
                ("mixed", None, 0.6, None),
                ("mixed", None, None, "explanation only"),
                ("empty", None, None, "explanation only"),
                ("label-only", "yes", None, None),
                ("score-only", None, 0.5, None),
            ]
            for model, parent_id_field, parent_id in (
                (models.SpanAnnotation, "span_rowid", span_one.id),
                (models.TraceAnnotation, "trace_rowid", trace_one.id),
                (
                    models.ProjectSessionAnnotation,
                    "project_session_id",
                    session_one.id,
                ),
            ):
                session.add_all(
                    [
                        model(
                            **{parent_id_field: parent_id},
                            name=name,
                            label=label,
                            score=score,
                            explanation=explanation,
                            metadata_={},
                            annotator_kind="HUMAN",
                            identifier=str(index),
                            source="APP",
                            user_id=None,
                        )
                        for index, (name, label, score, explanation) in enumerate(annotation_values)
                    ]
                )
            for model, parent_id_field, parent_id in (
                (models.SpanAnnotation, "span_rowid", span_two.id),
                (models.TraceAnnotation, "trace_rowid", trace_two.id),
                (
                    models.ProjectSessionAnnotation,
                    "project_session_id",
                    session_two.id,
                ),
            ):
                session.add(
                    model(
                        **{parent_id_field: parent_id},
                        name="mixed",
                        label="pass",
                        score=0.8,
                        explanation=None,
                        metadata_={},
                        annotator_kind="HUMAN",
                        identifier="hour-two",
                        source="APP",
                        user_id=None,
                    )
                )
        return project

    async def test_annotation_metrics_time_series_at_all_levels(
        self,
        _annotation_metrics_data: models.Project,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        query = """
            query($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                    ... on Project {
                        span: spanAnnotationMetricsTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                        trace: traceAnnotationMetricsTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                        session: sessionAnnotationMetricsTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                    }
                }
            }

            fragment metrics on AnnotationMetricsTimeSeries {
                names
                data {
                    timestamp
                    annotationSummaries {
                        name
                        count
                        scoreCount
                        labelCount
                        meanScore
                        labelFractions { label fraction }
                    }
                }
            }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "id": str(GlobalID(type_name="Project", node_id=str(_annotation_metrics_data.id))),
                "timeRange": {
                    "start": "2024-01-01T01:00:00+00:00",
                    "end": "2024-01-01T04:00:00+00:00",
                },
                "timeBinConfig": {"scale": "HOUR", "utcOffsetMinutes": 0},
            },
        )
        assert not response.errors
        assert response.data is not None
        for level in ("span", "trace", "session"):
            metrics = response.data["node"][level]
            assert metrics["names"] == ["label-only", "mixed", "score-only"]
            assert [point["timestamp"] for point in metrics["data"]] == [
                "2024-01-01T01:00:00+00:00",
                "2024-01-01T02:00:00+00:00",
                "2024-01-01T03:00:00+00:00",
            ]
            hour_one_summaries = {
                summary["name"]: summary for summary in metrics["data"][0]["annotationSummaries"]
            }
            assert hour_one_summaries["label-only"] == {
                "name": "label-only",
                "count": 1,
                "scoreCount": 0,
                "labelCount": 1,
                "meanScore": None,
                "labelFractions": [{"label": "yes", "fraction": 1.0}],
            }
            assert hour_one_summaries["score-only"] == {
                "name": "score-only",
                "count": 1,
                "scoreCount": 1,
                "labelCount": 0,
                "meanScore": pytest.approx(0.5),
                "labelFractions": [],
            }
            mixed_summary = hour_one_summaries["mixed"]
            assert mixed_summary["count"] == 3
            assert mixed_summary["scoreCount"] == 3
            assert mixed_summary["labelCount"] == 2
            assert mixed_summary["meanScore"] == pytest.approx(0.4)
            assert mixed_summary["labelFractions"] == [
                {"label": "fail", "fraction": pytest.approx(1 / 2)},
                {"label": "pass", "fraction": pytest.approx(1 / 2)},
            ]
            assert metrics["data"][2]["annotationSummaries"] == []

    async def test_annotation_metrics_time_series_filters_by_name_at_all_levels(
        self,
        _annotation_metrics_data: models.Project,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        query = """
            query(
                $id: ID!
                $annotationName: String!
                $timeRange: TimeRange!
                $timeBinConfig: TimeBinConfig
            ) {
                node(id: $id) {
                    ... on Project {
                        span: spanAnnotationMetricsTimeSeries(
                            annotationName: $annotationName
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                        trace: traceAnnotationMetricsTimeSeries(
                            annotationName: $annotationName
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                        session: sessionAnnotationMetricsTimeSeries(
                            annotationName: $annotationName
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                    }
                }
            }

            fragment metrics on AnnotationMetricsTimeSeries {
                names
                data {
                    timestamp
                    annotationSummaries {
                        name
                    }
                }
            }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "id": str(GlobalID(type_name="Project", node_id=str(_annotation_metrics_data.id))),
                "annotationName": "mixed",
                "timeRange": {
                    "start": "2024-01-01T01:00:00+00:00",
                    "end": "2024-01-01T04:00:00+00:00",
                },
                "timeBinConfig": {"scale": "HOUR", "utcOffsetMinutes": 0},
            },
        )
        assert not response.errors
        assert response.data is not None
        for level in ("span", "trace", "session"):
            metrics = response.data["node"][level]
            assert metrics["names"] == ["mixed"]
            assert [point["timestamp"] for point in metrics["data"]] == [
                "2024-01-01T01:00:00+00:00",
                "2024-01-01T02:00:00+00:00",
                "2024-01-01T03:00:00+00:00",
            ]
            assert [
                [summary["name"] for summary in point["annotationSummaries"]]
                for point in metrics["data"]
            ] == [["mixed"], ["mixed"], []]

    async def test_annotation_metrics_time_series_can_count_only_online_evaluation_results(
        self,
        _annotation_metrics_data: models.Project,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        hour_three = datetime.fromisoformat("2024-01-01T03:10:00+00:00")
        async with db() as session:
            project = await session.get(models.Project, _annotation_metrics_data.id)
            assert project is not None
            project_session = await _add_project_session(session, project, start_time=hour_three)
            trace = await _add_trace(session, project, project_session, start_time=hour_three)
            span = await _add_span(session, trace, start_time=hour_three)
            for model, parent_id_field, parent_id in (
                (models.SpanAnnotation, "span_rowid", span.id),
                (models.TraceAnnotation, "trace_rowid", trace.id),
                (models.ProjectSessionAnnotation, "project_session_id", project_session.id),
            ):
                session.add(
                    model(
                        **{parent_id_field: parent_id},
                        name="mixed",
                        label="pass",
                        score=1.0,
                        explanation=None,
                        metadata_={},
                        annotator_kind="CODE",
                        identifier=f"{ANNOTATION_IDENTIFIER_PREFIX}0123456789abcdef",
                        source="API",
                        user_id=None,
                    )
                )
        query = """
            query($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                    ... on Project {
                        span: spanAnnotationMetricsTimeSeries(
                            annotationName: "mixed"
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                            onlineEvaluationResultsOnly: true
                        ) { ...metrics }
                        trace: traceAnnotationMetricsTimeSeries(
                            annotationName: "mixed"
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                            onlineEvaluationResultsOnly: true
                        ) { ...metrics }
                        session: sessionAnnotationMetricsTimeSeries(
                            annotationName: "mixed"
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                            onlineEvaluationResultsOnly: true
                        ) { ...metrics }
                    }
                }
            }

            fragment metrics on AnnotationMetricsTimeSeries {
                data {
                    annotationSummaries { name count meanScore }
                }
            }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "id": str(GlobalID(type_name="Project", node_id=str(_annotation_metrics_data.id))),
                "timeRange": {
                    "start": "2024-01-01T01:00:00+00:00",
                    "end": "2024-01-01T04:00:00+00:00",
                },
                "timeBinConfig": {"scale": "HOUR", "utcOffsetMinutes": 0},
            },
        )
        assert not response.errors
        assert response.data is not None
        for level in ("span", "trace", "session"):
            # The human annotations in hours one and two are left out.
            assert [
                point["annotationSummaries"] for point in response.data["node"][level]["data"]
            ] == [[], [], [{"name": "mixed", "count": 1, "meanScore": pytest.approx(1.0)}]]

    async def test_annotation_metric_names_are_chartable_and_time_range_scoped(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        annotations = (
            ("before", "2024-01-01T00:59:00+00:00", 0.1, None, None),
            ("z-start", "2024-01-01T01:00:00+00:00", 0.2, None, None),
            (
                "explanation-only",
                "2024-01-01T01:15:00+00:00",
                None,
                None,
                "not chartable",
            ),
            ("a-within", "2024-01-01T01:30:00+00:00", None, "pass", None),
            ("at-end", "2024-01-01T02:00:00+00:00", 0.9, None, None),
        )
        async with db() as session:
            project = await _add_project(session)
            for name, timestamp_string, score, label, explanation in annotations:
                timestamp = datetime.fromisoformat(timestamp_string)
                project_session = await _add_project_session(session, project, start_time=timestamp)
                trace = await _add_trace(
                    session,
                    project,
                    project_session,
                    start_time=timestamp,
                )
                span = await _add_span(session, trace, start_time=timestamp)
                common_annotation_fields: dict[str, Any] = {
                    "label": label,
                    "score": score,
                    "explanation": explanation,
                    "metadata_": {},
                    "annotator_kind": "HUMAN",
                    "source": "APP",
                    "user_id": None,
                }
                session.add_all(
                    [
                        models.SpanAnnotation(
                            span_rowid=span.id,
                            name=f"span-{name}",
                            identifier=f"span-{name}",
                            **common_annotation_fields,
                        ),
                        models.TraceAnnotation(
                            trace_rowid=trace.id,
                            name=f"trace-{name}",
                            identifier=f"trace-{name}",
                            **common_annotation_fields,
                        ),
                        models.ProjectSessionAnnotation(
                            project_session_id=project_session.id,
                            name=f"session-{name}",
                            identifier=f"session-{name}",
                            **common_annotation_fields,
                        ),
                    ]
                )

            other_project = await _add_project(
                session,
                name="other-annotation-metrics-project",
            )
            other_timestamp = datetime.fromisoformat("2024-01-01T01:45:00+00:00")
            other_project_session = await _add_project_session(
                session,
                other_project,
                start_time=other_timestamp,
            )
            other_trace = await _add_trace(
                session,
                other_project,
                other_project_session,
                start_time=other_timestamp,
            )
            other_span = await _add_span(session, other_trace, start_time=other_timestamp)
            other_annotation_fields: dict[str, Any] = {
                "label": None,
                "score": 1.0,
                "explanation": None,
                "metadata_": {},
                "annotator_kind": "HUMAN",
                "source": "APP",
                "user_id": None,
            }
            session.add_all(
                [
                    models.SpanAnnotation(
                        span_rowid=other_span.id,
                        name="other-project-span",
                        identifier="other-project-span",
                        **other_annotation_fields,
                    ),
                    models.TraceAnnotation(
                        trace_rowid=other_trace.id,
                        name="other-project-trace",
                        identifier="other-project-trace",
                        **other_annotation_fields,
                    ),
                    models.ProjectSessionAnnotation(
                        project_session_id=other_project_session.id,
                        name="other-project-session",
                        identifier="other-project-session",
                        **other_annotation_fields,
                    ),
                ]
            )

        query = """
            query($id: ID!, $timeRange: TimeRange!) {
                node(id: $id) {
                    ... on Project {
                        spanAnnotationMetricNames(timeRange: $timeRange)
                        traceAnnotationMetricNames(timeRange: $timeRange)
                        sessionAnnotationMetricNames(timeRange: $timeRange)
                    }
                }
            }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "id": str(GlobalID(type_name="Project", node_id=str(project.id))),
                "timeRange": {
                    "start": "2024-01-01T01:00:00+00:00",
                    "end": "2024-01-01T02:00:00+00:00",
                },
            },
        )
        assert not response.errors
        assert response.data is not None
        assert response.data["node"] == {
            "spanAnnotationMetricNames": ["span-a-within", "span-z-start"],
            "traceAnnotationMetricNames": ["trace-a-within", "trace-z-start"],
            "sessionAnnotationMetricNames": ["session-a-within", "session-z-start"],
        }

    async def test_label_fractions_weight_entities_instead_of_annotation_rows(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        timestamp = datetime.fromisoformat("2024-01-01T01:15:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            project_sessions = [
                await _add_project_session(session, project, start_time=timestamp) for _ in range(3)
            ]
            traces = [
                await _add_trace(
                    session,
                    project,
                    project_session,
                    start_time=timestamp,
                )
                for project_session in project_sessions
            ]
            spans = [await _add_span(session, trace, start_time=timestamp) for trace in traces]

            for model, parent_id_field, parent_ids in (
                (models.SpanAnnotation, "span_rowid", [span.id for span in spans]),
                (models.TraceAnnotation, "trace_rowid", [trace.id for trace in traces]),
                (
                    models.ProjectSessionAnnotation,
                    "project_session_id",
                    [project_session.id for project_session in project_sessions],
                ),
            ):
                for index, (parent_id, label, score) in enumerate(
                    zip(
                        parent_ids,
                        ("pass", "fail", None),
                        (0.2, 0.4, 0.6),
                    )
                ):
                    session.add(
                        model(
                            **{parent_id_field: parent_id},
                            name="coverage",
                            label=label,
                            score=score,
                            explanation=None,
                            metadata_={},
                            annotator_kind="HUMAN",
                            identifier=f"entity-{index}",
                            source="APP",
                            user_id=None,
                        )
                    )
                session.add_all(
                    [
                        model(
                            **{parent_id_field: parent_ids[0]},
                            name="coverage",
                            label="pass",
                            score=None,
                            explanation=None,
                            metadata_={},
                            annotator_kind="HUMAN",
                            identifier=f"repeat-{index}",
                            source="APP",
                            user_id=None,
                        )
                        for index in range(9)
                    ]
                )

        query = """
            query($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                    ... on Project {
                        span: spanAnnotationMetricsTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                        trace: traceAnnotationMetricsTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                        session: sessionAnnotationMetricsTimeSeries(
                            timeRange: $timeRange
                            timeBinConfig: $timeBinConfig
                        ) { ...metrics }
                    }
                }
            }

            fragment metrics on AnnotationMetricsTimeSeries {
                data {
                    annotationSummaries {
                        name
                        count
                        scoreCount
                        labelCount
                        meanScore
                        labelFractions { label fraction }
                    }
                }
            }
        """
        response = await gql_client.execute(
            query=query,
            variables={
                "id": str(GlobalID(type_name="Project", node_id=str(project.id))),
                "timeRange": {
                    "start": "2024-01-01T01:00:00+00:00",
                    "end": "2024-01-01T02:00:00+00:00",
                },
                "timeBinConfig": {"scale": "HOUR", "utcOffsetMinutes": 0},
            },
        )

        assert not response.errors
        assert response.data is not None
        for level in ("span", "trace", "session"):
            summary = response.data["node"][level]["data"][0]["annotationSummaries"][0]
            assert summary == {
                "name": "coverage",
                "count": 12,
                "scoreCount": 3,
                "labelCount": 11,
                "meanScore": pytest.approx(0.4),
                "labelFractions": [
                    {"label": "fail", "fraction": pytest.approx(1 / 3)},
                    {"label": "pass", "fraction": pytest.approx(1 / 3)},
                ],
            }

    async def test_each_time_bin_returns_its_observed_labels(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        hour_one = datetime.fromisoformat("2024-01-01T01:15:00+00:00")
        hour_two = datetime.fromisoformat("2024-01-01T02:15:00+00:00")
        hour_three = datetime.fromisoformat("2024-01-01T03:15:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            project_session_one = await _add_project_session(session, project, start_time=hour_one)
            project_session_two = await _add_project_session(session, project, start_time=hour_two)
            project_session_three = await _add_project_session(
                session, project, start_time=hour_three
            )
            trace_one = await _add_trace(session, project, project_session_one, start_time=hour_one)
            trace_two = await _add_trace(session, project, project_session_two, start_time=hour_two)
            trace_three = await _add_trace(
                session, project, project_session_three, start_time=hour_three
            )
            labels_by_trace = (
                (trace_one, ["pass", "pass", "pass", "fail"]),
                (trace_two, ["pass", "review"]),
            )
            for trace, labels in labels_by_trace:
                session.add_all(
                    [
                        models.TraceAnnotation(
                            trace_rowid=trace.id,
                            name="quality",
                            label=label,
                            score=None,
                            explanation=None,
                            metadata_={},
                            annotator_kind="CODE",
                            identifier=str(index),
                            source="APP",
                            user_id=None,
                        )
                        for index, label in enumerate(labels)
                    ]
                )
            session.add(
                models.TraceAnnotation(
                    trace_rowid=trace_three.id,
                    name="quality",
                    label=None,
                    score=0.9,
                    explanation=None,
                    metadata_={},
                    annotator_kind="CODE",
                    identifier="score-only-tail",
                    source="APP",
                    user_id=None,
                )
            )

        query = """
          query ($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
            node(id: $id) {
              ... on Project {
                traceAnnotationMetricsTimeSeries(
                  timeRange: $timeRange
                  timeBinConfig: $timeBinConfig
                ) {
                  data {
                    annotationSummaries {
                      name
                      count
                      scoreCount
                      labelCount
                      labelFractions { label fraction }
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
                "id": str(GlobalID("Project", str(project.id))),
                "timeRange": {
                    "start": "2024-01-01T01:00:00+00:00",
                    "end": "2024-01-01T04:00:00+00:00",
                },
                "timeBinConfig": {"scale": "HOUR", "utcOffsetMinutes": 0},
            },
        )

        assert not response.errors
        assert response.data is not None
        data = response.data["node"]["traceAnnotationMetricsTimeSeries"]["data"]
        first_summary = data[0]["annotationSummaries"][0]
        second_summary = data[1]["annotationSummaries"][0]
        third_summary = data[2]["annotationSummaries"][0]
        assert first_summary["count"] == first_summary["labelCount"] == 4
        assert second_summary["count"] == second_summary["labelCount"] == 2
        assert [item["label"] for item in first_summary["labelFractions"]] == ["fail", "pass"]
        assert [item["label"] for item in second_summary["labelFractions"]] == [
            "pass",
            "review",
        ]
        assert sum(item["fraction"] for item in first_summary["labelFractions"]) == pytest.approx(1)
        assert sum(item["fraction"] for item in second_summary["labelFractions"]) == pytest.approx(
            1
        )
        assert third_summary["scoreCount"] == 1
        assert third_summary["labelFractions"] == []

    async def test_multi_unit_bins_summarize_entities_per_bin(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        # Two passing spans at 10:01 and one failing span at 10:03 share the 10:00
        # bin. Summarizing per entity gives pass 2/3 and a mean score of 0.6;
        # merging the 10:01 and 10:03 minute bins would give 1/2 and 0.45.
        annotated_spans = (
            ("2024-01-01T10:01:00+00:00", "pass", 1.0),
            ("2024-01-01T10:01:30+00:00", "pass", 0.8),
            ("2024-01-01T10:03:00+00:00", "fail", 0.0),
            ("2024-01-01T10:12:00+00:00", "fail", 0.2),
        )
        async with db() as session:
            project = await _add_project(session)
            for index, (start_time, label, score) in enumerate(annotated_spans):
                timestamp = datetime.fromisoformat(start_time)
                trace = await _add_trace(session, project, start_time=timestamp)
                span = await _add_span(session, trace, start_time=timestamp)
                session.add(
                    models.SpanAnnotation(
                        span_rowid=span.id,
                        name="quality",
                        label=label,
                        score=score,
                        explanation=None,
                        metadata_={},
                        annotator_kind="CODE",
                        identifier=str(index),
                        source="APP",
                        user_id=None,
                    )
                )

        query = """
          query ($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
            node(id: $id) {
              ... on Project {
                spanAnnotationMetricsTimeSeries(
                  timeRange: $timeRange
                  timeBinConfig: $timeBinConfig
                ) {
                  data {
                    timestamp
                    annotationSummaries {
                      name
                      count
                      meanScore
                      labelFractions { label fraction }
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
                "id": str(GlobalID("Project", str(project.id))),
                "timeRange": {
                    "start": "2024-01-01T10:00:00+00:00",
                    "end": "2024-01-01T10:20:00+00:00",
                },
                "timeBinConfig": {"scale": "MINUTE", "utcOffsetMinutes": 0, "unitsPerBin": 5},
            },
        )

        assert not response.errors
        assert response.data is not None
        data = response.data["node"]["spanAnnotationMetricsTimeSeries"]["data"]
        assert [point["timestamp"] for point in data] == [
            "2024-01-01T10:00:00+00:00",
            "2024-01-01T10:05:00+00:00",
            "2024-01-01T10:10:00+00:00",
            "2024-01-01T10:15:00+00:00",
        ]
        assert data[0]["annotationSummaries"] == [
            {
                "name": "quality",
                "count": 3,
                "meanScore": pytest.approx(0.6),
                "labelFractions": [
                    {"label": "fail", "fraction": pytest.approx(1 / 3)},
                    {"label": "pass", "fraction": pytest.approx(2 / 3)},
                ],
            }
        ]
        assert data[1]["annotationSummaries"] == []
        assert data[2]["annotationSummaries"] == [
            {
                "name": "quality",
                "count": 1,
                "meanScore": pytest.approx(0.2),
                "labelFractions": [{"label": "fail", "fraction": pytest.approx(1.0)}],
            }
        ]
        assert data[3]["annotationSummaries"] == []

    @pytest.mark.parametrize(
        "time_bin_config",
        [
            pytest.param({"scale": "MONTH", "unitsPerBin": 2}, id="calendar_scale"),
            pytest.param({"scale": "MINUTE", "unitsPerBin": 0}, id="zero_units_per_bin"),
        ],
    )
    async def test_rejects_unsupported_units_per_bin(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        time_bin_config: dict[str, Any],
    ) -> None:
        async with db() as session:
            project = await _add_project(session)
        response = await gql_client.execute(
            query="""
              query ($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig) {
                node(id: $id) {
                  ... on Project {
                    spanAnnotationMetricsTimeSeries(
                      timeRange: $timeRange
                      timeBinConfig: $timeBinConfig
                    ) { data { timestamp } }
                  }
                }
              }
            """,
            variables={
                "id": str(GlobalID("Project", str(project.id))),
                "timeRange": {
                    "start": "2024-01-01T00:00:00+00:00",
                    "end": "2024-06-01T00:00:00+00:00",
                },
                "timeBinConfig": time_bin_config,
            },
        )
        assert response.errors
        assert "unitsPerBin" in response.errors[0].message


async def test_trace_resolves_by_otel_id_and_global_node_id(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    # The trace resolver accepts either an OpenTelemetry trace id (a hex string)
    # or a Relay global node id, decoding the latter when possible and otherwise
    # falling back to an OpenTelemetry trace id lookup
    # (see https://github.com/Arize-ai/phoenix/issues/13513).
    async with db() as session:
        project = await _add_project(session)
        trace = await _add_trace(session, project)
    project_gid = str(GlobalID("Project", str(project.id)))
    trace_gid = str(GlobalID("Trace", str(trace.id)))
    query = """
    query ($pid: ID!, $tid: ID!) {
      node(id: $pid) {
        ... on Project {
          trace(traceId: $tid) { id }
        }
      }
    }
    """

    # Resolve by OpenTelemetry trace id.
    response = await gql_client.execute(
        query=query,
        variables={"pid": project_gid, "tid": trace.trace_id},
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["trace"]["id"] == trace_gid

    # Resolve by Relay global node id.
    response = await gql_client.execute(
        query=query,
        variables={"pid": project_gid, "tid": trace_gid},
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["trace"]["id"] == trace_gid


async def test_trace_with_unmatched_global_node_id_returns_null(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    async with db() as session:
        project = await _add_project(session)
    project_gid = str(GlobalID("Project", str(project.id)))
    node_id_as_trace_id = str(GlobalID("Trace", "2003"))
    response = await gql_client.execute(
        query="""
        query ($pid: ID!, $tid: ID!) {
          node(id: $pid) {
            ... on Project {
              trace(traceId: $tid) { id }
            }
          }
        }
        """,
        variables={"pid": project_gid, "tid": node_id_as_trace_id},
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["trace"] is None


async def test_session_stats(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    # session1 has two traces (i.e. two turns) and lasts 10 seconds; session2
    # has one trace and lasts 20 seconds
    base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    async with db() as session:
        project = await _add_project(session, name="session-stats-test")
        session1 = await _add_project_session(
            session,
            project,
            session_id="session-1-exact-id",
            start_time=base_time,
            end_time=base_time + timedelta(seconds=10),
        )
        trace1 = await _add_trace(session, project, session1, start_time=base_time)
        await _add_span(session, trace1, attributes={"input": {"value": "alpha task"}})
        trace1b = await _add_trace(
            session, project, session1, start_time=base_time + timedelta(seconds=5)
        )
        await _add_span(session, trace1b, attributes={"input": {"value": "alpha follow-up"}})
        session2 = await _add_project_session(
            session,
            project,
            start_time=base_time + timedelta(minutes=5),
            end_time=base_time + timedelta(minutes=5, seconds=20),
        )
        trace2 = await _add_trace(
            session, project, session2, start_time=base_time + timedelta(minutes=5)
        )
        await _add_span(session, trace2, attributes={"input": {"value": "beta task"}})

    query = """
      query ($projectId: ID!, $timeRange: TimeRange) {
        node(id: $projectId) {
          ... on Project {
            sessionCount(timeRange: $timeRange)
            averageSessionDurationMs(timeRange: $timeRange)
            averageTracesPerSession(timeRange: $timeRange)
            sessionDurationMsP50: sessionDurationMsQuantile(
              probability: 0.5
              timeRange: $timeRange
            )
            sessionDurationMsP99: sessionDurationMsQuantile(
              probability: 0.99
              timeRange: $timeRange
            )
          }
        }
      }
    """
    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

    response = await gql_client.execute(query=query, variables={"projectId": project_gid})
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["sessionCount"] == 2
    assert response.data["node"]["averageSessionDurationMs"] == 15000.0
    assert response.data["node"]["averageTracesPerSession"] == 1.5
    assert response.data["node"]["sessionDurationMsP50"] == pytest.approx(15000.0)
    assert response.data["node"]["sessionDurationMsP99"] == pytest.approx(19900.0)

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "timeRange": {
                "start": base_time.isoformat(),
                "end": (base_time + timedelta(minutes=1)).isoformat(),
            },
        },
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["sessionCount"] == 1
    assert response.data["node"]["averageSessionDurationMs"] == 10000.0
    assert response.data["node"]["averageTracesPerSession"] == 2.0
    assert response.data["node"]["sessionDurationMsP50"] == pytest.approx(10000.0)
    assert response.data["node"]["sessionDurationMsP99"] == pytest.approx(10000.0)

    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "timeRange": {
                "start": (base_time + timedelta(days=1)).isoformat(),
                "end": (base_time + timedelta(days=2)).isoformat(),
            },
        },
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["sessionCount"] == 0
    assert response.data["node"]["averageSessionDurationMs"] is None
    assert response.data["node"]["averageTracesPerSession"] is None
    assert response.data["node"]["sessionDurationMsP50"] is None
    assert response.data["node"]["sessionDurationMsP99"] is None


async def test_session_annotation_summary_returns_expected_results(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        project = await _add_project(session, name="session-annotation-summary-test")
        session1 = await _add_project_session(
            session, project, session_id="annotated-session-exact-id"
        )
        trace1 = await _add_trace(session, project, session1)
        await _add_span(session, trace1, attributes={"input": {"value": "priority task"}})
        session.add(
            models.ProjectSessionAnnotation(
                project_session_id=session1.id,
                name="test-annotation",
                label="important",
                score=1.0,
                explanation="Test annotation",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
            )
        )
        session2 = await _add_project_session(session, project)
        trace2 = await _add_trace(session, project, session2)
        await _add_span(session, trace2, attributes={"input": {"value": "normal task"}})
        session.add(
            models.ProjectSessionAnnotation(
                project_session_id=session2.id,
                name="test-annotation",
                label="normal",
                score=0.5,
                explanation="Test annotation",
                metadata_={},
                annotator_kind="HUMAN",
                source="APP",
            )
        )

    query = """
      query ($projectId: ID!) {
        node(id: $projectId) {
          ... on Project {
            sessionAnnotationSummary(annotationName: "test-annotation") {
              name
              count
              scoreCount
              labelCount
              meanScore
              labelFractions {
                label
                fraction
              }
            }
          }
        }
      }
    """
    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))

    response = await gql_client.execute(query=query, variables={"projectId": project_gid})
    assert not response.errors
    assert response.data is not None
    summary = response.data["node"]["sessionAnnotationSummary"]
    assert summary is not None
    assert summary["name"] == "test-annotation"
    assert summary["count"] == 2
    assert summary["scoreCount"] == 2
    assert summary["labelCount"] == 2
    assert summary["meanScore"] == 0.75
    assert summary["labelFractions"] == [
        {"label": "important", "fraction": 0.5},
        {"label": "normal", "fraction": 0.5},
    ]


async def test_session_annotation_summary_time_range_uses_interval_overlap(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    # long_running starts before the requested window but is active inside it;
    # before_window ends before the window starts. The summary must use the
    # same interval-overlap semantics as the sessions table and include only
    # long_running's annotation.
    base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    async with db() as session:
        project = await _add_project(session, name="session-annotation-overlap-test")
        intervals = {
            "long_running": (timedelta(0), timedelta(minutes=15)),
            "before_window": (timedelta(0), timedelta(minutes=5)),
        }
        for label, (start_offset, end_offset) in intervals.items():
            project_session = await _add_project_session(
                session,
                project,
                start_time=base_time + start_offset,
                end_time=base_time + end_offset,
            )
            session.add(
                models.ProjectSessionAnnotation(
                    project_session_id=project_session.id,
                    name="test-annotation",
                    label=label,
                    score=1.0,
                    explanation="Test annotation",
                    metadata_={},
                    annotator_kind="HUMAN",
                    source="APP",
                )
            )

    query = """
      query ($projectId: ID!, $timeRange: TimeRange) {
        node(id: $projectId) {
          ... on Project {
            sessionAnnotationSummary(
              annotationName: "test-annotation"
              timeRange: $timeRange
            ) {
              count
              labelFractions {
                label
                fraction
              }
            }
          }
        }
      }
    """
    project_gid = str(GlobalID(type_name="Project", node_id=str(project.id)))
    response = await gql_client.execute(
        query=query,
        variables={
            "projectId": project_gid,
            "timeRange": {
                "start": (base_time + timedelta(minutes=10)).isoformat(),
                "end": (base_time + timedelta(minutes=20)).isoformat(),
            },
        },
    )
    assert not response.errors
    assert response.data is not None
    summary = response.data["node"]["sessionAnnotationSummary"]
    assert summary is not None
    assert summary["count"] == 1
    assert summary["labelFractions"] == [{"label": "long_running", "fraction": 1.0}]


@dataclass
class _TimeRangeSessionsData:
    project: models.Project
    sessions_by_name: dict[str, models.ProjectSession]


class TestProjectSessionsTimeRange:
    """The sessions connection uses interval-overlap semantics for timeRange:
    a session is included iff [start_time, end_time] intersects [start, end)."""

    _QUERY = """
        query ($projectId: ID!, $timeRange: TimeRange, $sessionFilterCondition: String) {
          node(id: $projectId) {
            ... on Project {
              sessions(
                first: 50
                timeRange: $timeRange
                sessionFilterCondition: $sessionFilterCondition
              ) {
                edges { node { id } }
              }
            }
          }
        }
    """

    _BASE_TIME = datetime.fromisoformat("2024-01-01T00:00:00+00:00")
    _WINDOW_START = _BASE_TIME + timedelta(minutes=10)
    _WINDOW_END = _BASE_TIME + timedelta(minutes=20)

    @classmethod
    def _minutes(cls, minute: int) -> datetime:
        return cls._BASE_TIME + timedelta(minutes=minute)

    @pytest.fixture
    async def _sessions_data(
        self,
        db: DbSessionFactory,
    ) -> _TimeRangeSessionsData:
        minutes = self._minutes
        intervals = {
            # started before the window, last activity inside it (the long-running case)
            "long_running": (0, 15),
            # entirely before the window
            "before_window": (0, 5),
            # last activity exactly at the window start (closed lower bound)
            "ends_at_window_start": (0, 10),
            # entirely inside the window
            "inside_window": (12, 13),
            # spans the entire window
            "spans_window": (5, 25),
            # starts exactly at the window end (right-exclusive upper bound)
            "starts_at_window_end": (20, 30),
        }
        sessions_by_name = {}
        async with db() as session:
            project = await _add_project(session)
            for name, (start_minute, end_minute) in intervals.items():
                project_session = await _add_project_session(
                    session,
                    project,
                    start_time=minutes(start_minute),
                    end_time=minutes(end_minute),
                )
                sessions_by_name[name] = project_session
                trace = await _add_trace(
                    session,
                    project,
                    project_session,
                    start_time=minutes(start_minute),
                    end_time=minutes(start_minute) + timedelta(seconds=30),
                )
                await _add_span(
                    session,
                    trace,
                    start_time=minutes(start_minute),
                    end_time=minutes(start_minute) + timedelta(seconds=30),
                    attributes={"input": {"value": f"input for {name}"}},
                )
        return _TimeRangeSessionsData(project=project, sessions_by_name=sessions_by_name)

    async def _get_session_ids(
        self,
        gql_client: AsyncGraphQLClient,
        data: _TimeRangeSessionsData,
        time_range: Optional[dict[str, str]],
        session_filter_condition: Optional[str] = None,
    ) -> set[str]:
        response = await gql_client.execute(
            query=self._QUERY,
            variables={
                "projectId": str(GlobalID(Project.__name__, str(data.project.id))),
                "timeRange": time_range,
                "sessionFilterCondition": session_filter_condition,
            },
        )
        assert not response.errors
        assert response.data is not None
        edges = response.data["node"]["sessions"]["edges"]
        return {edge["node"]["id"] for edge in edges}

    def _expected_ids(self, data: _TimeRangeSessionsData, *names: str) -> set[str]:
        return {_gid(data.sessions_by_name[name]) for name in names}

    async def test_includes_sessions_overlapping_the_window(
        self,
        _sessions_data: _TimeRangeSessionsData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        time_range = {
            "start": self._WINDOW_START.isoformat(),
            "end": self._WINDOW_END.isoformat(),
        }
        actual = await self._get_session_ids(gql_client, _sessions_data, time_range)
        assert actual == self._expected_ids(
            _sessions_data,
            "long_running",
            "ends_at_window_start",
            "inside_window",
            "spans_window",
        )

    async def test_open_ended_lower_bound_filters_by_last_activity(
        self,
        _sessions_data: _TimeRangeSessionsData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        time_range = {"start": self._WINDOW_START.isoformat()}
        actual = await self._get_session_ids(gql_client, _sessions_data, time_range)
        assert actual == self._expected_ids(
            _sessions_data,
            "long_running",
            "ends_at_window_start",
            "inside_window",
            "spans_window",
            "starts_at_window_end",
        )

    async def test_open_ended_upper_bound_filters_by_start_time(
        self,
        _sessions_data: _TimeRangeSessionsData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        time_range = {"end": self._WINDOW_END.isoformat()}
        actual = await self._get_session_ids(gql_client, _sessions_data, time_range)
        assert actual == self._expected_ids(
            _sessions_data,
            "long_running",
            "before_window",
            "ends_at_window_start",
            "inside_window",
            "spans_window",
        )

    async def test_content_filter_matches_traces_outside_the_window(
        self,
        _sessions_data: _TimeRangeSessionsData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        # The long-running session's only trace starts before the window; the session
        # must still be returned because it overlaps the window and its content matches.
        time_range = {
            "start": self._WINDOW_START.isoformat(),
            "end": self._WINDOW_END.isoformat(),
        }
        actual = await self._get_session_ids(
            gql_client,
            _sessions_data,
            time_range,
            session_filter_condition="'input for long_running' in any_input",
        )
        assert actual == self._expected_ids(_sessions_data, "long_running")

    async def test_content_filter_does_not_widen_the_window(
        self,
        _sessions_data: _TimeRangeSessionsData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        # A session outside the window stays excluded even if its content matches.
        time_range = {
            "start": self._WINDOW_START.isoformat(),
            "end": self._WINDOW_END.isoformat(),
        }
        actual = await self._get_session_ids(
            gql_client,
            _sessions_data,
            time_range,
            session_filter_condition="'input for before_window' in any_input",
        )
        assert actual == set()

    async def test_dsl_start_time_compares_points_where_time_range_tests_overlap(
        self,
        _sessions_data: _TimeRangeSessionsData,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """`timeRange` selects by overlap; a DSL `start_time` cutoff compares a point.

        `long_running` began before the window and is still active inside it, so overlap
        includes it and a cutoff on its own start does not. Composing the two ANDs, which is
        how the same session can be both in the window and out of the filter.
        """
        time_range = {
            "start": self._WINDOW_START.isoformat(),
            "end": self._WINDOW_END.isoformat(),
        }
        by_overlap = await self._get_session_ids(gql_client, _sessions_data, time_range)
        assert _gid(_sessions_data.sessions_by_name["long_running"]) in by_overlap

        cutoff = self._WINDOW_START.isoformat()
        assert cutoff.endswith("+00:00")
        with_cutoff = await self._get_session_ids(
            gql_client,
            _sessions_data,
            time_range,
            session_filter_condition=f"start_time >= '{cutoff}'",
        )
        assert with_cutoff == self._expected_ids(_sessions_data, "inside_window")


class TestEvaluatorComparison:
    QUERY = """
        query (
            $id: ID!
            $a: ID!
            $b: ID!
            $timeRange: TimeRange!
            $thresholdA: Float
            $thresholdB: Float
            $annotationNameA: String
            $annotationNameB: String
            $includeDistributions: Boolean! = true
        ) {
            node(id: $id) {
                ... on Project {
                    evaluatorComparison(
                        evaluatorAId: $a
                        evaluatorBId: $b
                        timeRange: $timeRange
                        thresholdA: $thresholdA
                        thresholdB: $thresholdB
                        annotationNameA: $annotationNameA
                        annotationNameB: $annotationNameB
                    ) {
                        evaluationTarget
                        coverage {
                            evaluatedByBoth
                            onlyA
                            onlyB
                            totalInRange
                        }
                        populationSize
                        a {
                            evaluator {
                                id
                                name
                            }
                            annotationName
                            labels
                            threshold
                            sharedDistribution { ...DistributionFields }
                        }
                        b {
                            evaluator {
                                id
                                name
                            }
                            annotationName
                            labels
                            threshold
                            sharedDistribution { ...DistributionFields }
                        }
                        confusionMatrix
                        statistics {
                            agreement
                            cohensKappa
                            spearmanRho
                            disagreementCount
                        }
                    }
                }
            }
            evaluatorA: node(id: $a) @include(if: $includeDistributions) {
                ... on ProjectEvaluator {
                    distribution(timeRange: $timeRange) { ...DistributionFields }
                }
            }
            evaluatorB: node(id: $b) @include(if: $includeDistributions) {
                ... on ProjectEvaluator {
                    distribution(timeRange: $timeRange) { ...DistributionFields }
                }
            }
        }
        fragment DistributionFields on EvaluatorDistribution {
            evaluatedCount
            threshold
            meanScore
            scoreBinEdges
            scoreBinCounts
            scoreValueCounts { score count }
            labelCounts { label score isOther count }
        }
    """

    @pytest.fixture
    async def _comparison_data(self, db: DbSessionFactory) -> dict[str, Any]:
        in_range = datetime.fromisoformat("2024-01-01T01:15:00+00:00")
        async with db() as session:
            project = await _add_project(session)
            other_project = await _add_project(session)

            if await session.get(models.Language, "PYTHON") is None:
                session.add(models.Language(name="PYTHON"))
                await session.flush()

            categorical_evaluator = models.CodeEvaluator(
                name=DbIdentifier(root=f"code-{token_hex(4)}"),
                description=None,
                metadata_={},
                language="PYTHON",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="verdict",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="pass", score=1.0),
                            CategoricalAnnotationValue(label="fail", score=0.0),
                        ],
                    )
                ],
            )
            continuous_evaluator = models.CodeEvaluator(
                name=DbIdentifier(root=f"code-{token_hex(4)}"),
                description=None,
                metadata_={},
                language="PYTHON",
                output_configs=[
                    ContinuousOutputConfig(
                        type="CONTINUOUS",
                        name="score",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        lower_bound=0.0,
                        upper_bound=1.0,
                    )
                ],
            )
            multi_output_evaluator = models.CodeEvaluator(
                name=DbIdentifier(root=f"code-{token_hex(4)}"),
                description=None,
                metadata_={},
                language="PYTHON",
                output_configs=[
                    *categorical_evaluator.output_configs,
                    ContinuousOutputConfig(
                        type="CONTINUOUS",
                        name="score",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        lower_bound=0.0,
                        upper_bound=1.0,
                    ),
                ],
            )
            session.add_all([categorical_evaluator, continuous_evaluator, multi_output_evaluator])
            await session.flush()

            def project_evaluator(
                name: str,
                evaluator_id: int,
                project_id: int,
                evaluation_target: str = "SPAN",
            ) -> models.ProjectEvaluator:
                return models.ProjectEvaluator(
                    trace_project=models.Project(name=f"evaluator-{token_hex(12)}"),
                    project_id=project_id,
                    evaluator_id=evaluator_id,
                    name=DbIdentifier(root=name),
                    filter_condition="",
                    sampling_rate=1.0,
                    evaluation_target=evaluation_target,
                )

            correctness = project_evaluator("correctness", categorical_evaluator.id, project.id)
            toxicity = project_evaluator("toxicity", continuous_evaluator.id, project.id)
            harm = project_evaluator("harm", continuous_evaluator.id, project.id)
            session_evaluator = project_evaluator(
                "session_quality", continuous_evaluator.id, project.id, "SESSION"
            )
            session_quality_two = project_evaluator(
                "session_quality_two", continuous_evaluator.id, project.id, "SESSION"
            )
            foreign = project_evaluator("foreign", continuous_evaluator.id, other_project.id)
            judge = project_evaluator("judge", multi_output_evaluator.id, project.id)
            session.add_all(
                [
                    correctness,
                    toxicity,
                    harm,
                    session_evaluator,
                    session_quality_two,
                    foreign,
                    judge,
                ]
            )
            await session.flush()

            project_session = await _add_project_session(session, project, start_time=in_range)
            trace = await _add_trace(session, project, project_session, start_time=in_range)
            spans = [await _add_span(session, trace, start_time=in_range) for _ in range(7)]
            # Selection follows the trace's start time, not the span's: this
            # trace starts after the query window, so its span must not count
            # even though the span itself starts inside the window.
            out_of_range = in_range + timedelta(hours=4)
            late_session = await _add_project_session(session, project, start_time=out_of_range)
            late_trace = await _add_trace(session, project, late_session, start_time=out_of_range)
            late_span = await _add_span(session, late_trace, start_time=in_range)

            def span_annotation(
                span: models.Span,
                name: str,
                label: Optional[str],
                score: Optional[float],
                identifier: str = "",
                updated_at: Optional[datetime] = None,
            ) -> models.SpanAnnotation:
                return models.SpanAnnotation(
                    span_rowid=span.id,
                    name=name,
                    label=label,
                    score=score,
                    explanation=None,
                    metadata_={},
                    annotator_kind="CODE",
                    identifier=f"{ANNOTATION_IDENTIFIER_PREFIX}{identifier}",
                    source="API",
                    user_id=None,
                    updated_at=updated_at or in_range,
                )

            session.add_all(
                [
                    # A stale result under a second identifier: dedupe must prefer
                    # the more recently updated row below.
                    span_annotation(
                        spans[0],
                        "correctness",
                        "fail",
                        0.0,
                        identifier="stale",
                        updated_at=in_range - timedelta(minutes=5),
                    ),
                    span_annotation(spans[0], "correctness", "pass", 1.0),
                    span_annotation(spans[0], "toxicity", None, 0.1),
                    span_annotation(spans[1], "correctness", "fail", 0.0),
                    span_annotation(spans[1], "toxicity", None, 0.9),
                    span_annotation(spans[2], "correctness", "fail", 0.0),
                    span_annotation(spans[2], "toxicity", None, 0.2),
                    span_annotation(spans[3], "correctness", "pass", 1.0),
                    span_annotation(spans[3], "toxicity", None, 0.8),
                    span_annotation(spans[4], "correctness", "pass", 1.0),
                    span_annotation(spans[5], "toxicity", None, 0.5),
                    # Evaluated by both but unbinnable on the thresholded side:
                    # counts toward coverage, not toward the population.
                    span_annotation(spans[6], "correctness", "pass", 1.0),
                    span_annotation(spans[6], "toxicity", None, None),
                    # Out of the query window on every name.
                    span_annotation(late_span, "correctness", "fail", 0.0),
                    span_annotation(late_span, "toxicity", None, 0.9),
                    span_annotation(late_span, "harm", None, 0.9),
                    # Correlated with toxicity on the shared spans for Spearman.
                    span_annotation(spans[0], "harm", None, 0.2),
                    span_annotation(spans[1], "harm", None, 0.8),
                    span_annotation(spans[2], "harm", None, 0.3),
                    span_annotation(spans[3], "harm", None, 0.7),
                    span_annotation(spans[0], "judge.verdict", "pass", 1.0),
                    span_annotation(spans[0], "judge.score", None, 0.9),
                    span_annotation(spans[1], "judge.verdict", "fail", 0.0),
                    span_annotation(spans[1], "judge.score", None, 0.2),
                    span_annotation(spans[2], "judge.verdict", "pass", 1.0),
                    span_annotation(spans[2], "judge.score", None, 0.4),
                    span_annotation(spans[3], "judge.score", None, 0.7),
                ]
            )

            def session_annotation(
                name: str, score: float, session_id: Optional[int] = None
            ) -> models.ProjectSessionAnnotation:
                return models.ProjectSessionAnnotation(
                    project_session_id=session_id if session_id is not None else project_session.id,
                    name=name,
                    label=None,
                    score=score,
                    explanation=None,
                    metadata_={},
                    annotator_kind="CODE",
                    identifier=ANNOTATION_IDENTIFIER_PREFIX,
                    source="API",
                    user_id=None,
                )

            session.add_all(
                [
                    session_annotation("session_quality", 0.9),
                    session_annotation("session_quality_two", 0.2),
                    session_annotation("session_quality", 0.1, late_session.id),
                    session_annotation("session_quality_two", 0.1, late_session.id),
                ]
            )

        return {
            "project": project.id,
            "correctness": correctness.id,
            "toxicity": toxicity.id,
            "harm": harm.id,
            "session_evaluator": session_evaluator.id,
            "session_quality_two": session_quality_two.id,
            "foreign": foreign.id,
            "judge": judge.id,
        }

    @staticmethod
    def _variables(
        ids: dict[str, Any],
        a: str,
        b: str,
        threshold_a: Optional[float] = None,
        threshold_b: Optional[float] = None,
        annotation_name_a: Optional[str] = None,
        annotation_name_b: Optional[str] = None,
    ) -> dict[str, Any]:
        return {
            "id": str(GlobalID("Project", str(ids["project"]))),
            "a": str(GlobalID("ProjectEvaluator", str(ids[a]))),
            "b": str(GlobalID("ProjectEvaluator", str(ids[b]))),
            "timeRange": {
                "start": "2024-01-01T01:00:00+00:00",
                "end": "2024-01-01T03:00:00+00:00",
            },
            "thresholdA": threshold_a,
            "thresholdB": threshold_b,
            "annotationNameA": annotation_name_a,
            "annotationNameB": annotation_name_b,
        }

    async def _compare(
        self,
        gql_client: AsyncGraphQLClient,
        ids: dict[str, Any],
        a: str,
        b: str,
        threshold_a: Optional[float] = None,
        threshold_b: Optional[float] = None,
        annotation_name_a: Optional[str] = None,
        annotation_name_b: Optional[str] = None,
    ) -> dict[str, Any]:
        response = await gql_client.execute(
            query=self.QUERY,
            variables=self._variables(
                ids, a, b, threshold_a, threshold_b, annotation_name_a, annotation_name_b
            ),
        )
        assert not response.errors
        assert (data := response.data) is not None
        comparison: dict[str, Any] = data["node"]["evaluatorComparison"]
        return comparison

    async def _compare_expecting_error(
        self,
        gql_client: AsyncGraphQLClient,
        ids: dict[str, Any],
        a: str,
        b: str,
    ) -> str:
        response = await gql_client.execute(
            query=self.QUERY,
            variables={**self._variables(ids, a, b), "includeDistributions": False},
        )
        assert response.errors
        return response.errors[0].message

    async def test_categorical_versus_continuous(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        comparison = await self._compare(gql_client, _comparison_data, "correctness", "toxicity")
        assert comparison["evaluationTarget"] == "SPAN"
        assert comparison["coverage"] == {
            "evaluatedByBoth": 5,
            "onlyA": 1,
            "onlyB": 1,
            # Span targets count traces: the in-range spans share one trace.
            "totalInRange": 1,
        }
        assert comparison["populationSize"] == 4
        side_a = comparison["a"]
        assert side_a["evaluator"] == {
            "id": str(GlobalID("ProjectEvaluator", str(_comparison_data["correctness"]))),
            "name": "correctness",
        }
        assert side_a["annotationName"] == "correctness"
        assert side_a["labels"] == ["pass", "fail"]
        assert side_a["threshold"] is None
        side_b = comparison["b"]
        assert side_b["evaluator"]["name"] == "toxicity"
        assert side_b["annotationName"] == "toxicity"
        assert side_b["labels"] == ["flagged", "not flagged"]
        assert side_b["threshold"] == pytest.approx(0.5)
        assert comparison["confusionMatrix"] == [[1, 1], [1, 1]]
        statistics = comparison["statistics"]
        assert statistics["agreement"] == pytest.approx(0.5)
        assert statistics["cohensKappa"] == pytest.approx(0.0)
        assert statistics["spearmanRho"] is None
        assert statistics["disagreementCount"] == 2

    async def test_continuous_versus_continuous_has_spearman(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        comparison = await self._compare(gql_client, _comparison_data, "toxicity", "harm")
        assert comparison["coverage"] == {
            "evaluatedByBoth": 4,
            "onlyA": 2,
            "onlyB": 0,
            "totalInRange": 1,
        }
        assert comparison["populationSize"] == 4
        assert comparison["confusionMatrix"] == [[2, 0], [0, 2]]
        statistics = comparison["statistics"]
        assert statistics["agreement"] == pytest.approx(1.0)
        assert statistics["cohensKappa"] == pytest.approx(1.0)
        assert statistics["spearmanRho"] == pytest.approx(1.0)
        assert statistics["disagreementCount"] == 0

    async def test_threshold_override_rebins(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        comparison = await self._compare(
            gql_client, _comparison_data, "correctness", "toxicity", threshold_b=0.85
        )
        assert comparison["b"]["threshold"] == pytest.approx(0.85)
        assert comparison["confusionMatrix"] == [[0, 2], [1, 1]]
        statistics = comparison["statistics"]
        assert statistics["agreement"] == pytest.approx(0.75)
        assert statistics["disagreementCount"] == 1

    async def test_session_target_comparison(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        comparison = await self._compare(
            gql_client, _comparison_data, "session_evaluator", "session_quality_two"
        )
        assert comparison["evaluationTarget"] == "SESSION"
        assert comparison["coverage"] == {
            "evaluatedByBoth": 1,
            "onlyA": 0,
            "onlyB": 0,
            "totalInRange": 1,
        }
        # 0.9 flagged (MINIMIZE), 0.2 not flagged.
        assert comparison["confusionMatrix"] == [[0, 1], [0, 0]]
        assert comparison["statistics"]["agreement"] == pytest.approx(0.0)

    async def test_distributions_include_exclusive_results_and_deduplicate(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        response = await gql_client.execute(
            query=self.QUERY,
            variables=self._variables(_comparison_data, "correctness", "toxicity"),
        )
        assert not response.errors
        assert (data := response.data) is not None
        comparison = data["node"]["evaluatorComparison"]
        coverage = comparison["coverage"]
        distribution_a = data["evaluatorA"]["distribution"]
        distribution_b = data["evaluatorB"]["distribution"]
        # Every in-range correctness result counts: the shared spans, the span
        # only correctness evaluated, and the span whose toxicity score is
        # missing. The late trace's results are out of range on every name.
        assert distribution_a["scoreBinCounts"] is None
        assert distribution_a["scoreValueCounts"] == [
            {"score": 0, "count": 2},
            {"score": 1, "count": 4},
        ]
        assert distribution_a["labelCounts"] == [
            {"label": "pass", "score": 1, "isOther": False, "count": 4},
            {"label": "fail", "score": 0, "isOther": False, "count": 2},
        ]
        assert distribution_a["evaluatedCount"] == coverage["evaluatedByBoth"] + coverage["onlyA"]
        assert distribution_a["evaluatedCount"] == sum(
            point["count"] for point in distribution_a["scoreValueCounts"]
        )
        # toxicity: 0.1, 0.9, 0.2, 0.8 shared with correctness, 0.5 exclusive,
        # and one null score that is evaluated but not binnable.
        assert distribution_b["evaluatedCount"] == coverage["evaluatedByBoth"] + coverage["onlyB"]
        assert distribution_b["scoreBinCounts"] == [0, 1, 1, 0, 0, 1, 0, 0, 1, 1]
        assert sum(distribution_b["scoreBinCounts"]) == distribution_b["evaluatedCount"] - 1
        # The distribution's mean covers every in-range result.
        assert distribution_a["meanScore"] == pytest.approx(4 / 6)

    async def test_shared_distributions_cover_only_entities_evaluated_by_both(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        response = await gql_client.execute(
            query=self.QUERY,
            variables=self._variables(_comparison_data, "correctness", "toxicity"),
        )
        assert not response.errors
        assert (data := response.data) is not None
        comparison = data["node"]["evaluatorComparison"]
        evaluated_by_both = comparison["coverage"]["evaluatedByBoth"]
        shared_a = comparison["a"]["sharedDistribution"]
        shared_b = comparison["b"]["sharedDistribution"]
        # The exclusive results the independent distributions include drop out.
        assert shared_a["evaluatedCount"] == evaluated_by_both
        assert shared_b["evaluatedCount"] == evaluated_by_both
        assert shared_a["evaluatedCount"] < data["evaluatorA"]["distribution"]["evaluatedCount"]
        assert shared_b["evaluatedCount"] < data["evaluatorB"]["distribution"]["evaluatedCount"]
        assert sum(point["count"] for point in shared_a["labelCounts"]) == evaluated_by_both
        # A shared result with a null score is evaluated but not binnable.
        assert sum(shared_b["scoreBinCounts"]) == evaluated_by_both - 1
        assert shared_a["threshold"] == data["evaluatorA"]["distribution"]["threshold"]

    @pytest.mark.parametrize("target", ["SPAN", "TRACE", "SESSION"])
    async def test_distribution_membership_is_independent_of_value_eligibility(
        self,
        target: Literal["SPAN", "TRACE", "SESSION"],
        _comparison_data: dict[str, Any],
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        start = datetime.fromisoformat("2024-01-02T01:00:00+00:00")
        ids = _comparison_data
        async with db() as session:
            project = await session.get(models.Project, ids["project"])
            assert project is not None
            for name in ["toxicity", "harm"]:
                evaluator = await session.get(models.ProjectEvaluator, ids[name])
                assert evaluator is not None
                evaluator.evaluation_target = target
                evaluator.evaluation_delay_seconds = (
                    0 if target == "SPAN" else models.DEFAULT_EVALUATION_DELAY_SECONDS
                )
            results_by_target: list[list[tuple[str, Optional[float]]]] = [
                [("toxicity", 0.1), ("harm", None)],
                [("toxicity", 0.2)],
                [("harm", 0.3)],
                [("toxicity", 0.9), ("harm", 0.8)],
                [],
                [("toxicity", None), ("harm", 0.7)],
            ]
            for values in results_by_target:
                project_session = await _add_project_session(session, project, start_time=start)
                trace = await _add_trace(session, project, project_session, start_time=start)
                span = await _add_span(session, trace, start_time=start)
                for name, score in values:
                    fields: dict[str, Any] = dict(
                        name=name,
                        score=score,
                        label=None,
                        explanation=None,
                        metadata_={},
                        annotator_kind="CODE",
                        source="API",
                        identifier=ANNOTATION_IDENTIFIER_PREFIX,
                        user_id=None,
                    )
                    annotation: (
                        models.SpanAnnotation
                        | models.TraceAnnotation
                        | models.ProjectSessionAnnotation
                    )
                    if target == "SPAN":
                        annotation = models.SpanAnnotation(span_rowid=span.id, **fields)
                    elif target == "TRACE":
                        annotation = models.TraceAnnotation(trace_rowid=trace.id, **fields)
                    else:
                        annotation = models.ProjectSessionAnnotation(
                            project_session_id=project_session.id, **fields
                        )
                    session.add(annotation)
        variables = self._variables(ids, "toxicity", "harm")
        variables["timeRange"] = {
            "start": start.isoformat(),
            "end": (start + timedelta(hours=1)).isoformat(),
        }
        response = await gql_client.execute(query=self.QUERY, variables=variables)
        assert not response.errors
        assert response.data is not None
        comparison = response.data["node"]["evaluatorComparison"]
        assert comparison["coverage"] == {
            "evaluatedByBoth": 3,
            "onlyA": 1,
            "onlyB": 1,
            "totalInRange": 6,
        }
        data = response.data
        for alias in ["evaluatorA", "evaluatorB"]:
            distribution = data[alias]["distribution"]
            assert sum(distribution["scoreBinCounts"]) == 3
            assert distribution["evaluatedCount"] == 4
        assert sum(map(sum, comparison["confusionMatrix"])) == 1
        assert data["evaluatorA"]["distribution"]["meanScore"] == pytest.approx(0.4)

    async def test_comparing_an_output_with_itself_is_rejected(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        message = await self._compare_expecting_error(
            gql_client, _comparison_data, "toxicity", "toxicity"
        )
        assert "two different evaluators" in message

    async def test_two_outputs_of_one_evaluator_are_compared(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        comparison = await self._compare(
            gql_client,
            _comparison_data,
            "judge",
            "judge",
            annotation_name_a="judge.verdict",
            annotation_name_b="judge.score",
        )
        assert comparison["coverage"]["evaluatedByBoth"] == 3
        assert comparison["coverage"]["onlyB"] == 1
        assert comparison["a"]["evaluator"] == comparison["b"]["evaluator"]
        assert comparison["a"]["annotationName"] == "judge.verdict"
        assert comparison["b"]["annotationName"] == "judge.score"
        assert comparison["a"]["labels"] == ["pass", "fail"]
        assert comparison["b"]["labels"] == ["flagged", "not flagged"]
        assert comparison["confusionMatrix"] == [[1, 1], [1, 0]]

    async def _distribution(
        self,
        gql_client: AsyncGraphQLClient,
        ids: dict[str, Any],
        evaluator: str,
        annotation_name: Optional[str] = None,
    ) -> Any:
        variables = self._variables(ids, evaluator, evaluator)
        return await gql_client.execute(
            query="""
                query($id: ID!, $timeRange: TimeRange!, $annotationName: String) {
                    node(id: $id) {
                        ... on ProjectEvaluator {
                            distribution(timeRange: $timeRange, annotationName: $annotationName) {
                                evaluatedCount
                                threshold
                                meanScore
                                labelCounts { label count }
                            }
                        }
                    }
                }
            """,
            variables={
                "id": variables["a"],
                "timeRange": variables["timeRange"],
                "annotationName": annotation_name,
            },
        )

    async def test_distribution_annotation_name_selects_output(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        response = await self._distribution(gql_client, _comparison_data, "judge")
        assert not response.errors
        assert response.data is not None
        assert response.data["node"]["distribution"] == {
            "evaluatedCount": 3,
            "threshold": None,
            "meanScore": pytest.approx(2 / 3),
            "labelCounts": [{"label": "pass", "count": 2}, {"label": "fail", "count": 1}],
        }
        response = await self._distribution(
            gql_client, _comparison_data, "judge", annotation_name="judge.score"
        )
        assert not response.errors
        assert response.data is not None
        assert response.data["node"]["distribution"] == {
            "evaluatedCount": 4,
            "threshold": 0.5,
            "meanScore": pytest.approx(0.55),
            "labelCounts": None,
        }

    @pytest.mark.parametrize("annotation_name", ["judge", "toxicity"])
    async def test_distribution_rejects_names_the_evaluator_does_not_write(
        self,
        annotation_name: str,
        _comparison_data: dict[str, Any],
        gql_client: AsyncGraphQLClient,
    ) -> None:
        response = await self._distribution(
            gql_client, _comparison_data, "judge", annotation_name=annotation_name
        )
        assert response.errors
        assert repr(annotation_name) in response.errors[0].message

    async def test_mismatched_evaluation_targets_are_rejected(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        message = await self._compare_expecting_error(
            gql_client, _comparison_data, "correctness", "session_evaluator"
        )
        assert "evaluation target" in message

    async def test_evaluator_from_another_project_is_not_found(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        message = await self._compare_expecting_error(
            gql_client, _comparison_data, "correctness", "foreign"
        )
        assert "not found" in message

    async def test_distribution_without_comparison_and_independent_of_partner(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        variables = self._variables(_comparison_data, "toxicity", "correctness")
        response = await gql_client.execute(
            query="""
                query($id: ID!, $timeRange: TimeRange!) {
                    node(id: $id) {
                        ... on ProjectEvaluator {
                            distribution(timeRange: $timeRange) {
                                evaluatedCount
                                threshold
                                meanScore
                                scoreBinEdges
                                scoreBinCounts
                                scoreValueCounts { score count }
                                labelCounts { label score isOther count }
                            }
                        }
                    }
                }
            """,
            variables={"id": variables["a"], "timeRange": variables["timeRange"]},
        )
        assert not response.errors
        assert response.data is not None
        expected = response.data["node"]["distribution"]
        # Six spans carry an in-range toxicity annotation; the null score is
        # counted as evaluated but left out of the mean.
        assert expected["evaluatedCount"] == 6
        assert expected["meanScore"] == pytest.approx(0.5)
        assert expected["threshold"] == 0.5
        for partner in ["correctness", "harm"]:
            response = await gql_client.execute(
                query=self.QUERY,
                variables=self._variables(_comparison_data, "toxicity", partner),
            )
            assert not response.errors
            assert response.data is not None
            assert response.data["evaluatorA"]["distribution"] == expected

    async def test_distribution_empty_time_range(
        self, _comparison_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        variables = self._variables(_comparison_data, "correctness", "toxicity")
        variables["timeRange"] = {
            "start": "2024-01-02T01:00:00+00:00",
            "end": "2024-01-02T02:00:00+00:00",
        }
        response = await gql_client.execute(query=self.QUERY, variables=variables)
        assert not response.errors
        assert response.data is not None
        for evaluator in ["evaluatorA", "evaluatorB"]:
            distribution = response.data[evaluator]["distribution"]
            assert distribution["evaluatedCount"] == 0
            assert distribution["meanScore"] is None
            assert not any(distribution["scoreBinCounts"] or [])
            assert not distribution["scoreValueCounts"]
            assert not distribution["labelCounts"]

    async def test_distributions_survive_zero_overlap(
        self,
        _comparison_data: dict[str, Any],
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        ids = _comparison_data
        async with db() as session:
            # This evaluator writes under a new name on a target without toxicity results.
            evaluator = await session.get(models.ProjectEvaluator, ids["harm"])
            assert evaluator is not None
            evaluator.name = DbIdentifier(root="exclusive_result")
            project = await session.get(models.Project, ids["project"])
            assert project is not None
            trace = await _add_trace(
                session, project, start_time=datetime.fromisoformat("2024-01-01T01:30:00+00:00")
            )
            span = await _add_span(session, trace)
            session.add(
                models.SpanAnnotation(
                    span_rowid=span.id,
                    name="exclusive_result",
                    score=0.7,
                    label=None,
                    explanation=None,
                    metadata_={},
                    annotator_kind="CODE",
                    source="API",
                    identifier=ANNOTATION_IDENTIFIER_PREFIX,
                    user_id=None,
                )
            )
        response = await gql_client.execute(
            query=self.QUERY, variables=self._variables(ids, "toxicity", "harm")
        )
        assert not response.errors
        assert response.data is not None
        comparison = response.data["node"]["evaluatorComparison"]
        assert comparison["coverage"]["evaluatedByBoth"] == 0
        assert comparison["statistics"]["agreement"] is None
        # Six spans carry an in-range toxicity annotation, one of them without a score.
        assert response.data["evaluatorA"]["distribution"]["evaluatedCount"] == 6
        assert response.data["evaluatorB"]["distribution"]["evaluatedCount"] == 1
        assert response.data["evaluatorB"]["distribution"]["meanScore"] == pytest.approx(0.7)

    async def test_annotations_not_written_by_an_online_evaluation_are_left_out(
        self,
        _comparison_data: dict[str, Any],
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        ids = _comparison_data
        async with db() as session:
            project = await session.get(models.Project, ids["project"])
            assert project is not None
            trace = await _add_trace(
                session, project, start_time=datetime.fromisoformat("2024-01-01T01:30:00+00:00")
            )
            span = await _add_span(session, trace)
            session.add_all(
                [
                    models.SpanAnnotation(
                        span_rowid=span.id,
                        name=name,
                        label=label,
                        score=score,
                        explanation=None,
                        metadata_={},
                        annotator_kind="HUMAN",
                        source="APP",
                        identifier="",
                        user_id=None,
                    )
                    for name, label, score in [
                        ("toxicity", None, 0.9),
                        ("correctness", "fail", 0.0),
                    ]
                ]
            )
        response = await gql_client.execute(
            query=self.QUERY, variables=self._variables(ids, "toxicity", "correctness")
        )
        assert not response.errors
        assert response.data is not None
        comparison = response.data["node"]["evaluatorComparison"]
        assert comparison["coverage"]["evaluatedByBoth"] == 5
        assert comparison["populationSize"] == 4
        assert response.data["evaluatorA"]["distribution"]["evaluatedCount"] == 6
        assert response.data["evaluatorB"]["distribution"]["evaluatedCount"] == 6
