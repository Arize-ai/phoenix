import asyncio
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any, Optional

import pytest
from fastapi import FastAPI
from sqlalchemy import delete, event, insert, select
from strawberry.relay import GlobalID

from phoenix.config import PLAYGROUND_PROJECT_NAME
from phoenix.db import models
from phoenix.db.models import SandboxBackendType, UserRoleName
from phoenix.db.types.annotation_configs import (
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    OptimizationDirection,
)
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
    PromptStringTemplate,
    PromptTemplateFormat,
    PromptTemplateType,
)
from phoenix.server.api.auth import MSG_ADMIN_ONLY
from phoenix.server.api.dataloaders import (
    project_evaluator_queues as project_evaluator_queues_module,
)
from phoenix.server.api.dataloaders.dataset_evaluators_by_id import (
    DatasetEvaluatorsByIdDataLoader,
)
from phoenix.server.api.dataloaders.evaluator_by_id import EvaluatorByIdDataLoader
from phoenix.server.api.dataloaders.project_evaluator_by_id import (
    ProjectEvaluatorByIdDataLoader,
)
from phoenix.server.api.types.pagination import offset_to_cursor
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.cleanup.lifecycle import (
    tombstone_dataset_evaluators,
    tombstone_project_evaluators,
)
from phoenix.server.encryption import EncryptionService
from phoenix.server.online_eval import current_queue
from phoenix.server.redaction import Redactor
from phoenix.server.sandbox import SANDBOX_ADAPTER_METADATA
from phoenix.server.types import (
    AccessTokenAttributes,
    AccessTokenClaims,
    AccessTokenId,
    DbSessionFactory,
    RefreshTokenId,
    UserId,
)
from phoenix.utilities.template_formatters import TemplateFormatter
from tests.unit._helpers import _add_project, _add_project_session, _add_span, _add_trace
from tests.unit.graphql import AsyncGraphQLClient
from tests.unit.server.online_eval.test_span_producer import _seed_criteria


async def test_evaluator_gallery_configs_contract(
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from phoenix.__generated__.classification_evaluator_configs import (
        ClassificationEvaluatorConfig,
        PromptMessage,
    )
    from phoenix.server.api import queries

    config = ClassificationEvaluatorConfig.model_validate(
        {
            "name": "quality",
            "description": "Quality evaluator",
            "optimization_direction": "maximize",
            "messages": [PromptMessage(role="user", content="Review {{input}}")],
            "choices": {"good": 1, "bad": 0},
            "scope": "trace",
            "recommended": True,
            "category": "response_quality",
            "details": "Detailed guidance.",
            "inputs": {"input": {"description": "The user request."}},
            "default_filter_condition": "num_spans > 1",
            "default_path_mapping": {"input": "metadata.attributes.input.value"},
        }
    )
    monkeypatch.setattr(
        queries,
        "get_classification_evaluator_configs",
        lambda *, gallery_ready: [config] if gallery_ready else [],
    )

    response = await gql_client.execute(
        query="""
          query {
            evaluatorGalleryConfigs {
              name scope recommended category details
              inputs { name description }
              defaultFilterCondition defaultPathMapping
            }
          }
        """
    )

    assert response.data == {
        "evaluatorGalleryConfigs": [
            {
                "name": "quality",
                "scope": "TRACE",
                "recommended": True,
                "category": "RESPONSE_QUALITY",
                "details": "Detailed guidance.",
                "inputs": [{"name": "input", "description": "The user request."}],
                "defaultFilterCondition": "num_spans > 1",
                "defaultPathMapping": {"input": "metadata.attributes.input.value"},
            }
        ]
    }
    assert not response.errors


async def test_projects_omits_experiment_projects(
    gql_client: AsyncGraphQLClient,
    projects_with_and_without_experiments: Any,
) -> None:
    query = """
      query {
        projects(first: 50) {
          edges {
            project: node {
              id
              name
            }
          }
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert response.data == {
        "projects": {
            "edges": [
                {
                    "project": {
                        "id": str(GlobalID("Project", str(1))),
                        "name": "non-experiment-project-name",
                    }
                }
            ]
        }
    }


async def test_projects_omits_dataset_evaluator_projects(
    gql_client: AsyncGraphQLClient,
    projects_with_and_without_dataset_evaluators: Any,
) -> None:
    query = """
      query {
        projects(first: 50) {
          edges {
            project: node {
              id
              name
            }
          }
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert response.data == {
        "projects": {
            "edges": [
                {
                    "project": {
                        "id": str(GlobalID("Project", str(1))),
                        "name": "non-dataset-evaluator-project-name",
                    }
                }
            ]
        }
    }


async def test_prompts_filter_by_name(
    gql_client: AsyncGraphQLClient,
    prompts_for_filtering: Any,
) -> None:
    """Test that prompts can be filtered by name using partial matching."""
    query = """
      query ($filter: PromptFilter) {
        prompts(first: 50, filter: $filter) {
          edges {
            prompt: node {
              id
              name
            }
          }
        }
      }
    """

    # Test filtering by partial name match
    response = await gql_client.execute(
        query=query, variables={"filter": {"col": "name", "value": "test"}}
    )
    assert not response.errors
    assert response.data == {
        "prompts": {
            "edges": [
                {
                    "prompt": {
                        "id": str(GlobalID("Prompt", str(1))),
                        "name": "test_prompt_one",
                    }
                },
                {
                    "prompt": {
                        "id": str(GlobalID("Prompt", str(2))),
                        "name": "test_prompt_two",
                    }
                },
            ]
        }
    }

    # Test filtering with no matches
    response = await gql_client.execute(
        query=query, variables={"filter": {"col": "name", "value": "nonexistent"}}
    )
    assert not response.errors
    assert response.data == {"prompts": {"edges": []}}

    # Test filtering with specific match
    response = await gql_client.execute(
        query=query, variables={"filter": {"col": "name", "value": "production"}}
    )
    assert not response.errors
    assert response.data == {
        "prompts": {
            "edges": [
                {
                    "prompt": {
                        "id": str(GlobalID("Prompt", str(3))),
                        "name": "production_prompt",
                    }
                }
            ]
        }
    }


async def test_prompts_without_filter(
    gql_client: AsyncGraphQLClient,
    prompts_for_filtering: Any,
) -> None:
    """Test that prompts query returns all prompts by most recent creation."""
    query = """
      query {
        prompts(first: 50) {
          edges {
            prompt: node {
              id
              name
            }
          }
        }
      }
    """

    response = await gql_client.execute(query=query)
    assert not response.errors
    assert (data := response.data) is not None
    assert len(data["prompts"]["edges"]) == 3
    prompt_names = [edge["prompt"]["name"] for edge in data["prompts"]["edges"]]
    assert prompt_names == [
        "production_prompt",
        "test_prompt_one",
        "test_prompt_two",
    ]


async def test_prompt_version_is_latest(
    gql_client: AsyncGraphQLClient,
    prompt_with_multiple_versions: tuple[models.Prompt, list[models.PromptVersion]],
) -> None:
    """Test that isLatest returns True only for the latest version of a prompt."""
    prompt, versions = prompt_with_multiple_versions

    query = """
      query ($versionId: ID!) {
        node(id: $versionId) {
          ... on PromptVersion {
            id
            description
            isLatest
          }
        }
      }
    """

    # Test oldest version (should not be latest)
    oldest_version = versions[0]
    response = await gql_client.execute(
        query=query,
        variables={"versionId": str(GlobalID("PromptVersion", str(oldest_version.id)))},
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["isLatest"] is False
    assert response.data["node"]["description"] == "Version 1"

    # Test middle version (should not be latest)
    middle_version = versions[1]
    response = await gql_client.execute(
        query=query,
        variables={"versionId": str(GlobalID("PromptVersion", str(middle_version.id)))},
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["isLatest"] is False
    assert response.data["node"]["description"] == "Version 2"

    # Test latest version (should be latest)
    latest_version = versions[2]
    response = await gql_client.execute(
        query=query,
        variables={"versionId": str(GlobalID("PromptVersion", str(latest_version.id)))},
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["node"]["isLatest"] is True
    assert response.data["node"]["description"] == "Version 3"


async def test_compare_experiments_returns_expected_comparisons(
    gql_client: AsyncGraphQLClient,
    comparison_experiments: Any,
) -> None:
    query = """
      query ($baseExperimentId: ID!, $compareExperimentIds: [ID!]!, $first: Int!, $after: String) {
        compareExperiments(
          baseExperimentId: $baseExperimentId
          compareExperimentIds: $compareExperimentIds
          first: $first
          after: $after
        ) {
          edges {
            node {
              example {
                id
                revision {
                  input
                  output
                  metadata
                }
              }
              repeatedRunGroups {
                experimentId
                runs {
                  id
                  output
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
            "baseExperimentId": str(GlobalID("Experiment", str(2))),
            "compareExperimentIds": [
                str(GlobalID("Experiment", str(1))),
                str(GlobalID("Experiment", str(3))),
            ],
            "first": 50,
            "after": None,
        },
    )
    assert not response.errors
    assert response.data == {
        "compareExperiments": {
            "edges": [
                {
                    "node": {
                        "example": {
                            "id": str(GlobalID("DatasetExample", str(1))),
                            "revision": {
                                "input": {"revision-2-input-key": "revision-2-input-value"},
                                "output": {"revision-2-output-key": "revision-2-output-value"},
                                "metadata": {
                                    "revision-2-metadata-key": "revision-2-metadata-value"
                                },
                            },
                        },
                        "repeatedRunGroups": [
                            {
                                "experimentId": str(GlobalID("Experiment", str(2))),
                                "runs": [
                                    {
                                        "id": str(GlobalID("ExperimentRun", str(3))),
                                        "output": 3,
                                    },
                                ],
                            },
                            {
                                "experimentId": str(GlobalID("Experiment", str(1))),
                                "runs": [
                                    {
                                        "id": str(GlobalID("ExperimentRun", str(1))),
                                        "output": {"output": "run-1-output-value"},
                                    },
                                ],
                            },
                            {
                                "experimentId": str(GlobalID("Experiment", str(3))),
                                "runs": [
                                    {
                                        "id": str(GlobalID("ExperimentRun", str(5))),
                                        "output": None,
                                    },
                                    {
                                        "id": str(GlobalID("ExperimentRun", str(6))),
                                        "output": {"output": "run-6-output-value"},
                                    },
                                ],
                            },
                        ],
                    },
                },
                {
                    "node": {
                        "example": {
                            "id": str(GlobalID("DatasetExample", str(2))),
                            "revision": {
                                "input": {"revision-4-input-key": "revision-4-input-value"},
                                "output": {"revision-4-output-key": "revision-4-output-value"},
                                "metadata": {
                                    "revision-4-metadata-key": "revision-4-metadata-value"
                                },
                            },
                        },
                        "repeatedRunGroups": [
                            {
                                "experimentId": str(GlobalID("Experiment", str(2))),
                                "runs": [
                                    {
                                        "id": str(GlobalID("ExperimentRun", str(4))),
                                        "output": "",
                                    },
                                ],
                            },
                            {
                                "experimentId": str(GlobalID("Experiment", str(1))),
                                "runs": [],
                            },
                            {
                                "experimentId": str(GlobalID("Experiment", str(3))),
                                "runs": [
                                    {
                                        "id": str(GlobalID("ExperimentRun", str(7))),
                                        "output": "run-7-output-value",
                                    },
                                    {
                                        "id": str(GlobalID("ExperimentRun", str(8))),
                                        "output": 8,
                                    },
                                ],
                            },
                        ],
                    },
                },
            ],
        }
    }


@pytest.mark.parametrize(
    "variables, expected_error",
    [
        pytest.param(
            {
                "baseExperimentId": str(GlobalID("Experiment", str(1))),
                "compareExperimentIds": [
                    str(GlobalID("Experiment", str(1))),
                    str(GlobalID("Experiment", str(2))),
                ],
                "first": 50,
                "after": None,
            },
            "Compare experiment IDs cannot contain the base experiment ID",
            id="base-id-in-compare-ids",
        ),
        pytest.param(
            {
                "baseExperimentId": str(GlobalID("Experiment", str(1))),
                "compareExperimentIds": [
                    str(GlobalID("Experiment", str(2))),
                    str(GlobalID("Experiment", str(2))),
                ],
                "first": 50,
                "after": None,
            },
            "Compare experiment IDs must be unique",
            id="duplicate-compare-ids",
        ),
    ],
)
async def test_compare_experiments_validation_errors(
    gql_client: AsyncGraphQLClient,
    variables: dict[str, Any],
    expected_error: str,
) -> None:
    query = """
      query ($baseExperimentId: ID!, $compareExperimentIds: [ID!]!, $first: Int!, $after: String) {
        compareExperiments(
          baseExperimentId: $baseExperimentId
          compareExperimentIds: $compareExperimentIds
          first: $first
          after: $after
        ) {
          edges {
            node {
              example {
                id
              }
            }
          }
        }
      }
    """

    response = await gql_client.execute(
        query=query,
        variables=variables,
    )
    assert response.errors
    assert len(response.errors) == 1
    assert response.errors[0].message == expected_error


async def test_db_table_stats(gql_client: AsyncGraphQLClient, dialect: str) -> None:
    query = """
      query {
        dbTableStats {
          tableName
          numBytes
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert (data := response.data) is not None
    stats = data["dbTableStats"]
    assert all(s["numBytes"] >= 0 for s in stats)
    if dialect == "sqlite":
        # the sqlite resolver reports a single aggregate row for the whole file
        assert [s["tableName"] for s in stats] == ["SQLite"]
    else:
        assert {s["tableName"] for s in stats} >= {
            table.name for table in models.Base.metadata.tables.values()
        }


async def test_evaluation_queue(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = await _add_project(session)
        project_session = await _add_project_session(session, project)
        trace = await _add_trace(session, project, project_session)
        span = await _add_span(session, trace)
        running_span = await _add_span(session, trace)
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{uuid.uuid4().hex[:8]}"),
            kind="BUILTIN",
            key=uuid.uuid4().hex,
            input_schema={},
            output_configs=[],
        )
        session.add(evaluator)
        await session.flush()
        project_evaluator_ids: dict[str, int] = {}
        for evaluation_target in ("SPAN", "TRACE", "SESSION"):
            project_evaluator = models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{uuid.uuid4().hex}"),
                project_id=project.id,
                evaluator_id=evaluator.id,
                name=Identifier(f"project-evaluator-{uuid.uuid4().hex[:8]}"),
                evaluation_target=evaluation_target,
                filter_condition="",
                sampling_rate=1.0,
            )
            session.add(project_evaluator)
            await session.flush()
            project_evaluator_ids[evaluation_target] = project_evaluator.id
        session.add_all(
            [
                models.EvalWorkUnit(
                    span_rowid=span.id,
                    project_evaluator_id=project_evaluator_ids["SPAN"],
                    created_at=now - timedelta(minutes=5),
                ),
                # Running: queued, and not cleared by clearing the queue.
                models.EvalWorkUnit(
                    span_rowid=running_span.id,
                    project_evaluator_id=project_evaluator_ids["SPAN"],
                    status="RUNNING",
                    created_at=now - timedelta(minutes=10),
                ),
                # Awaiting a retry: queued, but not waiting in line.
                models.EvalTraceWorkUnit(
                    trace_rowid=trace.id,
                    project_evaluator_id=project_evaluator_ids["TRACE"],
                    decided_through=now,
                    status="ERROR",
                    attempts=1,
                    created_at=now - timedelta(minutes=30),
                ),
                models.EvalSessionWorkUnit(
                    project_session_rowid=project_session.id,
                    project_evaluator_id=project_evaluator_ids["SESSION"],
                    decided_through=now,
                    created_at=now - timedelta(minutes=1),
                ),
            ]
        )

    response = await gql_client.execute(
        """query {
            evaluationQueue {
                status
                queuedCount
                runningCount
                oldestWaitingAt
                addedPerMinute
                completedPerMinute
                targets {
                    evaluationTarget
                    queuedCount
                    oldestWaitingAt
                }
            }
        }"""
    )

    assert not response.errors and response.data
    queue = response.data["evaluationQueue"]
    targets = queue.pop("targets")
    # The longest wait in line is 5 minutes; the 30-minute evaluation is awaiting a retry.
    assert queue == {
        "status": "HEALTHY",
        "queuedCount": 4,
        "runningCount": 1,
        "oldestWaitingAt": queue["oldestWaitingAt"],
        "addedPerMinute": pytest.approx(4 / 60),
        "completedPerMinute": 0,
    }
    assert datetime.fromisoformat(queue["oldestWaitingAt"]) == now - timedelta(minutes=5)
    assert [target["evaluationTarget"] for target in targets] == ["SPAN", "TRACE", "SESSION"]
    assert [target["queuedCount"] for target in targets] == [2, 1, 1]
    oldest = [target["oldestWaitingAt"] for target in targets]
    assert oldest[1] is None
    assert datetime.fromisoformat(oldest[2]) == now - timedelta(minutes=1)


async def test_evaluation_queue_counts_stop_at_the_limit(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(current_queue, "MAX_QUEUE_COUNT", 2)
    async with db() as session:
        project = await _add_project(session)
    _, project_evaluator_id = await _seed_criteria(db, project.id)
    _, other_project_evaluator_id = await _seed_criteria(db, project.id)
    async with db() as session:
        trace = await _add_trace(session, project)
        for evaluator_id in (project_evaluator_id,) * 3 + (other_project_evaluator_id,):
            session.add(
                models.EvalWorkUnit(
                    span_rowid=(await _add_span(session, trace)).id,
                    project_evaluator_id=evaluator_id,
                )
            )

    response = await gql_client.execute(
        """query ($project: ID!, $projectEvaluator: ID!) {
            evaluationQueue {
                queuedCount
                targets { queuedCount }
                projects { queuedCount }
            }
            project: node(id: $project) {
                ... on Project {
                    evaluationQueue {
                        queuedCount
                        targets { queuedCount }
                    }
                }
            }
            projectEvaluator: node(id: $projectEvaluator) {
                ... on ProjectEvaluator { runSummary { queuedCount } }
            }
        }""",
        variables={
            "project": str(GlobalID("Project", str(project.id))),
            "projectEvaluator": str(GlobalID("ProjectEvaluator", str(project_evaluator_id))),
        },
    )

    assert not response.errors and response.data
    capped = {"queuedCount": 2}
    empty = {"queuedCount": 0}
    assert response.data["evaluationQueue"] == {
        **capped,
        "targets": [capped, empty, empty],
        "projects": [capped],
    }
    assert response.data["project"]["evaluationQueue"] == {
        **capped,
        "targets": [capped, empty, empty],
    }
    assert response.data["projectEvaluator"]["runSummary"] == capped


async def test_evaluation_queue_reads_each_evaluators_queue_once_per_request(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with db() as session:
        project = await _add_project(session)
    project_evaluator_ids = [(await _seed_criteria(db, project.id))[1] for _ in range(3)]
    load_queues = current_queue.load_project_evaluator_queues
    requested: list[int] = []

    async def counting_load_queues(db: DbSessionFactory, ids: list[int]) -> Any:
        requested.extend(ids)
        return await load_queues(db, ids)

    for module in (project_evaluator_queues_module, current_queue):
        monkeypatch.setattr(module, "load_project_evaluator_queues", counting_load_queues)

    response = await gql_client.execute(
        """query ($project: ID!) {
            evaluationQueue { projects { queuedCount } }
            project: node(id: $project) {
                ... on Project {
                    evaluationQueue { queuedCount }
                    evaluators(first: 100) { edges { node { runSummary { queuedCount } } } }
                }
            }
        }""",
        variables={"project": str(GlobalID("Project", str(project.id)))},
    )

    assert not response.errors and response.data
    assert sorted(requested) == sorted(project_evaluator_ids)


async def test_evaluation_queue_projects(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    async with db() as session:
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{uuid.uuid4().hex[:8]}"),
            kind="BUILTIN",
            key=uuid.uuid4().hex,
            input_schema={},
            output_configs=[],
        )
        session.add(evaluator)
        await session.flush()
        units: list[Any] = []
        project_names: list[str] = []
        # One queued span evaluation and two finished ones; two queued span evaluations and
        # a queued trace evaluation.
        for queued_spans, finished_spans, queued_traces in ((1, 2, 0), (2, 0, 1)):
            project = await _add_project(session)
            project_names.append(project.name)
            trace = await _add_trace(session, project)
            project_evaluators: dict[str, models.ProjectEvaluator] = {}
            for evaluation_target in ("SPAN", "TRACE"):
                project_evaluators[evaluation_target] = models.ProjectEvaluator(
                    trace_project=models.Project(name=f"project-evaluator-{uuid.uuid4().hex}"),
                    project_id=project.id,
                    evaluator_id=evaluator.id,
                    name=Identifier(f"project-evaluator-{uuid.uuid4().hex[:8]}"),
                    evaluation_target=evaluation_target,
                    filter_condition="",
                    sampling_rate=1.0,
                )
            session.add_all(project_evaluators.values())
            await session.flush()
            for status in ["PENDING"] * queued_spans + ["DONE"] * finished_spans:
                span = await _add_span(session, trace)
                units.append(
                    models.EvalWorkUnit(
                        span_rowid=span.id,
                        project_evaluator_id=project_evaluators["SPAN"].id,
                        status=status,
                    )
                )
            if queued_traces:
                units.append(
                    models.EvalTraceWorkUnit(
                        trace_rowid=trace.id,
                        project_evaluator_id=project_evaluators["TRACE"].id,
                        decided_through=datetime.now(timezone.utc),
                    )
                )
        session.add_all(units)
    fewer_queued, more_queued = project_names

    response = await gql_client.execute(
        """query {
            evaluationQueue {
                projects { project { name } queuedCount }
                top: projects(first: 1) { project { name } queuedCount }
            }
        }"""
    )

    assert not response.errors and response.data
    queue = response.data["evaluationQueue"]
    assert queue["projects"] == [
        {"project": {"name": more_queued}, "queuedCount": 3},
        {"project": {"name": fewer_queued}, "queuedCount": 1},
    ]
    assert queue["top"] == queue["projects"][:1]


async def test_project_evaluators(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    now = datetime.now(timezone.utc)
    async with db() as session:
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{uuid.uuid4().hex[:8]}"),
            kind="BUILTIN",
            key=uuid.uuid4().hex,
            input_schema={},
            output_configs=[],
        )
        session.add(evaluator)
        await session.flush()
        projects = [await _add_project(session) for _ in range(2)]
        for minutes_ago, project, name in (
            (3, projects[0], "relevance"),
            (2, projects[1], "toxicity"),
            (1, projects[0], "toxicity"),
        ):
            session.add(
                models.ProjectEvaluator(
                    trace_project=models.Project(name=f"project-evaluator-{uuid.uuid4().hex}"),
                    project_id=project.id,
                    evaluator_id=evaluator.id,
                    name=Identifier(name),
                    evaluation_target="SPAN",
                    filter_condition="",
                    sampling_rate=1.0,
                    created_at=now - timedelta(minutes=minutes_ago),
                )
            )
        await session.flush()

    query = """query ($filter: ProjectEvaluatorFilter, $projectId: ID) {
        projectEvaluators(first: 100, filter: $filter, projectId: $projectId) {
            edges { node { name project { name } } }
        }
    }"""

    async def evaluators(**variables: Any) -> list[tuple[str, str]]:
        response = await gql_client.execute(query, variables)
        assert not response.errors and response.data
        return [
            (edge["node"]["name"], edge["node"]["project"]["name"])
            for edge in response.data["projectEvaluators"]["edges"]
        ]

    first, second = (project.name for project in projects)
    assert await evaluators() == [
        ("toxicity", first),
        ("toxicity", second),
        ("relevance", first),
    ]
    assert await evaluators(projectId=str(GlobalID("Project", str(projects[0].id)))) == [
        ("toxicity", first),
        ("relevance", first),
    ]
    assert await evaluators(filter={"col": "name", "value": "TOX"}) == [
        ("toxicity", first),
        ("toxicity", second),
    ]
    count = await gql_client.execute("query { projectEvaluatorCount }")
    assert count.data == {"projectEvaluatorCount": 3}


async def test_dataset_evaluators(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    async with db() as session:
        builtin = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{uuid.uuid4().hex[:8]}"),
            kind="BUILTIN",
            key=uuid.uuid4().hex,
            input_schema={},
            output_configs=[],
        )
        prompt = models.Prompt(name=Identifier(f"prompt-{uuid.uuid4().hex[:8]}"), metadata_={})
        session.add_all([builtin, prompt])
        await session.flush()
        llm = models.LLMEvaluator(
            name=Identifier(f"evaluator-{uuid.uuid4().hex[:8]}"),
            metadata_={},
            prompt_id=prompt.id,
            output_configs=[],
        )
        alpha = models.Dataset(name="alpha", metadata_={})
        beta = models.Dataset(name="beta", metadata_={})
        session.add_all([llm, alpha, beta])
        await session.flush()
        created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        # Inserted in descending id order, so PostgreSQL scans ties in the
        # opposite order from the id tiebreak and the assertions below fail
        # without it. SQLite always scans in id order.
        for row_id, dataset, evaluator, name in (
            (4, beta, builtin, "accuracy"),
            (3, beta, llm, "relevance"),
            (2, alpha, llm, "toxicity"),
            (1, alpha, builtin, "relevance"),
        ):
            session.add(
                models.DatasetEvaluators(
                    id=row_id,
                    dataset_id=dataset.id,
                    evaluator_id=evaluator.id,
                    name=Identifier(name),
                    input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                    project=models.Project(name=f"dataset-evaluator-{uuid.uuid4().hex}"),
                    created_at=created_at + timedelta(minutes=row_id),
                )
            )
            await session.flush()

    query = """query (
        $first: Int!, $after: String, $sort: DatasetEvaluatorSort, $filter: DatasetEvaluatorFilter
    ) {
        datasetEvaluators(first: $first, after: $after, sort: $sort, filter: $filter) {
            edges { node { name dataset { name } } }
            pageInfo { hasNextPage endCursor }
        }
    }"""

    async def page(**variables: Any) -> tuple[list[tuple[str, str]], dict[str, Any]]:
        response = await gql_client.execute(query, {"first": 100, **variables})
        assert not response.errors and response.data
        connection = response.data["datasetEvaluators"]
        return [
            (edge["node"]["name"], edge["node"]["dataset"]["name"]) for edge in connection["edges"]
        ], connection["pageInfo"]

    by_name = [
        ("accuracy", "beta"),
        ("relevance", "alpha"),
        ("relevance", "beta"),
        ("toxicity", "alpha"),
    ]
    assert (await page())[0] == by_name

    paged: list[tuple[str, str]] = []
    after = None
    while True:
        rows, page_info = await page(first=1, after=after)
        paged.extend(rows)
        if not page_info["hasNextPage"]:
            break
        after = page_info["endCursor"]
    assert paged == by_name

    assert (await page(filter={"col": "name", "value": "TOX"}))[0] == [("toxicity", "alpha")]
    assert (await page(filter={"col": "name", "value": "BETA"}))[0] == [
        ("accuracy", "beta"),
        ("relevance", "beta"),
    ]
    assert (await page(sort={"col": "kind", "dir": "asc"}))[0] == [
        ("relevance", "alpha"),
        ("accuracy", "beta"),
        ("toxicity", "alpha"),
        ("relevance", "beta"),
    ]
    assert (await page(sort={"col": "name", "dir": "desc"}))[0] == [
        ("toxicity", "alpha"),
        ("relevance", "alpha"),
        ("relevance", "beta"),
        ("accuracy", "beta"),
    ]
    count = await gql_client.execute("query { datasetEvaluatorCount }")
    assert count.data == {"datasetEvaluatorCount": 4}

    newest = await gql_client.execute(
        """query {
            datasetEvaluators(first: 100, sort: {col: createdAt, dir: desc}) {
                edges { node { name createdAt } }
            }
        }"""
    )
    assert not newest.errors and newest.data
    assert [
        (edge["node"]["name"], datetime.fromisoformat(edge["node"]["createdAt"]))
        for edge in newest.data["datasetEvaluators"]["edges"]
    ] == [
        ("accuracy", created_at + timedelta(minutes=4)),
        ("relevance", created_at + timedelta(minutes=3)),
        ("toxicity", created_at + timedelta(minutes=2)),
        ("relevance", created_at + timedelta(minutes=1)),
    ]

    # A dataset's own field lists only that dataset's evaluators, and its name
    # filter does not match the dataset's name.
    dataset_query = """query ($id: ID!, $filter: DatasetEvaluatorFilter) {
        node(id: $id) {
            ... on Dataset {
                datasetEvaluators(first: 50, filter: $filter) { edges { node { name } } }
            }
        }
    }"""

    async def dataset_page(dataset: models.Dataset, **variables: Any) -> list[str]:
        response = await gql_client.execute(
            dataset_query, {"id": str(GlobalID("Dataset", str(dataset.id))), **variables}
        )
        assert not response.errors and response.data
        return [
            edge["node"]["name"] for edge in response.data["node"]["datasetEvaluators"]["edges"]
        ]

    assert await dataset_page(alpha) == ["relevance", "toxicity"]
    assert await dataset_page(beta) == ["accuracy", "relevance"]
    assert await dataset_page(alpha, filter={"col": "name", "value": "alpha"}) == []


async def test_evaluator_lists_survive_a_delete_during_the_request(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with db() as session:
        dataset = models.Dataset(name=f"dataset-{uuid.uuid4().hex[:8]}", metadata_={})
        project = await _add_project(session)
        session.add(dataset)
        await session.flush()
        evaluators: list[models.LLMEvaluator] = []
        for _ in range(2):
            prompt = models.Prompt(name=Identifier(f"prompt-{uuid.uuid4().hex[:8]}"), metadata_={})
            session.add(prompt)
            await session.flush()
            evaluator = models.LLMEvaluator(
                name=Identifier(f"evaluator-{uuid.uuid4().hex[:8]}"),
                metadata_={},
                prompt_id=prompt.id,
                output_configs=[],
            )
            session.add(evaluator)
            evaluators.append(evaluator)
        await session.flush()
        dataset_evaluator = models.DatasetEvaluators(
            dataset_id=dataset.id,
            evaluator_id=evaluators[0].id,
            name=Identifier("dataset-binding"),
            input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
            project=models.Project(name=f"dataset-evaluator-{uuid.uuid4().hex}"),
        )
        project_evaluator = models.ProjectEvaluator(
            project_id=project.id,
            evaluator_id=evaluators[1].id,
            trace_project=models.Project(name=f"project-evaluator-{uuid.uuid4().hex}"),
            name=Identifier("project-binding"),
            evaluation_target="SPAN",
            filter_condition="",
            sampling_rate=1.0,
        )
        session.add_all([dataset_evaluator, project_evaluator])
        await session.flush()

    # Deletes after the lists are read, before any row field loads.
    deleted = False

    async def delete_bindings() -> None:
        nonlocal deleted
        if deleted:
            return
        deleted = True
        async with db() as session:
            for tombstone, binding_id in (
                (tombstone_dataset_evaluators, dataset_evaluator.id),
                (tombstone_project_evaluators, project_evaluator.id),
            ):
                await tombstone(
                    session,
                    binding_ids=[binding_id],
                    collect_unused_evaluator=True,
                    delete_associated_prompt_or_decision=True,
                )

    for loader_class in (
        DatasetEvaluatorsByIdDataLoader,
        ProjectEvaluatorByIdDataLoader,
        EvaluatorByIdDataLoader,
    ):

        async def load_after_delete(
            self: Any, keys: list[int], load: Any = loader_class._load_fn
        ) -> Any:
            await delete_bindings()
            return await load(self, keys)

        monkeypatch.setattr(loader_class, "_load_fn", load_after_delete)

    response = await gql_client.execute(
        """query {
            projectEvaluators(first: 100) {
                edges { node { name evaluator { kind } } }
            }
            datasetEvaluators(first: 100, sort: {col: createdAt, dir: desc}) {
                edges { node { name evaluator { kind } } }
            }
        }"""
    )

    assert not response.errors and response.data
    assert response.data == {
        "projectEvaluators": {
            "edges": [{"node": {"name": "project-binding", "evaluator": {"kind": "LLM"}}}]
        },
        "datasetEvaluators": {
            "edges": [{"node": {"name": "dataset-binding", "evaluator": {"kind": "LLM"}}}]
        },
    }


async def test_agents_config_returns_env_values(
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHOENIX_AGENTS_COLLECTOR_ENDPOINT", "http://collector.example:4318")
    monkeypatch.setenv("PHOENIX_AGENTS_ASSISTANT_PROJECT_NAME", "custom_assistant")
    monkeypatch.setenv("PHOENIX_AGENTS_FORCE_TRACING", "true")
    monkeypatch.setenv("PHOENIX_ALLOW_EXTERNAL_RESOURCES", "true")
    monkeypatch.setenv("PHOENIX_AGENTS_DISABLE_WEB_ACCESS", "false")
    query = """
      query {
        agentsConfig {
          collectorEndpoint
          assistantProjectName
          forceTracing
          webAccessEnabled
          allowLocalTraces
          allowRemoteExport
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert (data := response.data) is not None
    assert data["agentsConfig"] == {
        "collectorEndpoint": "http://collector.example:4318",
        "assistantProjectName": "custom_assistant",
        "forceTracing": True,
        "webAccessEnabled": True,
        "allowLocalTraces": True,
        "allowRemoteExport": True,
    }


async def test_agents_config_defaults_when_env_unset(
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PHOENIX_AGENTS_COLLECTOR_ENDPOINT", raising=False)
    monkeypatch.delenv("PHOENIX_AGENTS_ASSISTANT_PROJECT_NAME", raising=False)
    monkeypatch.delenv("PHOENIX_AGENTS_FORCE_TRACING", raising=False)
    monkeypatch.delenv("PHOENIX_AGENTS_DISABLE_WEB_ACCESS", raising=False)
    monkeypatch.delenv("PHOENIX_ALLOW_EXTERNAL_RESOURCES", raising=False)
    query = """
      query {
        agentsConfig {
          collectorEndpoint
          assistantProjectName
          forceTracing
          webAccessEnabled
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert (data := response.data) is not None
    assert data["agentsConfig"] == {
        "collectorEndpoint": None,
        "assistantProjectName": "assistant_agent",
        "forceTracing": False,
        "webAccessEnabled": True,
    }


@pytest.mark.parametrize(
    ("allow_external_resources", "disable_web_access", "expected"),
    [
        ("true", "false", True),
        ("false", "false", False),
        ("true", "true", False),
    ],
)
async def test_agents_config_web_access_respects_env_flags(
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
    allow_external_resources: str,
    disable_web_access: str,
    expected: bool,
) -> None:
    monkeypatch.setenv("PHOENIX_ALLOW_EXTERNAL_RESOURCES", allow_external_resources)
    monkeypatch.setenv("PHOENIX_AGENTS_DISABLE_WEB_ACCESS", disable_web_access)
    query = """
      query {
        agentsConfig {
          webAccessEnabled
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert (data := response.data) is not None
    assert data["agentsConfig"] == {"webAccessEnabled": expected}


_MODEL_COST_MANIFEST_QUERY = """
  query {
    modelCostManifest {
      generatedAt
    }
  }
"""


async def test_model_cost_manifest_is_null_without_a_marker(
    gql_client: AsyncGraphQLClient,
) -> None:
    response = await gql_client.execute(query=_MODEL_COST_MANIFEST_QUERY)
    assert not response.errors
    assert response.data == {"modelCostManifest": None}


async def test_model_cost_manifest_returns_the_marker(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    async with db() as session:
        session.add(
            models.SystemState(
                key="cost_tracking.model_cost_manifest",
                value={"generated_at": "2099-01-01T00:00:00+00:00"},
            )
        )
    response = await gql_client.execute(query=_MODEL_COST_MANIFEST_QUERY)
    assert not response.errors
    assert response.data == {
        "modelCostManifest": {
            "generatedAt": "2099-01-01T00:00:00+00:00",
        }
    }


@pytest.fixture
async def prompts_for_filtering(
    db: DbSessionFactory,
) -> None:
    """
    Insert test prompts with different names for testing filtering functionality.
    """
    async with db() as session:
        # Create prompts with different names to test filtering
        prompts = [
            models.Prompt(
                name=Identifier(root="test_prompt_one"),
                description="First test prompt",
                metadata_={"type": "test"},
                created_at=datetime(2024, 1, 2, tzinfo=timezone.utc),
            ),
            models.Prompt(
                name=Identifier(root="test_prompt_two"),
                description="Second test prompt",
                metadata_={"type": "test"},
                created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
            ),
            models.Prompt(
                name=Identifier(root="production_prompt"),
                description="Production prompt",
                metadata_={"type": "production"},
                created_at=datetime(2024, 1, 3, tzinfo=timezone.utc),
            ),
        ]

        for prompt in prompts:
            session.add(prompt)

        await session.flush()  # Flush to get IDs for creating versions

        # Create a prompt version for each prompt
        for prompt in prompts:
            prompt_version = models.PromptVersion(
                prompt_id=prompt.id,
                description=f"Version for {prompt.name.root}",
                template_type=PromptTemplateType.STRING,
                template_format=PromptTemplateFormat.F_STRING,
                template=PromptStringTemplate(type="string", template="Hello, {name}!"),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-3.5-turbo",
                metadata_={},
            )
            session.add(prompt_version)

        await session.commit()


@pytest.fixture
async def prompt_with_multiple_versions(
    db: DbSessionFactory,
) -> tuple[models.Prompt, list[models.PromptVersion]]:
    """
    Create a prompt with three versions for testing isLatest resolver.
    Returns the prompt and list of versions (oldest first).
    """
    async with db() as session:
        prompt = models.Prompt(
            name=Identifier(root="multi_version_prompt"),
            description="Prompt with multiple versions",
            metadata_={"type": "test"},
        )
        session.add(prompt)
        await session.flush()

        versions = []
        for i in range(3):
            version = models.PromptVersion(
                prompt_id=prompt.id,
                description=f"Version {i + 1}",
                template_type=PromptTemplateType.STRING,
                template_format=PromptTemplateFormat.F_STRING,
                template=PromptStringTemplate(type="string", template=f"Hello v{i + 1}!"),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-3.5-turbo",
                metadata_={},
            )
            session.add(version)
            await session.flush()
            versions.append(version)

        await session.commit()
        return prompt, versions


@pytest.fixture
async def projects_with_and_without_experiments(
    db: DbSessionFactory,
) -> None:
    """
    Insert two projects, one that contains traces from an experiment and the other that does not.
    """
    async with db() as session:
        await session.scalar(
            insert(models.Project)
            .returning(models.Project.id)
            .values(
                name="non-experiment-project-name",
                description="non-experiment-project-description",
            )
        )
        await session.scalar(
            insert(models.Project)
            .returning(models.Project.id)
            .values(
                name="experiment-project-name",
                description="experiment-project-description",
            )
        )
        dataset_id = await session.scalar(
            insert(models.Dataset)
            .returning(models.Dataset.id)
            .values(name="dataset-name", metadata_={})
        )
        version_id = await session.scalar(
            insert(models.DatasetVersion)
            .returning(models.DatasetVersion.id)
            .values(dataset_id=dataset_id, metadata_={})
        )
        await session.scalar(
            insert(models.Experiment)
            .returning(models.Experiment.id)
            .values(
                dataset_id=dataset_id,
                dataset_version_id=version_id,
                name="experiment-name",
                repetitions=1,
                metadata_={},
                project_name="experiment-project-name",
            )
        )


@pytest.fixture
async def projects_with_and_without_dataset_evaluators(
    db: DbSessionFactory,
    seed_languages: None,
) -> None:
    """
    Insert two projects, one that is associated with a dataset evaluator and the other that is not.
    """
    async with db() as session:
        non_dataset_evaluator_project = models.Project(
            name="non-dataset-evaluator-project-name",
            description="non-dataset-evaluator-project-description",
        )
        dataset_evaluator_project = models.Project(
            name="dataset-evaluator-project-name",
            description="dataset-evaluator-project-description",
        )
        session.add(non_dataset_evaluator_project)
        session.add(dataset_evaluator_project)
        await session.flush()

        dataset = models.Dataset(
            name="dataset-name",
            metadata_={},
        )
        session.add(dataset)
        await session.flush()

        code_evaluator = models.CodeEvaluator(
            name=Identifier(root="test-evaluator"),
            description="Test evaluator",
            metadata_={},
            language="PYTHON",
        )
        session.add(code_evaluator)
        await session.flush()

        dataset_evaluator = models.DatasetEvaluators(
            dataset_id=dataset.id,
            evaluator_id=code_evaluator.id,
            name=Identifier(root="test-dataset-evaluator"),
            input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
            project_id=dataset_evaluator_project.id,
        )
        session.add(dataset_evaluator)
        await session.flush()


@pytest.fixture
async def project_with_a_project_evaluator_trace_project(
    db: DbSessionFactory,
) -> None:
    """Insert an evaluated project plus an evaluator whose trace project must stay hidden."""
    async with db() as session:
        evaluated_project = models.Project(name="evaluated-project-name")
        # An arbitrary name: the listing exclusion keys off the FK, not a name pattern.
        trace_project = models.Project(name="trace-sink-name")
        session.add_all([evaluated_project, trace_project])
        await session.flush()
        evaluator = models.BuiltinEvaluator(
            name=Identifier(root="listing-test-evaluator"),
            kind="BUILTIN",
            key="listing-test-key",
            input_schema={},
            output_configs=[],
        )
        session.add(evaluator)
        await session.flush()
        session.add(
            models.ProjectEvaluator(
                project_id=evaluated_project.id,
                evaluator_id=evaluator.id,
                trace_project=trace_project,
                name=Identifier(root="listing-test-project-evaluator"),
                evaluation_target="SPAN",
                filter_condition="",
                sampling_rate=1.0,
            )
        )
        await session.flush()


async def test_projects_omits_project_evaluator_trace_projects(
    gql_client: AsyncGraphQLClient,
    project_with_a_project_evaluator_trace_project: Any,
) -> None:
    query = """
      query {
        projects(first: 50) {
          edges {
            project: node {
              name
            }
          }
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert response.data == {
        "projects": {"edges": [{"project": {"name": "evaluated-project-name"}}]}
    }


@pytest.fixture
async def playground_project_with_an_experiment(
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        session.add(models.Project(name=PLAYGROUND_PROJECT_NAME))
        dataset = models.Dataset(name="playground-dataset-name", metadata_={})
        session.add(dataset)
        await session.flush()
        version = models.DatasetVersion(dataset_id=dataset.id, metadata_={})
        session.add(version)
        await session.flush()
        session.add(
            models.Experiment(
                dataset_id=dataset.id,
                dataset_version_id=version.id,
                name="playground-experiment-name",
                repetitions=1,
                metadata_={},
                project_name=PLAYGROUND_PROJECT_NAME,
            )
        )
        await session.flush()


@pytest.mark.parametrize(
    "project_filter, expected_names",
    [
        pytest.param(
            None,
            ["evaluated-project-name", "non-experiment-project-name", PLAYGROUND_PROJECT_NAME],
            id="default",
        ),
        pytest.param(
            {"kinds": ["STANDARD"]},
            ["evaluated-project-name", "non-experiment-project-name"],
            id="standard",
        ),
        pytest.param({"kinds": ["PLAYGROUND"]}, [PLAYGROUND_PROJECT_NAME], id="playground"),
        pytest.param({"kinds": ["EXPERIMENT"]}, ["experiment-project-name"], id="experiment"),
        pytest.param({"kinds": ["EVALUATOR"]}, ["trace-sink-name"], id="evaluator"),
        pytest.param(
            {"kinds": ["EXPERIMENT", "EVALUATOR"]},
            ["experiment-project-name", "trace-sink-name"],
            id="experiment-and-evaluator",
        ),
        pytest.param({"kinds": []}, [], id="none"),
        pytest.param(
            {"col": "name", "value": "experiment"},
            ["non-experiment-project-name"],
            id="name-with-default-kinds",
        ),
        pytest.param(
            {"col": "name", "value": "experiment", "kinds": ["STANDARD", "EXPERIMENT"]},
            ["experiment-project-name", "non-experiment-project-name"],
            id="name-and-kinds",
        ),
    ],
)
async def test_projects_filters_by_kind(
    gql_client: AsyncGraphQLClient,
    projects_with_and_without_experiments: Any,
    project_with_a_project_evaluator_trace_project: Any,
    playground_project_with_an_experiment: Any,
    project_filter: Optional[dict[str, Any]],
    expected_names: list[str],
) -> None:
    query = """
      query ($filter: ProjectFilter) {
        projects(first: 50, filter: $filter) {
          edges {
            project: node {
              name
            }
          }
        }
      }
    """
    variables = {} if project_filter is None else {"filter": project_filter}
    response = await gql_client.execute(query=query, variables=variables)
    assert not response.errors
    assert response.data is not None
    names = sorted(edge["project"]["name"] for edge in response.data["projects"]["edges"])
    assert names == expected_names


async def test_projects_filters_dataset_evaluator_projects_as_evaluators(
    gql_client: AsyncGraphQLClient,
    projects_with_and_without_dataset_evaluators: Any,
) -> None:
    query = """
      query {
        projects(first: 50, filter: {kinds: [EVALUATOR]}) {
          edges {
            project: node {
              name
            }
          }
        }
      }
    """
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert response.data == {
        "projects": {"edges": [{"project": {"name": "dataset-evaluator-project-name"}}]}
    }


async def test_experiment_run_metric_comparisons(
    gql_client: AsyncGraphQLClient,
    experiment_run_metric_comparison_experiments: tuple[
        models.Experiment, tuple[models.Experiment, ...]
    ],
) -> None:
    query = """
      query ($baseExperimentId: ID!, $compareExperimentIds: [ID!]!) {
        experimentRunMetricComparisons(
          baseExperimentId: $baseExperimentId
          compareExperimentIds: $compareExperimentIds
        ) {
          latency {
            numRunsImproved
            numRunsRegressed
            numRunsEqual
            numRunsWithoutComparison
          }
          totalTokenCount {
            numRunsImproved
            numRunsRegressed
            numRunsEqual
            numRunsWithoutComparison
          }
          promptTokenCount {
            numRunsImproved
            numRunsRegressed
            numRunsEqual
            numRunsWithoutComparison
          }
          completionTokenCount {
            numRunsImproved
            numRunsRegressed
            numRunsEqual
            numRunsWithoutComparison
          }
          totalCost {
            numRunsImproved
            numRunsRegressed
            numRunsEqual
            numRunsWithoutComparison
          }
          promptCost {
            numRunsImproved
            numRunsRegressed
            numRunsEqual
            numRunsWithoutComparison
          }
          completionCost {
            numRunsImproved
            numRunsRegressed
            numRunsEqual
            numRunsWithoutComparison
          }
        }
      }
    """
    base_experiment, compare_experiments = experiment_run_metric_comparison_experiments
    variables = {
        "baseExperimentId": str(GlobalID("Experiment", str(base_experiment.id))),
        "compareExperimentIds": [
            str(GlobalID("Experiment", str(experiment.id))) for experiment in compare_experiments
        ],
    }
    response = await gql_client.execute(query=query, variables=variables)
    assert not response.errors
    assert response.data is not None
    assert response.data == {
        "experimentRunMetricComparisons": {
            "latency": {
                "numRunsImproved": 2,
                "numRunsRegressed": 1,
                "numRunsEqual": 1,
                "numRunsWithoutComparison": 1,
            },
            "totalTokenCount": {
                "numRunsImproved": 1,
                "numRunsRegressed": 1,
                "numRunsEqual": 1,
                "numRunsWithoutComparison": 2,
            },
            "promptTokenCount": {
                "numRunsImproved": 1,
                "numRunsRegressed": 1,
                "numRunsEqual": 1,
                "numRunsWithoutComparison": 2,
            },
            "completionTokenCount": {
                "numRunsImproved": 1,
                "numRunsRegressed": 1,
                "numRunsEqual": 1,
                "numRunsWithoutComparison": 2,
            },
            "totalCost": {
                "numRunsImproved": 1,
                "numRunsRegressed": 1,
                "numRunsEqual": 1,
                "numRunsWithoutComparison": 2,
            },
            "promptCost": {
                "numRunsImproved": 1,
                "numRunsRegressed": 1,
                "numRunsEqual": 1,
                "numRunsWithoutComparison": 2,
            },
            "completionCost": {
                "numRunsImproved": 1,
                "numRunsRegressed": 1,
                "numRunsEqual": 1,
                "numRunsWithoutComparison": 2,
            },
        },
    }


@dataclass
class SpanCost:
    total_tokens: Optional[int]
    prompt_tokens: Optional[int]
    completion_tokens: Optional[int]
    total_cost: Optional[float]
    prompt_cost: Optional[float]
    completion_cost: Optional[float]


@dataclass
class ExperimentRunMetricValues:
    latency_ms: float
    span_cost: Optional[SpanCost]


@pytest.fixture
async def experiment_run_metric_comparison_experiments(
    db: DbSessionFactory,
) -> tuple[models.Experiment, tuple[models.Experiment, ...]]:
    """
    Creates experiments with the following latency values for each example:

    Example    Base Experiment    Compare Experiment 1    Compare Experiment 2
    -------    ---------------    --------------------    -------------------
    1          1                  2                       2
    2          3                  2                       1
    3          2                  2                       missing
    4          1                  2                       2
    5          3                  missing                 missing

    And the following token and cost values:

    Example    Base Experiment    Compare Experiment 1    Compare Experiment 2
    -------    ---------------    --------------------    -------------------
    1          missing            2                       2
    2          3                  2                       1
    3          2                  2                       missing
    4          1                  2                       2
    5          3                  missing                 missing

    Note these tables are the same, except we test the case of a missing span cost
    for the base experiment. This is because latency is required for any base experiment
    run, but span costs can be missing.
    """
    async with db() as session:
        dataset = models.Dataset(
            name="experiment-run-metric-comparison-dataset",
            description="Dataset for experiment run metric comparison tests",
            metadata_={"test-purpose": "experiment-run-metric-comparison"},
        )
        session.add(dataset)
        await session.flush()

        dataset_version = models.DatasetVersion(
            dataset_id=dataset.id,
            description="version-1-description",
            metadata_={"version-metadata-key": "version-metadata-value"},
        )
        session.add(dataset_version)
        await session.flush()

        examples = []
        for i in range(5):
            example = models.DatasetExample(
                dataset_id=dataset.id,
            )
            session.add(example)
            examples.append(example)
        await session.flush()

        for i, example in enumerate(examples):
            revision = models.DatasetExampleRevision(
                dataset_example_id=example.id,
                dataset_version_id=dataset_version.id,
                input={f"example-{i}-input-key": f"example-{i}-input-value"},
                output={f"example-{i}-output-key": f"example-{i}-output-value"},
                metadata_={f"example-{i}-metadata-key": f"example-{i}-metadata-value"},
                revision_kind="CREATE",
            )
            session.add(revision)

        base_experiment = models.Experiment(
            dataset_id=dataset.id,
            dataset_version_id=dataset_version.id,
            name="base-experiment",
            description="Base experiment for comparison",
            repetitions=1,
            metadata_={"experiment-type": "base"},
            project_name="test-project",
        )
        session.add(base_experiment)

        compare_experiment_1 = models.Experiment(
            dataset_id=dataset.id,
            dataset_version_id=dataset_version.id,
            name="compare-experiment-1",
            description="First comparison experiment",
            repetitions=1,
            metadata_={"experiment-type": "comparison", "version": "1"},
            project_name="test-project",
        )
        session.add(compare_experiment_1)

        compare_experiment_2 = models.Experiment(
            dataset_id=dataset.id,
            dataset_version_id=dataset_version.id,
            name="compare-experiment-2",
            description="Second comparison experiment",
            repetitions=1,
            metadata_={"experiment-type": "comparison", "version": "2"},
            project_name="test-project",
        )
        session.add(compare_experiment_2)

        await session.flush()

        project = models.Project(
            name="test-project",
            description="Test project for experiment runs",
        )
        session.add(project)
        await session.flush()

        base_time = datetime(2024, 1, 1, 12, 0, 0)
        base_experiment_run_metric_values: list[Optional[ExperimentRunMetricValues]] = [
            ExperimentRunMetricValues(1, None),
            ExperimentRunMetricValues(3, SpanCost(3, 3, 3, 3, 3, 3)),
            ExperimentRunMetricValues(2, SpanCost(2, 2, 2, 2, 2, 2)),
            ExperimentRunMetricValues(1, SpanCost(1, 1, 1, 1, 1, 1)),
            ExperimentRunMetricValues(3, SpanCost(3, 3, 3, 3, 3, 3)),
        ]
        compare_experiment_1_run_metric_values: list[Optional[ExperimentRunMetricValues]] = [
            ExperimentRunMetricValues(2, SpanCost(2, 2, 2, 2, 2, 2)),
            ExperimentRunMetricValues(2, SpanCost(2, 2, 2, 2, 2, 2)),
            ExperimentRunMetricValues(2, SpanCost(2, 2, 2, 2, 2, 2)),
            None,
        ]
        compare_experiment_2_run_metric_values: list[Optional[ExperimentRunMetricValues]] = [
            ExperimentRunMetricValues(2, SpanCost(2, 2, 2, 2, 2, 2)),
            ExperimentRunMetricValues(1, SpanCost(1, 1, 1, 1, 1, 1)),
            None,
            ExperimentRunMetricValues(2, SpanCost(2, 2, 2, 2, 2, 2)),
            None,
        ]

        for i, (example, metric_values) in enumerate(
            zip(examples, base_experiment_run_metric_values)
        ):
            if metric_values is None:
                continue
            start_time = base_time + timedelta(seconds=i * 10)
            end_time = start_time + timedelta(seconds=metric_values.latency_ms)

            trace = models.Trace(
                project_rowid=project.id,
                trace_id=str(uuid.uuid4()),
                start_time=base_time,
                end_time=base_time + timedelta(seconds=50),
            )
            session.add(trace)
            await session.flush()

            span = models.Span(
                trace_rowid=trace.id,
                span_id=f"span-{i}",
                name=f"experiment-run-{i}",
                span_kind="chain",
                start_time=start_time,
                end_time=end_time,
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

            experiment_run = models.ExperimentRun(
                experiment_id=base_experiment.id,
                dataset_example_id=example.id,
                repetition_number=1,
                output={"result": f"example-{i}-output"},
                start_time=start_time,
                end_time=end_time,
                trace_id=trace.trace_id,
            )
            session.add(experiment_run)

            if metric_values.span_cost is not None:
                span_cost = models.SpanCost(
                    span_rowid=span.id,
                    trace_rowid=trace.id,
                    span_start_time=start_time,
                    total_tokens=metric_values.span_cost.total_tokens,
                    prompt_tokens=metric_values.span_cost.prompt_tokens,
                    completion_tokens=metric_values.span_cost.completion_tokens,
                    total_cost=metric_values.span_cost.total_cost,
                    prompt_cost=metric_values.span_cost.prompt_cost,
                    completion_cost=metric_values.span_cost.completion_cost,
                )
                session.add(span_cost)

        for i, (example, metric_values) in enumerate(
            zip(examples, compare_experiment_1_run_metric_values)
        ):
            if metric_values is None:
                continue
            start_time = base_time + timedelta(seconds=i * 10)
            end_time = start_time + timedelta(seconds=metric_values.latency_ms)

            trace = models.Trace(
                project_rowid=project.id,
                trace_id=str(uuid.uuid4()),
                start_time=base_time,
                end_time=base_time + timedelta(seconds=50),
            )
            session.add(trace)
            await session.flush()

            span = models.Span(
                trace_rowid=trace.id,
                span_id=f"span-compare1-{i}",
                name=f"compare1-experiment-run-{i}",
                span_kind="chain",
                start_time=start_time,
                end_time=end_time,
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

            experiment_run = models.ExperimentRun(
                experiment_id=compare_experiment_1.id,
                dataset_example_id=example.id,
                repetition_number=1,
                output={"result": f"example-{i}-output"},
                start_time=start_time,
                end_time=end_time,
                trace_id=trace.trace_id,
            )
            session.add(experiment_run)

            if metric_values.span_cost is not None:
                span_cost = models.SpanCost(
                    span_rowid=span.id,
                    trace_rowid=trace.id,
                    span_start_time=start_time,
                    total_tokens=metric_values.span_cost.total_tokens,
                    prompt_tokens=metric_values.span_cost.prompt_tokens,
                    completion_tokens=metric_values.span_cost.completion_tokens,
                    total_cost=metric_values.span_cost.total_cost,
                    prompt_cost=metric_values.span_cost.prompt_cost,
                    completion_cost=metric_values.span_cost.completion_cost,
                )
                session.add(span_cost)

        for i, (example, metric_values) in enumerate(
            zip(examples, compare_experiment_2_run_metric_values)
        ):
            if metric_values is None:
                continue
            start_time = base_time + timedelta(seconds=i * 10)
            end_time = start_time + timedelta(seconds=metric_values.latency_ms)

            trace = models.Trace(
                project_rowid=project.id,
                trace_id=str(uuid.uuid4()),
                start_time=base_time,
                end_time=base_time + timedelta(seconds=50),
            )
            session.add(trace)
            await session.flush()

            span = models.Span(
                trace_rowid=trace.id,
                span_id=f"span-compare2-{i}",
                name=f"compare2-experiment-run-{i}",
                span_kind="chain",
                start_time=start_time,
                end_time=end_time,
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

            experiment_run = models.ExperimentRun(
                experiment_id=compare_experiment_2.id,
                dataset_example_id=example.id,
                repetition_number=1,
                output={"result": f"example-{i}-output"},
                start_time=start_time,
                end_time=end_time,
                trace_id=trace.trace_id,
            )
            session.add(experiment_run)

            if metric_values.span_cost is not None:
                span_cost = models.SpanCost(
                    span_rowid=span.id,
                    trace_rowid=trace.id,
                    span_start_time=start_time,
                    total_tokens=metric_values.span_cost.total_tokens,
                    prompt_tokens=metric_values.span_cost.prompt_tokens,
                    completion_tokens=metric_values.span_cost.completion_tokens,
                    total_cost=metric_values.span_cost.total_cost,
                    prompt_cost=metric_values.span_cost.prompt_cost,
                    completion_cost=metric_values.span_cost.completion_cost,
                )
                session.add(span_cost)

        await session.commit()

        return base_experiment, (compare_experiment_1, compare_experiment_2)


@pytest.mark.parametrize("repetitions", [1, 2])
async def test_experiment_run_metric_comparisons_identical_multi_span_experiments_are_equal(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    repetitions: int,
) -> None:
    """
    Two experiments whose runs are identical must compare as equal on every metric.

    Each run's trace has two LLM spans with 100 total tokens each, so every run costs
    200 tokens in both experiments. With repetitions, the first repetition of each example takes
    30 seconds and the second 10, in both experiments.
    """
    async with db() as session:
        dataset = models.Dataset(name="identical-experiments-dataset", metadata_={})
        session.add(dataset)
        await session.flush()
        dataset_version = models.DatasetVersion(dataset_id=dataset.id, metadata_={})
        session.add(dataset_version)
        await session.flush()
        examples = [models.DatasetExample(dataset_id=dataset.id) for _ in range(3)]
        session.add_all(examples)
        await session.flush()
        for i, example in enumerate(examples):
            session.add(
                models.DatasetExampleRevision(
                    dataset_example_id=example.id,
                    dataset_version_id=dataset_version.id,
                    input={"i": i},
                    output={},
                    metadata_={},
                    revision_kind="CREATE",
                )
            )
        project = models.Project(name="identical-experiments-project")
        session.add(project)
        experiments = [
            models.Experiment(
                dataset_id=dataset.id,
                dataset_version_id=dataset_version.id,
                name=name,
                repetitions=repetitions,
                metadata_={},
                project_name=project.name,
            )
            for name in ("base", "compare")
        ]
        session.add_all(experiments)
        await session.flush()

        base_time = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        for experiment in experiments:
            for i, example in enumerate(examples):
                for repetition_number in range(1, repetitions + 1):
                    # Repetitions run at different times, as they do in practice.
                    start_time = base_time + timedelta(minutes=10 * i + repetition_number)
                    end_time = start_time + timedelta(seconds=30 if repetition_number == 1 else 10)
                    trace = models.Trace(
                        project_rowid=project.id,
                        trace_id=str(uuid.uuid4()),
                        start_time=start_time,
                        end_time=end_time,
                    )
                    session.add(trace)
                    await session.flush()
                    for j in range(2):
                        span = models.Span(
                            trace_rowid=trace.id,
                            span_id=str(uuid.uuid4()),
                            name=f"llm-{j}",
                            span_kind="LLM",
                            start_time=start_time,
                            end_time=end_time,
                            attributes={},
                            events=[],
                            status_code="OK",
                            status_message="",
                            cumulative_error_count=0,
                            cumulative_llm_token_count_prompt=60,
                            cumulative_llm_token_count_completion=40,
                        )
                        session.add(span)
                        await session.flush()
                        session.add(
                            models.SpanCost(
                                span_rowid=span.id,
                                trace_rowid=trace.id,
                                span_start_time=start_time,
                                total_tokens=100,
                                prompt_tokens=60,
                                completion_tokens=40,
                                total_cost=1.0,
                                prompt_cost=0.6,
                                completion_cost=0.4,
                            )
                        )
                    session.add(
                        models.ExperimentRun(
                            experiment_id=experiment.id,
                            dataset_example_id=example.id,
                            repetition_number=repetition_number,
                            output={},
                            start_time=start_time,
                            end_time=end_time,
                            trace_id=trace.trace_id,
                        )
                    )
        await session.commit()
        base_experiment, compare_experiment = experiments

    query = """
      query ($baseExperimentId: ID!, $compareExperimentIds: [ID!]!) {
        experimentRunMetricComparisons(
          baseExperimentId: $baseExperimentId
          compareExperimentIds: $compareExperimentIds
        ) {
          latency { ...counts }
          totalTokenCount { ...counts }
          promptTokenCount { ...counts }
          completionTokenCount { ...counts }
          totalCost { ...counts }
          promptCost { ...counts }
          completionCost { ...counts }
        }
      }
      fragment counts on ExperimentRunMetricComparison {
        numRunsImproved
        numRunsRegressed
        numRunsEqual
        numRunsWithoutComparison
      }
    """
    response = await gql_client.execute(
        query=query,
        variables={
            "baseExperimentId": str(GlobalID("Experiment", str(base_experiment.id))),
            "compareExperimentIds": [str(GlobalID("Experiment", str(compare_experiment.id)))],
        },
    )
    assert not response.errors
    assert response.data is not None
    all_equal = {
        "numRunsImproved": 0,
        "numRunsRegressed": 0,
        "numRunsEqual": 3,
        "numRunsWithoutComparison": 0,
    }
    assert response.data["experimentRunMetricComparisons"] == {
        metric: all_equal
        for metric in (
            "latency",
            "totalTokenCount",
            "promptTokenCount",
            "completionTokenCount",
            "totalCost",
            "promptCost",
            "completionCost",
        )
    }


async def test_secrets_pagination(
    gql_client: AsyncGraphQLClient,
    secrets_for_pagination: Any,
    redactor: Redactor,
) -> None:
    """Test that secrets query supports pagination and keys filter correctly."""
    query = """
      query ($first: Int!, $after: String, $keys: [String!]) {
        secrets(first: $first, after: $after, keys: $keys) {
          edges {
            secret: node {
              id
              key
              value {
                ... on DecryptedSecret {
                  value
                }
              }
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
    """

    # ===== PAGINATION TESTS =====

    # Test first page with limit of 2
    response = await gql_client.execute(
        query=query,
        variables={"first": 2, "after": None},
    )
    assert not response.errors
    assert response.data is not None
    first_page = response.data["secrets"]
    first_page_secrets = [
        (edge["secret"]["key"], redactor.unredact(edge["secret"]["value"]["value"]))
        for edge in first_page["edges"]
    ]
    assert first_page_secrets == [("secret-a", "value-a"), ("secret-b", "value-b")]
    assert first_page["pageInfo"]["hasNextPage"] is True
    assert first_page["pageInfo"]["hasPreviousPage"] is False

    # Test second page
    after_cursor = first_page["pageInfo"]["endCursor"]
    response = await gql_client.execute(
        query=query,
        variables={"first": 2, "after": after_cursor},
    )
    assert not response.errors
    assert response.data is not None
    second_page = response.data["secrets"]
    second_page_secrets = [
        (edge["secret"]["key"], redactor.unredact(edge["secret"]["value"]["value"]))
        for edge in second_page["edges"]
    ]
    assert second_page_secrets == [("secret-c", "value-c"), ("secret-d", "value-d")]
    assert second_page["pageInfo"]["hasNextPage"] is True
    assert second_page["pageInfo"]["hasPreviousPage"] is True

    # Test third page (last page)
    after_cursor = second_page["pageInfo"]["endCursor"]
    response = await gql_client.execute(
        query=query,
        variables={"first": 2, "after": after_cursor},
    )
    assert not response.errors
    assert response.data is not None
    third_page = response.data["secrets"]
    third_page_secrets = [
        (edge["secret"]["key"], redactor.unredact(edge["secret"]["value"]["value"]))
        for edge in third_page["edges"]
    ]
    assert third_page_secrets == [("secret-e", "value-e"), ("secret-f", "value-f")]
    assert third_page["pageInfo"]["hasNextPage"] is False
    assert third_page["pageInfo"]["hasPreviousPage"] is True

    # ===== KEYS FILTER TESTS =====

    # Test filtering by specific keys
    response = await gql_client.execute(
        query=query,
        variables={"first": 10, "keys": ["secret-a", "secret-c", "secret-e"]},
    )
    assert not response.errors
    assert response.data is not None
    filtered_secrets = [
        (edge["secret"]["key"], redactor.unredact(edge["secret"]["value"]["value"]))
        for edge in response.data["secrets"]["edges"]
    ]
    assert filtered_secrets == [
        ("secret-a", "value-a"),
        ("secret-c", "value-c"),
        ("secret-e", "value-e"),
    ]

    # Test filtering with non-existent keys (should return empty)
    response = await gql_client.execute(
        query=query,
        variables={"first": 10, "keys": ["nonexistent-key"]},
    )
    assert not response.errors
    assert response.data is not None
    assert response.data["secrets"]["edges"] == []

    # Test filtering with mix of existing and non-existent keys
    response = await gql_client.execute(
        query=query,
        variables={"first": 10, "keys": ["secret-b", "nonexistent-key"]},
    )
    assert not response.errors
    assert response.data is not None
    mixed_secrets = [
        (edge["secret"]["key"], redactor.unredact(edge["secret"]["value"]["value"]))
        for edge in response.data["secrets"]["edges"]
    ]
    assert mixed_secrets == [("secret-b", "value-b")]


class TestUsersPagination:
    _QUERY = """
      query ($first: Int!, $after: String) {
        users(first: $first, after: $after) {
          edges { node { username } }
          pageInfo { hasNextPage endCursor }
        }
      }
    """

    @pytest.fixture
    async def usernames(self, db: DbSessionFactory) -> list[str]:
        """Adds users, two of them without an email, and lists every user but the SYSTEM ones."""
        async with db() as session:
            role_ids = {
                name: role_id
                for name, role_id in await session.execute(
                    select(models.UserRole.name, models.UserRole.id)
                )
            }
            for index in range(5):
                session.add(
                    models.LDAPUser(
                        email=None if index < 2 else f"user-{index}@example.com",
                        username=f"user-{index}",
                        ldap_unique_id=f"ldap-{index}",
                        user_role_id=role_ids["MEMBER"],
                    )
                )
            session.add(
                models.LDAPUser(
                    email="another-system@example.com",
                    username="another-system",
                    user_role_id=role_ids["SYSTEM"],
                )
            )
            await session.flush()
            return list(
                await session.scalars(
                    select(models.User.username)
                    .join(models.UserRole)
                    .where(models.UserRole.name != "SYSTEM")
                )
            )

    async def _fetch_page(
        self,
        *,
        app: FastAPI,
        db: DbSessionFactory,
        first: int,
        after: Optional[str] = None,
    ) -> tuple[list[str], dict[str, Any]]:
        result = await app.state.graphql_schema.execute(
            self._QUERY,
            variable_values={"first": first, "after": after},
            context_value=SimpleNamespace(auth_enabled=True, user=_phoenix_user("ADMIN"), db=db),
        )
        assert not result.errors
        assert result.data is not None
        connection = result.data["users"]
        return [edge["node"]["username"] for edge in connection["edges"]], connection["pageInfo"]

    @pytest.mark.parametrize("page_size", [1, 2, 100])
    async def test_pages_cover_every_user_once(
        self,
        app: FastAPI,
        db: DbSessionFactory,
        usernames: list[str],
        page_size: int,
    ) -> None:
        seen: list[str] = []
        after: Optional[str] = None
        has_next_page = True
        while has_next_page:
            page, page_info = await self._fetch_page(app=app, db=db, first=page_size, after=after)
            assert page
            seen.extend(page)
            after, has_next_page = page_info["endCursor"], page_info["hasNextPage"]
        assert sorted(seen) == sorted(usernames)

    async def test_a_page_loads_only_its_own_users(
        self,
        app: FastAPI,
        db: DbSessionFactory,
        usernames: list[str],
    ) -> None:
        loaded_user_ids: list[int] = []

        def record_load(user: models.User, _: Any) -> None:
            loaded_user_ids.append(user.id)

        event.listen(models.User, "load", record_load, propagate=True)
        try:
            page, page_info = await self._fetch_page(app=app, db=db, first=2)
        finally:
            event.remove(models.User, "load", record_load)

        assert len(usernames) > 3
        assert len(page) == 2
        assert page_info["hasNextPage"] is True
        assert len(loaded_user_ids) == 3  # the page, and one row to detect the next page

    async def test_a_cursor_past_the_last_user_returns_an_empty_page(
        self,
        app: FastAPI,
        db: DbSessionFactory,
        usernames: list[str],
    ) -> None:
        page, page_info = await self._fetch_page(
            app=app, db=db, first=2, after=offset_to_cursor(len(usernames) + 1)
        )
        assert page == []
        assert page_info["hasNextPage"] is False

    async def test_a_negative_cursor_returns_the_first_page(
        self,
        app: FastAPI,
        db: DbSessionFactory,
        usernames: list[str],
    ) -> None:
        first_page, _ = await self._fetch_page(app=app, db=db, first=2)
        page, page_info = await self._fetch_page(
            app=app, db=db, first=2, after=offset_to_cursor(-5)
        )
        assert page == first_page
        assert page_info["hasNextPage"] is True


@pytest.fixture
async def secrets_for_pagination(db: DbSessionFactory) -> None:
    """
    Creates multiple secrets for testing pagination and filtering.
    Creates 6 secrets for pagination tests.
    """
    encryption = EncryptionService()
    secrets = [
        models.Secret(key="secret-a", value=encryption.encrypt(b"value-a")),
        models.Secret(key="secret-b", value=encryption.encrypt(b"value-b")),
        models.Secret(key="secret-c", value=encryption.encrypt(b"value-c")),
        models.Secret(key="secret-d", value=encryption.encrypt(b"value-d")),
        models.Secret(key="secret-e", value=encryption.encrypt(b"value-e")),
        models.Secret(key="secret-f", value=encryption.encrypt(b"value-f")),
    ]
    async with db() as session:
        session.add_all(secrets)


@pytest.fixture
async def comparison_experiments(db: DbSessionFactory) -> None:
    """
    Creates a dataset with four examples, three versions, and four experiments.

                Version 1   Version 2   Version 3
    Example 1   CREATED     PATCHED     PATCHED
    Example 2               CREATED
    Example 3   CREATED     DELETED
    Example 4                           CREATED

    Experiment 1: V1 (1 repetition)
    Experiment 2: V2 (1 repetition)
    Experiment 3: V3 (2 repetitions)
    Experiment 4: V3 (1 repetition)
    """

    async with db() as session:
        dataset_id = await session.scalar(
            insert(models.Dataset)
            .returning(models.Dataset.id)
            .values(
                name="dataset-name",
                description="dataset-description",
                metadata_={"dataset-metadata-key": "dataset-metadata-value"},
            )
        )

        example_ids = (
            await session.scalars(
                insert(models.DatasetExample)
                .returning(models.DatasetExample.id)
                .values([{"dataset_id": dataset_id} for _ in range(4)])
            )
        ).all()

        version_ids = (
            await session.scalars(
                insert(models.DatasetVersion)
                .returning(models.DatasetVersion.id)
                .values(
                    [
                        {
                            "dataset_id": dataset_id,
                            "description": f"version-{index}-description",
                            "metadata_": {
                                f"version-{index}-metadata-key": f"version-{index}-metadata-value"
                            },
                        }
                        for index in range(1, 4)
                    ]
                )
            )
        ).all()

        await session.scalars(
            insert(models.DatasetExampleRevision)
            .returning(models.DatasetExampleRevision.id)
            .values(
                [
                    {
                        **revision,
                        "input": {
                            f"revision-{revision_index + 1}-input-key": f"revision-{revision_index + 1}-input-value"
                        },
                        "output": {
                            f"revision-{revision_index + 1}-output-key": f"revision-{revision_index + 1}-output-value"
                        },
                        "metadata_": {
                            f"revision-{revision_index + 1}-metadata-key": f"revision-{revision_index + 1}-metadata-value"
                        },
                    }
                    for revision_index, revision in enumerate(
                        [
                            {
                                "dataset_example_id": example_ids[0],
                                "dataset_version_id": version_ids[0],
                                "revision_kind": "CREATE",
                            },
                            {
                                "dataset_example_id": example_ids[0],
                                "dataset_version_id": version_ids[1],
                                "revision_kind": "PATCH",
                            },
                            {
                                "dataset_example_id": example_ids[0],
                                "dataset_version_id": version_ids[2],
                                "revision_kind": "PATCH",
                            },
                            {
                                "dataset_example_id": example_ids[1],
                                "dataset_version_id": version_ids[1],
                                "revision_kind": "CREATE",
                            },
                            {
                                "dataset_example_id": example_ids[2],
                                "dataset_version_id": version_ids[0],
                                "revision_kind": "CREATE",
                            },
                            {
                                "dataset_example_id": example_ids[2],
                                "dataset_version_id": version_ids[1],
                                "revision_kind": "DELETE",
                            },
                            {
                                "dataset_example_id": example_ids[3],
                                "dataset_version_id": version_ids[2],
                                "revision_kind": "CREATE",
                            },
                        ]
                    )
                ]
            )
        )

        experiment_ids = (
            await session.scalars(
                insert(models.Experiment)
                .returning(models.Experiment.id)
                .values(
                    [
                        {
                            **experiment,
                            "name": f"experiment-{experiment_index + 1}-name",
                            "description": f"experiment-{experiment_index + 1}-description",
                            "repetitions": 1,
                            "metadata_": {
                                f"experiment-{experiment_index + 1}-metadata-key": f"experiment-{experiment_index + 1}-metadata-value"
                            },
                        }
                        for experiment_index, experiment in enumerate(
                            [
                                {
                                    "dataset_id": dataset_id,
                                    "dataset_version_id": version_ids[0],
                                },
                                {
                                    "dataset_id": dataset_id,
                                    "dataset_version_id": version_ids[1],
                                },
                                {
                                    "dataset_id": dataset_id,
                                    "dataset_version_id": version_ids[2],
                                },
                                {
                                    "dataset_id": dataset_id,
                                    "dataset_version_id": version_ids[0],
                                },
                            ]
                        )
                    ]
                )
            )
        ).all()

        await session.scalars(
            insert(models.ExperimentRun)
            .returning(models.ExperimentRun.id)
            .values(
                [
                    {
                        **run,
                        "output": [
                            {"task_output": {"output": f"run-{run_index + 1}-output-value"}},
                            {"task_output": f"run-{run_index + 1}-output-value"},
                            {"task_output": run_index + 1},
                            {"task_output": ""},
                            {},
                        ][run_index % 5],
                    }
                    for run_index, run in enumerate(
                        [
                            {
                                "experiment_id": experiment_ids[0],
                                "dataset_example_id": example_ids[0],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[0],
                                "dataset_example_id": example_ids[3],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[1],
                                "dataset_example_id": example_ids[0],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[1],
                                "dataset_example_id": example_ids[1],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[2],
                                "dataset_example_id": example_ids[0],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[2],
                                "dataset_example_id": example_ids[0],
                                "trace_id": None,
                                "repetition_number": 2,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[2],
                                "dataset_example_id": example_ids[1],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[2],
                                "dataset_example_id": example_ids[1],
                                "trace_id": None,
                                "repetition_number": 2,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[3],
                                "dataset_example_id": example_ids[0],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[3],
                                "dataset_example_id": example_ids[1],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                            {
                                "experiment_id": experiment_ids[3],
                                "dataset_example_id": example_ids[3],
                                "trace_id": None,
                                "repetition_number": 1,
                                "start_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "end_time": datetime(
                                    year=2020, month=1, day=1, hour=0, minute=0, tzinfo=timezone.utc
                                ),
                                "error": None,
                            },
                        ]
                    )
                ]
            )
        )

        # Create ExperimentDatasetExample snapshot entries
        # This simulates what insert_experiment_with_examples_snapshot() does
        await session.execute(
            insert(models.ExperimentDatasetExample).values(
                [
                    # Experiment 1 (V1): examples 1 and 4
                    {
                        "experiment_id": experiment_ids[0],
                        "dataset_example_id": example_ids[0],
                        "dataset_example_revision_id": 1,  # revision 1 for example 1
                    },
                    {
                        "experiment_id": experiment_ids[0],
                        "dataset_example_id": example_ids[3],
                        "dataset_example_revision_id": 7,  # revision 7 for example 4
                    },
                    # Experiment 2 (V2): examples 1 and 2
                    {
                        "experiment_id": experiment_ids[1],
                        "dataset_example_id": example_ids[0],
                        "dataset_example_revision_id": 2,  # revision 2 for example 1
                    },
                    {
                        "experiment_id": experiment_ids[1],
                        "dataset_example_id": example_ids[1],
                        "dataset_example_revision_id": 4,  # revision 4 for example 2
                    },
                    # Experiment 3 (V3): examples 1 and 2
                    {
                        "experiment_id": experiment_ids[2],
                        "dataset_example_id": example_ids[0],
                        "dataset_example_revision_id": 3,  # revision 3 for example 1
                    },
                    {
                        "experiment_id": experiment_ids[2],
                        "dataset_example_id": example_ids[1],
                        "dataset_example_revision_id": 4,  # revision 4 for example 2
                    },
                    # Experiment 4 (V1): examples 1, 2, and 4
                    {
                        "experiment_id": experiment_ids[3],
                        "dataset_example_id": example_ids[0],
                        "dataset_example_revision_id": 1,  # revision 1 for example 1
                    },
                    {
                        "experiment_id": experiment_ids[3],
                        "dataset_example_id": example_ids[1],
                        "dataset_example_revision_id": 4,  # revision 4 for example 2
                    },
                    {
                        "experiment_id": experiment_ids[3],
                        "dataset_example_id": example_ids[3],
                        "dataset_example_revision_id": 7,  # revision 7 for example 4
                    },
                ]
            )
        )

        await session.commit()


class TestApplyChatTemplate:
    """Tests for the apply_chat_template query."""

    async def test_apply_mustache_template(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test applying Mustache template formatting to messages."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "SYSTEM",
                        "content": [
                            {"text": {"text": "You are a helpful assistant for {{ topic }}."}}
                        ],
                    },
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "Tell me about {{ subject }}."}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": {"topic": "programming", "subject": "Python"},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 2
        assert messages[0]["role"] == "SYSTEM"
        assert (
            messages[0]["content"][0]["text"]["text"]
            == "You are a helpful assistant for programming."
        )
        assert messages[1]["role"] == "USER"
        assert messages[1]["content"][0]["text"]["text"] == "Tell me about Python."

    async def test_apply_f_string_template(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test applying F-string template formatting to messages."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "Hello, {name}! How are you?"}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "F_STRING",
                "variables": {"name": "Alice"},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 1
        assert messages[0]["role"] == "USER"
        assert messages[0]["content"][0]["text"]["text"] == "Hello, Alice! How are you?"

    async def test_apply_no_template_format(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test with NONE format - content should pass through unchanged."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "Hello, {{ name }}! How are you?"}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "NONE",
                "variables": {"name": "Alice"},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 1
        # With NONE format, the template placeholders should remain unchanged
        assert messages[0]["content"][0]["text"]["text"] == "Hello, {{ name }}! How are you?"

    async def test_apply_template_with_tool_calls(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test that tool calls are preserved when applying templates."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                  ... on ToolCallContentPart {
                    toolCall {
                      toolCallId
                      toolCall {
                        name
                        arguments
                      }
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "AI",
                        "content": [
                            {
                                "toolCall": {
                                    "toolCallId": "call_123",
                                    "toolCall": {
                                        "name": "get_weather",
                                        "arguments": '{"city": "London"}',
                                    },
                                }
                            }
                        ],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": {},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 1
        assert messages[0]["role"] == "AI"
        # Find the tool call content part
        tool_call_parts = [
            part for part in messages[0]["content"] if part.get("toolCall") is not None
        ]
        assert len(tool_call_parts) == 1
        assert tool_call_parts[0]["toolCall"]["toolCallId"] == "call_123"
        assert tool_call_parts[0]["toolCall"]["toolCall"]["name"] == "get_weather"

    async def test_apply_template_with_tool_result(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test that tool results are properly handled."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                  ... on ToolResultContentPart {
                    toolResult {
                      toolCallId
                      result
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "TOOL",
                        "content": [
                            {
                                "toolResult": {
                                    "toolCallId": "call_123",
                                    "result": "The weather in London is sunny, 22°C",
                                }
                            }
                        ],
                    },
                ]
            },
            "templateOptions": {
                "format": "NONE",
                "variables": {},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 1
        assert messages[0]["role"] == "TOOL"
        # The content should be a tool result
        tool_result_parts = [
            part for part in messages[0]["content"] if part.get("toolResult") is not None
        ]
        assert len(tool_result_parts) == 1
        assert tool_result_parts[0]["toolResult"]["toolCallId"] == "call_123"

    async def test_apply_template_with_tool_result_empty_string_content(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test that tool results with empty string content create a proper ToolResultContentPart."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                  ... on ToolResultContentPart {
                    toolResult {
                      toolCallId
                      result
                    }
                  }
                }
              }
            }
          }
        """

        # Test with empty string result
        variables = {
            "template": {
                "messages": [
                    {
                        "role": "TOOL",
                        "content": [
                            {
                                "toolResult": {
                                    "toolCallId": "call_456",
                                    "result": "",
                                }
                            }
                        ],
                    },
                ]
            },
            "templateOptions": {
                "format": "NONE",
                "variables": {},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 1
        assert messages[0]["role"] == "TOOL"
        # The content should be a tool result with empty string
        tool_result_parts = [
            part for part in messages[0]["content"] if part.get("toolResult") is not None
        ]
        assert len(tool_result_parts) == 1
        assert tool_result_parts[0]["toolResult"]["toolCallId"] == "call_456"
        assert tool_result_parts[0]["toolResult"]["result"] == ""

    async def test_apply_template_multiple_messages(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test applying templates to a conversation with multiple message types."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "SYSTEM",
                        "content": [{"text": {"text": "You are a {{ role }} assistant."}}],
                    },
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "What is {{ topic }}?"}}],
                    },
                    {
                        "role": "AI",
                        "content": [{"text": {"text": "{{ topic }} is a {{ definition }}."}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": {
                    "role": "helpful",
                    "topic": "Python",
                    "definition": "programming language",
                },
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 3
        assert messages[0]["content"][0]["text"]["text"] == "You are a helpful assistant."
        assert messages[1]["content"][0]["text"]["text"] == "What is Python?"
        assert messages[2]["content"][0]["text"]["text"] == "Python is a programming language."

    async def test_apply_template_empty_variables(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test applying templates when no variables are provided."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "Hello, world!"}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": {},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 1
        assert messages[0]["content"][0]["text"]["text"] == "Hello, world!"

    async def test_apply_template_with_variables_as_json_string(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test applying templates when variables are passed as a JSON string."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "Hello, {{ name }}!"}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": '{"name": "Alice"}',  # JSON string instead of dict
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert not response.errors
        assert response.data is not None
        messages = response.data["applyChatTemplate"]["messages"]
        assert len(messages) == 1
        assert messages[0]["content"][0]["text"]["text"] == "Hello, Alice!"

    async def test_apply_template_with_invalid_json_string_variables(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test that non-dict JSON strings (like arrays) raise an error."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "Hello, {{ name }}!"}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": "[1, 2, 3]",  # JSON array string - not a dict
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert response.errors is not None
        assert len(response.errors) == 1
        assert response.errors[0].message == "Variables JSON string must parse to a dictionary"

    async def test_apply_template_with_invalid_jsonpath_returns_error(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test that invalid JSONPath expressions return a readable error message."""
        query = """
          query (
            $template: PromptChatTemplateInput!,
            $templateOptions: PromptTemplateOptions!,
            $inputMapping: EvaluatorInputMappingInput
          ) {
            applyChatTemplate(
              template: $template,
              templateOptions: $templateOptions,
              inputMapping: $inputMapping
            ) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "Hello, {{ name }}!"}}],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": {"name": "Alice"},
            },
            "inputMapping": {
                "literalMapping": {},
                "pathMapping": {"name": "[[[invalid jsonpath"},
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert response.errors is not None
        assert len(response.errors) == 1
        assert "Invalid JSONPath expression" in response.errors[0].message
        assert "name" in response.errors[0].message

    async def test_apply_template_with_missing_required_variable_returns_error(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test that missing required template variables return a readable error message."""
        query = """
          query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
            applyChatTemplate(template: $template, templateOptions: $templateOptions) {
              messages {
                role
                content {
                  ... on TextContentPart {
                    text {
                      text
                    }
                  }
                }
              }
            }
          }
        """

        variables = {
            "template": {
                "messages": [
                    {
                        "role": "USER",
                        "content": [
                            {"text": {"text": "Hello, {{ name }}! Welcome to {{ place }}."}}
                        ],
                    },
                ]
            },
            "templateOptions": {
                "format": "MUSTACHE",
                "variables": {"name": "Alice"},  # Missing 'place' variable
            },
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert response.errors is not None
        assert len(response.errors) == 1
        assert "Missing template variable(s)" in response.errors[0].message
        assert "place" in response.errors[0].message

    @pytest.mark.parametrize(
        "text, template_variables, input_mapping, expected_message",
        [
            pytest.param(
                "Reply with JSON: {answer}}",
                {"answer": "42"},
                None,
                "Invalid f-string template: Single '}' encountered in format string. "
                "To include a literal brace, double it: '{{' or '}}'.",
                id="stray-brace",
            ),
            pytest.param(
                "Reply with JSON: {answer}}",
                {"answer": "42"},
                {"literalMapping": {"answer": "42"}, "pathMapping": {}},
                "Invalid f-string template: Single '}' encountered in format string. "
                "To include a literal brace, double it: '{{' or '}}'.",
                id="stray-brace-with-input-mapping",
            ),
            pytest.param(
                "Hello {user.missing}",
                {"user": {"name": "Alice"}},
                None,
                "Template variable 'user.missing' could not be resolved",
                id="unresolved-path",
            ),
            pytest.param(
                "Score: {score:d}",
                {"score": "high"},
                None,
                "Format spec ':d' is not supported for the value of template variable 'score'",
                id="unsupported-format-spec",
            ),
            pytest.param(
                "Answer: {answer:>{width}}",
                {"answer": "42", "width": 100_000_000},
                None,
                "Format spec ':>{width}' on template variable 'answer' sets a width or "
                "precision above 1,000",
                id="width-above-limit",
            ),
        ],
    )
    async def test_apply_invalid_f_string_template_returns_client_error(
        self,
        gql_client: AsyncGraphQLClient,
        text: str,
        template_variables: dict[str, Any],
        input_mapping: Optional[dict[str, Any]],
        expected_message: str,
    ) -> None:
        query = """
          query (
            $template: PromptChatTemplateInput!,
            $templateOptions: PromptTemplateOptions!,
            $inputMapping: EvaluatorInputMappingInput
          ) {
            applyChatTemplate(
              template: $template,
              templateOptions: $templateOptions,
              inputMapping: $inputMapping
            ) {
              messages {
                role
              }
            }
          }
        """
        variables = {
            "template": {"messages": [{"role": "USER", "content": [{"text": {"text": text}}]}]},
            "templateOptions": {"format": "F_STRING", "variables": template_variables},
            "inputMapping": input_mapping,
        }

        response = await gql_client.execute(query=query, variables=variables)
        assert response.errors is not None
        assert [error.message for error in response.errors] == [expected_message]

    @pytest.mark.parametrize(
        "messages, template_variables",
        [
            pytest.param(
                # Three nested passes over 300 items would render 27 million characters.
                [
                    {
                        "role": "USER",
                        "content": [{"text": {"text": "{{#items}}" * 3 + "x" + "{{/items}}" * 3}}],
                    }
                ],
                {"items": list(range(300))},
                id="nested-sections",
            ),
            pytest.param(
                [
                    {"role": "SYSTEM", "content": [{"text": {"text": "{{text}}" * 6}}]},
                    {"role": "USER", "content": [{"text": {"text": "{{text}}" * 6}}]},
                ],
                {"text": "a" * 1_000_000},
                id="limit-spans-every-message",
            ),
        ],
    )
    async def test_template_past_render_limit_returns_client_error(
        self,
        gql_client: AsyncGraphQLClient,
        messages: list[dict[str, Any]],
        template_variables: dict[str, Any],
    ) -> None:
        variables = {
            "template": {"messages": messages},
            "templateOptions": {"format": "MUSTACHE", "variables": template_variables},
        }
        response = await gql_client.execute(query=_APPLY_CHAT_TEMPLATE_QUERY, variables=variables)
        assert response.errors is not None
        assert [error.message for error in response.errors] == [
            "Rendered template exceeds the maximum length of 10,000,000 characters"
        ]

    async def test_templates_render_off_the_event_loop(
        self,
        gql_client: AsyncGraphQLClient,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        threads_with_running_loop: list[bool] = []
        original_format = TemplateFormatter.format

        def recording_format(self: TemplateFormatter, template: str, **variables: Any) -> str:
            try:
                asyncio.get_running_loop()
            except RuntimeError:
                threads_with_running_loop.append(False)
            else:
                threads_with_running_loop.append(True)
            return original_format(self, template, **variables)

        monkeypatch.setattr(TemplateFormatter, "format", recording_format)
        variables = {
            "template": {
                "messages": [{"role": "USER", "content": [{"text": {"text": "Hi {{name}}"}}]}]
            },
            "templateOptions": {"format": "MUSTACHE", "variables": {"name": "Ada"}},
        }
        response = await gql_client.execute(query=_APPLY_CHAT_TEMPLATE_QUERY, variables=variables)
        assert not response.errors
        assert response.data == {"applyChatTemplate": {"messages": [{"role": "USER"}]}}
        assert threads_with_running_loop == [False]

    @pytest.mark.parametrize(
        "auth_enabled, role, expected_errors",
        [
            pytest.param(True, "VIEWER", ["Viewers cannot perform this action"], id="viewer"),
            pytest.param(True, "MEMBER", [], id="member"),
            pytest.param(True, "ADMIN", [], id="admin"),
            pytest.param(False, None, [], id="authentication-disabled"),
        ],
    )
    async def test_viewers_cannot_render_templates(
        self,
        app: FastAPI,
        auth_enabled: bool,
        role: Optional[UserRoleName],
        expected_errors: list[str],
    ) -> None:
        user = _phoenix_user(role) if role is not None else None
        result = await app.state.graphql_schema.execute(
            _APPLY_CHAT_TEMPLATE_QUERY,
            variable_values={
                "template": {
                    "messages": [{"role": "USER", "content": [{"text": {"text": "Hi {{name}}"}}]}]
                },
                "templateOptions": {"format": "MUSTACHE", "variables": {"name": "Ada"}},
            },
            context_value=SimpleNamespace(auth_enabled=auth_enabled, user=user),
        )
        assert [error.message for error in result.errors or []] == expected_errors
        if not expected_errors:
            assert result.data == {"applyChatTemplate": {"messages": [{"role": "USER"}]}}


_APPLY_CHAT_TEMPLATE_QUERY = """
  query ($template: PromptChatTemplateInput!, $templateOptions: PromptTemplateOptions!) {
    applyChatTemplate(template: $template, templateOptions: $templateOptions) {
      messages {
        role
      }
    }
  }
"""


class TestUserCount:
    async def test_counts_every_user_except_the_system_user(
        self,
        app: FastAPI,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            role_ids = {
                name: role_id
                for name, role_id in await session.execute(
                    select(models.UserRole.name, models.UserRole.id)
                )
            }
            for role in ("SYSTEM", "ADMIN", "MEMBER", "VIEWER"):
                session.add(
                    models.LocalUser(
                        email=f"{role.lower()}@example.com",
                        username=f"new-{role.lower()}",
                        user_role_id=role_ids[role],
                        reset_password=False,
                        password_hash=b"hash",
                        password_salt=b"salt",
                    )
                )

        result = await app.state.graphql_schema.execute(
            "query { userCount users(first: 100) { edges { node { username } } } }",
            context_value=SimpleNamespace(auth_enabled=True, user=_phoenix_user("ADMIN"), db=db),
        )

        assert not result.errors
        assert result.data is not None
        usernames = [edge["node"]["username"] for edge in result.data["users"]["edges"]]
        assert "new-system" not in usernames
        assert {"new-admin", "new-member", "new-viewer"} <= set(usernames)
        assert result.data["userCount"] == len(usernames)


class TestApiKeyCounts:
    async def test_counts_system_and_user_keys_separately(
        self,
        app: FastAPI,
        db: DbSessionFactory,
    ) -> None:
        num_keys_by_role = {"SYSTEM": 3, "ADMIN": 1, "MEMBER": 1}
        async with db() as session:
            for role, num_keys in num_keys_by_role.items():
                user = models.LocalUser(
                    email=f"{role.lower()}@example.com",
                    username=f"new-{role.lower()}",
                    user_role_id=await session.scalar(
                        select(models.UserRole.id).where(models.UserRole.name == role)
                    ),
                    reset_password=False,
                    password_hash=b"hash",
                    password_salt=b"salt",
                )
                session.add(user)
                await session.flush()
                session.add_all(
                    models.ApiKey(user_id=user.id, name=f"key-{index}") for index in range(num_keys)
                )

        result = await app.state.graphql_schema.execute(
            "query { systemApiKeyCount userApiKeyCount }",
            context_value=SimpleNamespace(auth_enabled=True, user=_phoenix_user("ADMIN"), db=db),
        )

        assert not result.errors
        assert result.data == {"systemApiKeyCount": 3, "userApiKeyCount": 2}


@pytest.mark.parametrize("field", ["userCount", "systemApiKeyCount", "userApiKeyCount"])
@pytest.mark.parametrize(
    "auth_enabled, role",
    [
        pytest.param(True, "VIEWER", id="viewer"),
        pytest.param(True, "MEMBER", id="member"),
        pytest.param(False, None, id="authentication-disabled"),
    ],
)
async def test_only_an_admin_reads_the_count(
    app: FastAPI,
    db: DbSessionFactory,
    field: str,
    auth_enabled: bool,
    role: Optional[UserRoleName],
) -> None:
    user = _phoenix_user(role) if role is not None else None
    result = await app.state.graphql_schema.execute(
        f"query {{ {field} }}",
        context_value=SimpleNamespace(auth_enabled=auth_enabled, user=user, db=db),
    )
    assert [error.message for error in result.errors or []] == [MSG_ADMIN_ONLY]
    assert result.data is None


def _phoenix_user(role: UserRoleName) -> PhoenixUser:
    user_id = UserId(1)
    return PhoenixUser(
        user_id,
        AccessTokenClaims(
            subject=user_id,
            token_id=AccessTokenId(1),
            attributes=AccessTokenAttributes(user_role=role, refresh_token_id=RefreshTokenId(1)),
        ),
    )


@pytest.fixture
async def evaluators_for_querying(
    db: DbSessionFactory,
    synced_builtin_evaluators: None,
) -> None:
    """
    Insert evaluators of different kinds for testing the evaluators query.
    Creates an LLM evaluator (with its required prompt) and associates a synced
    builtin evaluator with a dataset so it appears in results.
    """
    from sqlalchemy import select

    async with db() as session:
        # Project needed for dataset evaluator
        project = models.Project(name="eval-test-project")
        session.add(project)
        await session.flush()

        # Prompt needed for LLM evaluator
        prompt = models.Prompt(
            name=Identifier(root="llm_eval_prompt"),
            description="Prompt for LLM evaluator",
            metadata_={},
        )
        session.add(prompt)
        await session.flush()

        prompt_version = models.PromptVersion(
            prompt_id=prompt.id,
            description="v1",
            template_type=PromptTemplateType.STRING,
            template_format=PromptTemplateFormat.F_STRING,
            template=PromptStringTemplate(type="string", template="Evaluate: {input}"),
            invocation_parameters=PromptOpenAIInvocationParameters(
                type="openai", openai=PromptOpenAIInvocationParametersContent()
            ),
            model_provider=ModelProvider.OPENAI,
            model_name="gpt-4",
            metadata_={},
        )
        session.add(prompt_version)
        await session.flush()

        llm_evaluator = models.LLMEvaluator(
            name=Identifier(root="llm_eval"),
            description="An LLM evaluator",
            metadata_={},
            prompt_id=prompt.id,
            output_configs=[
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name="result",
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="good", score=1.0),
                        CategoricalAnnotationValue(label="bad", score=0.0),
                    ],
                ),
            ],
        )
        session.add(llm_evaluator)
        await session.flush()

        # Get the synced "contains" builtin evaluator from the database
        builtin_evaluator = await session.scalar(
            select(models.BuiltinEvaluator).where(models.BuiltinEvaluator.key == "contains")
        )
        assert builtin_evaluator is not None

        # Dataset and dataset evaluator linking the builtin evaluator
        # (builtin evaluators are only visible in the query when associated with a dataset)
        dataset = models.Dataset(
            name="eval-test-dataset",
            metadata_={},
        )
        session.add(dataset)
        await session.flush()

        dataset_evaluator = models.DatasetEvaluators(
            dataset_id=dataset.id,
            evaluator_id=builtin_evaluator.id,
            name=Identifier(root="builtin_dataset_eval"),
            input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
            project_id=project.id,
        )
        session.add(dataset_evaluator)
        await session.flush()


class TestEvaluatorsQuery:
    """Tests for the evaluators query."""

    _EVALUATORS_QUERY = """
      query {
        evaluators(first: 50) {
          edges {
            evaluator: node {
              id
              name
              description
              kind
            }
          }
        }
      }
    """

    async def test_evaluators_returns_all_evaluator_types(
        self,
        gql_client: AsyncGraphQLClient,
        evaluators_for_querying: Any,
    ) -> None:
        """Test that the evaluators query returns LLM and builtin evaluators with correct kinds."""
        response = await gql_client.execute(query=self._EVALUATORS_QUERY)
        assert not response.errors
        assert (data := response.data) is not None
        edges = data["evaluators"]["edges"]
        assert len(edges) == 2
        evaluators_by_name = {edge["evaluator"]["name"]: edge["evaluator"] for edge in edges}
        assert evaluators_by_name["llm_eval"]["kind"] == "LLM"
        assert evaluators_by_name["contains"]["kind"] == "BUILTIN"

    async def test_evaluators_excludes_unassociated_builtin_evaluators(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        """
        Test that builtin evaluators not associated with any dataset are excluded
        from the results.
        """
        async with db() as session:
            # Create a builtin evaluator without a dataset association
            orphan_builtin = models.BuiltinEvaluator(
                name=Identifier(root="orphan_builtin"),
                description="Orphan builtin",
                metadata_={},
                key="orphan_key",
                input_schema={"type": "object"},
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="a",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[CategoricalAnnotationValue(label="a", score=1.0)],
                    )
                ],
            )
            session.add(orphan_builtin)
            await session.flush()

        response = await gql_client.execute(query=self._EVALUATORS_QUERY)
        assert not response.errors
        assert (data := response.data) is not None
        names = {edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]}
        assert "orphan_builtin" not in names

    async def test_builtin_evaluator_used_by_multiple_datasets_appears_once(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """
        Test that a builtin evaluator associated with multiple datasets appears
        only once in the results (no duplicates from the join).
        """
        from sqlalchemy import select

        async with db() as session:
            builtin = await session.scalar(
                select(models.BuiltinEvaluator).where(models.BuiltinEvaluator.key == "exact_match")
            )
            assert builtin is not None

            project = models.Project(name="multi-dataset-project")
            session.add(project)
            await session.flush()

            datasets = [models.Dataset(name=f"dataset-{i}", metadata_={}) for i in range(3)]
            for ds in datasets:
                session.add(ds)
            await session.flush()

            for ds in datasets:
                session.add(
                    models.DatasetEvaluators(
                        dataset_id=ds.id,
                        evaluator_id=builtin.id,
                        name=Identifier(root=f"eval-for-{ds.name}"),
                        input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                        project_id=project.id,
                    )
                )
            await session.flush()

        response = await gql_client.execute(query=self._EVALUATORS_QUERY)
        assert not response.errors
        assert (data := response.data) is not None
        names = [edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]]
        assert names.count("exact_match") == 1

    async def test_evaluators_filter_by_name(
        self,
        gql_client: AsyncGraphQLClient,
        evaluators_for_querying: Any,
    ) -> None:
        """Test that evaluators can be filtered by name."""
        query = """
          query ($filter: EvaluatorFilter) {
            evaluators(first: 50, filter: $filter) {
              edges {
                evaluator: node {
                  name
                }
              }
            }
          }
        """

        # Filter by partial name match
        response = await gql_client.execute(
            query=query, variables={"filter": {"col": "name", "value": "llm"}}
        )
        assert not response.errors
        assert (data := response.data) is not None
        names = [edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]]
        assert names == ["llm_eval"]

        # Filter with no matches
        response = await gql_client.execute(
            query=query, variables={"filter": {"col": "name", "value": "nonexistent"}}
        )
        assert not response.errors
        assert response.data == {"evaluators": {"edges": []}}

    async def test_evaluators_filter_by_kinds(
        self,
        gql_client: AsyncGraphQLClient,
        evaluators_for_querying: Any,
    ) -> None:
        query = """
          query ($kinds: [EvaluatorKind!]) {
            evaluators(first: 50, kinds: $kinds, sort: { col: name, dir: asc }) {
              edges {
                evaluator: node {
                  name
                }
              }
            }
          }
        """

        async def list_evaluator_names(*, kinds: Optional[list[str]]) -> list[str]:
            response = await gql_client.execute(query=query, variables={"kinds": kinds})
            assert not response.errors
            assert (data := response.data) is not None
            return [edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]]

        assert await list_evaluator_names(kinds=["LLM"]) == ["llm_eval"]
        assert await list_evaluator_names(kinds=["BUILTIN"]) == ["contains"]
        assert await list_evaluator_names(kinds=["LLM", "BUILTIN"]) == ["contains", "llm_eval"]
        assert await list_evaluator_names(kinds=["CODE", "DECISION"]) == []
        assert await list_evaluator_names(kinds=[]) == []
        assert await list_evaluator_names(kinds=None) == ["contains", "llm_eval"]

    async def test_evaluators_excludes_project_associations_before_pagination(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        evaluators_for_querying: Any,
    ) -> None:
        from sqlalchemy import select

        async with db() as session:
            llm_evaluator = await session.scalar(
                select(models.LLMEvaluator).where(
                    models.LLMEvaluator.name == Identifier(root="llm_eval")
                )
            )
            assert llm_evaluator is not None
            project = models.Project(name="project-with-evaluator")
            trace_project = models.Project(name="project-with-evaluator-traces")
            session.add_all([project, trace_project])
            await session.flush()
            session.add(
                models.ProjectEvaluator(
                    project_id=project.id,
                    evaluator_id=llm_evaluator.id,
                    trace_project_id=trace_project.id,
                    name=Identifier(root="llm-online"),
                    filter_condition="",
                    evaluation_target="SPAN",
                    sampling_rate=1.0,
                )
            )
            await session.flush()
            project_id = str(GlobalID("Project", str(project.id)))

        query = """
          query ($excludeProjectId: ID) {
            evaluators(
              first: 1
              sort: { col: name, dir: desc }
              excludeProjectId: $excludeProjectId
            ) {
              edges {
                evaluator: node {
                  name
                }
              }
            }
          }
        """
        response = await gql_client.execute(
            query=query,
            variables={"excludeProjectId": project_id},
        )

        assert not response.errors
        assert response.data == {"evaluators": {"edges": [{"evaluator": {"name": "contains"}}]}}

    async def test_evaluators_sort_by_name(
        self,
        gql_client: AsyncGraphQLClient,
        evaluators_for_querying: Any,
    ) -> None:
        """Test that evaluators can be sorted by name."""
        query = """
          query ($sort: EvaluatorSort) {
            evaluators(first: 50, sort: $sort) {
              edges {
                evaluator: node {
                  name
                }
              }
            }
          }
        """

        # Sort ascending (default)
        response = await gql_client.execute(
            query=query, variables={"sort": {"col": "name", "dir": "asc"}}
        )
        assert not response.errors
        assert (data := response.data) is not None
        names = [edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]]
        # Sorted by DB name column: "contains" < "llm_eval"
        assert names == ["contains", "llm_eval"]

        # Sort descending
        response = await gql_client.execute(
            query=query, variables={"sort": {"col": "name", "dir": "desc"}}
        )
        assert not response.errors
        assert (data := response.data) is not None
        names = [edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]]
        assert names == ["llm_eval", "contains"]

    async def test_evaluators_sort_by_kind(
        self,
        gql_client: AsyncGraphQLClient,
        evaluators_for_querying: Any,
    ) -> None:
        """Test that evaluators can be sorted by kind."""
        query = """
          query ($sort: EvaluatorSort) {
            evaluators(first: 50, sort: $sort) {
              edges {
                evaluator: node {
                  name
                  kind
                }
              }
            }
          }
        """

        response = await gql_client.execute(
            query=query, variables={"sort": {"col": "kind", "dir": "asc"}}
        )
        assert not response.errors
        assert (data := response.data) is not None
        kinds = [edge["evaluator"]["kind"] for edge in data["evaluators"]["edges"]]
        assert kinds == sorted(kinds)

    async def test_evaluators_sort_by_updated_at(
        self,
        gql_client: AsyncGraphQLClient,
        evaluators_for_querying: Any,
    ) -> None:
        """Test that evaluators can be sorted by updatedAt without errors."""
        query = """
          query ($sort: EvaluatorSort) {
            evaluators(first: 50, sort: $sort) {
              edges {
                evaluator: node {
                  name
                  kind
                }
              }
            }
          }
        """

        # Sort ascending
        response = await gql_client.execute(
            query=query, variables={"sort": {"col": "updatedAt", "dir": "asc"}}
        )
        assert not response.errors
        assert (data := response.data) is not None
        names_asc = [edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]]
        assert len(names_asc) == 2

        # Sort descending
        response = await gql_client.execute(
            query=query, variables={"sort": {"col": "updatedAt", "dir": "desc"}}
        )
        assert not response.errors
        assert (data := response.data) is not None
        names_desc = [edge["evaluator"]["name"] for edge in data["evaluators"]["edges"]]
        assert len(names_desc) == 2
        # Both directions return the same evaluators (order may vary
        # when timestamps are close together in test fixtures)
        assert set(names_desc) == set(names_asc)

    async def test_evaluators_pagination(
        self,
        gql_client: AsyncGraphQLClient,
        evaluators_for_querying: Any,
    ) -> None:
        """Test that evaluators query supports pagination."""
        query = """
          query ($first: Int!, $after: String) {
            evaluators(first: $first, after: $after) {
              edges {
                cursor
                evaluator: node {
                  name
                }
              }
              pageInfo {
                hasNextPage
                endCursor
              }
            }
          }
        """

        # Get first page with 1 item
        response = await gql_client.execute(query=query, variables={"first": 1})
        assert not response.errors
        assert (data := response.data) is not None
        edges = data["evaluators"]["edges"]
        assert len(edges) == 1
        assert data["evaluators"]["pageInfo"]["hasNextPage"] is True

        # Get next page using cursor
        end_cursor = data["evaluators"]["pageInfo"]["endCursor"]
        response = await gql_client.execute(
            query=query, variables={"first": 1, "after": end_cursor}
        )
        assert not response.errors
        assert (data := response.data) is not None
        edges = data["evaluators"]["edges"]
        assert len(edges) == 1
        assert data["evaluators"]["pageInfo"]["hasNextPage"] is False

    async def test_evaluators_empty_result(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Test that evaluators query returns empty edges when no evaluators exist."""
        response = await gql_client.execute(query=self._EVALUATORS_QUERY)
        assert not response.errors
        assert response.data == {"evaluators": {"edges": []}}


@pytest.mark.parametrize("backend_type", list(SANDBOX_ADAPTER_METADATA.keys()))
async def test_sandbox_backends_capability_flags(
    backend_type: SandboxBackendType,
    gql_client: AsyncGraphQLClient,
    seed_sandbox_providers: None,
) -> None:
    query = """
      query {
        sandboxBackends {
          backendType
          supportedLanguages
          supportsEnvVars
          internetAccess
          supportsDependencies
        }
      }
    """
    meta = SANDBOX_ADAPTER_METADATA[backend_type]
    response = await gql_client.execute(query=query)
    assert not response.errors
    assert response.data is not None
    backends = {b["backendType"]: b for b in response.data["sandboxBackends"]}
    assert backend_type in backends, f"{backend_type} not found in sandboxBackends response"
    backend = backends[backend_type]

    assert backend["supportedLanguages"] == sorted(meta.supported_languages)
    assert backend["supportsEnvVars"] is meta.supports_env_vars, backend_type
    assert backend["internetAccess"] == meta.internet_access_capability.upper(), backend_type
    assert backend["supportsDependencies"] is meta.supports_dependencies, backend_type


_AVAILABLE_AGENT_SKILLS_QUERY = """
  query {
    availableAgentSkills {
      name
      description
      summary
    }
  }
"""


async def test_available_agent_skills_returns_the_whole_catalog(
    gql_client: AsyncGraphQLClient,
) -> None:
    response = await gql_client.execute(query=_AVAILABLE_AGENT_SKILLS_QUERY)
    assert not response.errors
    assert response.data is not None
    names = [skill["name"] for skill in response.data["availableAgentSkills"]]
    # Every skill, in catalog order: the shared root first, then the agent's own,
    # by name within each. The field takes no arguments: there is no UI state
    # that can narrow this list, because `load_skill` will load any of them from
    # any page.
    assert names == [
        "phoenix-error-analysis",
        "datasets",
        "evaluators",
        "experiments",
        "phoenix-graphql",
        "playground",
    ]
    # progressive-disclosure header is populated
    assert all(skill["description"] for skill in response.data["availableAgentSkills"])
    assert all(skill["summary"] for skill in response.data["availableAgentSkills"])


async def test_available_agent_skills_matches_what_the_agent_is_advertised(
    gql_client: AsyncGraphQLClient,
) -> None:
    """The picker and the agent read the same catalog, so neither can drift."""
    from phoenix.server.mcp.skills import PXI_SKILLS_ROOTS, load_skills

    response = await gql_client.execute(query=_AVAILABLE_AGENT_SKILLS_QUERY)
    assert not response.errors
    assert response.data is not None
    names = [skill["name"] for skill in response.data["availableAgentSkills"]]
    assert names == [skill.name for skill in load_skills(PXI_SKILLS_ROOTS)]


async def test_node_with_noninteger_payload_returns_bad_request(
    gql_client: AsyncGraphQLClient,
) -> None:
    bad_id = str(GlobalID("Trace", "abc"))
    response = await gql_client.execute(
        query="query ($id: ID!) { node(id: $id) { __typename } }",
        variables={"id": bad_id},
    )
    assert response.data is None
    assert response.errors
    assert f"Invalid node id: {bad_id}" in response.errors[0].message


@pytest.fixture
async def resources_for_search(
    db: DbSessionFactory,
) -> None:
    """
    Seed projects, datasets, experiments, and prompts where some match the
    term "chatbot" by name, some by description, and some not at all.
    """
    async with db() as session:
        session.add(models.Project(name="chatbot-project"))
        session.add(models.Project(name="other-project", description="A chatbot playground"))
        session.add(models.Project(name="unrelated-project", description="nothing to see"))

        dataset_matching_by_name = models.Dataset(name="chatbot-dataset", metadata_={})
        dataset_matching_by_description = models.Dataset(
            name="golden-questions",
            description="Examples for the CHATBOT",
            metadata_={},
        )
        unmatched_dataset = models.Dataset(name="other-dataset", metadata_={})
        session.add(dataset_matching_by_name)
        session.add(dataset_matching_by_description)
        session.add(unmatched_dataset)
        await session.flush()

        dataset_version = models.DatasetVersion(
            dataset_id=dataset_matching_by_name.id, metadata_={}
        )
        session.add(dataset_version)
        await session.flush()

        session.add(
            models.Experiment(
                dataset_id=dataset_matching_by_name.id,
                dataset_version_id=dataset_version.id,
                name="chatbot-experiment",
                repetitions=1,
                metadata_={},
            )
        )
        session.add(
            models.Experiment(
                dataset_id=dataset_matching_by_name.id,
                dataset_version_id=dataset_version.id,
                name="chatbot-ephemeral-experiment",
                repetitions=1,
                is_ephemeral=True,
                metadata_={},
            )
        )

        session.add(models.Prompt(name=Identifier(root="chatbot_prompt"), metadata_={}))
        session.add(
            models.Prompt(
                name=Identifier(root="agent_prompt"),
                description="Prompt for the chatbot",
                metadata_={},
            )
        )
        session.add(models.Prompt(name=Identifier(root="unrelated_prompt"), metadata_={}))


class TestSearchResources:
    _QUERY = """
      query ($query: String!, $limitPerType: Int! = 5) {
        searchResources(query: $query, limitPerType: $limitPerType) {
          __typename
          ... on Project { name }
          ... on Dataset { name }
          ... on Experiment { name }
          ... on Prompt { promptName: name }
        }
      }
    """

    async def test_matches_name_and_description_across_types(
        self,
        gql_client: AsyncGraphQLClient,
        resources_for_search: None,
    ) -> None:
        response = await gql_client.execute(query=self._QUERY, variables={"query": "chatbot"})
        assert response.data and not response.errors
        results = response.data["searchResources"]
        by_type: dict[str, list[str]] = {}
        for result in results:
            name = result.get("name") or result["promptName"]
            by_type.setdefault(result["__typename"], []).append(name)
        # Name matches rank before description-only matches within each type
        assert by_type["Project"] == ["chatbot-project", "other-project"]
        assert by_type["Dataset"] == ["chatbot-dataset", "golden-questions"]
        # Ephemeral (playground) experiments are excluded
        assert by_type["Experiment"] == ["chatbot-experiment"]
        assert by_type["Prompt"] == ["chatbot_prompt", "agent_prompt"]

    async def test_search_is_case_insensitive(
        self,
        gql_client: AsyncGraphQLClient,
        resources_for_search: None,
    ) -> None:
        response = await gql_client.execute(query=self._QUERY, variables={"query": "CHATBOT"})
        assert response.data and not response.errors
        assert len(response.data["searchResources"]) == 7

    async def test_blank_query_returns_no_results(
        self,
        gql_client: AsyncGraphQLClient,
        resources_for_search: None,
    ) -> None:
        response = await gql_client.execute(query=self._QUERY, variables={"query": "   "})
        assert response.data and not response.errors
        assert response.data["searchResources"] == []

    async def test_limit_per_type_caps_each_type(
        self,
        gql_client: AsyncGraphQLClient,
        resources_for_search: None,
    ) -> None:
        response = await gql_client.execute(
            query=self._QUERY, variables={"query": "chatbot", "limitPerType": 1}
        )
        assert response.data and not response.errors
        names = [
            result.get("name") or result["promptName"]
            for result in response.data["searchResources"]
        ]
        # One result per type, and the name match wins over the description match
        assert names == [
            "chatbot-project",
            "chatbot-dataset",
            "chatbot-experiment",
            "chatbot_prompt",
        ]

    async def test_like_wildcards_are_matched_literally(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            session.add(models.Project(name="a_b metrics"))
            session.add(models.Project(name="axb metrics"))
            session.add(models.Project(name="100% coverage"))
            session.add(models.Project(name="fifty coverage"))

        # "_" must not act as a single-character wildcard
        response = await gql_client.execute(query=self._QUERY, variables={"query": "a_b"})
        assert response.data and not response.errors
        names = [result["name"] for result in response.data["searchResources"]]
        assert names == ["a_b metrics"]

        # "%" must not act as a multi-character wildcard
        response = await gql_client.execute(query=self._QUERY, variables={"query": "100%"})
        assert response.data and not response.errors
        names = [result["name"] for result in response.data["searchResources"]]
        assert names == ["100% coverage"]


class TestSecretNode:
    _QUERY = """
      query($id: ID!) {
        node(id: $id) {
          __typename
          ... on Secret { key updatedAt }
        }
      }
    """

    async def test_node_for_missing_secret_returns_not_found(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        secret_id = str(GlobalID("Secret", "no-such-secret"))
        response = await gql_client.execute(query=self._QUERY, variables={"id": secret_id})
        assert response.errors
        assert len(response.errors) == 1
        assert response.errors[0].message == f"Unknown node: {secret_id}"
        # `node` is non-nullable, so a not-found error nulls the whole response.
        assert response.data is None

    async def test_node_for_existing_secret_resolves(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            session.add(
                models.Secret(key="existing-secret", value=EncryptionService().encrypt(b"value"))
            )
        secret_id = str(GlobalID("Secret", "existing-secret"))
        response = await gql_client.execute(query=self._QUERY, variables={"id": secret_id})
        assert not response.errors
        assert response.data
        assert response.data["node"]["__typename"] == "Secret"
        assert response.data["node"]["key"] == "existing-secret"
        assert response.data["node"]["updatedAt"]


class TestProjectNode:
    _QUERY = """
      query($id: ID!) {
        node(id: $id) {
          __typename
          id
          ... on Project { name }
        }
      }
    """

    async def test_node_for_deleted_project_returns_not_found(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        async with db() as session:
            project = models.Project(name="deleted-project")
            session.add(project)
            await session.flush()
            project_rowid = project.id
        async with db() as session:
            await session.execute(delete(models.Project).where(models.Project.id == project_rowid))
        project_id = str(GlobalID("Project", str(project_rowid)))
        response = await gql_client.execute(query=self._QUERY, variables={"id": project_id})
        assert response.errors
        assert len(response.errors) == 1
        assert response.errors[0].message == f"Unknown node: {project_id}"
        assert response.data is None


async def test_get_by_otel_id_finds_rows_whose_id_is_zero(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Ids pass through zero on PostgreSQL deployments that start them negative."""
    async with db() as session:
        project = await _add_project(session)
        trace = await _add_trace(session, project)
        trace.id = 0
        await session.flush()
        span = await _add_span(session, trace)
        span.id = 0
        variables = {"spanId": span.span_id, "traceId": trace.trace_id}

    response = await gql_client.execute(
        query="""
          query ($spanId: String!, $traceId: String!) {
            getSpanByOtelId(spanId: $spanId) { id }
            getTraceByOtelId(traceId: $traceId) { id }
          }
        """,
        variables=variables,
    )
    assert not response.errors
    assert response.data == {
        "getSpanByOtelId": {"id": str(GlobalID("Span", "0"))},
        "getTraceByOtelId": {"id": str(GlobalID("Trace", "0"))},
    }
