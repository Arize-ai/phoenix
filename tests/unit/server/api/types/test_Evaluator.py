import contextlib
from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Any, AsyncIterator, Optional, Sequence, Union
from unittest.mock import patch

import httpx2
import pytest
from asgi_lifespan import LifespanManager
from sqlalchemy import select, update
from strawberry.relay import GlobalID

from phoenix.config import get_env_online_eval_retention_seconds
from phoenix.db import models
from phoenix.db.eval_work import MAX_ATTEMPTS
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.types.annotation_configs import (
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    ContinuousOutputConfig,
    OptimizationDirection,
)
from phoenix.db.types.decision_evaluators import DecisionScoringConfig, PredicateScoring
from phoenix.db.types.decisions import JsonState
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
from phoenix.server import app as server_app
from phoenix.server.api.dataloaders import (
    CacheForDataLoaders,
    project_evaluator_run_counts,
    project_evaluator_scheduling,
)
from phoenix.server.api.dataloaders.record_counts import RecordCountDataLoader
from phoenix.server.api.dataloaders.span_cost_summary_by_project import (
    SpanCostSummaryByProjectDataLoader,
)
from phoenix.server.api.types.Evaluator import (
    BuiltInEvaluator,
    DatasetEvaluator,
    LLMEvaluator,
)
from phoenix.server.app import create_app
from phoenix.server.dml_event import SpanAnnotationInsertEvent
from phoenix.server.dml_event_handler import DmlEventHandler
from phoenix.server.evaluators.services.project_bindings import (
    ProjectEvaluatorPatch,
    apply_project_evaluator_patch,
)
from phoenix.server.types import DbSessionFactory, LastUpdatedAt
from tests.unit._helpers import (
    _add_project,
    _add_span,
    _add_trace,
    _count_reads_of,
    _explain_reads_of,
    _user_role_id,
)
from tests.unit.conftest import (
    TestBulkInserter,
    patch_dml_event_handler,
    patch_grpc_server,
    patch_online_eval_daemons,
)
from tests.unit.db.types.test_decision_evaluators import questions as decision_questions
from tests.unit.graphql import AsyncGraphQLClient


def _create_prompt_version(prompt_id: int, template: str, model: str) -> models.PromptVersion:
    """Helper to create a prompt version with consistent defaults."""
    return models.PromptVersion(
        prompt_id=prompt_id,
        template_type=PromptTemplateType.STRING,
        template_format=PromptTemplateFormat.F_STRING,
        template=PromptStringTemplate(type="string", template=template),
        invocation_parameters=PromptOpenAIInvocationParameters(
            type="openai", openai=PromptOpenAIInvocationParametersContent()
        ),
        tools=None,
        response_format=None,
        model_provider=ModelProvider.OPENAI,
        model_name=model,
        metadata_={},
    )


class TestEvaluatorFields:
    """Tests for evaluator polymorphism and field resolution."""

    @pytest.fixture
    async def _test_data(self, db: DbSessionFactory) -> AsyncIterator[dict[str, Any]]:
        """Create test data: prompt with 2 versions, 1 tag pointing to v1, 2 evaluators,
        and dataset evaluator assignments for the untagged evaluator."""
        async with db() as session:
            prompt = models.Prompt(name=Identifier(token_hex(4)))
            session.add(prompt)
            await session.flush()

            v1, v2 = (
                _create_prompt_version(prompt.id, "V1: {tagged_input}", "gpt-4"),
                _create_prompt_version(prompt.id, "V2: {latest_input}", "gpt-3.5-turbo"),
            )
            session.add_all([v1, v2])
            await session.flush()

            tag = models.PromptVersionTag(
                name=Identifier(token_hex(4)), prompt_id=prompt.id, prompt_version_id=v1.id
            )
            session.add(tag)
            await session.flush()

            untagged = models.LLMEvaluator(
                name=Identifier(token_hex(4)),
                prompt_id=prompt.id,
                metadata_={"key": "value", "count": 42},
            )
            tagged = models.LLMEvaluator(
                name=Identifier(token_hex(4)),
                prompt_id=prompt.id,
                prompt_version_tag_id=tag.id,
                metadata_=None,
            )
            session.add_all([untagged, tagged])
            await session.flush()

            # Dataset evaluator assignments for the untagged evaluator
            dataset_a = models.Dataset(name=f"dataset-a-{token_hex(4)}", metadata_={})
            dataset_b = models.Dataset(name=f"dataset-b-{token_hex(4)}", metadata_={})
            session.add_all([dataset_a, dataset_b])
            await session.flush()

            de_1 = models.DatasetEvaluators(
                dataset_id=dataset_a.id,
                evaluator_id=untagged.id,
                name=Identifier("de_one"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                project=models.Project(name=f"{dataset_a.name}/de_one"),
            )
            de_2 = models.DatasetEvaluators(
                dataset_id=dataset_b.id,
                evaluator_id=untagged.id,
                name=Identifier("de_two"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                project=models.Project(name=f"{dataset_b.name}/de_two"),
            )
            session.add_all([de_1, de_2])
            await session.flush()

            # Project evaluator associations for the untagged evaluator
            project_a = models.Project(name=f"project-a-{token_hex(4)}")
            project_b = models.Project(name=f"project-b-{token_hex(4)}")
            session.add_all([project_a, project_b])
            await session.flush()

            criteria_1 = models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
                project_id=project_a.id,
                evaluator_id=untagged.id,
                name=Identifier("criteria_one"),
                filter_condition="",
                sampling_rate=1.0,
                evaluation_target="SPAN",
            )
            criteria_2 = models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
                project_id=project_b.id,
                evaluator_id=untagged.id,
                name=Identifier("criteria_two"),
                filter_condition="",
                sampling_rate=1.0,
                evaluation_target="SPAN",
            )
            session.add_all([criteria_1, criteria_2])
            await session.flush()

        ids = {
            "prompt": prompt.id,
            "v1": v1.id,
            "v2": v2.id,
            "tag": tag.id,
            "untagged": untagged.id,
            "tagged": tagged.id,
            "de_1": de_1.id,
            "de_2": de_2.id,
            "project_a": project_a.id,
            "project_b": project_b.id,
        }
        yield ids

    async def test_llm_evaluator_fields(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test LLMEvaluator interface fields, relationships, and version resolution logic."""
        # Test untagged evaluator: interface fields, promptVersion returns latest, and metadata is non-null
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on Evaluator { id name kind metadata createdAt updatedAt }
                    ... on LLMEvaluator { prompt { id } promptVersion { id } }
                }
            }""",
            variables={"id": str(GlobalID(LLMEvaluator.__name__, str(_test_data["untagged"])))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["kind"] == "LLM"
        assert node["createdAt"] and node["updatedAt"]
        assert node["metadata"] == {"key": "value", "count": 42}
        assert node["prompt"]["id"] == str(GlobalID("Prompt", str(_test_data["prompt"])))
        assert node["promptVersion"]["id"] == str(GlobalID("PromptVersion", str(_test_data["v2"])))

        # Test tagged evaluator: promptVersionTag exists, promptVersion returns tagged version, and metadata is null
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on Evaluator { metadata }
                    ... on LLMEvaluator {
                        promptVersionTag { id }
                        promptVersion { id }
                    }
                }
            }""",
            variables={"id": str(GlobalID(LLMEvaluator.__name__, str(_test_data["tagged"])))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["metadata"] == {}
        assert node["promptVersionTag"]["id"] == str(
            GlobalID("PromptVersionTag", str(_test_data["tag"]))
        )
        assert node["promptVersion"]["id"] == str(GlobalID("PromptVersion", str(_test_data["v1"])))

    async def test_llm_evaluator_input_schema_uses_resolved_prompt_version(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        for evaluator_key, input_name in (
            ("untagged", "latest_input"),
            ("tagged", "tagged_input"),
        ):
            response = await gql_client.execute(
                """query ($id: ID!) {
                    node(id: $id) {
                        ... on LLMEvaluator { inputSchema }
                    }
                }""",
                variables={
                    "id": str(GlobalID(LLMEvaluator.__name__, str(_test_data[evaluator_key])))
                },
            )
            assert not response.errors and response.data
            assert response.data["node"]["inputSchema"] == {
                "type": "object",
                "properties": {input_name: {"type": "string"}},
                "required": [input_name],
            }

    async def test_dataset_evaluators_field(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test Evaluator.datasetEvaluators returns associated assignments or empty list."""
        # Untagged evaluator has two dataset evaluator assignments
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on LLMEvaluator {
                        datasetEvaluators { id name }
                    }
                }
            }""",
            variables={"id": str(GlobalID(LLMEvaluator.__name__, str(_test_data["untagged"])))},
        )
        assert not resp.errors and resp.data
        dataset_evaluators = resp.data["node"]["datasetEvaluators"]
        assert len(dataset_evaluators) == 2
        returned_ids = {de["id"] for de in dataset_evaluators}
        expected_ids = {
            str(GlobalID(DatasetEvaluator.__name__, str(_test_data["de_1"]))),
            str(GlobalID(DatasetEvaluator.__name__, str(_test_data["de_2"]))),
        }
        assert returned_ids == expected_ids
        assert {de["name"] for de in dataset_evaluators} == {"de_one", "de_two"}

        # Tagged evaluator has no dataset evaluator assignments
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on LLMEvaluator {
                        datasetEvaluators { id }
                    }
                }
            }""",
            variables={"id": str(GlobalID(LLMEvaluator.__name__, str(_test_data["tagged"])))},
        )
        assert not resp.errors and resp.data
        assert resp.data["node"]["datasetEvaluators"] == []

    async def test_projects_field(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        # Untagged evaluator is attached to two projects as a project evaluator
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on Evaluator {
                        projects(first: 10) {
                            edges { node { id name } }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(LLMEvaluator.__name__, str(_test_data["untagged"])))},
        )
        assert not resp.errors and resp.data
        projects = [edge["node"] for edge in resp.data["node"]["projects"]["edges"]]
        returned_ids = [project["id"] for project in projects]
        # Sorted by project name ascending: project-a before project-b
        assert returned_ids == [
            str(GlobalID("Project", str(_test_data["project_a"]))),
            str(GlobalID("Project", str(_test_data["project_b"]))),
        ]

        # Tagged evaluator is not attached to any project
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on Evaluator {
                        projects(first: 10) {
                            edges { node { id } }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(LLMEvaluator.__name__, str(_test_data["tagged"])))},
        )
        assert not resp.errors and resp.data
        assert resp.data["node"]["projects"]["edges"] == []


async def test_project_evaluator_scheduling_fields(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add_all([project, evaluator])
        await session.flush()
        session_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier("session-target"),
            evaluation_target="SESSION",
            filter_condition="span_kind == 'LLM'",
            sampling_rate=1.0,
            evaluation_delay_seconds=45,
        )
        trace_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier("trace-target"),
            evaluation_target="TRACE",
            filter_condition="num_spans > 3",
            sampling_rate=1.0,
            evaluation_delay_seconds=90,
        )
        session.add_all([session_evaluator, trace_evaluator])
        await session.flush()
        project_id = project.id

    response = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on Project {
                    evaluators(first: 30) {
                        edges {
                            node {
                                evaluationDelaySeconds
                            }
                        }
                    }
                }
            }
        }""",
        variables={"id": str(GlobalID("Project", str(project_id)))},
    )

    assert not response.errors and response.data
    edges = response.data["node"]["evaluators"]["edges"]
    assert [edge["node"]["evaluationDelaySeconds"] for edge in edges] == [45, 90]


class TestDatasetEvaluatorDescriptionFallback:
    """Tests for DatasetEvaluator.description fallback behavior."""

    @pytest.fixture
    async def _test_data(self, db: DbSessionFactory) -> AsyncIterator[dict[str, Any]]:
        """Create test data: dataset, LLM evaluator with description, and dataset evaluators."""
        async with db() as session:
            dataset = models.Dataset(
                name=f"test-dataset-{token_hex(4)}",
                metadata_={},
            )
            session.add(dataset)
            await session.flush()

            prompt = models.Prompt(name=Identifier(token_hex(4)))
            session.add(prompt)
            await session.flush()

            prompt_version = _create_prompt_version(prompt.id, "Test: {input}", "gpt-4")
            session.add(prompt_version)
            await session.flush()

            llm_evaluator = models.LLMEvaluator(
                name=Identifier(token_hex(4)),
                prompt_id=prompt.id,
                description="Base evaluator description",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="result",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    )
                ],
            )
            session.add(llm_evaluator)
            await session.flush()

            dataset_evaluator_with_desc = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=llm_evaluator.id,
                name=Identifier("eval_with_desc"),
                description="Dataset evaluator override description",
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                project=models.Project(
                    name=f"{dataset.name}/eval_with_desc",
                    description="Project for dataset evaluator with description",
                ),
            )
            session.add(dataset_evaluator_with_desc)
            await session.flush()

            dataset_evaluator_no_desc = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=llm_evaluator.id,
                name=Identifier("eval_no_desc"),
                description=None,
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                project=models.Project(
                    name=f"{dataset.name}/eval_no_desc",
                    description="Project for dataset evaluator without description",
                ),
            )
            session.add(dataset_evaluator_no_desc)
            await session.flush()

            llm_evaluator_no_desc = models.LLMEvaluator(
                name=Identifier(token_hex(4)),
                prompt_id=prompt.id,
                description=None,
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="result2",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    )
                ],
            )
            session.add(llm_evaluator_no_desc)
            await session.flush()

            # Create project for dataset evaluator with both null descriptions
            project_both_null = models.Project(
                name=f"{dataset.name}/eval_both_null",
                description="Project for dataset evaluator both null",
            )
            session.add(project_both_null)
            await session.flush()

            dataset_evaluator_both_null = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=llm_evaluator_no_desc.id,
                name=Identifier("eval_both_null"),
                description=None,
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                project_id=project_both_null.id,
            )
            session.add(dataset_evaluator_both_null)
            await session.flush()

        ids = {
            "dataset": dataset.id,
            "llm_evaluator": llm_evaluator.id,
            "dataset_evaluator_with_desc": dataset_evaluator_with_desc.id,
            "dataset_evaluator_no_desc": dataset_evaluator_no_desc.id,
            "llm_evaluator_no_desc": llm_evaluator_no_desc.id,
            "dataset_evaluator_both_null": dataset_evaluator_both_null.id,
        }
        yield ids

    async def test_dataset_evaluator_returns_own_description_when_set(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """When dataset evaluator has its own description, it should return that."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator { description }
                }
            }""",
            variables={
                "id": str(
                    GlobalID(
                        DatasetEvaluator.__name__, str(_test_data["dataset_evaluator_with_desc"])
                    )
                )
            },
        )
        assert not resp.errors and resp.data
        assert resp.data["node"]["description"] == "Dataset evaluator override description"

    async def test_dataset_evaluator_falls_back_to_base_evaluator_description(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """When dataset evaluator description is null, it should return base evaluator's description."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator { description }
                }
            }""",
            variables={
                "id": str(
                    GlobalID(
                        DatasetEvaluator.__name__, str(_test_data["dataset_evaluator_no_desc"])
                    )
                )
            },
        )
        assert not resp.errors and resp.data
        assert resp.data["node"]["description"] == "Base evaluator description"

    async def test_dataset_evaluator_returns_null_when_both_null(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """When both dataset evaluator and base evaluator descriptions are null, it returns null."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator { description }
                }
            }""",
            variables={
                "id": str(
                    GlobalID(
                        DatasetEvaluator.__name__, str(_test_data["dataset_evaluator_both_null"])
                    )
                )
            },
        )
        assert not resp.errors and resp.data
        assert resp.data["node"]["description"] is None


class TestBuiltInEvaluatorOutputConfig:
    """Tests for BuiltInEvaluator.outputConfigs field resolution."""

    async def test_categorical_builtin_returns_categorical_output_config(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """Test that Contains evaluator returns an CategoricalAnnotationConfig."""
        from sqlalchemy import select

        # Look up the evaluator ID from the database by key
        async with db() as session:
            evaluator_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(models.BuiltinEvaluator.key == "contains")
            )
        assert evaluator_id is not None

        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on BuiltInEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(BuiltInEvaluator.__name__, str(evaluator_id)))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "contains"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list) and len(output_configs) >= 1
        output_config = output_configs[0]
        assert output_config["__typename"] == "CategoricalAnnotationConfig"
        assert output_config["name"] == "contains"
        assert output_config["optimizationDirection"] == "MAXIMIZE"
        assert len(output_config["values"]) == 2
        labels = {v["label"] for v in output_config["values"]}
        assert labels == {"true", "false"}

    async def test_continuous_builtin_returns_continuous_output_config(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """Test that LevenshteinDistance evaluator returns an ContinuousAnnotationConfig."""
        from sqlalchemy import select

        # Look up the evaluator ID from the database by key
        async with db() as session:
            evaluator_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(
                    models.BuiltinEvaluator.key == "levenshtein_distance"
                )
            )
        assert evaluator_id is not None

        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on BuiltInEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on ContinuousAnnotationConfig {
                                name
                                optimizationDirection
                                lowerBound
                                upperBound
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(BuiltInEvaluator.__name__, str(evaluator_id)))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "levenshtein_distance"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list) and len(output_configs) >= 1
        output_config = output_configs[0]
        assert output_config["__typename"] == "ContinuousAnnotationConfig"
        assert output_config["name"] == "levenshtein_distance"
        assert output_config["optimizationDirection"] == "MINIMIZE"
        assert output_config["lowerBound"] == 0.0
        assert output_config["upperBound"] is None


class TestDatasetEvaluatorBuiltinOutputConfig:
    """Tests for DatasetEvaluator.outputConfigs with builtin evaluators."""

    @pytest.fixture
    async def _test_data(
        self, db: DbSessionFactory, synced_builtin_evaluators: None
    ) -> AsyncIterator[dict[str, Any]]:
        """Create test data: dataset with builtin evaluator assignments."""
        from sqlalchemy import select

        async with db() as session:
            project = models.Project(name=f"test-project-{token_hex(4)}")
            session.add(project)
            await session.flush()

            dataset = models.Dataset(
                name=f"test-dataset-{token_hex(4)}",
                metadata_={},
            )
            session.add(dataset)
            await session.flush()

            # Look up the builtin evaluator IDs from the database by key
            contains_evaluator_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(models.BuiltinEvaluator.key == "contains")
            )
            levenshtein_evaluator_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(
                    models.BuiltinEvaluator.key == "levenshtein_distance"
                )
            )
            assert contains_evaluator_id is not None
            assert levenshtein_evaluator_id is not None

            dataset_eval_categorical_no_override = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=contains_evaluator_id,
                name=Identifier("contains_no_override"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[],
                project_id=project.id,
            )
            session.add(dataset_eval_categorical_no_override)
            await session.flush()

            dataset_eval_categorical_with_override = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=contains_evaluator_id,
                name=Identifier("contains_with_override"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="contains",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="yes", score=1.0),
                            CategoricalAnnotationValue(label="no", score=0.0),
                        ],
                    )
                ],
                description="Overridden description",
                project_id=project.id,
            )
            session.add(dataset_eval_categorical_with_override)
            await session.flush()

            dataset_eval_continuous_no_override = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=levenshtein_evaluator_id,
                name=Identifier("levenshtein_no_override"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[],
                project_id=project.id,
            )
            session.add(dataset_eval_continuous_no_override)
            await session.flush()

            dataset_eval_continuous_with_override = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=levenshtein_evaluator_id,
                name=Identifier("levenshtein_with_override"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    ContinuousOutputConfig(
                        type="CONTINUOUS",
                        name="levenshtein_distance",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        lower_bound=0.1,
                        upper_bound=0.9,
                    )
                ],
                project_id=project.id,
            )
            session.add(dataset_eval_continuous_with_override)
            await session.flush()

        ids = {
            "dataset": dataset.id,
            "categorical_no_override": dataset_eval_categorical_no_override.id,
            "categorical_with_override": dataset_eval_categorical_with_override.id,
            "continuous_no_override": dataset_eval_continuous_no_override.id,
            "continuous_with_override": dataset_eval_continuous_with_override.id,
        }
        yield ids

    async def test_categorical_builtin_without_configs_returns_empty(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test that categorical builtin without output configs returns empty list."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={
                "id": str(
                    GlobalID(DatasetEvaluator.__name__, str(_test_data["categorical_no_override"]))
                )
            },
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "contains_no_override"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) == 0

    async def test_categorical_builtin_with_override(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test that categorical builtin with override returns merged config."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        description
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                description
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={
                "id": str(
                    GlobalID(
                        DatasetEvaluator.__name__, str(_test_data["categorical_with_override"])
                    )
                )
            },
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "contains_with_override"
        assert node["description"] == "Overridden description"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list) and len(output_configs) >= 1
        output_config = output_configs[0]
        assert output_config["__typename"] == "CategoricalAnnotationConfig"
        assert output_config["name"] == "contains"
        assert output_config["optimizationDirection"] == "MINIMIZE"
        labels = {v["label"] for v in output_config["values"]}
        assert labels == {"yes", "no"}

    async def test_continuous_builtin_without_configs_returns_empty(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test that continuous builtin without output configs returns empty list."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on ContinuousAnnotationConfig {
                                name
                                optimizationDirection
                                lowerBound
                                upperBound
                            }
                        }
                    }
                }
            }""",
            variables={
                "id": str(
                    GlobalID(DatasetEvaluator.__name__, str(_test_data["continuous_no_override"]))
                )
            },
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "levenshtein_no_override"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) == 0

    async def test_continuous_builtin_with_override(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test that continuous builtin with override returns merged config."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on ContinuousAnnotationConfig {
                                name
                                optimizationDirection
                                lowerBound
                                upperBound
                            }
                        }
                    }
                }
            }""",
            variables={
                "id": str(
                    GlobalID(DatasetEvaluator.__name__, str(_test_data["continuous_with_override"]))
                )
            },
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "levenshtein_with_override"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list) and len(output_configs) >= 1
        output_config = output_configs[0]
        assert output_config["__typename"] == "ContinuousAnnotationConfig"
        assert output_config["name"] == "levenshtein_distance"
        assert output_config["optimizationDirection"] == "MINIMIZE"
        assert output_config["lowerBound"] == 0.1
        assert output_config["upperBound"] == 0.9


class TestBuiltInEvaluatorMultiOutput:
    """Tests for builtin evaluator multi-output (list-based output_configs) support."""

    async def test_builtin_sync_with_list_configs(
        self,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """Verify sync mechanism stores output_configs as a list in the database."""
        from sqlalchemy import select

        async with db() as session:
            # Verify all builtin evaluators have output_configs stored as lists
            evaluators = (await session.execute(select(models.BuiltinEvaluator))).scalars().all()
            assert len(evaluators) > 0, "Expected builtin evaluators to be synced"

            for evaluator in evaluators:
                assert evaluator.output_configs is not None
                assert isinstance(evaluator.output_configs, list)
                assert len(evaluator.output_configs) >= 1, (
                    f"Evaluator {evaluator.key} should have at least one output config"
                )
                # Verify each config is a valid annotation config type
                for config in evaluator.output_configs:
                    assert hasattr(config, "type")
                    assert config.type in ("CATEGORICAL", "CONTINUOUS")

    async def test_builtin_graphql_returns_list(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """Verify GraphQL outputConfigs returns a list for builtin evaluators."""
        from sqlalchemy import select

        from phoenix.server.api.types.Evaluator import BuiltInEvaluator

        # Look up the Contains evaluator (categorical) from the database
        async with db() as session:
            contains_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(models.BuiltinEvaluator.key == "contains")
            )
            levenshtein_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(
                    models.BuiltinEvaluator.key == "levenshtein_distance"
                )
            )
        assert contains_id is not None
        assert levenshtein_id is not None

        # Test Contains evaluator returns list with categorical config
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on BuiltInEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                                values { label score }
                            }
                            ... on ContinuousAnnotationConfig {
                                name
                                optimizationDirection
                                lowerBound
                                upperBound
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(BuiltInEvaluator.__name__, str(contains_id)))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "contains"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) >= 1
        assert output_configs[0]["__typename"] == "CategoricalAnnotationConfig"

        # Test LevenshteinDistance evaluator returns list with continuous config
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on BuiltInEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                            }
                            ... on ContinuousAnnotationConfig {
                                name
                                optimizationDirection
                                lowerBound
                                upperBound
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(BuiltInEvaluator.__name__, str(levenshtein_id)))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "levenshtein_distance"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) >= 1
        assert output_configs[0]["__typename"] == "ContinuousAnnotationConfig"

    async def test_builtin_override_merges_by_name(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """Verify output_configs are correctly stored for builtin evaluators."""
        from sqlalchemy import select

        async with db() as session:
            # Create dataset
            dataset = models.Dataset(
                name="test-dataset-override-merge",
                metadata_={},
            )
            session.add(dataset)
            await session.flush()

            # Create project for dataset evaluator
            project = models.Project(name="test-override-project")
            session.add(project)
            await session.flush()

            # Look up Contains evaluator (categorical)
            contains_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(models.BuiltinEvaluator.key == "contains")
            )
            assert contains_id is not None

            # Look up LevenshteinDistance evaluator (continuous)
            levenshtein_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(
                    models.BuiltinEvaluator.key == "levenshtein_distance"
                )
            )
            assert levenshtein_id is not None

            # Create dataset evaluator with categorical output configs
            categorical_override = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=contains_id,
                name=Identifier("contains_overridden"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="contains",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="matched", score=1.0),
                            CategoricalAnnotationValue(label="not_matched", score=0.0),
                        ],
                    )
                ],
                project_id=project.id,
            )
            session.add(categorical_override)
            await session.flush()

            # Create another project for second dataset evaluator
            project2 = models.Project(name="test-override-project-2")
            session.add(project2)
            await session.flush()

            # Create dataset evaluator with continuous output configs
            continuous_override = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=levenshtein_id,
                name=Identifier("levenshtein_overridden"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    ContinuousOutputConfig(
                        type="CONTINUOUS",
                        name="levenshtein_distance",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        lower_bound=0.0,
                        upper_bound=100.0,
                    )
                ],
                project_id=project2.id,
            )
            session.add(continuous_override)
            await session.flush()

            categorical_override_id = categorical_override.id
            continuous_override_id = continuous_override.id

        # Verify categorical override was merged by config name
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={
                "id": str(GlobalID(DatasetEvaluator.__name__, str(categorical_override_id)))
            },
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "contains_overridden"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) >= 1
        config = output_configs[0]
        assert config["__typename"] == "CategoricalAnnotationConfig"
        # The override should have changed optimization direction to MINIMIZE
        assert config["optimizationDirection"] == "MINIMIZE"
        # The override should have changed the values
        labels = {v["label"] for v in config["values"]}
        assert labels == {"matched", "not_matched"}

        # Verify continuous override was merged by config name
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on ContinuousAnnotationConfig {
                                name
                                optimizationDirection
                                lowerBound
                                upperBound
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(DatasetEvaluator.__name__, str(continuous_override_id)))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "levenshtein_overridden"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) >= 1
        config = output_configs[0]
        assert config["__typename"] == "ContinuousAnnotationConfig"
        # The override should have changed optimization direction to MAXIMIZE
        assert config["optimizationDirection"] == "MAXIMIZE"
        # The override should have changed the bounds
        assert config["lowerBound"] == 0.0
        assert config["upperBound"] == 100.0

    async def test_builtin_empty_output_configs_returns_empty(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """Verify that empty output_configs returns an empty list."""
        from sqlalchemy import select

        async with db() as session:
            # Create dataset
            dataset = models.Dataset(
                name="test-dataset-no-override",
                metadata_={},
            )
            session.add(dataset)
            await session.flush()

            # Create project
            project = models.Project(name="test-no-override-project")
            session.add(project)
            await session.flush()

            # Look up Contains evaluator
            contains_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(models.BuiltinEvaluator.key == "contains")
            )
            assert contains_id is not None

            # Create dataset evaluator with empty output configs
            dataset_eval = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=contains_id,
                name=Identifier("contains_no_override"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[],
                project_id=project.id,
            )
            session.add(dataset_eval)
            await session.flush()
            dataset_eval_id = dataset_eval.id

        # Query the dataset evaluator
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(DatasetEvaluator.__name__, str(dataset_eval_id)))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) == 0

    async def test_builtin_null_output_configs_falls_back_to_base_evaluator(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        synced_builtin_evaluators: None,
    ) -> None:
        """Verify that null output_configs falls back to the builtin evaluator's configs."""
        async with db() as session:
            dataset = models.Dataset(
                name=f"test-dataset-null-output-configs-{token_hex(4)}",
                metadata_={},
            )
            session.add(dataset)
            await session.flush()

            project = models.Project(name=f"test-null-output-configs-project-{token_hex(4)}")
            session.add(project)
            await session.flush()

            contains_id = await session.scalar(
                select(models.BuiltinEvaluator.id).where(models.BuiltinEvaluator.key == "contains")
            )
            assert contains_id is not None

            dataset_eval = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=contains_id,
                name=Identifier("contains_null_output_configs"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=None,
                project_id=project.id,
            )
            session.add(dataset_eval)
            await session.flush()
            dataset_eval_id = dataset_eval.id

        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator {
                        name
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID(DatasetEvaluator.__name__, str(dataset_eval_id)))},
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["name"] == "contains_null_output_configs"
        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) >= 1
        output_config = output_configs[0]
        assert output_config["__typename"] == "CategoricalAnnotationConfig"
        assert output_config["name"] == "contains"


class TestLLMEvaluatorOutputConfigs:
    """Tests for LLMEvaluator.outputConfigs GraphQL field resolution."""

    @pytest.fixture
    async def _test_data(self, db: DbSessionFactory) -> AsyncIterator[dict[str, Any]]:
        """Create test data: LLM evaluator with multiple output configs."""
        async with db() as session:
            prompt = models.Prompt(name=Identifier(token_hex(4)))
            session.add(prompt)
            await session.flush()

            v1 = _create_prompt_version(prompt.id, "V1: {input}", "gpt-4")
            session.add(v1)
            await session.flush()

            llm_evaluator = models.LLMEvaluator(
                name=Identifier(token_hex(4)),
                prompt_id=prompt.id,
                description="Multi-output LLM evaluator",
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="quality",
                        description="Quality assessment",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="high", score=1.0),
                            CategoricalAnnotationValue(label="low", score=0.0),
                        ],
                    ),
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="relevance",
                        description="Relevance assessment",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        values=[
                            CategoricalAnnotationValue(label="relevant", score=1.0),
                            CategoricalAnnotationValue(label="irrelevant", score=0.0),
                        ],
                    ),
                ],
            )
            session.add(llm_evaluator)
            await session.flush()

        yield {
            "llm_evaluator": llm_evaluator.id,
        }

    async def test_llm_evaluator_output_configs_returns_all_configs(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Query an LLM evaluator node and verify outputConfigs returns
        the correct list of configs with all fields populated."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on LLMEvaluator {
                        name
                        description
                        outputConfigs {
                            __typename
                            ... on CategoricalAnnotationConfig {
                                name
                                description
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={
                "id": str(GlobalID(LLMEvaluator.__name__, str(_test_data["llm_evaluator"])))
            },
        )
        assert not resp.errors and resp.data
        node = resp.data["node"]
        assert node["description"] == "Multi-output LLM evaluator"

        output_configs = node["outputConfigs"]
        assert isinstance(output_configs, list)
        assert len(output_configs) == 2

        # Verify first config
        first = output_configs[0]
        assert first["__typename"] == "CategoricalAnnotationConfig"
        assert first["name"] == "quality"
        assert first["description"] == "Quality assessment"
        assert first["optimizationDirection"] == "MAXIMIZE"
        assert len(first["values"]) == 2
        labels_1 = {v["label"] for v in first["values"]}
        assert labels_1 == {"high", "low"}
        scores_1 = {v["label"]: v["score"] for v in first["values"]}
        assert scores_1["high"] == 1.0
        assert scores_1["low"] == 0.0

        # Verify second config
        second = output_configs[1]
        assert second["__typename"] == "CategoricalAnnotationConfig"
        assert second["name"] == "relevance"
        assert second["description"] == "Relevance assessment"
        assert second["optimizationDirection"] == "MINIMIZE"
        assert len(second["values"]) == 2
        labels_2 = {v["label"] for v in second["values"]}
        assert labels_2 == {"relevant", "irrelevant"}
        scores_2 = {v["label"]: v["score"] for v in second["values"]}
        assert scores_2["relevant"] == 1.0
        assert scores_2["irrelevant"] == 0.0


class TestDatasetEvaluatorFields:
    """Tests for DatasetEvaluator field resolution."""

    @pytest.fixture
    async def _test_data(self, db: DbSessionFactory) -> AsyncIterator[dict[str, Any]]:
        """Create test data: dataset evaluators with and without a user."""
        async with db() as session:
            dataset = models.Dataset(
                name=f"test-dataset-{token_hex(4)}",
                metadata_={},
            )
            session.add(dataset)
            await session.flush()

            prompt = models.Prompt(name=Identifier(token_hex(4)))
            session.add(prompt)
            await session.flush()

            prompt_version = _create_prompt_version(prompt.id, "Test: {input}", "gpt-4")
            session.add(prompt_version)
            await session.flush()

            llm_evaluator = models.LLMEvaluator(
                name=Identifier(token_hex(4)),
                prompt_id=prompt.id,
            )
            session.add(llm_evaluator)
            await session.flush()

            user = models.User(
                user_role_id=await _user_role_id(session, "MEMBER"),
                username=f"test-user-{token_hex(4)}",
                email=f"{token_hex(4)}@test.com",
                password_hash=b"hash",
                password_salt=b"salt",
                reset_password=False,
                auth_method="LOCAL",
            )
            session.add(user)
            await session.flush()

            de_with_user = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=llm_evaluator.id,
                name=Identifier("eval_with_user"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                user_id=user.id,
                project=models.Project(name=f"{dataset.name}/eval_with_user"),
            )
            session.add(de_with_user)
            await session.flush()

            de_without_user = models.DatasetEvaluators(
                dataset_id=dataset.id,
                evaluator_id=llm_evaluator.id,
                name=Identifier("eval_without_user"),
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                project=models.Project(name=f"{dataset.name}/eval_without_user"),
            )
            session.add(de_without_user)
            await session.flush()

        yield {
            "dataset": dataset.id,
            "user": user.id,
            "de_with_user": de_with_user.id,
            "de_without_user": de_without_user.id,
        }

    async def test_dataset_evaluator_resolves_dataset(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test that DatasetEvaluator.dataset returns the associated dataset."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator { dataset { id } }
                }
            }""",
            variables={
                "id": str(GlobalID(DatasetEvaluator.__name__, str(_test_data["de_with_user"])))
            },
        )
        assert not resp.errors and resp.data
        expected_dataset_id = str(GlobalID("Dataset", str(_test_data["dataset"])))
        assert resp.data["node"]["dataset"]["id"] == expected_dataset_id

    async def test_dataset_evaluator_resolves_user_when_present(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test that DatasetEvaluator.user returns the user when user_id is set."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator { user { id } }
                }
            }""",
            variables={
                "id": str(GlobalID(DatasetEvaluator.__name__, str(_test_data["de_with_user"])))
            },
        )
        assert not resp.errors and resp.data
        expected_user_id = str(GlobalID("User", str(_test_data["user"])))
        assert resp.data["node"]["user"]["id"] == expected_user_id

    async def test_dataset_evaluator_returns_null_user_when_not_set(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """Test that DatasetEvaluator.user returns null when user_id is not set."""
        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on DatasetEvaluator { user { id } }
                }
            }""",
            variables={
                "id": str(GlobalID(DatasetEvaluator.__name__, str(_test_data["de_without_user"])))
            },
        )
        assert not resp.errors and resp.data
        assert resp.data["node"]["user"] is None


class TestCodeEvaluatorVersionGraphQLTraversal:
    async def test_currentVersion_versions_sequence_previous(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        import sqlalchemy as sa

        from phoenix.server.sandbox.sync import sync_languages

        async with db() as session:
            await sync_languages(session)
            language_row = await session.scalar(
                sa.select(models.Language).where(models.Language.name == "PYTHON")
            )
            assert language_row is not None

            evaluator_row = models.CodeEvaluator(
                name=Identifier(root=f"traverse-{token_hex(4)}"),
                description="traversal test",
                metadata_={},
                language="PYTHON",
            )
            session.add(evaluator_row)
            await session.flush()

            v1 = models.CodeEvaluatorVersion(
                code_evaluator_id=evaluator_row.id,
                source_code="def evaluate(input): return {'score': 0.0}",
            )
            session.add(v1)
            await session.flush()
            v2 = models.CodeEvaluatorVersion(
                code_evaluator_id=evaluator_row.id,
                source_code="def evaluate(input): return {'score': 1.0}",
            )
            session.add(v2)
            await session.flush()
            evaluator_id = evaluator_row.id
            v1_gid = str(GlobalID("CodeEvaluatorVersion", str(v1.id)))
            v2_gid = str(GlobalID("CodeEvaluatorVersion", str(v2.id)))

        evaluator_gid = str(GlobalID("CodeEvaluator", str(evaluator_id)))
        resp = await gql_client.execute(
            """
            query ($id: ID!, $versionId: ID!) {
                node(id: $id) {
                    ... on CodeEvaluator {
                        sourceCode
                        inputSchema
                        currentVersion {
                            id
                            sequenceNumber
                            previousVersion { id }
                        }
                        versions(first: 10) {
                            edges { node { id sequenceNumber } }
                        }
                        version(versionId: $versionId) {
                            id
                            sequenceNumber
                        }
                    }
                }
            }
            """,
            variables={"id": evaluator_gid, "versionId": v1_gid},
        )
        assert not resp.errors and resp.data is not None
        ce = resp.data["node"]
        assert ce["sourceCode"] == "def evaluate(input): return {'score': 1.0}"
        assert set(ce["inputSchema"]["properties"]) == {"input"}
        cv = ce["currentVersion"]
        assert cv["id"] == v2_gid
        assert cv["sequenceNumber"] == 2
        assert cv["previousVersion"]["id"] == v1_gid

        version_node_ids = [edge["node"]["id"] for edge in ce["versions"]["edges"]]
        assert version_node_ids == [v2_gid, v1_gid]

        looked_up = ce["version"]
        assert looked_up["id"] == v1_gid
        assert looked_up["sequenceNumber"] == 1


class TestCodeEvaluatorOutputConfigs:
    """Stored code-evaluator output configs must survive the GraphQL read path.

    Stored configs deserialize as base annotation-config models, so a naive
    isinstance filter against the OutputConfig subclasses silently drops every
    config (regression: the resolver returned [] and the frontend lost
    coloring metadata for attached code evaluators).
    """

    async def test_stored_output_configs_resolve_over_graphql(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        from phoenix.server.sandbox.sync import sync_languages

        async with db() as session:
            await sync_languages(session)
            evaluator_row = models.CodeEvaluator(
                name=Identifier(root=f"output-configs-{token_hex(4)}"),
                metadata_={},
                language="PYTHON",
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    ContinuousOutputConfig(
                        type="CONTINUOUS",
                        name="score",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        description=None,
                        lower_bound=0.0,
                        upper_bound=1.0,
                    ),
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="verdict",
                        optimization_direction=OptimizationDirection.MINIMIZE,
                        description=None,
                        values=[
                            CategoricalAnnotationValue(label="good", score=1.0),
                            CategoricalAnnotationValue(label="bad", score=0.0),
                        ],
                    ),
                ],
            )
            session.add(evaluator_row)
            await session.flush()
            evaluator_id = evaluator_row.id

        resp = await gql_client.execute(
            """query ($id: ID!) {
                node(id: $id) {
                    ... on CodeEvaluator {
                        outputConfigs {
                            __typename
                            ... on ContinuousAnnotationConfig {
                                name
                                optimizationDirection
                                lowerBound
                                upperBound
                            }
                            ... on CategoricalAnnotationConfig {
                                name
                                optimizationDirection
                                values { label score }
                            }
                        }
                    }
                }
            }""",
            variables={"id": str(GlobalID("CodeEvaluator", str(evaluator_id)))},
        )
        assert not resp.errors and resp.data
        output_configs = resp.data["node"]["outputConfigs"]
        assert len(output_configs) == 2
        continuous, categorical = output_configs
        assert continuous["__typename"] == "ContinuousAnnotationConfig"
        assert continuous["name"] == "score"
        assert continuous["optimizationDirection"] == "MAXIMIZE"
        assert continuous["lowerBound"] == 0.0
        assert continuous["upperBound"] == 1.0
        assert categorical["__typename"] == "CategoricalAnnotationConfig"
        assert categorical["name"] == "verdict"
        assert categorical["optimizationDirection"] == "MINIMIZE"
        assert {v["label"] for v in categorical["values"]} == {"good", "bad"}


async def test_project_evaluator_run_summary(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add_all([project, evaluator])
        await session.flush()
        project_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
            evaluation_target="SPAN",
            filter_condition="",
            sampling_rate=1.0,
        )
        trace = models.Trace(
            trace_id=token_hex(8),
            project_rowid=project.id,
            start_time=now,
            end_time=now,
        )
        project_session = models.ProjectSession(
            session_id=token_hex(8),
            project_id=project.id,
            start_time=now,
            end_time=now,
        )
        emptied_session = models.ProjectSession(
            session_id=token_hex(8),
            project_id=project.id,
            start_time=now,
            end_time=now,
        )
        session.add_all([project_evaluator, trace, project_session, emptied_session])
        await session.flush()
        spans = [
            models.Span(
                trace_rowid=trace.id,
                span_id=token_hex(8),
                name=f"span-{index}",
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
            for index in range(8)
        ]
        session.add_all(spans)
        await session.flush()
        session.add_all(
            [
                models.EvalWorkUnit(
                    span_rowid=spans[0].id,
                    project_evaluator_id=project_evaluator.id,
                    status="DONE",
                    updated_at=now - timedelta(minutes=1),
                ),
                models.EvalWorkUnit(
                    span_rowid=spans[1].id,
                    project_evaluator_id=project_evaluator.id,
                    status="FAILED",
                    attempts=MAX_ATTEMPTS,
                    error="rate limited",
                    updated_at=now - timedelta(minutes=10),
                ),
                models.EvalWorkUnit(
                    span_rowid=spans[2].id,
                    project_evaluator_id=project_evaluator.id,
                    status="PENDING",
                    created_at=now - timedelta(minutes=3),
                    updated_at=now,
                ),
                # Queued first, but running, so not waiting.
                models.EvalWorkUnit(
                    span_rowid=spans[7].id,
                    project_evaluator_id=project_evaluator.id,
                    status="RUNNING",
                    created_at=now - timedelta(minutes=30),
                    updated_at=now,
                ),
                # An error with attempts remaining is a retry in progress, not a
                # failure — it must count as queued and must not surface its error.
                models.EvalWorkUnit(
                    span_rowid=spans[3].id,
                    project_evaluator_id=project_evaluator.id,
                    status="ERROR",
                    attempts=1,
                    error="retrying rate limit",
                    created_at=now - timedelta(minutes=1),
                    updated_at=now,
                ),
                # An expiry was given up on — it counts as failed and, being the
                # newest failure, owns lastError.
                models.EvalWorkUnit(
                    span_rowid=spans[4].id,
                    project_evaluator_id=project_evaluator.id,
                    status="EXPIRED",
                    error="execution deadline exceeded",
                    updated_at=now - timedelta(minutes=5),
                ),
                # Cleared from the queue: the newest unit of all, so were it counted as a
                # failure it would flip the status and own lastError.
                models.EvalWorkUnit(
                    span_rowid=spans[6].id,
                    project_evaluator_id=project_evaluator.id,
                    status="DROPPED",
                    attempts=1,
                    error="retrying rate limit",
                    updated_at=now + timedelta(minutes=1),
                ),
                models.EvalSessionWorkUnit(
                    project_session_rowid=project_session.id,
                    project_evaluator_id=project_evaluator.id,
                    decided_through=now,
                    status="DONE",
                    updated_at=now - timedelta(minutes=2),
                ),
                # The session's traces were deleted before the evaluation ran — a
                # lifecycle event outside every bucket, and never the last error.
                models.EvalSessionWorkUnit(
                    project_session_rowid=emptied_session.id,
                    project_evaluator_id=project_evaluator.id,
                    decided_through=now,
                    status="CONTENT_LOST",
                    error="NO_ROOT_TURNS",
                    updated_at=now,
                ),
            ]
        )
        await session.flush()
        project_evaluator_id = project_evaluator.id

    response = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    runSummary {
                        status
                        lastRunAt
                        queuedCount
                        runningCount
                        oldestWaitingOrRetryingAt
                        evaluatedCount
                        failedCount
                        clearedCount
                        lastError
                    }
                }
            }
        }""",
        variables={"id": str(GlobalID("ProjectEvaluator", str(project_evaluator_id)))},
    )

    assert not response.errors and response.data
    run_summary = response.data["node"]["runSummary"]
    assert run_summary["status"] == "HEALTHY"
    assert run_summary["evaluatedCount"] == 2
    # Given up on: the FAILED unit and the EXPIRED one. CONTENT_LOST falls outside
    # every bucket; DROPPED has its own.
    assert run_summary["failedCount"] == 2
    assert run_summary["clearedCount"] == 1
    # Queued: the PENDING unit, the RUNNING one, and the ERROR with attempts remaining.
    assert run_summary["queuedCount"] == 3
    assert run_summary["runningCount"] == 1
    # The oldest waiting is the PENDING unit, not the earlier-queued RUNNING one.
    assert datetime.fromisoformat(run_summary["oldestWaitingOrRetryingAt"]) == now - timedelta(
        minutes=3
    )
    # The newest FAILED unit's error — not the retrying unit's, which is newer but
    # not a failure, and not a lifecycle expiry's.
    assert run_summary["lastError"] == "execution deadline exceeded"
    assert datetime.fromisoformat(run_summary["lastRunAt"]) == now - timedelta(minutes=1)


async def test_a_cleared_evaluation_is_not_a_failure(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """An evaluator whose newest evaluation was cleared after a success reads healthy."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = await _add_project(session)
        trace = await _add_trace(session, project)
        evaluated_span, cleared_span = [await _add_span(session, trace) for _ in range(2)]
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add(evaluator)
        await session.flush()
        project_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
            evaluation_target="SPAN",
            filter_condition="",
            sampling_rate=1.0,
        )
        session.add(project_evaluator)
        await session.flush()
        session.add_all(
            [
                models.EvalWorkUnit(
                    span_rowid=evaluated_span.id,
                    project_evaluator_id=project_evaluator.id,
                    status="DONE",
                    created_at=now - timedelta(minutes=2),
                    updated_at=now - timedelta(minutes=1),
                ),
                models.EvalWorkUnit(
                    span_rowid=cleared_span.id,
                    project_evaluator_id=project_evaluator.id,
                    created_at=now - timedelta(seconds=30),
                ),
            ]
        )
    project_evaluator_id = str(GlobalID("ProjectEvaluator", str(project_evaluator.id)))

    cleared = await gql_client.execute(
        """mutation ($input: ClearProjectEvaluatorQueuedEvaluationsInput!) {
            clearProjectEvaluatorQueuedEvaluations(input: $input) { clearedCount }
        }""",
        variables={"input": {"projectEvaluatorId": project_evaluator_id}},
    )
    assert not cleared.errors and cleared.data
    assert cleared.data["clearProjectEvaluatorQueuedEvaluations"]["clearedCount"] == 1

    response = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    runSummary { status failedCount clearedCount lastError }
                }
            }
        }""",
        variables={"id": project_evaluator_id},
    )
    assert not response.errors and response.data
    assert response.data["node"]["runSummary"] == {
        "status": "HEALTHY",
        "failedCount": 0,
        "clearedCount": 1,
        "lastError": None,
    }


async def test_project_evaluator_run_summary_counts_trace_work(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A trace evaluator's funnel reads its own work-unit table, not an empty one."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add_all([project, evaluator])
        await session.flush()
        project_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
            evaluation_target="TRACE",
            filter_condition="",
            sampling_rate=1.0,
        )
        traces = [
            models.Trace(
                trace_id=token_hex(8),
                project_rowid=project.id,
                start_time=now,
                end_time=now,
            )
            for _ in range(2)
        ]
        session.add_all([project_evaluator, *traces])
        await session.flush()
        session.add_all(
            [
                models.EvalTraceWorkUnit(
                    trace_rowid=traces[0].id,
                    project_evaluator_id=project_evaluator.id,
                    decided_through=now,
                    status="DONE",
                    updated_at=now - timedelta(minutes=1),
                ),
                models.EvalTraceWorkUnit(
                    trace_rowid=traces[1].id,
                    project_evaluator_id=project_evaluator.id,
                    decided_through=now,
                    status="EXPIRED",
                    error="ROOT_SPAN_MISSING",
                    updated_at=now - timedelta(minutes=5),
                ),
            ]
        )
        await session.flush()
        project_evaluator_id = project_evaluator.id

    response = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    runSummary {
                        status
                        lastRunAt
                        queuedCount
                        evaluatedCount
                        failedCount
                        lastError
                    }
                }
            }
        }""",
        variables={"id": str(GlobalID("ProjectEvaluator", str(project_evaluator_id)))},
    )

    assert not response.errors and response.data
    run_summary = response.data["node"]["runSummary"]
    assert run_summary["status"] == "HEALTHY"
    assert run_summary["evaluatedCount"] == 1
    assert run_summary["failedCount"] == 1
    assert run_summary["queuedCount"] == 0
    assert run_summary["lastError"] == "ROOT_SPAN_MISSING"
    assert datetime.fromisoformat(run_summary["lastRunAt"]) == now - timedelta(minutes=1)


async def test_project_evaluator_run_summary_reports_error_when_failure_is_newest(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Failure newer than the last success wins the status — the direction that
    matters for an evaluator that used to work and no longer does."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add_all([project, evaluator])
        await session.flush()
        project_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
            evaluation_target="SPAN",
            filter_condition="",
            sampling_rate=1.0,
        )
        trace = models.Trace(
            trace_id=token_hex(8),
            project_rowid=project.id,
            start_time=now,
            end_time=now,
        )
        session.add_all([project_evaluator, trace])
        await session.flush()
        spans = [
            models.Span(
                trace_rowid=trace.id,
                span_id=token_hex(8),
                name=f"span-{index}",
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
            for index in range(2)
        ]
        session.add_all(spans)
        await session.flush()
        session.add_all(
            [
                models.EvalWorkUnit(
                    span_rowid=spans[0].id,
                    project_evaluator_id=project_evaluator.id,
                    status="DONE",
                    updated_at=now - timedelta(minutes=10),
                ),
                models.EvalWorkUnit(
                    span_rowid=spans[1].id,
                    project_evaluator_id=project_evaluator.id,
                    status="FAILED",
                    attempts=MAX_ATTEMPTS,
                    error="credentials expired",
                    updated_at=now - timedelta(minutes=1),
                ),
            ]
        )
        await session.flush()
        project_evaluator_id = project_evaluator.id

    response = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    runSummary { status lastError }
                }
            }
        }""",
        variables={"id": str(GlobalID("ProjectEvaluator", str(project_evaluator_id)))},
    )

    assert not response.errors and response.data
    run_summary = response.data["node"]["runSummary"]
    assert run_summary["status"] == "ERROR"
    assert run_summary["lastError"] == "credentials expired"


async def _seed_span_project_evaluator(
    db: DbSessionFactory,
    *,
    span_start_time: datetime,
    span_count: int = 1,
    evaluator: Optional[models.Evaluator] = None,
    evaluation_target: models.EvaluationTarget = "SPAN",
    filter_condition: str = "",
) -> tuple[int, list[int]]:
    """A project evaluator and spans in its project, ingested at ``span_start_time``:
    (project evaluator, span) ids."""
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        if evaluator is None:
            evaluator = models.BuiltinEvaluator(
                name=Identifier(f"evaluator-{token_hex(4)}"),
                kind="BUILTIN",
                key=token_hex(8),
                input_schema={},
                output_configs=[],
            )
        session.add_all([project, evaluator])
        await session.flush()
        project_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
            evaluation_target=evaluation_target,
            filter_condition=filter_condition,
            sampling_rate=1.0,
        )
        trace = models.Trace(
            trace_id=token_hex(8),
            project_rowid=project.id,
            start_time=span_start_time,
            end_time=span_start_time,
            last_span_ingested_at=span_start_time,
        )
        session.add_all([project_evaluator, trace])
        await session.flush()
        spans = [
            models.Span(
                trace_rowid=trace.id,
                span_id=token_hex(8),
                name="span",
                span_kind="LLM",
                start_time=span_start_time,
                end_time=span_start_time,
                attributes={},
                events=[],
                status_code="OK",
                status_message="",
                cumulative_error_count=0,
                cumulative_llm_token_count_prompt=0,
                cumulative_llm_token_count_completion=0,
            )
            for _ in range(span_count)
        ]
        session.add_all(spans)
        await session.flush()
        return project_evaluator.id, [span.id for span in spans]


def _span_work_unit(
    project_evaluator_id: int,
    span_id: int,
    status: str,
    *,
    queued_at: datetime,
    updated_at: datetime,
) -> models.EvalWorkUnit:
    return models.EvalWorkUnit(
        span_rowid=span_id,
        project_evaluator_id=project_evaluator_id,
        status=status,
        attempts=1 if status == "ERROR" else 0,
        created_at=queued_at,
        updated_at=updated_at,
    )


_RUN_STATUSES_QUERY = """query ($a: ID!, $b: ID!) {
    a: node(id: $a) { ... on ProjectEvaluator { runSummary { status lastRunAt } } }
    b: node(id: $b) { ... on ProjectEvaluator { runSummary { status lastRunAt } } }
}"""


async def test_project_evaluator_run_status_reflects_only_its_own_work(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Another project's evaluator has waited half an hour, which degrades the shared
    queue, but each other evaluator's status follows its own evaluations."""
    now = datetime.now(timezone.utc)
    seconds_ago = now - timedelta(seconds=5)
    stuck, (stuck_span,) = await _seed_span_project_evaluator(db, span_start_time=now)
    never_run, _ = await _seed_span_project_evaluator(db, span_start_time=now)
    queued, (queued_span,) = await _seed_span_project_evaluator(db, span_start_time=now)
    running, (running_span,) = await _seed_span_project_evaluator(db, span_start_time=now)
    async with db() as session:
        session.add_all(
            [
                _span_work_unit(
                    stuck,
                    stuck_span,
                    "PENDING",
                    queued_at=now - timedelta(minutes=30),
                    updated_at=now - timedelta(minutes=30),
                ),
                _span_work_unit(
                    queued, queued_span, "PENDING", queued_at=seconds_ago, updated_at=seconds_ago
                ),
                _span_work_unit(
                    running, running_span, "DONE", queued_at=seconds_ago, updated_at=seconds_ago
                ),
            ]
        )

    response = await gql_client.execute(
        """query ($stuck: ID!, $neverRun: ID!, $queued: ID!, $running: ID!) {
            evaluationQueue { status }
            stuck: node(id: $stuck) { ...RunStatus }
            neverRun: node(id: $neverRun) { ...RunStatus }
            queued: node(id: $queued) { ...RunStatus }
            running: node(id: $running) { ...RunStatus }
        }
        fragment RunStatus on ProjectEvaluator { runSummary { status } }""",
        variables={
            alias: str(GlobalID("ProjectEvaluator", str(project_evaluator_id)))
            for alias, project_evaluator_id in {
                "stuck": stuck,
                "neverRun": never_run,
                "queued": queued,
                "running": running,
            }.items()
        },
    )

    assert not response.errors and response.data
    assert response.data.pop("evaluationQueue") == {"status": "DEGRADED"}
    assert {alias: node["runSummary"]["status"] for alias, node in response.data.items()} == {
        "stuck": "DEGRADED",
        "neverRun": "NEVER_RUN",
        "queued": "STARTING",
        "running": "HEALTHY",
    }


async def test_project_evaluator_run_summary_is_degraded_while_its_own_evaluation_retries(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A retry keeps its place in the queue but not in line, so the queue stays healthy:
    only the evaluator stuck retrying reads degraded."""
    now = datetime.now(timezone.utc)
    seconds_ago = now - timedelta(seconds=5)
    retrying, retrying_spans = await _seed_span_project_evaluator(
        db, span_start_time=now, span_count=2
    )
    flowing, flowing_spans = await _seed_span_project_evaluator(
        db, span_start_time=now, span_count=2
    )
    async with db() as session:
        session.add_all(
            [
                _span_work_unit(
                    retrying,
                    retrying_spans[0],
                    "ERROR",
                    queued_at=now - timedelta(minutes=30),
                    updated_at=now,
                ),
                _span_work_unit(
                    retrying,
                    retrying_spans[1],
                    "DONE",
                    queued_at=seconds_ago,
                    updated_at=seconds_ago,
                ),
                _span_work_unit(
                    flowing, flowing_spans[0], "DONE", queued_at=seconds_ago, updated_at=seconds_ago
                ),
                _span_work_unit(
                    flowing,
                    flowing_spans[1],
                    "PENDING",
                    queued_at=now - timedelta(minutes=1),
                    updated_at=now,
                ),
            ]
        )

    response = await gql_client.execute(
        _RUN_STATUSES_QUERY,
        variables={
            "a": str(GlobalID("ProjectEvaluator", str(retrying))),
            "b": str(GlobalID("ProjectEvaluator", str(flowing))),
        },
    )

    assert not response.errors and response.data
    assert response.data["a"]["runSummary"]["status"] == "DEGRADED"
    assert response.data["b"]["runSummary"]["status"] == "HEALTHY"


_RUN_STATUS_FRAGMENT = (
    "fragment RunStatus on ProjectEvaluator { runSummary { status allArrivalsDeclined } }"
)


async def _query_run_statuses(
    gql_client: AsyncGraphQLClient, project_evaluator_ids: dict[str, int]
) -> dict[str, tuple[str, bool]]:
    """Each project evaluator's run status and whether everything that arrived was declined."""
    variables = ", ".join(f"${alias}: ID!" for alias in project_evaluator_ids)
    nodes = " ".join(
        f"{alias}: node(id: ${alias}) {{ ...RunStatus }}" for alias in project_evaluator_ids
    )
    response = await gql_client.execute(
        f"query ({variables}) {{ {nodes} }} {_RUN_STATUS_FRAGMENT}",
        variables={
            alias: str(GlobalID("ProjectEvaluator", str(project_evaluator_id)))
            for alias, project_evaluator_id in project_evaluator_ids.items()
        },
    )
    assert not response.errors and response.data
    return {
        alias: (node["runSummary"]["status"], node["runSummary"]["allArrivalsDeclined"])
        for alias, node in response.data.items()
    }


def _code_evaluator(sandbox_config_id: Optional[int]) -> models.CodeEvaluator:
    return models.CodeEvaluator(
        name=Identifier(f"code-{token_hex(4)}"),
        description=None,
        kind="CODE",
        language="PYTHON",
        sandbox_config_id=sandbox_config_id,
        input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
        output_configs=[],
        versions=[models.CodeEvaluatorVersion(source_code="def evaluate(): return 1")],
    )


async def test_project_evaluator_run_status_is_error_while_its_sandbox_is_unavailable(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    sandbox_config: models.SandboxConfig,
) -> None:
    now = datetime.now(timezone.utc)
    async with db() as session:
        turned_off_config = models.SandboxConfig(
            backend_type=sandbox_config.backend_type,
            language="PYTHON",
            name=Identifier(f"turned-off-{token_hex(4)}"),
            config={},
            timeout=30,
            enabled=False,
        )
        session.add(turned_off_config)
        await session.flush()
        turned_off_config_id = turned_off_config.id
    available, (available_span,) = await _seed_span_project_evaluator(
        db, span_start_time=now, evaluator=_code_evaluator(sandbox_config.id)
    )
    config_turned_off, _ = await _seed_span_project_evaluator(
        db, span_start_time=now, evaluator=_code_evaluator(turned_off_config_id)
    )
    config_removed, _ = await _seed_span_project_evaluator(
        db, span_start_time=now, evaluator=_code_evaluator(None)
    )
    async with db() as session:
        session.add(
            _span_work_unit(available, available_span, "DONE", queued_at=now, updated_at=now)
        )
    project_evaluator_ids = {
        "available": available,
        "configTurnedOff": config_turned_off,
        "configRemoved": config_removed,
    }

    assert await _query_run_statuses(gql_client, project_evaluator_ids) == {
        "available": ("HEALTHY", False),
        "configTurnedOff": ("ERROR", False),
        "configRemoved": ("ERROR", False),
    }

    async with db() as session:
        await session.execute(
            update(models.SandboxProvider)
            .where(models.SandboxProvider.backend_type == sandbox_config.backend_type)
            .values(enabled=False)
        )

    assert await _query_run_statuses(gql_client, {"available": available}) == {
        "available": ("ERROR", False)
    }


async def test_project_evaluator_run_summary_declined_all_once_scanned_spans_were_declined(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A filtered span evaluator declined everything only for spans above its start that the
    span producer has scanned, and only while it has no work at all."""
    now = datetime.now(timezone.utc)
    declined, declined_spans = await _seed_span_project_evaluator(
        db, span_start_time=now, filter_condition="span_kind == 'TOOL'"
    )
    unfiltered, unfiltered_spans = await _seed_span_project_evaluator(db, span_start_time=now)
    cleared, (cleared_span,) = await _seed_span_project_evaluator(
        db, span_start_time=now, filter_condition="span_kind == 'TOOL'"
    )
    before_start, before_start_spans = await _seed_span_project_evaluator(
        db, span_start_time=now, filter_condition="span_kind == 'TOOL'"
    )
    produced_through_id = max(before_start_spans)
    unscanned, _ = await _seed_span_project_evaluator(
        db, span_start_time=now, filter_condition="span_kind == 'TOOL'"
    )
    async with db() as session:
        session.add(models.EvalSpanCursor(id=1, produced_through_id=produced_through_id))
        session.add_all(
            [
                models.ProjectEvaluatorState(
                    project_evaluator_id=declined, span_start_rowid=min(declined_spans) - 1
                ),
                models.ProjectEvaluatorState(
                    project_evaluator_id=unfiltered, span_start_rowid=min(unfiltered_spans) - 1
                ),
                models.ProjectEvaluatorState(
                    project_evaluator_id=before_start, span_start_rowid=max(before_start_spans)
                ),
                _span_work_unit(cleared, cleared_span, "DROPPED", queued_at=now, updated_at=now),
            ]
        )

    assert await _query_run_statuses(
        gql_client,
        {
            "declined": declined,
            "unfiltered": unfiltered,
            "cleared": cleared,
            "beforeStart": before_start,
            "unscanned": unscanned,
        },
    ) == {
        "declined": ("NEVER_RUN", True),
        "unfiltered": ("NEVER_RUN", False),
        "cleared": ("NEVER_RUN", False),
        "beforeStart": ("NEVER_RUN", False),
        "unscanned": ("NEVER_RUN", False),
    }


async def test_project_evaluator_run_summary_declined_all_for_spans_with_negative_ids(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Span ids start just above the floor on a new PostgreSQL deployment, so an evaluator with
    no span start has scanned every span above the floor, while an explicit start of 0 sits above
    them."""
    now = datetime.now(timezone.utc)
    no_start, (no_start_span,) = await _seed_span_project_evaluator(
        db, span_start_time=now, filter_condition="span_kind == 'TOOL'"
    )
    started_at_zero, (started_at_zero_span,) = await _seed_span_project_evaluator(
        db, span_start_time=now, filter_condition="span_kind == 'TOOL'"
    )
    negative_span_ids = {
        no_start_span: models.SPAN_ROWID_FLOOR + 1,
        started_at_zero_span: models.SPAN_ROWID_FLOOR + 2,
    }
    async with db() as session:
        for span_id, negative_span_id in negative_span_ids.items():
            await session.execute(
                update(models.Span).where(models.Span.id == span_id).values(id=negative_span_id)
            )
        session.add_all(
            [
                models.EvalSpanCursor(id=1, produced_through_id=max(negative_span_ids.values())),
                models.ProjectEvaluatorState(
                    project_evaluator_id=started_at_zero, span_start_rowid=0
                ),
            ]
        )

    assert await _query_run_statuses(
        gql_client, {"noStart": no_start, "startedAtZero": started_at_zero}
    ) == {
        "noStart": ("NEVER_RUN", True),
        "startedAtZero": ("NEVER_RUN", False),
    }


async def test_project_evaluator_run_summary_not_declined_for_spans_read_before_it_started(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """A span evaluator given a new filter after the span producer read its project's spans
    starts above them, so they say nothing about whether the new filter declines."""
    now = datetime.now(timezone.utc)
    project_evaluator_id, span_ids = await _seed_span_project_evaluator(
        db, span_start_time=now, filter_condition="span_kind == 'TOOL'"
    )
    async with db() as session:
        session.add(models.EvalSpanCursor(id=1, produced_through_id=min(span_ids) - 1))
    async with db() as session:
        await apply_project_evaluator_patch(
            session,
            await session.get_one(models.ProjectEvaluator, project_evaluator_id),
            ProjectEvaluatorPatch(filter_condition="span_kind == 'CHAIN'"),
        )
    async with db() as session:
        await session.execute(
            update(models.EvalSpanCursor).values(produced_through_id=max(span_ids))
        )

    assert await _query_run_statuses(gql_client, {"restarted": project_evaluator_id}) == {
        "restarted": ("NEVER_RUN", False),
    }


async def test_project_evaluator_run_summary_not_declined_for_spans_older_than_work_retention(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Retention deletes finished span work but keeps the traces, so spans that arrived before
    the retention window say nothing about whether the filter declined them."""
    now = datetime.now(timezone.utc)
    before_retention = (
        now - timedelta(seconds=get_env_online_eval_retention_seconds()) - timedelta(days=1)
    )
    project_evaluator_id, span_ids = await _seed_span_project_evaluator(
        db, span_start_time=before_retention, filter_condition="span_kind == 'TOOL'"
    )
    async with db() as session:
        await session.execute(
            update(models.ProjectEvaluator)
            .where(models.ProjectEvaluator.id == project_evaluator_id)
            .values(updated_at=before_retention)
        )
        session.add_all(
            [
                models.EvalSpanCursor(id=1, produced_through_id=max(span_ids)),
                models.ProjectEvaluatorState(
                    project_evaluator_id=project_evaluator_id, span_start_rowid=min(span_ids) - 1
                ),
            ]
        )

    assert await _query_run_statuses(gql_client, {"reaped": project_evaluator_id}) == {
        "reaped": ("NEVER_RUN", False),
    }


async def test_project_evaluator_run_summary_declined_all_when_only_declined_traces_exist(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    now = datetime.now(timezone.utc)
    statuses_by_project_evaluator_id: dict[int, list[str]] = {}
    project_evaluator_ids: dict[str, int] = {}
    for alias, statuses in {
        "filteredOut": ["FILTERED_OUT"],
        "sampledOut": ["SAMPLED_OUT"],
        "declinedThenEvaluated": ["FILTERED_OUT", "DONE"],
        "declinedThenCleared": ["SAMPLED_OUT", "DROPPED"],
        "declinedThenRescoped": ["FILTERED_OUT"],
    }.items():
        project_evaluator_id, _ = await _seed_span_project_evaluator(
            db, span_start_time=now, span_count=0, evaluation_target="TRACE"
        )
        project_evaluator_ids[alias] = project_evaluator_id
        statuses_by_project_evaluator_id[project_evaluator_id] = statuses
    async with db() as session:
        for project_evaluator_id, statuses in statuses_by_project_evaluator_id.items():
            rescoped = project_evaluator_id == project_evaluator_ids["declinedThenRescoped"]
            project_id = await session.scalar(
                update(models.ProjectEvaluator)
                .where(models.ProjectEvaluator.id == project_evaluator_id)
                .values(updated_at=now + timedelta(minutes=1) if rescoped else now)
                .returning(models.ProjectEvaluator.project_id)
            )
            for status in statuses:
                trace = models.Trace(
                    trace_id=token_hex(8),
                    project_rowid=project_id,
                    start_time=now,
                    end_time=now,
                )
                session.add(trace)
                await session.flush()
                session.add(
                    models.EvalTraceWorkUnit(
                        trace_rowid=trace.id,
                        project_evaluator_id=project_evaluator_id,
                        decided_through=now,
                        status=status,
                        created_at=now,
                        updated_at=now,
                    )
                )

    assert await _query_run_statuses(gql_client, project_evaluator_ids) == {
        "filteredOut": ("NEVER_RUN", True),
        "sampledOut": ("NEVER_RUN", True),
        "declinedThenEvaluated": ("HEALTHY", False),
        "declinedThenCleared": ("NEVER_RUN", False),
        "declinedThenRescoped": ("NEVER_RUN", False),
    }


async def test_project_evaluator_run_summary_reads_counts_only_when_selected(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The evaluators page polls the status and queue fields, which don't count the
    evaluator's history, and checks for declined arrivals only for an evaluator that never ran.
    A failure at the same time as a success reads ERROR."""
    now = datetime.now(timezone.utc)
    finished_at = now - timedelta(minutes=1)
    project_evaluator_id, span_ids = await _seed_span_project_evaluator(
        db, span_start_time=now, span_count=2
    )
    async with db() as session:
        session.add_all(
            [
                _span_work_unit(
                    project_evaluator_id,
                    span_ids[0],
                    "DONE",
                    queued_at=finished_at,
                    updated_at=finished_at,
                ),
                _span_work_unit(
                    project_evaluator_id,
                    span_ids[1],
                    "FAILED",
                    queued_at=finished_at,
                    updated_at=finished_at,
                ),
            ]
        )
    load_run_counts = project_evaluator_run_counts._load_run_counts
    count_reads: list[Any] = []

    async def _counting_load_run_counts(*args: Any) -> Any:
        count_reads.append(args)
        return await load_run_counts(*args)

    monkeypatch.setattr(project_evaluator_run_counts, "_load_run_counts", _counting_load_run_counts)
    load_all_declined_ids = project_evaluator_scheduling._load_all_declined_ids
    declined_reads: list[Any] = []

    async def _counting_load_all_declined_ids(*args: Any) -> Any:
        declined_reads.append(args)
        return await load_all_declined_ids(*args)

    monkeypatch.setattr(
        project_evaluator_scheduling, "_load_all_declined_ids", _counting_load_all_declined_ids
    )
    variables = {"id": str(GlobalID("ProjectEvaluator", str(project_evaluator_id)))}

    polled = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    runSummary {
                        status lastRunAt queuedCount runningCount oldestWaitingOrRetryingAt
                        allArrivalsDeclined
                    }
                }
            }
        }""",
        variables=variables,
    )

    assert not polled.errors and polled.data
    run_summary = polled.data["node"]["runSummary"]
    assert run_summary["status"] == "ERROR"
    assert datetime.fromisoformat(run_summary["lastRunAt"]) == finished_at
    assert run_summary["allArrivalsDeclined"] is False
    assert count_reads == []
    assert declined_reads == []

    counted = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator { runSummary { evaluatedCount failedCount } }
            }
        }""",
        variables=variables,
    )

    assert not counted.errors and counted.data
    assert counted.data["node"]["runSummary"] == {"evaluatedCount": 1, "failedCount": 1}
    assert len(count_reads) == 1


async def test_project_evaluator_failure_summary_is_scoped_to_the_time_range(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    """Only work finished within [start, end) counts, and the last error is the
    newest one in range even when a newer one falls just outside it."""
    now = datetime.now(timezone.utc)
    start, end = now - timedelta(hours=24), now - timedelta(hours=1)
    # (status, updated_at, error, belongs to the evaluator under test)
    units = [
        ("FAILED", start, "oldest", True),  # start is inclusive
        ("EXPIRED", now - timedelta(hours=12), "middle", True),
        ("FAILED", now - timedelta(hours=2), "newest in range", True),
        ("DONE", now - timedelta(hours=3), None, True),
        ("DONE", start - timedelta(seconds=1), None, True),
        ("CONTENT_LOST", now - timedelta(hours=2), None, True),
        ("FAILED", start - timedelta(seconds=1), "before", True),
        ("FAILED", end, "after", True),  # end is exclusive
        ("FAILED", now - timedelta(hours=2), "other", False),
    ]
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add_all([project, evaluator])
        await session.flush()
        project_evaluator, other_project_evaluator = (
            models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
                project_id=project.id,
                evaluator_id=evaluator.id,
                name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
                evaluation_target="TRACE",
                filter_condition="",
                sampling_rate=1.0,
            )
            for _ in range(2)
        )
        traces = [
            models.Trace(
                trace_id=token_hex(8),
                project_rowid=project.id,
                start_time=now,
                end_time=now,
            )
            for _ in units
        ]
        session.add_all([project_evaluator, other_project_evaluator, *traces])
        await session.flush()
        session.add_all(
            [
                models.EvalTraceWorkUnit(
                    trace_rowid=trace.id,
                    project_evaluator_id=(
                        project_evaluator if is_own else other_project_evaluator
                    ).id,
                    decided_through=now,
                    status=status,
                    error=error,
                    updated_at=updated_at,
                )
                for trace, (status, updated_at, error, is_own) in zip(traces, units)
            ]
        )
        await session.flush()
        project_evaluator_id = project_evaluator.id

    response = await gql_client.execute(
        """query ($id: ID!, $timeRange: TimeRange!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    failureSummary(timeRange: $timeRange) {
                        failedCount
                        evaluatedCount
                        failureRate
                        lastFailedAt
                        lastError
                    }
                    unbounded: failureSummary(timeRange: {}) {
                        failedCount
                        evaluatedCount
                        lastError
                    }
                    runSummary {
                        failedCount
                        evaluatedCount
                        lastError
                    }
                }
            }
        }""",
        variables={
            "id": str(GlobalID("ProjectEvaluator", str(project_evaluator_id))),
            "timeRange": {"start": start.isoformat(), "end": end.isoformat()},
        },
    )

    assert not response.errors and response.data
    summary = response.data["node"]["failureSummary"]
    assert summary["failedCount"] == 3
    assert summary["evaluatedCount"] == 1
    assert summary["failureRate"] == pytest.approx(3 / 4)
    assert datetime.fromisoformat(summary["lastFailedAt"]) == now - timedelta(hours=2)
    assert summary["lastError"] == "newest in range"
    unbounded = response.data["node"]["unbounded"]
    assert (unbounded["failedCount"], unbounded["evaluatedCount"]) == (5, 2)
    assert unbounded["lastError"] == "after"
    # The status column's all-time summary shares the batch with the ranged one.
    assert response.data["node"]["runSummary"] == unbounded


async def test_project_evaluator_trace_project_resolves_to_its_dedicated_project(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add_all([project, evaluator])
        await session.flush()
        trace_project = models.Project(name=f"project-evaluator-{token_hex(12)}")
        project_evaluator = models.ProjectEvaluator(
            trace_project=trace_project,
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
            evaluation_target="SPAN",
            filter_condition="",
            sampling_rate=1.0,
        )
        session.add(project_evaluator)
        await session.flush()
        project_evaluator_id = project_evaluator.id
        trace_project_id = trace_project.id
        trace_project_name = trace_project.name

    response = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    traceProject { id name }
                }
            }
        }""",
        variables={"id": str(GlobalID("ProjectEvaluator", str(project_evaluator_id)))},
    )

    assert not response.errors and response.data
    resolved = response.data["node"]["traceProject"]
    assert resolved["id"] == str(GlobalID("Project", str(trace_project_id)))
    assert resolved["name"] == trace_project_name


async def test_project_evaluator_trace_project_spans_are_scoped_to_the_evaluator(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
) -> None:
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        session.add_all([project, evaluator])
        await session.flush()
        project_evaluator = [
            models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
                project_id=project.id,
                evaluator_id=evaluator.id,
                name=Identifier(f"project-evaluator-name-{token_hex(4)}"),
                evaluation_target="SPAN",
                filter_condition="",
                sampling_rate=1.0,
            )
            for _ in range(2)
        ]
        session.add_all(project_evaluator)
        await session.flush()
        project_evaluator_ids = [c.id for c in project_evaluator]
        # Both spans land in the first evaluator's trace project, so the scope has a foreign span.
        trace = models.Trace(
            trace_id=token_hex(8),
            project_rowid=project_evaluator[0].trace_project_id,
            start_time=now,
            end_time=now,
        )
        session.add(trace)
        await session.flush()
        for c in project_evaluator:
            session.add(
                models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=None,
                    name=f"Evaluator: {c.id}",
                    span_kind="EVALUATOR",
                    start_time=now,
                    end_time=now,
                    attributes={
                        "phoenix": {
                            "evaluator_trace": True,
                            "project_evaluator_id": str(GlobalID("ProjectEvaluator", str(c.id))),
                        }
                    },
                    events=[],
                    status_code="OK",
                    status_message="",
                    cumulative_error_count=0,
                    cumulative_llm_token_count_prompt=0,
                    cumulative_llm_token_count_completion=0,
                )
            )
        await session.flush()

    response = await gql_client.execute(
        """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluator {
                    traceProject {
                        spans(first: 10, projectEvaluatorId: $id) {
                            edges { node { name } }
                        }
                    }
                }
            }
        }""",
        variables={"id": str(GlobalID("ProjectEvaluator", str(project_evaluator_ids[0])))},
    )

    assert not response.errors and response.data
    trace_project = response.data["node"]["traceProject"]
    assert [edge["node"]["name"] for edge in trace_project["spans"]["edges"]] == [
        f"Evaluator: {project_evaluator_ids[0]}"
    ]


async def test_project_evaluator_cost_is_measured_only_for_traced_model_evaluators(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LLM and decision evaluators call a model, so their traced cost is read. Code and
    built-in evaluators make no model calls, and a tracing-off evaluator's traces cover
    only part of the range, so their cost is null and the trace and span cost scans are
    never queued for their trace projects."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        project = await _add_project(session)
        prompt = models.Prompt(name=Identifier(token_hex(4)))
        session.add(prompt)
        await session.flush()
        session.add(_create_prompt_version(prompt.id, "{input}", "gpt-4"))
        llm = models.LLMEvaluator(name=Identifier(token_hex(4)), prompt_id=prompt.id)
        code = models.CodeEvaluator(name=Identifier(token_hex(4)), language="PYTHON")
        builtin = models.BuiltinEvaluator(
            name=Identifier(token_hex(4)),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        decision = models.Decision(name=Identifier(token_hex(4)), metadata_={})
        decision_version = models.DecisionVersion(
            decision=decision,
            template_format=PromptTemplateFormat.MUSTACHE,
            state=JsonState(type="json", template="{{output}}"),
            questions=decision_questions(),
            model_provider=ModelProvider.TYPESAFE,
            model_name="jev-latest",
            metadata_={},
        )
        session.add(decision_version)
        await session.flush()
        decision_judge = models.DecisionEvaluator(
            name=Identifier(token_hex(4)),
            metadata_={},
            decision_id=decision.id,
            decision_version_tag=models.DecisionVersionTag(
                name=Identifier(token_hex(4)),
                decision=decision,
                decision_version=decision_version,
            ),
            scoring_config=DecisionScoringConfig(
                questions={"correct": PredicateScoring(type="predicate", threshold=0.8)}
            ),
        )
        session.add_all([llm, code, builtin, decision_judge])
        await session.flush()
        trace_project_ids: dict[str, int] = {}
        for name, evaluator_id, tracing_enabled in (
            ("llm", llm.id, True),
            ("llm-tracing-off", llm.id, False),
            ("code", code.id, True),
            ("builtin", builtin.id, True),
            ("decision", decision_judge.id, True),
        ):
            project_evaluator = models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
                project_id=project.id,
                evaluator_id=evaluator_id,
                name=Identifier(name),
                evaluation_target="SPAN",
                filter_condition="",
                sampling_rate=1.0,
                tracing_enabled=tracing_enabled,
            )
            session.add(project_evaluator)
            await session.flush()
            trace_project_ids[name] = project_evaluator.trace_project_id
            # Every trace project holds a costed trace, so a null is the short circuit.
            trace = await _add_trace(session, project_evaluator.trace_project, start_time=now)
            span = await _add_span(session, trace, start_time=now, end_time=now)
            session.add(
                models.SpanCost(
                    span_rowid=span.id,
                    trace_rowid=trace.id,
                    span_start_time=now,
                    total_cost=0.5,
                    prompt_cost=0.2,
                    completion_cost=0.3,
                )
            )
        await session.flush()

    loaded_project_ids: dict[str, list[int]] = {"counts": [], "costs": []}
    record_count_load = RecordCountDataLoader.load
    cost_summary_load = SpanCostSummaryByProjectDataLoader.load

    def _record_count_load(self: RecordCountDataLoader, key: Any) -> Any:
        loaded_project_ids["counts"].append(key[1])
        return record_count_load(self, key)

    def _cost_summary_load(self: SpanCostSummaryByProjectDataLoader, key: Any) -> Any:
        loaded_project_ids["costs"].append(key[0])
        return cost_summary_load(self, key)

    monkeypatch.setattr(RecordCountDataLoader, "load", _record_count_load)
    monkeypatch.setattr(SpanCostSummaryByProjectDataLoader, "load", _cost_summary_load)

    response = await gql_client.execute(
        """query ($id: ID!, $timeRange: TimeRange!) {
            node(id: $id) {
                ... on Project {
                    evaluators(first: 10) {
                        edges {
                            node {
                                name
                                tracedEvaluationCount(timeRange: $timeRange)
                                costSummary(timeRange: $timeRange) {
                                    total { cost }
                                    prompt { cost }
                                    completion { cost }
                                }
                            }
                        }
                    }
                }
            }
        }""",
        variables={
            "id": str(GlobalID("Project", str(project.id))),
            "timeRange": {
                "start": (now - timedelta(days=1)).isoformat(),
                "end": (now + timedelta(days=1)).isoformat(),
            },
        },
    )

    assert not response.errors and response.data
    by_name = {
        edge["node"]["name"]: edge["node"] for edge in response.data["node"]["evaluators"]["edges"]
    }
    for name in ("llm", "decision"):
        assert by_name[name]["tracedEvaluationCount"] == 1, name
        assert by_name[name]["costSummary"] == {
            "total": {"cost": pytest.approx(0.5)},
            "prompt": {"cost": pytest.approx(0.2)},
            "completion": {"cost": pytest.approx(0.3)},
        }, name
    for name in ("llm-tracing-off", "code", "builtin"):
        assert by_name[name]["tracedEvaluationCount"] is None, name
        assert by_name[name]["costSummary"] is None, name
    measured_trace_project_ids = sorted([trace_project_ids["llm"], trace_project_ids["decision"]])
    assert {key: sorted(ids) for key, ids in loaded_project_ids.items()} == {
        "counts": measured_trace_project_ids,
        "costs": measured_trace_project_ids,
    }


class TestProjectEvaluatorAnnotationScoreMetrics:
    """Tests for ProjectEvaluator.annotationScoreMetrics."""

    _QUERY = """query (
        $id: ID!
        $timeRange: TimeRange!
        $timeBinConfig: TimeBinConfig!
        $previousTimeRange: TimeRange
    ) {
        node(id: $id) {
            ... on ProjectEvaluator {
                annotationScoreMetrics(
                    timeRange: $timeRange
                    timeBinConfig: $timeBinConfig
                    previousTimeRange: $previousTimeRange
                ) {
                    annotationName
                    summary { meanScore count scoreCount labelFractions { label fraction } }
                    previousSummary { meanScore }
                    series {
                        timestamp meanScore count labelFractions { label fraction } resultCount
                    }
                }
            }
        }
    }"""

    @pytest.fixture
    async def _test_data(self, db: DbSessionFactory) -> AsyncIterator[dict[str, Any]]:
        """A SPAN evaluator whose annotations span two adjacent daily windows.

        Current window (day 0, two daily bins used by the query): scores
        [1.0, 0.0, 1.0, 1.0] on day 0 and [0.0, 0.0] on day 1 -> mean 0.5.
        Previous window: scores [1.0, 1.0] -> mean 1.0.
        """
        from phoenix.server.sandbox.sync import sync_languages

        window_start = datetime(2024, 6, 10, tzinfo=timezone.utc)
        async with db() as session:
            await sync_languages(session)
            project = models.Project(name=f"project-{token_hex(4)}")
            session.add(project)
            await session.flush()

            evaluator_row = models.CodeEvaluator(
                name=Identifier(root=f"scores-{token_hex(4)}"),
                metadata_={},
                language="PYTHON",
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    CategoricalOutputConfig(
                        type="CATEGORICAL",
                        name="verdict",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        description=None,
                        values=[
                            CategoricalAnnotationValue(label="pass", score=1.0),
                            CategoricalAnnotationValue(label="fail", score=0.0),
                        ],
                    ),
                ],
            )
            session.add(evaluator_row)
            await session.flush()

            project_evaluator = models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
                project_id=project.id,
                evaluator_id=evaluator_row.id,
                name=Identifier("quality"),
                filter_condition="",
                sampling_rate=1.0,
                evaluation_target="SPAN",
            )
            session.add(project_evaluator)
            await session.flush()

            async def add_annotated_span(start_time: datetime, score: float) -> None:
                trace = models.Trace(
                    trace_id=token_hex(16),
                    project_rowid=project.id,
                    start_time=start_time,
                    end_time=start_time + timedelta(seconds=1),
                )
                session.add(trace)
                await session.flush()
                span = models.Span(
                    trace_rowid=trace.id,
                    span_id=token_hex(8),
                    parent_id=None,
                    name=token_hex(8),
                    span_kind="LLM",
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
                session.add(span)
                await session.flush()
                session.add(
                    models.SpanAnnotation(
                        span_rowid=span.id,
                        name="quality",
                        label="pass" if score else "fail",
                        score=score,
                        annotator_kind="CODE",
                        source="API",
                        metadata_={},
                        identifier=token_hex(4),
                    )
                )
                await session.flush()

            for hour, score in [(0, 1.0), (1, 0.0), (2, 1.0), (3, 1.0)]:
                await add_annotated_span(window_start + timedelta(hours=hour), score)
            for hour, score in [(0, 0.0), (1, 0.0)]:
                await add_annotated_span(window_start + timedelta(days=1, hours=hour), score)
            for hour, score in [(0, 1.0), (1, 1.0)]:
                await add_annotated_span(window_start - timedelta(days=1, hours=-hour), score)

        yield {
            "project": project.id,
            "project_evaluator": project_evaluator.id,
            "window_start": window_start,
        }

    @pytest.fixture
    async def _cached_app(
        self, db: DbSessionFactory
    ) -> AsyncIterator[tuple[AsyncGraphQLClient, CacheForDataLoaders]]:
        """The app with its dataloader caches on, which the shared `app`
        fixture turns off. The DML daemon stays off; tests deliver events to
        a handler themselves."""
        if db.dialect is not SupportedSQLDialect.SQLITE:
            pytest.skip("the dataloader caches are SQLite-only")
        cache = CacheForDataLoaders()
        async with contextlib.AsyncExitStack() as stack:
            await stack.enter_async_context(patch_dml_event_handler())
            await stack.enter_async_context(patch_online_eval_daemons())
            await stack.enter_async_context(patch_grpc_server())
            stack.enter_context(patch.object(server_app, "CacheForDataLoaders", lambda: cache))
            app = create_app(
                db=db,
                authentication_enabled=False,
                serve_ui=False,
                bulk_inserter_factory=TestBulkInserter,
            )
            manager = await stack.enter_async_context(LifespanManager(app))
            transport = httpx2.ASGITransport(app=manager.app)
            client = httpx2.AsyncClient(transport=transport, base_url="http://test")
            yield AsyncGraphQLClient(client), cache

    async def test_annotation_writes_invalidate_the_cached_metrics(
        self,
        db: DbSessionFactory,
        _test_data: dict[str, Any],
        _cached_app: tuple[AsyncGraphQLClient, CacheForDataLoaders],
    ) -> None:
        """A live window is served from the cache until an annotation write
        reaches the DML event handler, which clears the summary and series."""
        gql_client, cache = _cached_app
        window_start = _test_data["window_start"]
        variables = {
            "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
            "timeRange": {"start": window_start.isoformat()},
            "previousTimeRange": {
                "start": (window_start - timedelta(days=2)).isoformat(),
                "end": window_start.isoformat(),
            },
            "timeBinConfig": {"scale": "YEAR", "utcOffsetMinutes": 0},
        }

        async def metrics() -> dict[str, Any]:
            resp = await gql_client.execute(self._QUERY, variables=variables)
            assert not resp.errors
            assert resp.data is not None
            (result,) = resp.data["node"]["annotationScoreMetrics"]
            return dict(result)

        before = await metrics()
        assert before["summary"]["count"] == 6
        assert before["summary"]["meanScore"] == pytest.approx(0.5)
        assert before["series"][0]["meanScore"] == pytest.approx(0.5)

        # A seventh passing score inside the window
        start_time = window_start + timedelta(hours=5)
        async with db() as session:
            trace = models.Trace(
                trace_id=token_hex(16),
                project_rowid=_test_data["project"],
                start_time=start_time,
                end_time=start_time + timedelta(seconds=1),
            )
            session.add(trace)
            await session.flush()
            span = models.Span(
                trace_rowid=trace.id,
                span_id=token_hex(8),
                parent_id=None,
                name=token_hex(8),
                span_kind="LLM",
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
            session.add(span)
            await session.flush()
            annotation = models.SpanAnnotation(
                span_rowid=span.id,
                name="quality",
                label="pass",
                score=1.0,
                annotator_kind="CODE",
                source="API",
                metadata_={},
                identifier=token_hex(4),
            )
            session.add(annotation)
            await session.flush()
            annotation_id = annotation.id

        # Same variables, same cache keys: the cached values come back
        assert await metrics() == before

        handler = DmlEventHandler(
            db=db, last_updated_at=LastUpdatedAt(), cache_for_dataloaders=cache
        )
        handler.put(SpanAnnotationInsertEvent(ids=(annotation_id,)))
        # One pass of each handler's daemon loop, run inline
        for batched in handler._all_handlers:
            if not batched._batch.empty:
                await batched()
                batched._batch.clear()

        after = await metrics()
        assert after["summary"]["count"] == 7
        assert after["summary"]["meanScore"] == pytest.approx(4 / 7)
        assert after["series"][0]["meanScore"] == pytest.approx(4 / 7)
        assert after["series"][0]["count"] == 7

    async def test_returns_window_previous_window_and_series(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        window_start = _test_data["window_start"]
        resp = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                "timeRange": {
                    "start": window_start.isoformat(),
                    "end": (window_start + timedelta(days=2)).isoformat(),
                },
                "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
            },
        )
        assert not resp.errors
        assert resp.data is not None
        (metrics,) = resp.data["node"]["annotationScoreMetrics"]
        # A lone output config writes under the project evaluator's own name
        assert metrics["annotationName"] == "quality"
        summary = metrics["summary"]
        assert summary["count"] == 6
        assert summary["scoreCount"] == 6
        assert summary["meanScore"] == pytest.approx(0.5)
        fractions = {entry["label"]: entry["fraction"] for entry in summary["labelFractions"]}
        assert fractions["pass"] == pytest.approx(0.5)
        assert fractions["fail"] == pytest.approx(0.5)
        # The previous window holds only the two passing scores
        assert metrics["previousSummary"]["meanScore"] == pytest.approx(1.0)
        series = metrics["series"]
        assert [bin["meanScore"] for bin in series] == [
            pytest.approx(0.75),
            pytest.approx(0.0),
        ]
        # The weight of each bin's mean: four scored spans on day 0, two on day 1
        assert [bin["count"] for bin in series] == [4, 2]
        assert series[0]["timestamp"] == window_start.isoformat()
        # Each bin's label shares, in label order, over its result-bearing spans
        assert [
            {entry["label"]: entry["fraction"] for entry in bin["labelFractions"]} for bin in series
        ] == [
            {"fail": pytest.approx(0.25), "pass": pytest.approx(0.75)},
            {"fail": pytest.approx(1.0)},
        ]
        assert [[entry["label"] for entry in bin["labelFractions"]] for bin in series] == [
            ["fail", "pass"],
            ["fail"],
        ]
        assert [bin["resultCount"] for bin in series] == [4, 2]

    async def test_series_fills_empty_bins_with_null_means(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        window_start = _test_data["window_start"]
        resp = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                "timeRange": {
                    "start": window_start.isoformat(),
                    "end": (window_start + timedelta(days=4)).isoformat(),
                },
                "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
            },
        )
        assert not resp.errors
        assert resp.data is not None
        (metrics,) = resp.data["node"]["annotationScoreMetrics"]
        assert [bin["meanScore"] for bin in metrics["series"]] == [
            pytest.approx(0.75),
            pytest.approx(0.0),
            None,
            None,
        ]
        assert [bin["count"] for bin in metrics["series"]] == [4, 2, 0, 0]
        assert [len(bin["labelFractions"]) for bin in metrics["series"]] == [2, 1, 0, 0]
        assert [bin["resultCount"] for bin in metrics["series"]] == [4, 2, 0, 0]

    async def test_two_statements_each_read_the_annotations_once(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """The window's summary and series come from one statement and the previous
        window's summary from another, and each reads span_annotations once in its query
        plan. Re-reading the scoped annotation join in each aggregate made the page take
        minutes on large projects."""
        window_start = _test_data["window_start"]
        with _explain_reads_of("span_annotations") as plans:
            resp = await gql_client.execute(
                """query ($id: ID!, $timeRange: TimeRange!, $timeBinConfig: TimeBinConfig!) {
                    node(id: $id) {
                        ... on ProjectEvaluator {
                            annotationScoreMetrics(
                                timeRange: $timeRange
                                timeBinConfig: $timeBinConfig
                            ) {
                                summary { meanScore }
                                previousSummary { meanScore }
                                series { meanScore }
                            }
                        }
                    }
                }""",
                variables={
                    "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                    "timeRange": {
                        "start": window_start.isoformat(),
                        "end": (window_start + timedelta(days=2)).isoformat(),
                    },
                    "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
                },
            )
        assert not resp.errors
        assert [_count_reads_of("span_annotations", plan) for plan in plans] == [1, 1]

    async def test_open_end_requires_an_explicit_previous_window(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        resp = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                "timeRange": {"start": _test_data["window_start"].isoformat()},
                "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
            },
        )
        assert resp.errors
        assert "previous_time_range is required" in resp.errors[0].message

    async def test_open_ended_window_covers_up_to_now(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """A live window: open end plus an explicit previous window. YEAR bins
        keep the axis small (the fixture's 2024 data through the present)."""
        window_start = _test_data["window_start"]
        resp = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                "timeRange": {"start": window_start.isoformat()},
                "previousTimeRange": {
                    "start": (window_start - timedelta(days=2)).isoformat(),
                    "end": window_start.isoformat(),
                },
                "timeBinConfig": {"scale": "YEAR", "utcOffsetMinutes": 0},
            },
        )
        assert not resp.errors
        assert resp.data is not None
        (metrics,) = resp.data["node"]["annotationScoreMetrics"]
        summary = metrics["summary"]
        # Everything from the window start onward: 6 annotations, mean 0.5
        assert summary["count"] == 6
        assert summary["meanScore"] == pytest.approx(0.5)
        assert metrics["previousSummary"]["meanScore"] == pytest.approx(1.0)
        series = metrics["series"]
        # The axis runs to "now": the 2024 bucket holds the data, later years none
        assert len(series) >= 2
        assert series[0]["meanScore"] == pytest.approx(0.5)
        assert all(bin["meanScore"] is None for bin in series[1:])

    async def test_explicit_previous_window_overrides_the_derived_one(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        """A closed range given an explicit previous window uses it rather than
        the equal-length window before the range, which holds two passing scores."""
        window_start = _test_data["window_start"]
        resp = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                "timeRange": {
                    "start": window_start.isoformat(),
                    "end": (window_start + timedelta(days=2)).isoformat(),
                },
                "previousTimeRange": {
                    "start": (window_start - timedelta(days=10)).isoformat(),
                    "end": (window_start - timedelta(days=5)).isoformat(),
                },
                "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
            },
        )
        assert not resp.errors
        assert resp.data is not None
        (metrics,) = resp.data["node"]["annotationScoreMetrics"]
        assert metrics["summary"]["meanScore"] == pytest.approx(0.5)
        assert metrics["previousSummary"] is None

    @pytest.mark.parametrize(
        "time_range, previous_time_range, message",
        [
            pytest.param(
                {"end": "2024-06-12T00:00:00+00:00"},
                None,
                "time_range must have a start",
                id="window-without-start",
            ),
            pytest.param(
                {"start": "2024-06-10T00:00:00+00:00"},
                {"start": "2024-06-08T00:00:00+00:00"},
                "previous_time_range must have both a start and an end",
                id="previous-window-without-end",
            ),
        ],
    )
    async def test_incomplete_windows_are_rejected(
        self,
        _test_data: dict[str, Any],
        gql_client: AsyncGraphQLClient,
        time_range: dict[str, str],
        previous_time_range: Optional[dict[str, str]],
        message: str,
    ) -> None:
        resp = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                "timeRange": time_range,
                "previousTimeRange": previous_time_range,
                "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
            },
        )
        assert resp.errors
        assert message in resp.errors[0].message

    async def test_series_honors_units_per_bin_alongside_single_unit_bins(
        self, _test_data: dict[str, Any], gql_client: AsyncGraphQLClient
    ) -> None:
        # Requesting both widths at once checks that the data loader keeps them apart.
        window_start = _test_data["window_start"]
        resp = await gql_client.execute(
            """query ($id: ID!, $timeRange: TimeRange!) {
                node(id: $id) {
                    ... on ProjectEvaluator {
                        hourly: annotationScoreMetrics(
                            timeRange: $timeRange
                            timeBinConfig: { scale: HOUR }
                        ) { series { timestamp meanScore count } }
                        twoHourly: annotationScoreMetrics(
                            timeRange: $timeRange
                            timeBinConfig: { scale: HOUR, unitsPerBin: 2 }
                        ) { series { timestamp meanScore count } }
                    }
                }
            }""",
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(_test_data["project_evaluator"]))),
                "timeRange": {
                    "start": window_start.isoformat(),
                    "end": (window_start + timedelta(days=2)).isoformat(),
                },
            },
        )
        assert not resp.errors
        assert resp.data is not None
        (hourly,) = resp.data["node"]["hourly"]
        (two_hourly,) = resp.data["node"]["twoHourly"]
        assert len(hourly["series"]) == 48
        assert [bin["count"] for bin in hourly["series"][:4]] == [1, 1, 1, 1]
        series = two_hourly["series"]
        assert len(series) == 24
        assert series[1]["timestamp"] == (window_start + timedelta(hours=2)).isoformat()
        # Day 0 hours 0-1 score [1.0, 0.0], hours 2-3 score [1.0, 1.0], day 1 hours 0-1 [0.0, 0.0]
        assert [bin["meanScore"] for bin in series[:3]] == [
            pytest.approx(0.5),
            pytest.approx(1.0),
            None,
        ]
        assert series[12]["meanScore"] == pytest.approx(0.0)
        assert [bin["count"] for bin in series if bin["count"]] == [2, 2, 2]


class TestProjectEvaluatorAnnotationScoreMetricsMultiOutput:
    """Multi-output evaluators report one entry per dotted annotation name."""

    async def test_multi_output_names_follow_the_dotted_contract(
        self, db: DbSessionFactory, gql_client: AsyncGraphQLClient
    ) -> None:
        from phoenix.server.sandbox.sync import sync_languages

        async with db() as session:
            await sync_languages(session)
            project = models.Project(name=f"project-{token_hex(4)}")
            session.add(project)
            await session.flush()
            evaluator_row = models.CodeEvaluator(
                name=Identifier(root=f"multi-{token_hex(4)}"),
                metadata_={},
                language="PYTHON",
                input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
                output_configs=[
                    ContinuousOutputConfig(
                        type="CONTINUOUS",
                        name="depth",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        description=None,
                        lower_bound=0.0,
                        upper_bound=1.0,
                    ),
                    ContinuousOutputConfig(
                        type="CONTINUOUS",
                        name="clarity",
                        optimization_direction=OptimizationDirection.MAXIMIZE,
                        description=None,
                        lower_bound=0.0,
                        upper_bound=1.0,
                    ),
                ],
            )
            session.add(evaluator_row)
            await session.flush()
            project_evaluator = models.ProjectEvaluator(
                trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
                project_id=project.id,
                evaluator_id=evaluator_row.id,
                name=Identifier("rubric"),
                filter_condition="",
                sampling_rate=1.0,
                evaluation_target="SPAN",
            )
            session.add(project_evaluator)
            await session.flush()

        start = datetime(2024, 6, 10, tzinfo=timezone.utc)
        resp = await gql_client.execute(
            TestProjectEvaluatorAnnotationScoreMetrics._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(project_evaluator.id))),
                "timeRange": {
                    "start": start.isoformat(),
                    "end": (start + timedelta(days=1)).isoformat(),
                },
                "timeBinConfig": {"scale": "DAY", "utcOffsetMinutes": 0},
            },
        )
        assert not resp.errors
        assert resp.data is not None
        names = [
            metrics["annotationName"] for metrics in resp.data["node"]["annotationScoreMetrics"]
        ]
        assert names == ["rubric.depth", "rubric.clarity"]
        for metrics in resp.data["node"]["annotationScoreMetrics"]:
            assert metrics["summary"] is None
            assert metrics["previousSummary"] is None
            assert [bin["meanScore"] for bin in metrics["series"]] == [None]


class TestProjectEvaluatorEvaluations:
    _QUERY = """query (
        $id: ID!
        $timeRange: TimeRange!
        $first: Int!
        $after: String
        $filter: ProjectEvaluatorEvaluationFilter
    ) {
        node(id: $id) {
            ... on ProjectEvaluator {
                evaluations(
                    timeRange: $timeRange
                    first: $first
                    after: $after
                    filter: $filter
                ) {
                    pageInfo { hasNextPage endCursor }
                    edges {
                        node {
                            id
                            startTime
                            target {
                                __typename
                                ... on Span { id }
                                ... on Trace { id }
                                ... on ProjectSession { id }
                            }
                            results { name label score explanation }
                            evaluatorTrace { id }
                        }
                    }
                }
            }
        }
    }"""
    _START = datetime(2024, 6, 10, tzinfo=timezone.utc)

    @staticmethod
    async def _add_project_evaluator(
        session: Any,
        *,
        evaluation_target: models.EvaluationTarget,
        output_config_names: Sequence[str] = ("verdict",),
    ) -> models.ProjectEvaluator:
        project = models.Project(name=f"project-{token_hex(4)}")
        evaluator = models.BuiltinEvaluator(
            name=Identifier(f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[
                CategoricalOutputConfig(
                    type="CATEGORICAL",
                    name=name,
                    optimization_direction=OptimizationDirection.MAXIMIZE,
                    values=[
                        CategoricalAnnotationValue(label="pass", score=1.0),
                        CategoricalAnnotationValue(label="fail", score=0.0),
                    ],
                )
                for name in output_config_names
            ],
        )
        session.add_all([project, evaluator])
        await session.flush()
        project_evaluator = models.ProjectEvaluator(
            trace_project=models.Project(name=f"project-evaluator-{token_hex(12)}"),
            project_id=project.id,
            evaluator_id=evaluator.id,
            name=Identifier("quality"),
            evaluation_target=evaluation_target,
            filter_condition="",
            sampling_rate=1.0,
        )
        session.add(project_evaluator)
        await session.flush()
        return project_evaluator

    @staticmethod
    def _span_annotation(
        span: models.Span,
        *,
        label: str,
        name: str = "quality",
        identifier: str = "",
        metadata: Optional[dict[str, Any]] = None,
        updated_at: Optional[datetime] = None,
    ) -> models.SpanAnnotation:
        annotation = models.SpanAnnotation(
            span_rowid=span.id,
            name=name,
            label=label,
            score=1.0 if label == "pass" else 0.0,
            explanation=f"{label} because",
            annotator_kind="LLM",
            source="API",
            metadata_=metadata or {},
            identifier=identifier,
        )
        if updated_at is not None:
            annotation.updated_at = updated_at
        return annotation

    async def _query(
        self,
        gql_client: AsyncGraphQLClient,
        project_evaluator_id: int,
        *,
        first: int = 10,
        after: Optional[str] = None,
        end: Optional[datetime] = None,
        filter: Optional[dict[str, str]] = None,
    ) -> dict[str, Any]:
        response = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(project_evaluator_id))),
                "timeRange": {
                    "start": self._START.isoformat(),
                    "end": (end or self._START + timedelta(days=1)).isoformat(),
                },
                "first": first,
                "after": after,
                "filter": filter,
            },
        )
        assert not response.errors and response.data
        evaluations: dict[str, Any] = response.data["node"]["evaluations"]
        return evaluations

    async def test_lists_evaluated_targets_newest_first_by_trace_start_across_pages(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(session, evaluation_target="SPAN")
            project = await session.get(models.Project, project_evaluator.project_id)
            assert project is not None
            early_trace = await _add_trace(session, project, start_time=self._START)
            late_trace = await _add_trace(
                session, project, start_time=self._START + timedelta(hours=2)
            )
            outside_trace = await _add_trace(
                session, project, start_time=self._START - timedelta(hours=1)
            )
            end_trace = await _add_trace(
                session, project, start_time=self._START + timedelta(days=1)
            )
            other_project_trace = await _add_trace(
                session, await _add_project(session), start_time=self._START
            )
            early_span = await _add_span(session, early_trace)
            late_spans = [await _add_span(session, late_trace) for _ in range(2)]
            outside_spans = [
                await _add_span(session, trace)
                for trace in (outside_trace, end_trace, other_project_trace)
            ]
            other_name_span = await _add_span(session, early_trace)
            session.add_all(
                [
                    self._span_annotation(early_span, label="pass"),
                    *(self._span_annotation(span, label="fail") for span in late_spans),
                    *(self._span_annotation(span, label="pass") for span in outside_spans),
                    self._span_annotation(other_name_span, name="other", label="pass"),
                ]
            )
            await session.flush()

        pages = [await self._query(gql_client, project_evaluator.id, first=1)]
        while pages[-1]["pageInfo"]["hasNextPage"]:
            assert len(pages) < 4
            pages.append(
                await self._query(
                    gql_client,
                    project_evaluator.id,
                    first=1,
                    after=pages[-1]["pageInfo"]["endCursor"],
                )
            )

        nodes = [edge["node"] for page in pages for edge in page["edges"]]
        assert [node["target"]["id"] for node in nodes] == [
            str(GlobalID("Span", str(span.id)))
            for span in sorted(late_spans, key=lambda span: span.id, reverse=True) + [early_span]
        ]
        assert [node["results"][0]["label"] for node in nodes] == ["fail", "fail", "pass"]
        assert datetime.fromisoformat(nodes[-1]["startTime"]) == self._START

    async def test_reads_the_newest_traces_first(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """A page stops at its limit instead of reading every result in the time range."""
        if db.dialect is not SupportedSQLDialect.SQLITE:
            pytest.skip("PostgreSQL plans depend on table statistics")
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(session, evaluation_target="SPAN")

        for filter in (None, {"annotationName": "quality", "label": "pass"}):
            with _explain_reads_of("span_annotations") as plans:
                await self._query(gql_client, project_evaluator.id, filter=filter)

            [plan] = plans
            assert "ix_traces_project_rowid_start_time" in plan[0]
            assert "USE TEMP B-TREE FOR ORDER BY" not in plan

    async def test_returns_the_latest_result_per_name_with_the_primary_first(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(
                session,
                evaluation_target="SPAN",
                output_config_names=("depth", "clarity"),
            )
            project = await session.get(models.Project, project_evaluator.project_id)
            assert project is not None
            trace = await _add_trace(session, project, start_time=self._START)
            span = await _add_span(session, trace)
            session.add_all(
                [
                    self._span_annotation(span, name="quality.clarity", label="pass"),
                    self._span_annotation(
                        span,
                        name="quality.depth",
                        label="pass",
                        identifier="old",
                        updated_at=self._START,
                    ),
                    self._span_annotation(
                        span,
                        name="quality.depth",
                        label="fail",
                        identifier="new",
                        updated_at=self._START + timedelta(hours=1),
                    ),
                ]
            )
            await session.flush()

        evaluations = await self._query(gql_client, project_evaluator.id)

        [edge] = evaluations["edges"]
        assert [(result["name"], result["label"]) for result in edge["node"]["results"]] == [
            ("quality.depth", "fail"),
            ("quality.clarity", "pass"),
        ]

    async def test_label_filter_matches_the_latest_result_under_its_name_across_pages(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        # (depth results by row id, clarity result)
        targets: list[tuple[tuple[str, ...], str]] = [
            (("fail",), "pass"),
            (("fail", "pass"), "fail"),  # corrected since
            (("pass", "fail"), "pass"),
            (("pass",), "fail"),
            (("fail", "fail"), "fail"),
            (("pass", "fail"), "pass"),  # the first row was updated last
        ]
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(
                session,
                evaluation_target="SPAN",
                output_config_names=("depth", "clarity"),
            )
            project = await session.get(models.Project, project_evaluator.project_id)
            assert project is not None
            spans = []
            for hour, (depth_labels, clarity_label) in enumerate(targets):
                trace = await _add_trace(
                    session, project, start_time=self._START + timedelta(hours=hour)
                )
                span = await _add_span(session, trace)
                spans.append(span)
                session.add(
                    self._span_annotation(span, name="quality.clarity", label=clarity_label)
                )
                # Up to the last target the update times are the same, so the row id decides
                # which result is the latest.
                is_last = hour == len(targets) - 1
                for index, label in enumerate(depth_labels):
                    session.add(
                        self._span_annotation(
                            span,
                            name="quality.depth",
                            label=label,
                            identifier=str(index),
                            updated_at=self._START - timedelta(hours=index if is_last else 0),
                        )
                    )
                    await session.flush()

        async def list_target_ids(annotation_name: str, label: str) -> list[str]:
            target_ids: list[str] = []
            after: Optional[str] = None
            while True:
                page = await self._query(
                    gql_client,
                    project_evaluator.id,
                    first=2,
                    after=after,
                    filter={"annotationName": annotation_name, "label": label},
                )
                target_ids += [edge["node"]["target"]["id"] for edge in page["edges"]]
                if not page["pageInfo"]["hasNextPage"]:
                    return target_ids
                after = page["pageInfo"]["endCursor"]

        def ids(*indexes: int) -> list[str]:
            return [str(GlobalID("Span", str(spans[index].id))) for index in indexes]

        assert await list_target_ids("quality.depth", "fail") == ids(4, 2, 0)
        assert await list_target_ids("quality.depth", "pass") == ids(5, 3, 1)
        assert await list_target_ids("quality.clarity", "fail") == ids(4, 3, 1)
        assert await list_target_ids("quality.depth", "absent") == []

    async def test_label_filter_rejects_a_name_the_evaluator_does_not_write(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(session, evaluation_target="SPAN")

        response = await gql_client.execute(
            self._QUERY,
            variables={
                "id": str(GlobalID("ProjectEvaluator", str(project_evaluator.id))),
                "timeRange": {"start": self._START.isoformat()},
                "first": 10,
                "filter": {"annotationName": "other", "label": "pass"},
            },
        )

        assert response.errors and "writes no results under 'other'" in response.errors[0].message

    async def test_evaluator_trace_is_read_only_from_the_evaluator_trace_project(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(session, evaluation_target="SPAN")
            project = await session.get(models.Project, project_evaluator.project_id)
            trace_project = await session.get(models.Project, project_evaluator.trace_project_id)
            assert project is not None and trace_project is not None
            evaluator_trace = await _add_trace(session, trace_project)
            unrelated_trace = await _add_trace(session, project)
            traced_span = await _add_span(
                session, await _add_trace(session, project, start_time=self._START)
            )
            misattributed_span = await _add_span(
                session,
                await _add_trace(session, project, start_time=self._START + timedelta(hours=1)),
            )
            session.add_all(
                [
                    self._span_annotation(
                        traced_span,
                        label="pass",
                        metadata={"phoenix.evaluator_trace_id": evaluator_trace.trace_id},
                    ),
                    self._span_annotation(
                        misattributed_span,
                        label="pass",
                        metadata={"phoenix.evaluator_trace_id": unrelated_trace.trace_id},
                    ),
                ]
            )
            await session.flush()

        evaluations = await self._query(gql_client, project_evaluator.id)

        assert [edge["node"]["evaluatorTrace"] for edge in evaluations["edges"]] == [
            None,
            {"id": str(GlobalID("Trace", str(evaluator_trace.id)))},
        ]

    async def test_an_evaluation_resolves_by_node_id_only_when_its_target_has_a_result(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(session, evaluation_target="SPAN")
            project = await session.get(models.Project, project_evaluator.project_id)
            assert project is not None
            trace = await _add_trace(session, project, start_time=self._START)
            evaluated_span = await _add_span(session, trace)
            unevaluated_span = await _add_span(session, trace)
            session.add(self._span_annotation(evaluated_span, label="pass"))
            await session.flush()
        [edge] = (await self._query(gql_client, project_evaluator.id))["edges"]
        query = """query ($id: ID!) {
            node(id: $id) {
                ... on ProjectEvaluatorEvaluation {
                    target { ... on Span { id } }
                    results { label }
                }
            }
        }"""

        found = await gql_client.execute(query, variables={"id": edge["node"]["id"]})
        missing = await gql_client.execute(
            query,
            variables={
                "id": str(
                    GlobalID(
                        "ProjectEvaluatorEvaluation",
                        f"{project_evaluator.id}_{unevaluated_span.id}",
                    )
                )
            },
        )

        assert not found.errors and found.data
        assert found.data["node"] == {
            "target": {"id": str(GlobalID("Span", str(evaluated_span.id)))},
            "results": [{"label": "pass"}],
        }
        assert missing.errors and "Unknown evaluation" in missing.errors[0].message

    @pytest.mark.parametrize("evaluation_target", ["TRACE", "SESSION"])
    async def test_trace_and_session_evaluations_resolve_their_target(
        self,
        db: DbSessionFactory,
        gql_client: AsyncGraphQLClient,
        evaluation_target: models.EvaluationTarget,
    ) -> None:
        async with db() as session:
            project_evaluator = await self._add_project_evaluator(
                session, evaluation_target=evaluation_target
            )
            project = await session.get(models.Project, project_evaluator.project_id)
            assert project is not None
            project_session = models.ProjectSession(
                session_id=token_hex(4),
                project_id=project.id,
                start_time=self._START,
                end_time=self._START,
            )
            session.add(project_session)
            await session.flush()
            trace = await _add_trace(session, project, project_session, start_time=self._START)
            annotation: Union[models.TraceAnnotation, models.ProjectSessionAnnotation]
            common: dict[str, Any] = dict(
                name="quality",
                label="pass",
                score=1.0,
                explanation=None,
                annotator_kind="LLM",
                source="API",
                metadata_={},
            )
            if evaluation_target == "TRACE":
                annotation = models.TraceAnnotation(trace_rowid=trace.id, **common)
                expected_target = GlobalID("Trace", str(trace.id))
            else:
                annotation = models.ProjectSessionAnnotation(
                    project_session_id=project_session.id, **common
                )
                expected_target = GlobalID("ProjectSession", str(project_session.id))
            session.add(annotation)
            await session.flush()

        evaluations = await self._query(gql_client, project_evaluator.id)

        [edge] = evaluations["edges"]
        assert edge["node"]["target"]["id"] == str(expected_target)
        assert [result["label"] for result in edge["node"]["results"]] == ["pass"]
