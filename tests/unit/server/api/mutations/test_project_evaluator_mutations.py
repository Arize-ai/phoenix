from collections import Counter
from datetime import datetime, timedelta, timezone
from secrets import token_hex
from types import SimpleNamespace
from typing import Any, Optional, Sequence

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.types.identifier import Identifier
from phoenix.server.cleanup.coordinator import CleanupCoordinator
from phoenix.server.evaluators.services import project_bindings
from phoenix.server.online_eval.coordinator import EvalWorkCoordinator
from phoenix.server.online_eval.span_producer import SpanEvaluationProducer
from phoenix.server.online_eval.sweeping_producer import (
    SessionEvaluationProducer,
    TraceEvaluationProducer,
)
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _add_project_session, _add_span, _add_trace
from tests.unit.graphql import AsyncGraphQLClient

from .test_saved_decision_mutations import version_input

_PROJECT_EVALUATOR_FIELDS = """
id
name
updatedAt
filterCondition
samplingRate
evaluationTarget
evaluationDelaySeconds
traceProject { name description }
enabled
tracingEnabled
inputMapping { literalMapping pathMapping }
evaluator {
  id
  kind
  name
  ... on CodeEvaluator { currentVersion { sourceCode } }
  ... on LLMEvaluator { promptVersion { id } }
}
"""

_CREATE_CODE = f"""
mutation($input: CreateProjectCodeEvaluatorInput!) {{
  createProjectCodeEvaluator(input: $input) {{
    evaluator {{ {_PROJECT_EVALUATOR_FIELDS} }}
  }}
}}
"""

_ADD_CODE = f"""
mutation($input: AddProjectCodeEvaluatorInput!) {{
  addProjectCodeEvaluator(input: $input) {{
    evaluator {{ {_PROJECT_EVALUATOR_FIELDS} }}
  }}
}}
"""

_UPDATE_CODE = f"""
mutation($input: UpdateProjectCodeEvaluatorInput!) {{
  updateProjectCodeEvaluator(input: $input) {{
    evaluator {{ {_PROJECT_EVALUATOR_FIELDS} }}
  }}
}}
"""

_CREATE_DATASET_CODE = """
mutation($input: CreateDatasetCodeEvaluatorInput!) {
  createDatasetCodeEvaluator(input: $input) { evaluator { id } }
}
"""

_CREATE_LLM = f"""
mutation($input: CreateProjectLLMEvaluatorInput!) {{
  createProjectLlmEvaluator(input: $input) {{
    evaluator {{ {_PROJECT_EVALUATOR_FIELDS} }}
  }}
}}
"""

_UPDATE_LLM = f"""
mutation($input: UpdateProjectLLMEvaluatorInput!) {{
  updateProjectLlmEvaluator(input: $input) {{
    evaluator {{ {_PROJECT_EVALUATOR_FIELDS} }}
  }}
}}
"""

_DELETE = """
mutation($input: DeleteProjectEvaluatorsInput!) {
  deleteProjectEvaluators(input: $input) {
    projectEvaluatorIds
  }
}
"""

_SET_ENABLED = f"""
mutation($input: SetProjectEvaluatorEnabledInput!) {{
  setProjectEvaluatorEnabled(input: $input) {{
    evaluator {{ {_PROJECT_EVALUATOR_FIELDS} }}
  }}
}}
"""

_SET_EVALUATORS_ENABLED = """
mutation($input: SetProjectEvaluatorsEnabledInput!) {
  setProjectEvaluatorsEnabled(input: $input) {
    evaluators { id enabled }
  }
}
"""

_CLEAR_PROJECT_EVALUATOR_QUEUED_EVALUATIONS = """
mutation($input: ClearProjectEvaluatorQueuedEvaluationsInput!) {
  clearProjectEvaluatorQueuedEvaluations(input: $input) {
    clearedCount
    evaluator { id enabled }
  }
}
"""

_CLEAR_QUEUED_EVALUATIONS = """
mutation($input: ClearProjectQueuedEvaluationsInput!) {
  clearProjectQueuedEvaluations(input: $input) {
    clearedCount
    project { id }
  }
}
"""

_CLEAR_ALL_QUEUED_EVALUATIONS = """
mutation {
  clearAllQueuedEvaluations {
    clearedCount
  }
}
"""

_PROJECT_EVALUATORS = f"""
query($id: ID!) {{
  node(id: $id) {{
    ... on Project {{
      name
      evaluatorCount
      evaluators {{ edges {{ node {{ {_PROJECT_EVALUATOR_FIELDS} }} }} }}
    }}
  }}
}}
"""

_FILTERED_PROJECT_EVALUATORS = f"""
query($id: ID!, $filter: ProjectEvaluatorFilter) {{
  node(id: $id) {{
    ... on Project {{
      evaluators(filter: $filter) {{ edges {{ node {{ {_PROJECT_EVALUATOR_FIELDS} }} }} }}
    }}
  }}
}}
"""

_PROJECT_EVALUATOR_NODE = f"""
query($id: ID!) {{
  node(id: $id) {{
    ... on ProjectEvaluator {{ {_PROJECT_EVALUATOR_FIELDS} }}
  }}
}}
"""


async def _add_project(db: DbSessionFactory) -> models.Project:
    async with db() as session:
        project = models.Project(name=f"project-{token_hex(4)}")
        session.add(project)
        await session.flush()
        project_id = project.id
    async with db() as session:
        loaded_project = await session.get(models.Project, project_id)
        assert loaded_project is not None
        return loaded_project


async def _queue_work(
    db: DbSessionFactory,
    project_evaluator_global_id: str,
    statuses: Sequence[models.EvalWorkStatus],
) -> None:
    """Add one work unit per status, each for its own record, in the table matching the
    evaluator's target."""
    project_evaluator_id = int(GlobalID.from_id(project_evaluator_global_id).node_id)
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        project = await session.get(models.Project, project_evaluator.project_id)
        assert project is not None
        for status in statuses:
            project_session = await _add_project_session(session, project)
            trace = await _add_trace(session, project, project_session)
            span = await _add_span(session, trace)
            key: dict[str, Any] = {
                "project_evaluator_id": project_evaluator.id,
                "status": status,
            }
            decided_through = datetime.now(timezone.utc)
            if project_evaluator.evaluation_target == "SPAN":
                session.add(models.EvalWorkUnit(span_rowid=span.id, **key))
            elif project_evaluator.evaluation_target == "TRACE":
                session.add(
                    models.EvalTraceWorkUnit(
                        trace_rowid=trace.id, decided_through=decided_through, **key
                    )
                )
            else:
                session.add(
                    models.EvalSessionWorkUnit(
                        project_session_rowid=project_session.id,
                        decided_through=decided_through,
                        **key,
                    )
                )


async def _work_statuses(db: DbSessionFactory, project_evaluator_global_id: str) -> list[str]:
    project_evaluator_id = int(GlobalID.from_id(project_evaluator_global_id).node_id)
    statuses: list[str] = []
    async with db() as session:
        for model in (models.EvalWorkUnit, models.EvalTraceWorkUnit, models.EvalSessionWorkUnit):
            statuses.extend(
                await session.scalars(
                    select(model.status)
                    .where(model.project_evaluator_id == project_evaluator_id)
                    .order_by(model.id)
                )
            )
    return statuses


def _count_completed_work(monkeypatch: pytest.MonkeyPatch) -> Counter[tuple[str, str]]:
    """Record what the completed-work counter is incremented by, per target and outcome."""
    increments: Counter[tuple[str, str]] = Counter()

    def labels(*, evaluation_target: str, outcome: str) -> SimpleNamespace:
        return SimpleNamespace(
            inc=lambda count=1: increments.update({(evaluation_target, outcome): count})
        )

    monkeypatch.setattr(project_bindings, "get_env_enable_prometheus", lambda: True)
    monkeypatch.setattr(
        project_bindings,
        "ONLINE_EVAL_COMPLETED_WORK_UNITS",
        SimpleNamespace(labels=labels),
    )
    return increments


def _mapping(**literal_mapping: Any) -> dict[str, Any]:
    return {"literalMapping": literal_mapping, "pathMapping": {}}


def _code_create_input(
    project: models.Project,
    sandbox_config: models.SandboxConfig,
    *,
    filter_condition: str = "",
) -> dict[str, Any]:
    return {
        "projectId": str(GlobalID("Project", str(project.id))),
        "name": f"code-{token_hex(4)}",
        "sourceCode": "def evaluate(output):\n    return {'score': 1.0}",
        "language": "PYTHON",
        "sandboxConfigId": str(GlobalID("SandboxConfig", str(sandbox_config.id))),
        "evaluatorInputMapping": _mapping(output="value"),
        "outputConfigs": [{"continuous": {"name": "score", "optimizationDirection": "MAXIMIZE"}}],
        "samplingRate": 0.5,
        "evaluationTarget": "SPAN",
        "inputMapping": None,
        "filterCondition": filter_condition,
        "enabled": True,
    }


def _code_add_input(
    project: models.Project,
    evaluator_id: str,
    *,
    name: str = "attached-code",
) -> dict[str, Any]:
    return {
        "projectId": str(GlobalID("Project", str(project.id))),
        "evaluatorId": evaluator_id,
        "name": name,
        "samplingRate": 0.25,
        "evaluationTarget": "SESSION",
        "inputMapping": _mapping(context="override"),
        "filterCondition": "num_traces >= 1",
        "enabled": False,
        "evaluationDelaySeconds": 30,
    }


def _prompt_version(text: str) -> dict[str, Any]:
    return {
        "description": "prompt version",
        "templateFormat": "MUSTACHE",
        "template": {"messages": [{"role": "USER", "content": [{"text": {"text": text}}]}]},
        "invocationParameters": {"openai": {"temperature": 0.0}},
        "tools": {
            "tools": [
                {
                    "function": {
                        "name": "correctness",
                        "description": "correctness",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "label": {
                                    "type": "string",
                                    "description": "correctness",
                                    "enum": ["correct", "incorrect"],
                                }
                            },
                            "required": ["label"],
                        },
                    }
                }
            ],
            "toolChoice": {"functionName": "correctness"},
        },
        "modelProvider": "OPENAI",
        "modelName": "gpt-4",
    }


def _llm_input(project: models.Project, *, name: str, text: str) -> dict[str, Any]:
    return {
        "projectId": str(GlobalID("Project", str(project.id))),
        "name": name,
        "promptVersion": _prompt_version(text),
        "outputConfigs": [
            {
                "categorical": {
                    "name": "correctness",
                    "optimizationDirection": "MAXIMIZE",
                    "values": [
                        {"label": "correct", "score": 1},
                        {"label": "incorrect", "score": 0},
                    ],
                }
            }
        ],
        "inputMapping": _mapping(input="value"),
        "samplingRate": 1.0,
        "evaluationTarget": "TRACE",
        "filterCondition": "",
        "enabled": True,
    }


async def test_project_code_evaluator_crud_and_connection(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_CODE,
        {"input": _code_create_input(project, sandbox_config)},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]
    assert created["evaluationTarget"] == "SPAN"
    assert created["evaluationDelaySeconds"] == 0  # SPAN evaluators store no quiet period
    assert created["inputMapping"] == _mapping(output="value")
    assert created["evaluator"]["kind"] == "CODE"

    project_result = await gql_client.execute(
        _PROJECT_EVALUATORS,
        {"id": str(GlobalID("Project", str(project.id)))},
    )
    assert project_result.data and not project_result.errors
    nodes = [edge["node"] for edge in project_result.data["node"]["evaluators"]["edges"]]
    assert [node["id"] for node in nodes] == [created["id"]]
    assert project_result.data["node"]["evaluatorCount"] == 1

    await _queue_work(db, created["id"], ["PENDING"])
    update_result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": created["id"],
                "name": "updated-code",
                "description": "updated",
                "sourceCode": "def evaluate(output):\n    return {'score': 0.5}",
                "evaluatorInputMapping": _mapping(output="updated"),
                "inputMapping": _mapping(context="override"),
                "samplingRate": 0.25,
                "evaluationTarget": "SPAN",
                "filterCondition": "span_kind == 'LLM'",
                "enabled": False,
            }
        },
    )
    assert update_result.data and not update_result.errors
    assert await _work_statuses(db, created["id"]) == ["DROPPED"]
    updated = update_result.data["updateProjectCodeEvaluator"]["evaluator"]
    assert updated["name"] == "updated-code"
    assert updated["evaluationTarget"] == "SPAN"
    assert updated["inputMapping"] == _mapping(context="override")
    assert updated["evaluator"]["name"] == "updated-code"

    project_evaluator_id = int(GlobalID.from_id(created["id"]).node_id)
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        assert project_evaluator.input_mapping is not None
        assert project_evaluator.input_mapping.literal_mapping == {"context": "override"}
        evaluator = await session.get(models.CodeEvaluator, project_evaluator.evaluator_id)
        assert evaluator is not None
        user_role_id = await session.scalar(select(models.UserRole.id).limit(1))
        assert user_role_id is not None
        owner = models.User(
            user_role_id=user_role_id,
            username=f"project-evaluator-owner-{token_hex(4)}",
            email=f"{token_hex(4)}@test.com",
            password_hash=b"hash",
            password_salt=b"salt",
            reset_password=False,
            auth_method="LOCAL",
        )
        session.add(owner)
        await session.flush()
        evaluator.user_id = owner.id
        owner_id = owner.id

    omitted_result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": created["id"],
                "name": "updated-code",
                "samplingRate": 0.75,
                "evaluationTarget": "SPAN",
                "filterCondition": "",
            }
        },
    )
    assert omitted_result.data and not omitted_result.errors
    omitted = omitted_result.data["updateProjectCodeEvaluator"]["evaluator"]
    assert omitted["inputMapping"] == _mapping(context="override")
    assert omitted["enabled"] is False
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        assert project_evaluator.input_mapping is not None
        assert project_evaluator.input_mapping.literal_mapping == {"context": "override"}
        evaluator = await session.get(models.CodeEvaluator, project_evaluator.evaluator_id)
        assert evaluator is not None
        assert evaluator.description == "updated"
        assert evaluator.input_mapping.literal_mapping == {"output": "updated"}
        assert evaluator.user_id == owner_id

    inherited_result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": created["id"],
                "name": "updated-code",
                "description": "updated with inheritance",
                "evaluatorInputMapping": _mapping(output="inherited"),
                "inputMapping": None,
                "samplingRate": 1.0,
                "evaluationTarget": "SPAN",
                "evaluationDelaySeconds": None,
                "filterCondition": "",
                "enabled": True,
            }
        },
    )
    assert inherited_result.data and not inherited_result.errors
    inherited = inherited_result.data["updateProjectCodeEvaluator"]["evaluator"]
    assert inherited["inputMapping"] == _mapping(output="inherited")
    assert inherited["evaluationDelaySeconds"] == 0
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        assert project_evaluator.input_mapping is None
        assert project_evaluator.evaluation_delay_seconds == 0

    delete_result = await gql_client.execute(
        _DELETE,
        {"input": {"projectEvaluatorIds": [created["id"]]}},
    )
    assert delete_result.data and not delete_result.errors
    assert delete_result.data["deleteProjectEvaluators"]["projectEvaluatorIds"] == [created["id"]]
    async with db() as session:
        assert await session.get(models.Project, project.id) is not None

    emptied_result = await gql_client.execute(
        _PROJECT_EVALUATORS,
        {"id": str(GlobalID("Project", str(project.id)))},
    )
    assert emptied_result.data and not emptied_result.errors
    assert emptied_result.data["node"]["evaluatorCount"] == 0


@pytest.mark.parametrize("other_binding_type", ["project", "dataset"])
async def test_project_code_binding_rename_keeps_shared_definition_name(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
    other_binding_type: str,
) -> None:
    source_project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_CODE,
        {"input": _code_create_input(source_project, sandbox_config)},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]
    project_evaluator_id = int(GlobalID.from_id(created["id"]).node_id)
    evaluator_id = int(GlobalID.from_id(created["evaluator"]["id"]).node_id)
    original_definition_name = created["evaluator"]["name"]

    if other_binding_type == "dataset":
        async with db() as session:
            dataset = models.Dataset(name=f"shared-code-{token_hex(4)}", metadata_={})
            session.add(dataset)
            await session.flush()
            dataset_id = dataset.id
        attach_result = await gql_client.execute(
            _CREATE_DATASET_CODE,
            {
                "input": {
                    "datasetId": str(GlobalID("Dataset", str(dataset_id))),
                    "source": {"evaluatorId": created["evaluator"]["id"]},
                    "name": "dataset-code-binding",
                    "inputMapping": _mapping(output="value"),
                }
            },
        )
    else:
        other_project = await _add_project(db)
        attach_result = await gql_client.execute(
            _ADD_CODE,
            {"input": _code_add_input(other_project, created["evaluator"]["id"])},
        )
    assert attach_result.data and not attach_result.errors

    result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": created["id"],
                "name": "renamed-project-binding",
                "samplingRate": 0.5,
                "evaluationTarget": "SPAN",
                "filterCondition": "",
            }
        },
    )

    assert result.data and not result.errors
    updated = result.data["updateProjectCodeEvaluator"]["evaluator"]
    assert updated["name"] == "renamed-project-binding"
    assert updated["evaluator"]["name"] == original_definition_name
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        evaluator = await session.get(models.CodeEvaluator, evaluator_id)
        assert project_evaluator is not None and project_evaluator.name.root == (
            "renamed-project-binding"
        )
        assert evaluator is not None and evaluator.name.root == original_definition_name


async def test_add_project_code_evaluator_binds_existing_core(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    source_project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_CODE,
        {"input": _code_create_input(source_project, sandbox_config)},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]
    core_id = created["evaluator"]["id"]

    async with db() as session:
        evaluator_count_before = await session.scalar(
            select(func.count()).select_from(models.Evaluator)
        )
        version_count_before = await session.scalar(
            select(func.count()).select_from(models.CodeEvaluatorVersion)
        )

    add_result = await gql_client.execute(
        _ADD_CODE,
        {"input": _code_add_input(source_project, core_id)},
    )
    assert add_result.data and not add_result.errors
    attached = add_result.data["addProjectCodeEvaluator"]["evaluator"]
    assert attached["evaluator"]["id"] == core_id
    assert attached["name"] == "attached-code"
    assert attached["samplingRate"] == 0.25
    assert attached["evaluationTarget"] == "SESSION"
    assert attached["inputMapping"] == _mapping(context="override")
    assert attached["filterCondition"] == "num_traces >= 1"
    assert attached["enabled"] is False
    assert attached["evaluationDelaySeconds"] == 30

    project_result = await gql_client.execute(
        _PROJECT_EVALUATORS,
        {"id": str(GlobalID("Project", str(source_project.id)))},
    )
    assert project_result.data and not project_result.errors
    nodes = [edge["node"] for edge in project_result.data["node"]["evaluators"]["edges"]]
    assert {node["id"] for node in nodes} == {created["id"], attached["id"]}

    async with db() as session:
        project_evaluator_id = int(GlobalID.from_id(attached["id"]).node_id)
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        assert project_evaluator.evaluator_id == int(GlobalID.from_id(core_id).node_id)
        assert await session.scalar(select(func.count()).select_from(models.Evaluator)) == (
            evaluator_count_before
        )
        assert (
            await session.scalar(select(func.count()).select_from(models.CodeEvaluatorVersion))
            == version_count_before
        )


async def test_add_project_code_evaluator_rejects_non_code_evaluator(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    source_project = await _add_project(db)
    target_project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_LLM,
        {"input": _llm_input(source_project, name="shared-llm", text="Evaluate {{input}}")},
    )
    assert create_result.data and not create_result.errors
    evaluator_id = create_result.data["createProjectLlmEvaluator"]["evaluator"]["evaluator"]["id"]
    project_evaluator_count_before = await _project_evaluator_count(db)

    result = await gql_client.execute(
        _ADD_CODE,
        {"input": _code_add_input(target_project, evaluator_id)},
    )

    assert result.errors
    assert result.errors[0].message == "Evaluator must be a CODE evaluator"
    assert await _project_evaluator_count(db) == project_evaluator_count_before


async def test_add_project_code_evaluator_rejects_missing_evaluator(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)
    project_evaluator_count_before = await _project_evaluator_count(db)

    result = await gql_client.execute(
        _ADD_CODE,
        {
            "input": _code_add_input(
                project,
                str(GlobalID("CodeEvaluator", "999999999")),
            )
        },
    )

    assert result.errors
    assert result.errors[0].message.startswith("Code evaluator with id ")
    assert result.errors[0].message.endswith(" not found")
    assert await _project_evaluator_count(db) == project_evaluator_count_before


async def test_delete_project_binding_preserves_core_attached_to_another_project(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    source_project = await _add_project(db)
    target_project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_CODE,
        {"input": _code_create_input(source_project, sandbox_config)},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]
    core_id = created["evaluator"]["id"]

    add_result = await gql_client.execute(
        _ADD_CODE,
        {"input": _code_add_input(target_project, core_id)},
    )
    assert add_result.data and not add_result.errors
    attached = add_result.data["addProjectCodeEvaluator"]["evaluator"]

    delete_result = await gql_client.execute(
        _DELETE,
        {"input": {"projectEvaluatorIds": [created["id"]]}},
    )
    assert delete_result.data and not delete_result.errors

    async with db() as session:
        core_rowid = int(GlobalID.from_id(core_id).node_id)
        created_criteria_id = int(GlobalID.from_id(created["id"]).node_id)
        attached_criteria_id = int(GlobalID.from_id(attached["id"]).node_id)
        tombstoned = await session.get(models.ProjectEvaluator, created_criteria_id)
        assert tombstoned is not None and tombstoned.deleted_at is not None
        assert tombstoned.evaluator_id is None
        attached_criteria = await session.get(models.ProjectEvaluator, attached_criteria_id)
        assert attached_criteria is not None
        assert attached_criteria.evaluator_id == core_rowid
        assert await session.get(models.CodeEvaluator, core_rowid) is not None

    coordinator = CleanupCoordinator(db)
    while (await coordinator.step_or_next_delay())[0]:
        pass

    async with db() as session:
        assert await session.get(models.ProjectEvaluator, created_criteria_id) is None
        assert await session.get(models.CodeEvaluator, core_rowid) is not None


async def _has_evaluator_label(db: DbSessionFactory, prompt_id: int) -> bool:
    async with db() as session:
        return (
            await session.scalar(
                select(models.PromptPromptLabel.id)
                .join(
                    models.PromptLabel,
                    models.PromptPromptLabel.prompt_label_id == models.PromptLabel.id,
                )
                .where(
                    models.PromptPromptLabel.prompt_id == prompt_id,
                    models.PromptLabel.name == "evaluator",
                )
            )
        ) is not None


async def test_delete_last_binding_removes_the_tag_and_label_when_prompt_is_kept(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """Deleting an LLM evaluator's last binding, with its prompt kept, deletes the tag the
    evaluator owned and drops the prompt's "evaluator" label since nothing else uses it."""
    project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_LLM,
        {"input": _llm_input(project, name="solo-llm", text="Evaluate {{input}}")},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectLlmEvaluator"]["evaluator"]

    async with db() as session:
        evaluator = await session.get(
            models.LLMEvaluator, int(GlobalID.from_id(created["evaluator"]["id"]).node_id)
        )
        assert evaluator is not None
        prompt_id = evaluator.prompt_id
        tag_id = evaluator.prompt_version_tag_id
        assert tag_id is not None
    assert await _has_evaluator_label(db, prompt_id)

    delete_result = await gql_client.execute(
        _DELETE,
        {
            "input": {
                "projectEvaluatorIds": [created["id"]],
                "deleteAssociatedPromptOrDecision": False,
            }
        },
    )
    assert delete_result.data and not delete_result.errors

    async with db() as session:
        assert await session.get(models.PromptVersionTag, tag_id) is None
        assert await session.get(models.Prompt, prompt_id) is not None
    assert not await _has_evaluator_label(db, prompt_id)


async def test_delete_binding_keeps_the_label_when_another_evaluator_shares_the_prompt(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """Deleting one LLM evaluator's binding removes its own tag but leaves the prompt's
    "evaluator" label in place as long as another LLM evaluator still runs that prompt."""
    project = await _add_project(db)
    first_result = await gql_client.execute(
        _CREATE_LLM,
        {"input": _llm_input(project, name="first-llm", text="Evaluate {{input}}")},
    )
    assert first_result.data and not first_result.errors
    first = first_result.data["createProjectLlmEvaluator"]["evaluator"]
    prompt_version_id = first["evaluator"]["promptVersion"]["id"]

    second_input = _llm_input(project, name="second-llm", text="Evaluate {{input}}")
    second_input["promptVersionId"] = prompt_version_id
    second_result = await gql_client.execute(_CREATE_LLM, {"input": second_input})
    assert second_result.data and not second_result.errors
    second = second_result.data["createProjectLlmEvaluator"]["evaluator"]

    async with db() as session:
        first_evaluator = await session.get(
            models.LLMEvaluator, int(GlobalID.from_id(first["evaluator"]["id"]).node_id)
        )
        second_evaluator = await session.get(
            models.LLMEvaluator, int(GlobalID.from_id(second["evaluator"]["id"]).node_id)
        )
        assert first_evaluator is not None and second_evaluator is not None
        assert first_evaluator.prompt_id == second_evaluator.prompt_id
        prompt_id = first_evaluator.prompt_id
        first_tag_id = first_evaluator.prompt_version_tag_id
        assert first_tag_id is not None

    delete_result = await gql_client.execute(
        _DELETE,
        {
            "input": {
                "projectEvaluatorIds": [first["id"]],
                "deleteAssociatedPromptOrDecision": False,
            }
        },
    )
    assert delete_result.data and not delete_result.errors

    async with db() as session:
        assert await session.get(models.PromptVersionTag, first_tag_id) is None
        assert await session.get(models.Prompt, prompt_id) is not None
    assert await _has_evaluator_label(db, prompt_id)


async def test_delete_last_binding_with_associated_prompt_deletes_it_without_error(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """delete_associated_prompt_or_decision=true removes the prompt too; the tag and label cleanup that
    runs afterward is a no-op on the now-missing prompt rather than an error."""
    project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_LLM,
        {"input": _llm_input(project, name="deleted-prompt-llm", text="Evaluate {{input}}")},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectLlmEvaluator"]["evaluator"]

    async with db() as session:
        evaluator = await session.get(
            models.LLMEvaluator, int(GlobalID.from_id(created["evaluator"]["id"]).node_id)
        )
        assert evaluator is not None
        prompt_id = evaluator.prompt_id

    delete_result = await gql_client.execute(
        _DELETE,
        {
            "input": {
                "projectEvaluatorIds": [created["id"]],
                "deleteAssociatedPromptOrDecision": True,
            }
        },
    )
    assert delete_result.data and not delete_result.errors

    async with db() as session:
        assert await session.get(models.Prompt, prompt_id) is None


async def test_delete_binding_deletes_an_unused_prompt_when_asked_but_keeps_a_shared_one(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)
    first_result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="first-llm", text="Evaluate {{input}}")}
    )
    assert first_result.data and not first_result.errors
    first = first_result.data["createProjectLlmEvaluator"]["evaluator"]
    second_input = _llm_input(project, name="second-llm", text="Evaluate {{input}}")
    second_input["promptVersionId"] = first["evaluator"]["promptVersion"]["id"]
    second_result = await gql_client.execute(_CREATE_LLM, {"input": second_input})
    assert second_result.data and not second_result.errors
    second = second_result.data["createProjectLlmEvaluator"]["evaluator"]
    async with db() as session:
        first_evaluator = await session.get(
            models.LLMEvaluator, int(GlobalID.from_id(first["evaluator"]["id"]).node_id)
        )
        assert first_evaluator is not None
        prompt_id = first_evaluator.prompt_id

    shared_result = await gql_client.execute(
        _DELETE,
        {"input": {"projectEvaluatorIds": [first["id"]], "deleteAssociatedPromptOrDecision": True}},
    )
    assert shared_result.data and not shared_result.errors
    async with db() as session:
        assert await session.get(models.Prompt, prompt_id) is not None

    unused_result = await gql_client.execute(
        _DELETE,
        {
            "input": {
                "projectEvaluatorIds": [second["id"]],
                "deleteAssociatedPromptOrDecision": True,
            }
        },
    )
    assert unused_result.data and not unused_result.errors
    async with db() as session:
        assert await session.get(models.Prompt, prompt_id) is None


async def test_project_evaluator_tracing_defaults_on_and_is_preserved_unless_set(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)
    default_result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="traced", text="Evaluate {{input}}")}
    )
    assert default_result.data and not default_result.errors
    assert default_result.data["createProjectLlmEvaluator"]["evaluator"]["tracingEnabled"] is True

    create_input = _llm_input(project, name="untraced", text="Evaluate {{input}}")
    create_input["tracingEnabled"] = False
    create_result = await gql_client.execute(_CREATE_LLM, {"input": create_input})
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectLlmEvaluator"]["evaluator"]
    assert created["tracingEnabled"] is False

    update_input = _llm_input(project, name="untraced", text="Updated {{input}}")
    update_input.pop("projectId")
    update_input["projectEvaluatorId"] = created["id"]
    omitted_result = await gql_client.execute(_UPDATE_LLM, {"input": update_input})
    assert omitted_result.data and not omitted_result.errors
    assert omitted_result.data["updateProjectLlmEvaluator"]["evaluator"]["tracingEnabled"] is False

    null_result = await gql_client.execute(
        _UPDATE_LLM, {"input": {**update_input, "tracingEnabled": None}}
    )
    assert null_result.errors
    assert "tracing_enabled cannot be set to null" in null_result.errors[0].message

    enable_result = await gql_client.execute(
        _UPDATE_LLM, {"input": {**update_input, "tracingEnabled": True}}
    )
    assert enable_result.data and not enable_result.errors
    assert enable_result.data["updateProjectLlmEvaluator"]["evaluator"]["tracingEnabled"] is True
    async with db() as session:
        stored = await session.scalar(
            select(models.ProjectEvaluator.tracing_enabled).where(
                models.ProjectEvaluator.id == int(GlobalID.from_id(created["id"]).node_id)
            )
        )
    assert stored is True


async def test_project_llm_evaluator_create_update_delete(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)
    create_input = _llm_input(project, name="llm-evaluator", text="Evaluate {{input}}")
    create_input["evaluationDelaySeconds"] = 60
    create_result = await gql_client.execute(_CREATE_LLM, {"input": create_input})
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectLlmEvaluator"]["evaluator"]
    assert created["evaluationTarget"] == "TRACE"
    assert created["evaluationDelaySeconds"] == 60
    assert created["evaluator"]["kind"] == "LLM"

    disable_result = await gql_client.execute(
        _SET_ENABLED,
        {"input": {"projectEvaluatorId": created["id"], "enabled": False}},
    )
    assert disable_result.data and not disable_result.errors

    update_input = _llm_input(project, name="updated-llm", text="Updated {{input}}")
    update_input.pop("projectId")
    update_input.pop("enabled")
    update_input["projectEvaluatorId"] = created["id"]
    update_input["evaluationTarget"] = "TRACE"
    update_result = await gql_client.execute(_UPDATE_LLM, {"input": update_input})
    assert update_result.data and not update_result.errors
    updated = update_result.data["updateProjectLlmEvaluator"]["evaluator"]
    assert updated["evaluator"]["name"] == "updated-llm"
    assert updated["evaluationTarget"] == "TRACE"
    assert updated["enabled"] is False
    assert updated["evaluationDelaySeconds"] == 60

    clear_input = _llm_input(project, name="cleared-llm", text="Clear {{input}}")
    clear_input.pop("projectId")
    clear_input["projectEvaluatorId"] = created["id"]
    clear_input["evaluationTarget"] = "TRACE"
    clear_input["evaluationDelaySeconds"] = None
    await _queue_work(db, created["id"], ["PENDING"])
    clear_result = await gql_client.execute(_UPDATE_LLM, {"input": clear_input})
    assert clear_result.data and not clear_result.errors
    # The update enables the disabled evaluator, which drops what was queued before.
    assert await _work_statuses(db, created["id"]) == ["DROPPED"]
    cleared = clear_result.data["updateProjectLlmEvaluator"]["evaluator"]
    assert cleared["evaluationDelaySeconds"] == 300

    project_evaluator_id = int(GlobalID.from_id(created["id"]).node_id)
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        assert project_evaluator.evaluation_delay_seconds == 300

    delete_result = await gql_client.execute(
        _DELETE,
        {"input": {"projectEvaluatorIds": [created["id"]]}},
    )
    assert delete_result.data and not delete_result.errors


_INPUT_SCHEMA_FIELDS = """
id
evaluator {
  ... on LLMEvaluator { llmInputSchema: inputSchema }
  ... on CodeEvaluator { codeInputSchema: inputSchema currentVersion { inputSchema } }
}
"""

_CREATE_LLM_WITH_SCHEMA = f"""
mutation($input: CreateProjectLLMEvaluatorInput!) {{
  createProjectLlmEvaluator(input: $input) {{ evaluator {{ {_INPUT_SCHEMA_FIELDS} }} }}
}}
"""

_UPDATE_LLM_WITH_SCHEMA = f"""
mutation($input: UpdateProjectLLMEvaluatorInput!) {{
  updateProjectLlmEvaluator(input: $input) {{ evaluator {{ {_INPUT_SCHEMA_FIELDS} }} }}
}}
"""

_CREATE_CODE_WITH_SCHEMA = f"""
mutation($input: CreateProjectCodeEvaluatorInput!) {{
  createProjectCodeEvaluator(input: $input) {{ evaluator {{ {_INPUT_SCHEMA_FIELDS} }} }}
}}
"""

_UPDATE_CODE_WITH_SCHEMA = f"""
mutation($input: UpdateProjectCodeEvaluatorInput!) {{
  updateProjectCodeEvaluator(input: $input) {{ evaluator {{ {_INPUT_SCHEMA_FIELDS} }} }}
}}
"""


def _described(**descriptions: str) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {name: {"description": text} for name, text in descriptions.items()},
    }


async def test_project_llm_evaluator_input_descriptions_round_trip(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """Descriptions ride on the prompt's inferred variables: kept on an update that omits
    them, dropped with a variable the prompt no longer names, and cleared by null."""
    project = await _add_project(db)
    create_input = _llm_input(project, name="described-llm", text="Judge {{input}} against {{ctx}}")
    create_input["inputSchema"] = _described(input="The question.", ctx="Retrieved documents.")
    create_result = await gql_client.execute(_CREATE_LLM_WITH_SCHEMA, {"input": create_input})
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectLlmEvaluator"]["evaluator"]
    assert created["evaluator"]["llmInputSchema"] == {
        "type": "object",
        "properties": {
            "ctx": {"type": "string", "description": "Retrieved documents."},
            "input": {"type": "string", "description": "The question."},
        },
        "required": ["ctx", "input"],
    }

    def _update(text: str, **overrides: Any) -> dict[str, Any]:
        update_input = _llm_input(project, name="described-llm", text=text)
        update_input.pop("projectId")
        update_input.pop("enabled")
        update_input["projectEvaluatorId"] = created["id"]
        update_input.update(overrides)
        return update_input

    # Omitting the field keeps the descriptions of the variables still named; dropping a
    # variable from the prompt drops its description.
    kept = await gql_client.execute(_UPDATE_LLM_WITH_SCHEMA, {"input": _update("Judge {{input}}")})
    assert kept.data and not kept.errors
    assert kept.data["updateProjectLlmEvaluator"]["evaluator"]["evaluator"]["llmInputSchema"] == {
        "type": "object",
        "properties": {"input": {"type": "string", "description": "The question."}},
        "required": ["input"],
    }

    # Describing a variable the prompt does not name is refused.
    refused = await gql_client.execute(
        _UPDATE_LLM_WITH_SCHEMA,
        {"input": _update("Judge {{input}}", inputSchema=_described(output="The answer."))},
    )
    assert refused.errors and "does not declare: output" in refused.errors[0].message

    # Null clears them, and the column goes back to NULL.
    cleared = await gql_client.execute(
        _UPDATE_LLM_WITH_SCHEMA, {"input": _update("Judge {{input}}", inputSchema=None)}
    )
    assert cleared.data and not cleared.errors
    assert cleared.data["updateProjectLlmEvaluator"]["evaluator"]["evaluator"][
        "llmInputSchema"
    ] == {
        "type": "object",
        "properties": {"input": {"type": "string"}},
        "required": ["input"],
    }
    project_evaluator_id = int(GlobalID.from_id(created["id"]).node_id)
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        evaluator = await session.get(models.LLMEvaluator, project_evaluator.evaluator_id)
        assert evaluator is not None
        assert evaluator.input_schema is None


async def test_project_llm_evaluator_with_unparseable_template_saves_without_descriptions(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    """A prompt with an unclosed Mustache section still saves, as it did before input
    descriptions existed; only an attempt to describe its variables is refused."""
    project = await _add_project(db)
    create_input = _llm_input(project, name="broken-llm", text="Judge {{#ctx}}{{input}}")
    created = await gql_client.execute(_CREATE_LLM, {"input": create_input})
    assert created.data and not created.errors, created.errors

    described = _llm_input(project, name="broken-llm-2", text="Judge {{#ctx}}{{input}}")
    described["inputSchema"] = _described(input="The question.")
    refused = await gql_client.execute(_CREATE_LLM, {"input": described})
    assert refused.errors and "could not be parsed" in refused.errors[0].message


async def test_project_code_evaluator_input_descriptions_round_trip(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    """Descriptions ride on the parameters of the code the evaluator runs: a new version
    keeps the ones its signature still declares, and an edit can rewrite them."""
    project = await _add_project(db)
    create_input = _code_create_input(project, sandbox_config)
    create_input["sourceCode"] = "def evaluate(output, expected=None):\n    return {'score': 1.0}"
    create_input["inputSchema"] = _described(output="The answer.", expected="The reference.")
    create_result = await gql_client.execute(_CREATE_CODE_WITH_SCHEMA, {"input": create_input})
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]
    expected_schema = {
        "type": "object",
        "properties": {
            "output": {"description": "The answer."},
            "expected": {"description": "The reference."},
        },
        "required": ["output"],
    }
    assert created["evaluator"]["codeInputSchema"] == expected_schema
    assert created["evaluator"]["currentVersion"]["inputSchema"] == expected_schema

    def _update(**overrides: Any) -> dict[str, Any]:
        return {
            "projectEvaluatorId": created["id"],
            "name": create_input["name"],
            "samplingRate": 0.5,
            "evaluationTarget": "SPAN",
            "filterCondition": "",
            **overrides,
        }

    # New source that drops a parameter drops its description and keeps the other.
    deployed = await gql_client.execute(
        _UPDATE_CODE_WITH_SCHEMA,
        {"input": _update(sourceCode="def evaluate(output):\n    return {'score': 0.5}")},
    )
    assert deployed.data and not deployed.errors, deployed.errors
    assert deployed.data["updateProjectCodeEvaluator"]["evaluator"]["evaluator"][
        "codeInputSchema"
    ] == {
        "type": "object",
        "properties": {"output": {"description": "The answer."}},
        "required": ["output"],
    }

    # A description-only edit rewrites them without a new version.
    rewritten = await gql_client.execute(
        _UPDATE_CODE_WITH_SCHEMA,
        {"input": _update(inputSchema=_described(output="The model's reply."))},
    )
    assert rewritten.data and not rewritten.errors, rewritten.errors
    assert rewritten.data["updateProjectCodeEvaluator"]["evaluator"]["evaluator"][
        "codeInputSchema"
    ] == {
        "type": "object",
        "properties": {"output": {"description": "The model's reply."}},
        "required": ["output"],
    }
    refused = await gql_client.execute(
        _UPDATE_CODE_WITH_SCHEMA,
        {"input": _update(inputSchema=_described(expected="Gone."))},
    )
    assert refused.errors and "does not declare: expected" in refused.errors[0].message


async def test_project_evaluators_filters_by_name(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)
    project_gid = str(GlobalID("Project", str(project.id)))
    for name in ("hallucination-judge", "toxicity-judge", "relevance"):
        result = await gql_client.execute(
            _CREATE_LLM,
            {"input": _llm_input(project, name=name, text="Evaluate {{input}}")},
        )
        assert result.data and not result.errors

    async def _names(filter_value: Optional[str]) -> list[str]:
        result = await gql_client.execute(
            _FILTERED_PROJECT_EVALUATORS,
            {
                "id": project_gid,
                "filter": None if filter_value is None else {"col": "name", "value": filter_value},
            },
        )
        assert result.data and not result.errors
        return [edge["node"]["name"] for edge in result.data["node"]["evaluators"]["edges"]]

    all_names = ["hallucination-judge", "relevance", "toxicity-judge"]
    assert await _names(None) == all_names
    # Substring match spanning more than one evaluator, and case insensitive.
    assert await _names("judge") == ["hallucination-judge", "toxicity-judge"]
    assert await _names("HALLUC") == ["hallucination-judge"]
    assert await _names("nothing-matches-this") == []
    # A blank search is not a filter -- it must not exclude everything.
    assert await _names("   ") == all_names


async def test_update_project_llm_evaluator_preserves_description_and_owner_on_no_op_save(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)

    def _described_input(**overrides: Any) -> dict[str, Any]:
        payload = _llm_input(project, name="llm-owner", text="Evaluate {{input}}")
        payload["description"] = "original description"
        payload.update(overrides)
        return payload

    create_result = await gql_client.execute(_CREATE_LLM, {"input": _described_input()})
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectLlmEvaluator"]["evaluator"]

    project_evaluator_id = int(GlobalID.from_id(created["id"]).node_id)
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        evaluator = await session.get(models.LLMEvaluator, project_evaluator.evaluator_id)
        assert evaluator is not None
        assert evaluator.description == "original description"
        user_role_id = await session.scalar(select(models.UserRole.id).limit(1))
        assert user_role_id is not None
        owner = models.User(
            user_role_id=user_role_id,
            username=f"llm-evaluator-owner-{token_hex(4)}",
            email=f"{token_hex(4)}@test.com",
            password_hash=b"hash",
            password_salt=b"salt",
            reset_password=False,
            auth_method="LOCAL",
        )
        session.add(owner)
        await session.flush()
        evaluator.user_id = owner.id
        owner_id = owner.id

    # Same prompt content and output configs, no description: nothing about the shared
    # evaluator changed, so neither its description nor its owner may be rewritten.
    update_input = _described_input()
    update_input.pop("projectId")
    update_input.pop("enabled")
    update_input.pop("description")
    update_input["projectEvaluatorId"] = created["id"]
    update_result = await gql_client.execute(_UPDATE_LLM, {"input": update_input})
    assert update_result.data and not update_result.errors

    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        evaluator = await session.get(models.LLMEvaluator, project_evaluator.evaluator_id)
        assert evaluator is not None
        assert evaluator.description == "original description"
        assert evaluator.user_id == owner_id


@pytest.mark.parametrize("evaluator_kind", ["LLM", "CODE"])
async def test_set_project_evaluator_enabled_toggles_only_enabled(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
    evaluator_kind: str,
) -> None:
    project = await _add_project(db)
    if evaluator_kind == "LLM":
        create_mutation = _CREATE_LLM
        create_input = _llm_input(project, name="toggle-llm", text="Evaluate {{input}}")
        payload_name = "createProjectLlmEvaluator"
    else:
        create_mutation = _CREATE_CODE
        create_input = _code_create_input(project, sandbox_config)
        payload_name = "createProjectCodeEvaluator"
    create_result = await gql_client.execute(create_mutation, {"input": create_input})
    assert create_result.data and not create_result.errors
    created = create_result.data[payload_name]["evaluator"]
    assert created["evaluator"]["kind"] == evaluator_kind
    assert created["enabled"] is True

    disable_result = await gql_client.execute(
        _SET_ENABLED,
        {"input": {"projectEvaluatorId": created["id"], "enabled": False}},
    )
    assert disable_result.data and not disable_result.errors
    disabled = disable_result.data["setProjectEvaluatorEnabled"]["evaluator"]
    assert disabled["id"] == created["id"]
    assert disabled["enabled"] is False
    assert disabled["name"] == created["name"]
    assert disabled["evaluationTarget"] == created["evaluationTarget"]
    assert disabled["samplingRate"] == created["samplingRate"]


@pytest.mark.parametrize(
    "write",
    ["setProjectEvaluatorEnabled", "updateProjectLlmEvaluator", "updateProjectCodeEvaluator"],
)
async def test_disabling_clears_queued_evaluations_and_leaves_running_ones(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
    monkeypatch: pytest.MonkeyPatch,
    write: str,
) -> None:
    project = await _add_project(db)
    if write == "updateProjectCodeEvaluator":
        result = await gql_client.execute(
            _CREATE_CODE, {"input": _code_create_input(project, sandbox_config)}
        )
        assert result.data and not result.errors
        toggled = result.data["createProjectCodeEvaluator"]["evaluator"]
    else:
        result = await gql_client.execute(
            _CREATE_LLM, {"input": _llm_input(project, name="toggled", text="{{input}}")}
        )
        assert result.data and not result.errors
        toggled = result.data["createProjectLlmEvaluator"]["evaluator"]
    await _queue_work(db, toggled["id"], ["PENDING", "ERROR", "RUNNING"])
    completed = _count_completed_work(monkeypatch)

    if write == "setProjectEvaluatorEnabled":
        result = await gql_client.execute(
            _SET_ENABLED, {"input": {"projectEvaluatorId": toggled["id"], "enabled": False}}
        )
    elif write == "updateProjectLlmEvaluator":
        result = await gql_client.execute(
            _UPDATE_LLM,
            {
                "input": _llm_update_input(
                    project, toggled["id"], evaluationTarget="TRACE", enabled=False
                )
            },
        )
    else:
        result = await gql_client.execute(
            _UPDATE_CODE,
            {
                "input": {
                    "projectEvaluatorId": toggled["id"],
                    "name": toggled["name"],
                    "samplingRate": toggled["samplingRate"],
                    "evaluationTarget": "SPAN",
                    "filterCondition": "",
                    "enabled": False,
                }
            },
        )

    assert result.data and not result.errors
    assert result.data[write]["evaluator"]["enabled"] is False
    assert await _work_statuses(db, toggled["id"]) == ["DROPPED", "DROPPED", "RUNNING"]
    assert completed == {(toggled["evaluationTarget"], "cleared"): 2}


async def test_clear_after_disabling_stops_once_the_evaluator_is_enabled_again(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _add_project(db)
    result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="toggled", text="{{input}}")}
    )
    assert result.data and not result.errors
    toggled = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    toggled_rowid = int(GlobalID.from_id(toggled).node_id)
    await _queue_work(db, toggled, ["PENDING", "PENDING", "PENDING", "PENDING", "PENDING"])
    monkeypatch.setattr(project_bindings, "CLEAR_CHUNK_ROWS", 2)
    clear = project_bindings._clear_queued_work
    num_chunks_cleared: list[int] = []

    async def enable_after_first_chunk(session: AsyncSession, *args: Any, **kwargs: Any) -> int:
        num_cleared: int = await clear(session, *args, **kwargs)
        if num_cleared:
            num_chunks_cleared.append(num_cleared)
            await session.execute(
                update(models.ProjectEvaluator)
                .where(models.ProjectEvaluator.id == toggled_rowid)
                .values(enabled=True)
            )
        return num_cleared

    monkeypatch.setattr(project_bindings, "_clear_queued_work", enable_after_first_chunk)

    assert (await _set_enabled(gql_client, toggled, False))["enabled"] is False
    assert num_chunks_cleared == [2]
    assert Counter(await _work_statuses(db, toggled)) == {"DROPPED": 2, "PENDING": 3}


async def test_reenabling_clears_the_queue_in_chunks_before_the_evaluator_is_on(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _add_project(db)
    result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="toggled", text="{{input}}")}
    )
    assert result.data and not result.errors
    toggled = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    toggled_rowid = int(GlobalID.from_id(toggled).node_id)
    assert (await _set_enabled(gql_client, toggled, False))["enabled"] is False
    await _queue_work(db, toggled, ["PENDING", "PENDING", "PENDING", "PENDING", "ERROR", "RUNNING"])
    completed = _count_completed_work(monkeypatch)
    monkeypatch.setattr(project_bindings, "CLEAR_CHUNK_ROWS", 2)
    chunks: list[tuple[int, bool]] = []
    clear = project_bindings._clear_queued_work

    async def recording_clear(session: AsyncSession, *args: Any, **kwargs: Any) -> int:
        num_cleared: int = await clear(session, *args, **kwargs)
        enabled = await session.scalar(
            select(models.ProjectEvaluator.enabled).where(
                models.ProjectEvaluator.id == toggled_rowid
            )
        )
        if num_cleared:
            chunks.append((num_cleared, bool(enabled)))
        return num_cleared

    monkeypatch.setattr(project_bindings, "_clear_queued_work", recording_clear)

    assert (await _set_enabled(gql_client, toggled, True))["enabled"] is True
    # Every chunk committed while the evaluator was still off, so a consumer that claimed
    # one of these units then would have dropped it.
    assert chunks == [(2, False), (2, False), (1, False)]
    assert await _work_statuses(db, toggled) == ["DROPPED"] * 5 + ["RUNNING"]
    assert (
        await EvalWorkCoordinator(db, evaluation_target="TRACE").claim(
            claimed_by="after-enable", limit=10
        )
        == []
    )
    assert completed == {("TRACE", "cleared"): 5}


async def _set_enabled(
    gql_client: AsyncGraphQLClient, project_evaluator_id: str, enabled: bool
) -> dict[str, Any]:
    result = await gql_client.execute(
        _SET_ENABLED, {"input": {"projectEvaluatorId": project_evaluator_id, "enabled": enabled}}
    )
    assert result.data and not result.errors
    evaluator: dict[str, Any] = result.data["setProjectEvaluatorEnabled"]["evaluator"]
    return evaluator


async def test_set_project_evaluators_enabled_clears_queues_as_one_toggle_would(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _add_project(db)
    project_evaluator_ids: list[str] = []
    for name in ("enabling", "disabling-first", "disabling-second"):
        result = await gql_client.execute(
            _CREATE_LLM, {"input": _llm_input(project, name=name, text="{{input}}")}
        )
        assert result.data and not result.errors
        project_evaluator_ids.append(result.data["createProjectLlmEvaluator"]["evaluator"]["id"])
    enabling, disabling_first, disabling_second = project_evaluator_ids
    enabling_rowid = int(GlobalID.from_id(enabling).node_id)
    assert (await _set_enabled(gql_client, enabling, False))["enabled"] is False
    await _queue_work(db, enabling, ["PENDING", "ERROR"])
    for disabling in (disabling_first, disabling_second):
        await _queue_work(db, disabling, ["PENDING", "ERROR", "RUNNING"])
    completed = _count_completed_work(monkeypatch)
    num_cleared_by_enabling_state: Counter[bool] = Counter()
    clear = project_bindings._clear_queued_work

    async def recording_clear(session: AsyncSession, *args: Any, **kwargs: Any) -> int:
        num_cleared: int = await clear(session, *args, **kwargs)
        enabled = await session.scalar(
            select(models.ProjectEvaluator.enabled).where(
                models.ProjectEvaluator.id == enabling_rowid
            )
        )
        num_cleared_by_enabling_state[bool(enabled)] += num_cleared
        return num_cleared

    monkeypatch.setattr(project_bindings, "_clear_queued_work", recording_clear)

    result = await gql_client.execute(
        _SET_EVALUATORS_ENABLED,
        {
            "input": {
                "evaluators": [
                    {"projectEvaluatorId": disabling_first, "enabled": False},
                    {"projectEvaluatorId": enabling, "enabled": True},
                    {"projectEvaluatorId": disabling_second, "enabled": False},
                ]
            }
        },
    )

    assert result.data and not result.errors
    assert result.data["setProjectEvaluatorsEnabled"]["evaluators"] == [
        {"id": disabling_first, "enabled": False},
        {"id": enabling, "enabled": True},
        {"id": disabling_second, "enabled": False},
    ]
    assert await _work_statuses(db, enabling) == ["DROPPED", "DROPPED"]
    for disabling in (disabling_first, disabling_second):
        assert await _work_statuses(db, disabling) == ["DROPPED", "DROPPED", "RUNNING"]
    # The enabling evaluator's queue is cleared while it is still off; the disabled
    # evaluators' queues are cleared after the write that turns it on has committed.
    assert num_cleared_by_enabling_state == {False: 2, True: 4}
    assert completed == {("TRACE", "cleared"): 6}


@pytest.mark.parametrize(
    "enabled, second_entry",
    [
        pytest.param(False, "unknown", id="disabling-with-unknown"),
        pytest.param(False, "duplicate", id="disabling-with-duplicate"),
        pytest.param(True, "unknown", id="enabling-with-unknown"),
    ],
)
async def test_set_project_evaluators_enabled_refuses_the_batch_and_writes_nothing(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    enabled: bool,
    second_entry: str,
) -> None:
    project = await _add_project(db)
    result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="kept", text="{{input}}")}
    )
    assert result.data and not result.errors
    kept = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    if enabled:
        assert (await _set_enabled(gql_client, kept, False))["enabled"] is False
    await _queue_work(db, kept, ["PENDING", "ERROR"])
    if second_entry == "unknown":
        other = str(GlobalID("ProjectEvaluator", "999999999"))
        expected_message = f"Project evaluator not found: {other}"
    else:
        other = kept
        expected_message = f"Project evaluator listed more than once: {kept}"

    result = await gql_client.execute(
        _SET_EVALUATORS_ENABLED,
        {
            "input": {
                "evaluators": [
                    {"projectEvaluatorId": kept, "enabled": enabled},
                    {"projectEvaluatorId": other, "enabled": enabled},
                ]
            }
        },
    )

    assert result.errors
    assert result.errors[0].message == expected_message
    async with db() as session:
        project_evaluator = await session.get(
            models.ProjectEvaluator, int(GlobalID.from_id(kept).node_id)
        )
        assert project_evaluator is not None
        assert project_evaluator.enabled is not enabled
    assert await _work_statuses(db, kept) == ["PENDING", "ERROR"]


async def test_set_project_evaluators_enabled_with_no_evaluators_changes_nothing(
    gql_client: AsyncGraphQLClient,
) -> None:
    result = await gql_client.execute(_SET_EVALUATORS_ENABLED, {"input": {"evaluators": []}})

    assert result.data and not result.errors
    assert result.data["setProjectEvaluatorsEnabled"] == {"evaluators": []}


def _llm_update_input(
    project: models.Project, project_evaluator_id: str, **overrides: Any
) -> dict[str, Any]:
    update_input = _llm_input(project, name="span-llm", text="{{input}}")
    update_input.pop("projectId")
    update_input.pop("enabled")
    update_input.update(projectEvaluatorId=project_evaluator_id, evaluationTarget="SPAN")
    update_input.update(overrides)
    return update_input


@pytest.mark.parametrize(
    "start",
    ["create", "create_code", "add", "enable", "re_enable", "filter_edit", "sampling_edit"],
)
async def test_span_evaluator_skips_spans_that_arrived_before_it_started(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
    start: str,
) -> None:
    project = await _add_project(db)
    async with db() as session:
        trace = await _add_trace(session, project)
        old_spans = [await _add_span(session, trace) for _ in range(4)]
        session.add(models.EvalSpanCursor(id=1, produced_through_id=old_spans[-1].id))

    if start == "add":
        created = await gql_client.execute(
            _CREATE_CODE, {"input": _code_create_input(await _add_project(db), sandbox_config)}
        )
        assert created.data and not created.errors
        core_id = created.data["createProjectCodeEvaluator"]["evaluator"]["evaluator"]["id"]
        add_input = {
            **_code_add_input(project, core_id),
            "evaluationTarget": "SPAN",
            "filterCondition": "",
            "samplingRate": 1.0,
            "enabled": True,
        }
        add_input.pop("evaluationDelaySeconds")
        added = await gql_client.execute(_ADD_CODE, {"input": add_input})
        assert added.data and not added.errors
        project_evaluator_id = added.data["addProjectCodeEvaluator"]["evaluator"]["id"]
    elif start == "create_code":
        created = await gql_client.execute(
            _CREATE_CODE,
            {"input": {**_code_create_input(project, sandbox_config), "samplingRate": 1.0}},
        )
        assert created.data and not created.errors
        project_evaluator_id = created.data["createProjectCodeEvaluator"]["evaluator"]["id"]
    else:
        create_input = {
            **_llm_input(project, name="span-llm", text="{{input}}"),
            "evaluationTarget": "SPAN",
            "enabled": start != "enable",
            "samplingRate": 0.5 if start == "sampling_edit" else 1.0,
            "filterCondition": "span_kind == 'TOOL'" if start == "filter_edit" else "",
        }
        created = await gql_client.execute(_CREATE_LLM, {"input": create_input})
        assert created.data and not created.errors
        project_evaluator_id = created.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    if start not in ("create", "create_code", "add"):
        # Started before these spans, as if the producer had passed them while it was off.
        async with db() as session:
            await session.merge(
                models.ProjectEvaluatorState(
                    project_evaluator_id=int(GlobalID.from_id(project_evaluator_id).node_id),
                    span_start_rowid=old_spans[0].id - 1,
                )
            )
    if start == "re_enable":
        await _set_enabled(gql_client, project_evaluator_id, False)
    if start in ("enable", "re_enable"):
        await _set_enabled(gql_client, project_evaluator_id, True)
    if start in ("filter_edit", "sampling_edit"):
        result = await gql_client.execute(
            _UPDATE_LLM,
            {
                "input": _llm_update_input(
                    project, project_evaluator_id, samplingRate=1.0, filterCondition=""
                )
            },
        )
        assert result.data and not result.errors
    async with db() as session:
        new_span = await _add_span(session, await session.get_one(models.Trace, trace.id))

    producer = SpanEvaluationProducer(
        db, visibility_lag_seconds=0, catch_up_scan_interval_seconds=0
    )
    await producer._tick()
    await producer._tick()

    async with db() as session:
        queued = set(
            await session.scalars(
                select(models.EvalWorkUnit.span_rowid).where(
                    models.EvalWorkUnit.project_evaluator_id
                    == int(GlobalID.from_id(project_evaluator_id).node_id)
                )
            )
        )
    assert queued == {new_span.id}


async def _add_quiet_trace(db: DbSessionFactory, project: models.Project) -> None:
    """A trace, in a session, both last active an hour ago."""
    quiet_since = datetime.now(timezone.utc) - timedelta(hours=1)
    async with db() as session:
        project_session = await _add_project_session(session, project)
        trace = await _add_trace(session, project, project_session)
        await _add_span(session, trace)
        trace.last_span_ingested_at = quiet_since
        project_session.last_span_ingested_at = quiet_since


@pytest.mark.parametrize("start", ["enable", "re_enable"])
@pytest.mark.parametrize("evaluation_target", ["TRACE", "SESSION"])
async def test_trace_and_session_evaluators_skip_activity_from_before_they_started(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    evaluation_target: models.EvaluationTarget,
    start: str,
) -> None:
    project = await _add_project(db)
    create_input = {
        **_llm_input(project, name="quiet", text="{{input}}"),
        "evaluationTarget": evaluation_target,
        "enabled": start == "re_enable",
    }
    created = await gql_client.execute(_CREATE_LLM, {"input": create_input})
    assert created.data and not created.errors
    project_evaluator_id = created.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    async with db() as session:
        # Created long before the activity, so only the start of evaluation can skip it.
        await session.execute(
            update(models.ProjectEvaluator)
            .where(
                models.ProjectEvaluator.id == int(GlobalID.from_id(project_evaluator_id).node_id)
            )
            .values(created_at=datetime.now(timezone.utc) - timedelta(days=1))
        )
    if start == "re_enable":
        await _set_enabled(gql_client, project_evaluator_id, False)
    await _add_quiet_trace(db, project)

    await _set_enabled(gql_client, project_evaluator_id, True)
    producer_class = (
        TraceEvaluationProducer if evaluation_target == "TRACE" else SessionEvaluationProducer
    )
    await producer_class(db)._tick()

    assert await _work_statuses(db, project_evaluator_id) == []


async def test_clear_project_evaluator_queued_evaluations_drops_only_its_queued_work(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _add_project(db)
    project_evaluator_ids: list[str] = []
    for name in ("cleared", "untouched"):
        result = await gql_client.execute(
            _CREATE_LLM, {"input": _llm_input(project, name=name, text="{{input}}")}
        )
        assert result.data and not result.errors
        project_evaluator_ids.append(result.data["createProjectLlmEvaluator"]["evaluator"]["id"])
    cleared, untouched = project_evaluator_ids
    await _queue_work(db, cleared, ["PENDING", "ERROR", "RUNNING"])
    await _queue_work(db, untouched, ["PENDING"])
    completed = _count_completed_work(monkeypatch)

    result = await gql_client.execute(
        _CLEAR_PROJECT_EVALUATOR_QUEUED_EVALUATIONS,
        {"input": {"projectEvaluatorId": cleared}},
    )

    assert result.data and not result.errors
    assert result.data["clearProjectEvaluatorQueuedEvaluations"] == {
        "clearedCount": 2,
        "evaluator": {"id": cleared, "enabled": True},
    }
    assert await _work_statuses(db, cleared) == ["DROPPED", "DROPPED", "RUNNING"]
    assert await _work_statuses(db, untouched) == ["PENDING"]
    assert completed == {("TRACE", "cleared"): 2}


async def test_clear_queued_evaluations_drops_every_target_in_the_project_only(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project, other_project = await _add_project(db), await _add_project(db)
    project_evaluator_ids: dict[tuple[int, str], str] = {}
    for target_project, target in (
        (project, "SPAN"),
        (project, "TRACE"),
        (project, "SESSION"),
        (other_project, "TRACE"),
    ):
        create_input = _llm_input(target_project, name=target.lower(), text="{{input}}")
        create_input["evaluationTarget"] = target
        result = await gql_client.execute(_CREATE_LLM, {"input": create_input})
        assert result.data and not result.errors
        project_evaluator_id = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
        await _queue_work(db, project_evaluator_id, ["PENDING", "ERROR"])
        project_evaluator_ids[(target_project.id, target)] = project_evaluator_id
    project_global_id = str(GlobalID("Project", str(project.id)))

    result = await gql_client.execute(
        _CLEAR_QUEUED_EVALUATIONS, {"input": {"projectId": project_global_id}}
    )

    assert result.data and not result.errors
    assert result.data["clearProjectQueuedEvaluations"] == {
        "clearedCount": 6,
        "project": {"id": project_global_id},
    }
    for target in ("SPAN", "TRACE", "SESSION"):
        statuses = await _work_statuses(db, project_evaluator_ids[(project.id, target)])
        assert statuses == ["DROPPED", "DROPPED"]
    other_statuses = await _work_statuses(db, project_evaluator_ids[(other_project.id, "TRACE")])
    assert other_statuses == ["PENDING", "ERROR"]


async def test_clear_all_queued_evaluations_drops_every_project_and_target(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project, other_project = await _add_project(db), await _add_project(db)
    project_evaluator_ids: list[str] = []
    for target_project, target in (
        (project, "SPAN"),
        (project, "SESSION"),
        (other_project, "TRACE"),
    ):
        create_input = _llm_input(target_project, name=target.lower(), text="{{input}}")
        create_input["evaluationTarget"] = target
        result = await gql_client.execute(_CREATE_LLM, {"input": create_input})
        assert result.data and not result.errors
        project_evaluator_id = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
        await _queue_work(db, project_evaluator_id, ["PENDING", "ERROR", "RUNNING"])
        project_evaluator_ids.append(project_evaluator_id)
    completed = _count_completed_work(monkeypatch)

    result = await gql_client.execute(_CLEAR_ALL_QUEUED_EVALUATIONS)

    assert result.data and not result.errors
    assert result.data["clearAllQueuedEvaluations"] == {"clearedCount": 6}
    assert completed == {(target, "cleared"): 2 for target in ("SPAN", "SESSION", "TRACE")}
    for project_evaluator_id in project_evaluator_ids:
        statuses = await _work_statuses(db, project_evaluator_id)
        assert statuses == ["DROPPED", "DROPPED", "RUNNING"]


@pytest.mark.parametrize("cleared_scope", ["evaluator", "project", "all"])
async def test_clearing_queued_evaluations_commits_in_chunks_and_returns_the_total(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    cleared_scope: str,
) -> None:
    project = await _add_project(db)
    result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="queued", text="{{input}}")}
    )
    assert result.data and not result.errors
    project_evaluator_id = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    await _queue_work(db, project_evaluator_id, ["PENDING", "PENDING", "PENDING", "ERROR", "ERROR"])
    monkeypatch.setattr(project_bindings, "CLEAR_CHUNK_ROWS", 2)
    num_cleared_per_commit: list[int] = []
    monkeypatch.setattr(project_bindings, "get_env_enable_prometheus", lambda: True)
    monkeypatch.setattr(
        project_bindings,
        "ONLINE_EVAL_COMPLETED_WORK_UNITS",
        SimpleNamespace(
            labels=lambda **_: SimpleNamespace(
                inc=lambda count=1: num_cleared_per_commit.append(count)
            )
        ),
    )

    if cleared_scope == "evaluator":
        result = await gql_client.execute(
            _CLEAR_PROJECT_EVALUATOR_QUEUED_EVALUATIONS,
            {"input": {"projectEvaluatorId": project_evaluator_id}},
        )
        payload_name = "clearProjectEvaluatorQueuedEvaluations"
    elif cleared_scope == "project":
        result = await gql_client.execute(
            _CLEAR_QUEUED_EVALUATIONS,
            {"input": {"projectId": str(GlobalID("Project", str(project.id)))}},
        )
        payload_name = "clearProjectQueuedEvaluations"
    else:
        result = await gql_client.execute(_CLEAR_ALL_QUEUED_EVALUATIONS)
        payload_name = "clearAllQueuedEvaluations"

    assert result.data and not result.errors
    assert result.data[payload_name]["clearedCount"] == 5
    assert num_cleared_per_commit == [2, 2, 1]
    assert await _work_statuses(db, project_evaluator_id) == ["DROPPED"] * 5


async def test_clearing_continues_after_a_short_chunk_until_one_clears_nothing(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _add_project(db)
    result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="queued", text="{{input}}")}
    )
    assert result.data and not result.errors
    project_evaluator_id = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    await _queue_work(db, project_evaluator_id, ["PENDING", "PENDING", "PENDING", "ERROR", "ERROR"])
    monkeypatch.setattr(project_bindings, "CLEAR_CHUNK_ROWS", 2)
    clear = project_bindings._clear_queued_work
    num_chunks_cleared: list[int] = []

    async def clear_a_short_first_chunk(session: AsyncSession, *args: Any, **kwargs: Any) -> int:
        monkeypatch.setattr(project_bindings, "CLEAR_CHUNK_ROWS", 2 if num_chunks_cleared else 1)
        num_cleared: int = await clear(session, *args, **kwargs)
        monkeypatch.setattr(project_bindings, "CLEAR_CHUNK_ROWS", 2)
        if num_cleared:
            num_chunks_cleared.append(num_cleared)
        return num_cleared

    monkeypatch.setattr(project_bindings, "_clear_queued_work", clear_a_short_first_chunk)

    result = await gql_client.execute(
        _CLEAR_PROJECT_EVALUATOR_QUEUED_EVALUATIONS,
        {"input": {"projectEvaluatorId": project_evaluator_id}},
    )

    assert result.data and not result.errors
    assert result.data["clearProjectEvaluatorQueuedEvaluations"]["clearedCount"] == 5
    assert num_chunks_cleared == [1, 2, 2]
    assert await _work_statuses(db, project_evaluator_id) == ["DROPPED"] * 5


async def test_clearing_leaves_work_queued_after_the_clear_starts(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _add_project(db)
    result = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="queued", text="{{input}}")}
    )
    assert result.data and not result.errors
    project_evaluator_id = result.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    project_evaluator_rowid = int(GlobalID.from_id(project_evaluator_id).node_id)
    await _queue_work(db, project_evaluator_id, ["PENDING", "PENDING", "PENDING", "ERROR", "ERROR"])
    monkeypatch.setattr(project_bindings, "CLEAR_CHUNK_ROWS", 2)
    clear = project_bindings._clear_queued_work
    num_chunks_cleared: list[int] = []

    async def queue_work_after_first_chunk(session: AsyncSession, *args: Any, **kwargs: Any) -> int:
        num_cleared: int = await clear(session, *args, **kwargs)
        if num_cleared and not num_chunks_cleared:
            project_session = await _add_project_session(session, project)
            trace = await _add_trace(session, project, project_session)
            session.add(
                models.EvalTraceWorkUnit(
                    project_evaluator_id=project_evaluator_rowid,
                    status="PENDING",
                    trace_rowid=trace.id,
                    decided_through=datetime.now(timezone.utc),
                )
            )
        if num_cleared:
            num_chunks_cleared.append(num_cleared)
        return num_cleared

    monkeypatch.setattr(project_bindings, "_clear_queued_work", queue_work_after_first_chunk)

    result = await gql_client.execute(
        _CLEAR_PROJECT_EVALUATOR_QUEUED_EVALUATIONS,
        {"input": {"projectEvaluatorId": project_evaluator_id}},
    )

    assert result.data and not result.errors
    assert result.data["clearProjectEvaluatorQueuedEvaluations"]["clearedCount"] == 5
    assert num_chunks_cleared == [2, 2, 1]
    assert await _work_statuses(db, project_evaluator_id) == ["DROPPED"] * 5 + ["PENDING"]


async def test_set_project_evaluator_enabled_rejects_unknown_evaluator(
    gql_client: AsyncGraphQLClient,
) -> None:
    project_evaluator_id = str(GlobalID("ProjectEvaluator", "999999999"))
    result = await gql_client.execute(
        _SET_ENABLED,
        {"input": {"projectEvaluatorId": project_evaluator_id, "enabled": False}},
    )

    assert result.errors
    assert result.errors[0].message == f"Project evaluator not found: {project_evaluator_id}"


async def test_set_project_evaluator_enabled_rejects_malformed_global_id(
    gql_client: AsyncGraphQLClient,
) -> None:
    project_evaluator_id = str(GlobalID("ProjectEvaluator", "not-an-integer"))
    result = await gql_client.execute(
        _SET_ENABLED,
        {"input": {"projectEvaluatorId": project_evaluator_id, "enabled": False}},
    )

    assert result.errors
    assert result.errors[0].message == (
        "The node id must correspond to a node of type ProjectEvaluator, "
        "but the id is not a valid integer"
    )


async def test_project_evaluator_node_resolves_by_global_id(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)
    create_input = _llm_input(project, name="llm-node", text="Evaluate {{input}}")
    create_result = await gql_client.execute(_CREATE_LLM, {"input": create_input})
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectLlmEvaluator"]["evaluator"]

    node_result = await gql_client.execute(
        _PROJECT_EVALUATOR_NODE,
        {"id": created["id"]},
    )
    assert node_result.data and not node_result.errors
    node = node_result.data["node"]
    assert node["id"] == created["id"]
    assert node["evaluationTarget"] == "TRACE"
    assert node["evaluator"]["kind"] == "LLM"


async def test_project_evaluator_node_rejects_unknown_global_id(
    gql_client: AsyncGraphQLClient,
) -> None:
    project_evaluator_id = str(GlobalID("ProjectEvaluator", "999999999"))
    result = await gql_client.execute(
        _PROJECT_EVALUATOR_NODE,
        {"id": project_evaluator_id},
    )

    assert result.errors
    assert result.errors[0].message == f"Unknown project evaluator: {project_evaluator_id}"


async def test_invalid_filter_rejects_before_project_evaluator_writes(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    before = await _row_counts(db)
    result = await gql_client.execute(
        _CREATE_CODE,
        {
            "input": _code_create_input(
                project,
                sandbox_config,
                filter_condition="span_kind === 'LLM'",
            )
        },
    )
    assert result.errors
    assert "Invalid filter condition:" in str(result.errors)
    assert await _row_counts(db) == before


async def test_session_filter_validation_uses_session_dsl(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    valid_input = _code_create_input(
        project,
        sandbox_config,
        filter_condition="any(span.latency_ms > 1_000 for span in spans)",
    )
    valid_input["evaluationTarget"] = "SESSION"

    valid_result = await gql_client.execute(_CREATE_CODE, {"input": valid_input})

    assert valid_result.data and not valid_result.errors
    before = await _row_counts(db)
    invalid_input = _code_create_input(
        project,
        sandbox_config,
        filter_condition="span_kind == 'LLM'",
    )
    invalid_input["evaluationTarget"] = "SESSION"
    invalid_result = await gql_client.execute(_CREATE_CODE, {"input": invalid_input})
    assert invalid_result.errors
    assert "Invalid filter condition:" in str(invalid_result.errors)
    assert await _row_counts(db) == before


async def test_trace_filter_validation_uses_trace_dsl(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    # Span-element iteration compiles in the trace DSL and not in the span DSL.
    condition = "any(span.span_kind == 'LLM' for span in spans)"
    valid_input = _code_create_input(project, sandbox_config, filter_condition=condition)
    valid_input["evaluationTarget"] = "TRACE"

    valid_result = await gql_client.execute(_CREATE_CODE, {"input": valid_input})

    assert valid_result.data and not valid_result.errors
    before = await _row_counts(db)
    span_input = _code_create_input(project, sandbox_config, filter_condition=condition)
    span_result = await gql_client.execute(_CREATE_CODE, {"input": span_input})
    assert span_result.errors
    assert "Invalid filter condition:" in str(span_result.errors)
    assert await _row_counts(db) == before


_SPAN_DELAY_REFUSED = (
    "An evaluation delay is not accepted for SPAN evaluators: span scheduling "
    "does not honor an evaluation delay"
)


@pytest.mark.parametrize("write", ["create", "update"])
@pytest.mark.parametrize(
    "evaluation_target,setting,message",
    [
        ("TRACE", {"samplingRate": 1.5}, "The sampling rate must be between 0 and 1"),
        ("TRACE", {"samplingRate": -0.1}, "The sampling rate must be between 0 and 1"),
        (
            "TRACE",
            {"evaluationDelaySeconds": 9},
            "The evaluation delay must be at least 10 seconds",
        ),
        ("SPAN", {"evaluationDelaySeconds": 30}, _SPAN_DELAY_REFUSED),
    ],
    ids=["sampling-above-one", "sampling-below-zero", "delay-below-minimum", "delay-on-span"],
)
async def test_binding_settings_outside_their_bounds_are_refused(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    write: str,
    evaluation_target: str,
    setting: dict[str, Any],
    message: str,
) -> None:
    project = await _add_project(db)
    create_input = {
        **_llm_input(project, name=f"bounds-{token_hex(4)}", text="Evaluate {{input}}"),
        "evaluationTarget": evaluation_target,
    }
    if write == "create":
        before = await _row_counts(db)
        result = await gql_client.execute(_CREATE_LLM, {"input": {**create_input, **setting}})
        assert result.errors and result.errors[0].message == message
        assert await _row_counts(db) == before
        return

    created = await gql_client.execute(_CREATE_LLM, {"input": create_input})
    assert created.data and not created.errors
    binding_id = created.data["createProjectLlmEvaluator"]["evaluator"]["id"]
    update_input = {k: v for k, v in create_input.items() if k != "projectId"}
    before = await _row_counts(db)
    result = await gql_client.execute(
        _UPDATE_LLM, {"input": {**update_input, "projectEvaluatorId": binding_id, **setting}}
    )
    assert result.errors and result.errors[0].message == message
    assert await _row_counts(db) == before
    async with db() as session:
        binding = await session.get(
            models.ProjectEvaluator, int(GlobalID.from_id(binding_id).node_id)
        )
    assert binding is not None
    assert (binding.sampling_rate, binding.evaluation_delay_seconds) == (
        1.0,
        0 if evaluation_target == "SPAN" else 300,
    )


async def test_evaluation_target_change_rejected_from_creation(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    create_input = _code_create_input(project, sandbox_config)
    create_result = await gql_client.execute(_CREATE_CODE, {"input": create_input})
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]
    project_evaluator_id = int(GlobalID.from_id(created["id"]).node_id)

    update_result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": created["id"],
                "name": created["name"],
                "evaluatorInputMapping": _mapping(output="value"),
                "samplingRate": 1.0,
                "evaluationTarget": "SESSION",
                "filterCondition": "",
                "enabled": True,
            }
        },
    )

    assert update_result.errors
    assert update_result.errors[0].message == (
        "The evaluation target is fixed when the project evaluator is created"
    )
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        assert project_evaluator.evaluation_target == "SPAN"


async def test_update_code_evaluator_rejects_explicit_null_source_code(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_CODE,
        {"input": _code_create_input(project, sandbox_config)},
    )
    assert create_result.data and not create_result.errors
    evaluator_id = create_result.data["createProjectCodeEvaluator"]["evaluator"]["id"]

    result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": evaluator_id,
                "name": f"null-source-{token_hex(4)}",
                "sourceCode": None,
                "evaluatorInputMapping": _mapping(output="value"),
                "samplingRate": 0.5,
                "evaluationTarget": "SPAN",
                "filterCondition": "",
                "enabled": True,
            }
        },
    )
    assert result.errors
    assert result.errors[0].message == "source_code cannot be set to null"


@pytest.mark.parametrize(
    "write,output_configs",
    [("create", []), ("create", None), ("update", [])],
    ids=["create-empty", "create-omitted", "update-empty"],
)
async def test_a_code_evaluator_keeps_at_least_one_output_config(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
    write: str,
    output_configs: Optional[list[Any]],
) -> None:
    project = await _add_project(db)
    create_input = _code_create_input(project, sandbox_config)
    if write == "create":
        before = await _row_counts(db)
        result = await gql_client.execute(
            _CREATE_CODE, {"input": {**create_input, "outputConfigs": output_configs}}
        )
        assert result.errors
        assert result.errors[0].message == "At least one output config is required."
        assert await _row_counts(db) == before
        return

    created = await gql_client.execute(_CREATE_CODE, {"input": create_input})
    assert created.data and not created.errors
    evaluator = created.data["createProjectCodeEvaluator"]["evaluator"]
    result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": evaluator["id"],
                "name": evaluator["name"],
                "outputConfigs": output_configs,
                "samplingRate": 0.5,
                "evaluationTarget": "SPAN",
                "filterCondition": "",
            }
        },
    )
    assert result.errors
    assert result.errors[0].message == "At least one output config is required."
    async with db() as session:
        code_evaluator = await session.get(
            models.CodeEvaluator, int(GlobalID.from_id(evaluator["evaluator"]["id"]).node_id)
        )
    assert code_evaluator is not None
    assert [config.name for config in code_evaluator.output_configs] == ["score"]


_CREATE_DECISION = """
mutation($input: CreateProjectDecisionEvaluatorInput!) {
  createProjectDecisionEvaluator(input: $input) { evaluator { id } }
}
"""


@pytest.mark.parametrize("kind", ["llm", "code", "decision"])
async def test_create_and_attach_with_a_taken_name_leaves_nothing_behind(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
    kind: str,
) -> None:
    project = await _add_project(db)
    taken = await gql_client.execute(
        _CREATE_LLM, {"input": _llm_input(project, name="taken", text="Evaluate {{input}}")}
    )
    assert taken.data and not taken.errors

    before = await _row_counts(db)
    if kind == "llm":
        mutation = _CREATE_LLM
        create_input = _llm_input(project, name="taken", text="Judge {{input}}")
    elif kind == "code":
        mutation = _CREATE_CODE
        create_input = {**_code_create_input(project, sandbox_config), "name": "taken"}
    else:
        mutation = _CREATE_DECISION
        create_input = {
            "projectId": str(GlobalID("Project", str(project.id))),
            "name": "taken",
            "evaluatorName": "triage",
            "decisionVersion": version_input(),
            "inputMapping": {"pathMapping": {"ticket": "input"}, "literalMapping": {}},
            "samplingRate": 1.0,
            "evaluationTarget": "TRACE",
        }
    result = await gql_client.execute(mutation, {"input": create_input})

    assert result.errors
    assert result.errors[0].message == (
        "A project evaluator named 'taken' already exists for this project"
    )
    assert await _row_counts(db) == before


async def test_a_suffixed_project_definition_names_its_prompt_and_tag_after_the_typed_name(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    created = [
        await gql_client.execute(
            """
            mutation($input: CreateProjectLLMEvaluatorInput!) {
              createProjectLlmEvaluator(input: $input) {
                evaluator {
                  evaluator {
                    ... on LLMEvaluator { name prompt { name } promptVersionTag { name } }
                  }
                }
              }
            }
            """,
            {"input": _llm_input(await _add_project(db), name="judge", text="Judge {{input}}")},
        )
        for _ in range(2)
    ]
    assert all(result.data and not result.errors for result in created)
    assert created[1].data is not None
    definition = created[1].data["createProjectLlmEvaluator"]["evaluator"]["evaluator"]

    assert definition["name"] != "judge"
    assert definition["prompt"]["name"].startswith("judge-evaluator-")
    assert definition["promptVersionTag"]["name"].startswith("judge-evaluator-")


async def test_create_rejects_invalid_llm_output_config_as_client_error(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    project = await _add_project(db)
    create_input = _llm_input(project, name="empty-label", text="Evaluate {{input}}")
    create_input["outputConfigs"][0]["categorical"]["values"][0]["label"] = ""
    before = await _row_counts(db)
    result = await gql_client.execute(_CREATE_LLM, {"input": create_input})

    assert result.errors
    assert "Label must be non-empty" in result.errors[0].message
    assert await _row_counts(db) == before


async def test_update_source_only_edit_validates_against_current_sandbox(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    """A source-only edit (sandboxConfigId omitted) is checked against the evaluator's
    current sandbox, the same as a create or an explicit sandbox change."""
    project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_CODE,
        {"input": _code_create_input(project, sandbox_config)},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]

    async with db() as session:
        monty_provider = await session.get(models.SandboxProvider, "MONTY")
        assert monty_provider is not None
        monty_config = models.SandboxConfig(
            backend_type="MONTY",
            language="PYTHON",
            name=Identifier(f"monty-{token_hex(4)}"),
            description=None,
            config={"backend_type": "MONTY", "language": "PYTHON"},
            timeout=45,
        )
        session.add(monty_config)
        await session.flush()
        project_evaluator = await session.get(
            models.ProjectEvaluator, int(GlobalID.from_id(created["id"]).node_id)
        )
        assert project_evaluator is not None
        evaluator_id = project_evaluator.evaluator_id
        evaluator = await session.get(models.CodeEvaluator, evaluator_id)
        assert evaluator is not None
        evaluator.sandbox_config_id = monty_config.id

    update_result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": created["id"],
                "name": "updated-code",
                "sourceCode": (
                    "import definitely_missing\ndef evaluate(output):\n    return {'score': 1.0}"
                ),
                "evaluatorInputMapping": _mapping(output="value"),
                "samplingRate": 0.5,
                "evaluationTarget": "SPAN",
                "filterCondition": "",
                "enabled": True,
            }
        },
    )
    assert update_result.errors
    assert "not supported by the Monty runtime" in str(update_result.errors)
    async with db() as session:
        version_count = await session.scalar(
            select(func.count(models.CodeEvaluatorVersion.id)).where(
                models.CodeEvaluatorVersion.code_evaluator_id == evaluator_id
            )
        )
    assert version_count == 1


async def test_update_rolls_back_code_version_and_state_on_late_name_conflict(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    first_input = _code_create_input(project, sandbox_config)
    first_input["name"] = "first-project-evaluator"
    first_result = await gql_client.execute(_CREATE_CODE, {"input": first_input})
    assert first_result.data and not first_result.errors
    first = first_result.data["createProjectCodeEvaluator"]["evaluator"]

    second_input = _code_create_input(project, sandbox_config)
    second_input["name"] = "second-project-evaluator"
    second_result = await gql_client.execute(_CREATE_CODE, {"input": second_input})
    assert second_result.data and not second_result.errors

    project_evaluator_id = int(GlobalID.from_id(first["id"]).node_id)
    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        assert project_evaluator is not None
        evaluator = await session.get(models.CodeEvaluator, project_evaluator.evaluator_id)
        assert evaluator is not None
        evaluator_id = evaluator.id
        state_before = (
            str(evaluator.name),
            evaluator.description,
            evaluator.input_mapping.model_dump(mode="json"),
            str(project_evaluator.name),
            project_evaluator.filter_condition,
            project_evaluator.sampling_rate,
            project_evaluator.evaluation_target,
            project_evaluator.input_mapping,
            project_evaluator.enabled,
        )
        versions_before = tuple(
            await session.scalars(
                select(models.CodeEvaluatorVersion.source_code)
                .where(models.CodeEvaluatorVersion.code_evaluator_id == evaluator_id)
                .order_by(models.CodeEvaluatorVersion.id)
            )
        )
    counts_before = await _row_counts(db)

    result = await gql_client.execute(
        _UPDATE_CODE,
        {
            "input": {
                "projectEvaluatorId": first["id"],
                "name": "second-project-evaluator",
                "description": "must roll back",
                "sourceCode": "def evaluate(output):\n    return {'score': 0.0}",
                "evaluatorInputMapping": _mapping(changed="value"),
                "inputMapping": _mapping(override="value"),
                "samplingRate": 0.9,
                "evaluationTarget": "SPAN",
                "filterCondition": "span_kind == 'LLM'",
                "enabled": False,
            }
        },
    )
    assert result.errors
    assert result.errors[0].message == (
        "A project evaluator named 'second-project-evaluator' already exists for this project"
    )
    assert await _row_counts(db) == counts_before

    async with db() as session:
        project_evaluator = await session.get(models.ProjectEvaluator, project_evaluator_id)
        evaluator = await session.get(models.CodeEvaluator, evaluator_id)
        assert project_evaluator is not None and evaluator is not None
        state_after = (
            str(evaluator.name),
            evaluator.description,
            evaluator.input_mapping.model_dump(mode="json"),
            str(project_evaluator.name),
            project_evaluator.filter_condition,
            project_evaluator.sampling_rate,
            project_evaluator.evaluation_target,
            project_evaluator.input_mapping,
            project_evaluator.enabled,
        )
        versions_after = tuple(
            await session.scalars(
                select(models.CodeEvaluatorVersion.source_code)
                .where(models.CodeEvaluatorVersion.code_evaluator_id == evaluator_id)
                .order_by(models.CodeEvaluatorVersion.id)
            )
        )
    assert state_after == state_before
    assert versions_after == versions_before


async def test_an_evaluator_trace_project_cannot_be_given_an_evaluator(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
) -> None:
    async with db() as session:
        evaluator = models.BuiltinEvaluator(
            name=Identifier(root=f"evaluator-{token_hex(4)}"),
            kind="BUILTIN",
            key=token_hex(8),
            input_schema={},
            output_configs=[],
        )
        # An arbitrary name: the gate keys off the FK, not a name pattern.
        trace_project = models.Project(name=f"trace-sink-{token_hex(4)}")
        session.add_all([evaluator, trace_project])
        await session.flush()
        session.add(
            models.ProjectEvaluator(
                trace_project=trace_project,
                project=models.Project(name=f"project-{token_hex(4)}"),
                evaluator_id=evaluator.id,
                name=Identifier(root=f"project-evaluator-name-{token_hex(4)}"),
                evaluation_target="SPAN",
                filter_condition="",
                sampling_rate=1.0,
            )
        )
        await session.flush()
    counts_before = await _row_counts(db)

    result = await gql_client.execute(
        _CREATE_LLM,
        {
            "input": _llm_input(
                trace_project, name="evaluates-evaluators", text="Evaluate {{input}}"
            )
        },
    )

    assert result.errors
    assert result.errors[0].message == (
        "This project holds evaluator traces and cannot be evaluated"
    )
    assert await _row_counts(db) == counts_before


async def _row_counts(db: DbSessionFactory) -> dict[str, int]:
    async with db() as session:
        model_types = (
            models.Project,
            models.Evaluator,
            models.Prompt,
            models.PromptVersion,
            models.PromptVersionTag,
            models.PromptLabel,
            models.PromptPromptLabel,
            models.CodeEvaluatorVersion,
            models.ProjectEvaluator,
            models.Decision,
            models.DecisionVersion,
            models.DecisionVersionTag,
        )
        return {
            model_type.__name__: await session.scalar(select(func.count()).select_from(model_type))
            or 0
            for model_type in model_types
        }


async def _project_evaluator_count(db: DbSessionFactory) -> int:
    async with db() as session:
        return await session.scalar(select(func.count()).select_from(models.ProjectEvaluator)) or 0


async def test_one_delete_removes_evaluators_from_several_projects(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    created_ids: list[str] = []
    for _ in range(2):
        project = await _add_project(db)
        result = await gql_client.execute(
            _CREATE_CODE, {"input": _code_create_input(project, sandbox_config)}
        )
        assert result.data and not result.errors
        created_ids.append(result.data["createProjectCodeEvaluator"]["evaluator"]["id"])

    delete_result = await gql_client.execute(
        """
        mutation($input: DeleteProjectEvaluatorsInput!) {
          deleteProjectEvaluators(input: $input) {
            projectEvaluatorIds
            query { projectEvaluatorCount }
          }
        }
        """,
        {"input": {"projectEvaluatorIds": created_ids}},
    )
    assert delete_result.data and not delete_result.errors
    payload = delete_result.data["deleteProjectEvaluators"]
    assert sorted(payload["projectEvaluatorIds"]) == sorted(created_ids)
    assert payload["query"]["projectEvaluatorCount"] == 0


async def test_create_mints_a_dedicated_trace_project_and_delete_removes_it(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    sandbox_config: models.SandboxConfig,
) -> None:
    project = await _add_project(db)
    create_result = await gql_client.execute(
        _CREATE_CODE,
        {"input": _code_create_input(project, sandbox_config)},
    )
    assert create_result.data and not create_result.errors
    created = create_result.data["createProjectCodeEvaluator"]["evaluator"]
    trace_project = created["traceProject"]
    assert trace_project["name"].startswith("project-evaluator-")
    assert created["name"] in trace_project["description"]
    assert project.name in trace_project["description"]

    async with db() as session:
        trace_project_id = await session.scalar(
            select(models.Project.id).where(models.Project.name == trace_project["name"])
        )
        assert trace_project_id is not None

    delete_result = await gql_client.execute(
        _DELETE,
        {
            "input": {
                "projectEvaluatorIds": [created["id"]],
                "deleteAssociatedPromptOrDecision": True,
            }
        },
    )
    assert delete_result.data and not delete_result.errors

    async with db() as session:
        tombstoned_project = await session.get(models.Project, trace_project_id)
        assert tombstoned_project is not None and tombstoned_project.deleted_at is not None

    coordinator = CleanupCoordinator(db)
    while (await coordinator.step_or_next_delay())[0]:
        pass

    async with db() as session:
        assert (
            await session.scalar(
                select(models.Project.id).where(models.Project.id == trace_project_id)
            )
        ) is None
