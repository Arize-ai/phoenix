"""REST project evaluator bindings: checks that only the unit harness can drive cheaply."""

from secrets import token_hex
from typing import Any

import httpx
from sqlalchemy import func, select
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.identifier import Identifier
from phoenix.server.online_eval.span_producer import SpanEvaluationProducer
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _add_span, _add_trace
from tests.unit.db.types.test_decision_evaluators import questions as decision_questions
from tests.unit.server.api.types.test_Evaluator import _continuous_config, _decision_evaluator


async def _binding_count(db: DbSessionFactory, project_id: int) -> int:
    async with db() as session:
        count = await session.scalar(
            select(func.count(models.ProjectEvaluator.id)).where(
                models.ProjectEvaluator.project_id == project_id
            )
        )
    return count or 0


async def _project(db: DbSessionFactory) -> models.Project:
    async with db() as session:
        project = models.Project(name=f"bindings-{token_hex(4)}")
        session.add(project)
        await session.flush()
    return project


async def test_llm_binding_without_input_mapping_stores_null(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    """An LLM evaluator has no mapping of its own, so null binds variables by name."""
    project = await _project(db)
    response = await httpx_client.post(
        f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators",
        json={
            "name": "unmapped",
            "evaluator_id": str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id))),
            "evaluation_target": "SESSION",
            "sampling_rate": 0.5,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["input_mapping"] is None
    async with db() as session:
        stored = await session.scalar(
            select(models.ProjectEvaluator.input_mapping).where(
                models.ProjectEvaluator.project_id == project.id
            )
        )
    assert stored is None


async def test_trace_target_binding_round_trips(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    """TRACE-target bindings create and list like SPAN and SESSION do; only those two
    are covered elsewhere."""
    project = await _project(db)
    response = await httpx_client.post(
        f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators",
        json={
            "name": "trace-target",
            "evaluator_id": str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id))),
            "evaluation_target": "TRACE",
            "sampling_rate": 1.0,
        },
    )
    assert response.status_code == 201, response.text
    created = response.json()["data"]
    assert created["evaluation_target"] == "TRACE"

    response = await httpx_client.get(
        f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators"
    )
    assert response.status_code == 200, response.text
    listed = response.json()["data"]
    assert [item["id"] for item in listed] == [created["id"]]
    assert listed[0]["evaluation_target"] == "TRACE"


async def test_tracing_enabled_defaults_on_and_round_trips_through_patch(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    project = await _project(db)
    evaluator_id = str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id)))
    url = f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators"
    response = await httpx_client.post(
        url,
        json={
            "name": "traced",
            "evaluator_id": evaluator_id,
            "evaluation_target": "SPAN",
            "sampling_rate": 1.0,
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["tracing_enabled"] is True

    response = await httpx_client.post(
        url,
        json={
            "name": "untraced",
            "evaluator_id": evaluator_id,
            "evaluation_target": "SPAN",
            "sampling_rate": 1.0,
            "tracing_enabled": False,
        },
    )
    assert response.status_code == 201, response.text
    untraced = response.json()["data"]
    assert untraced["tracing_enabled"] is False
    assert [item["name"] for item in untraced["result_annotations"]] == ["untraced"]

    response = await httpx_client.patch(
        f"v1/project_evaluators/{untraced['id']}",
        json={"tracing_enabled": True, "name": "retraced"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["tracing_enabled"] is True
    assert [item["name"] for item in response.json()["data"]["result_annotations"]] == ["retraced"]


async def test_detach_removes_trace_projects_atomically_and_keeps_definition_and_prompt(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    projects = [await _project(db), await _project(db)]
    project_routes = [
        f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators" for project in projects
    ]
    evaluator_id = str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id)))

    async def create_binding(route: str, name: str) -> dict[str, Any]:
        response = await httpx_client.post(
            route,
            json={
                "name": name,
                "evaluator_id": evaluator_id,
                "evaluation_target": "SPAN",
                "sampling_rate": 1.0,
            },
        )
        assert response.status_code == 201, response.text
        binding: dict[str, Any] = response.json()["data"]
        return binding

    bindings = [
        await create_binding(project_routes[0], f"first-{token_hex(4)}"),
        await create_binding(project_routes[0], f"second-{token_hex(4)}"),
        await create_binding(project_routes[1], f"other-{token_hex(4)}"),
    ]
    wrong_owner = await httpx_client.delete(
        project_routes[0],
        params={"project_evaluator_id": [binding["id"] for binding in bindings]},
    )
    assert wrong_owner.status_code == 422, wrong_owner.text
    for binding in bindings:
        assert (await httpx_client.get(f"v1/project_evaluators/{binding['id']}")).status_code == 200
        assert (
            await httpx_client.get(f"v1/projects/{binding['trace_project_id']}")
        ).status_code == 200

    first_project_bindings = bindings[:2]
    delete_params = {"project_evaluator_id": [binding["id"] for binding in first_project_bindings]}
    assert (await httpx_client.delete(project_routes[0], params=delete_params)).status_code == 204
    assert (await httpx_client.delete(project_routes[0], params=delete_params)).status_code == 204
    for binding in first_project_bindings:
        assert (
            await httpx_client.get(f"v1/projects/{binding['trace_project_id']}")
        ).status_code == 404
    assert (
        await httpx_client.get(f"v1/projects/{bindings[2]['trace_project_id']}")
    ).status_code == 200

    assert (
        await httpx_client.delete(
            project_routes[1], params={"project_evaluator_id": bindings[2]["id"]}
        )
    ).status_code == 204
    assert (
        await httpx_client.get(f"v1/projects/{bindings[2]['trace_project_id']}")
    ).status_code == 404
    for project in projects:
        assert (
            await httpx_client.get(f"v1/projects/{GlobalID('Project', str(project.id))}")
        ).status_code == 200
    assert (await httpx_client.get(f"v1/evaluators/{evaluator_id}")).status_code == 200
    async with db() as session:
        assert (
            await session.scalar(
                select(models.Prompt.id).where(
                    models.Prompt.id == correctness_llm_evaluator.prompt_id
                )
            )
            == correctness_llm_evaluator.prompt_id
        )


async def test_referencing_a_missing_evaluator_is_not_found(
    httpx_client: httpx.AsyncClient, db: DbSessionFactory
) -> None:
    """A well-formed id for a definition that does not exist is 404, as on datasets."""
    project = await _project(db)
    for typename in ("CodeEvaluator", "LLMEvaluator"):
        response = await httpx_client.post(
            f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators",
            json={
                "name": "missing-definition",
                "evaluator_id": str(GlobalID(typename, "999999999")),
                "evaluation_target": "SPAN",
                "sampling_rate": 1.0,
            },
        )
        assert response.status_code == 404, response.text
        assert response.json()["code"] == "not_found"
    assert await _binding_count(db, project.id) == 0


async def test_patch_rename_to_taken_name_is_already_exists(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    """Renaming a binding to a name another binding on the same project already holds is
    the same already_exists conflict a create would give, not a generic one."""
    project = await _project(db)
    route = f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators"
    evaluator_id = str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id)))

    holder = (
        await httpx_client.post(
            route,
            json={
                "name": "holder",
                "evaluator_id": evaluator_id,
                "evaluation_target": "SPAN",
                "sampling_rate": 1.0,
            },
        )
    ).json()["data"]
    renamer = (
        await httpx_client.post(
            route,
            json={
                "name": "renamer",
                "evaluator_id": evaluator_id,
                "evaluation_target": "SPAN",
                "sampling_rate": 1.0,
            },
        )
    ).json()["data"]

    response = await httpx_client.patch(
        f"v1/project_evaluators/{renamer['id']}", json={"name": "holder"}
    )
    assert response.status_code == 409, response.text
    problem = response.json()
    assert problem["code"] == "already_exists"
    assert problem["existing_id"] == holder["id"]


async def test_patch_checks_the_filter_against_the_stored_evaluation_target(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    project = await _project(db)
    created = (
        await httpx_client.post(
            f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators",
            json={
                "name": "trace-evaluator",
                "evaluator_id": str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id))),
                "evaluation_target": "TRACE",
                "sampling_rate": 1.0,
            },
        )
    ).json()["data"]

    response = await httpx_client.patch(
        f"v1/project_evaluators/{created['id']}",
        json={"filter_condition": "span_kind == 'LLM'"},
    )

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "invalid_argument"
    async with db() as session:
        stored = await session.scalar(
            select(models.ProjectEvaluator.filter_condition).where(
                models.ProjectEvaluator.project_id == project.id
            )
        )
    assert stored == ""


async def test_malformed_ids_are_invalid_argument_not_a_crash(
    httpx_client: httpx.AsyncClient,
) -> None:
    """A GlobalID that fails to parse is a client error on every route that takes one,
    matching the other evaluator-binding routes; none of them may leak a raw ValueError."""
    for response in (
        await httpx_client.patch("v1/project_evaluators/not-a-real-id", json={"name": "x"}),
        await httpx_client.delete("v1/project_evaluators/not-a-real-id"),
    ):
        assert response.status_code == 422, response.text
        assert response.json()["code"] == "invalid_argument"


async def test_malformed_bulk_delete_id_is_invalid_argument_not_a_crash(
    httpx_client: httpx.AsyncClient, db: DbSessionFactory
) -> None:
    """The bulk-delete route decodes each id in the list; a malformed one is still a client
    error, not a raw ValueError leaking past the project lookup that runs first."""
    project = await _project(db)
    response = await httpx_client.delete(
        f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators",
        params={"project_evaluator_id": "not-a-real-id"},
    )
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "invalid_argument"


async def test_wrong_typed_ids_are_invalid_argument_not_a_crash(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    """A well-formed GlobalID of the wrong node type -- not just a malformed one -- is a
    client error on every id field these routes decode, in the path, the query, and the
    body, never a raw ValueError leaking as a 500."""
    wrong_type = str(GlobalID("Dataset", "1"))
    project = await _project(db)
    project_route = f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators"
    body = {
        "name": f"wrong-type-{token_hex(4)}",
        "evaluator_id": str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id))),
        "evaluation_target": "SESSION",
        "sampling_rate": 0.5,
    }
    created = await httpx_client.post(project_route, json=body)
    assert created.status_code == 201, created.text
    binding_route = f"v1/project_evaluators/{created.json()['data']['id']}"

    responses = (
        # path: project_evaluator_id, on every verb that takes one
        await httpx_client.get(f"v1/project_evaluators/{wrong_type}"),
        await httpx_client.patch(f"v1/project_evaluators/{wrong_type}", json={"name": "x"}),
        await httpx_client.delete(f"v1/project_evaluators/{wrong_type}"),
        # query: the list route's cursor, and the bulk delete's repeated id
        await httpx_client.get(project_route, params={"cursor": wrong_type}),
        await httpx_client.delete(project_route, params={"project_evaluator_id": wrong_type}),
        # body: evaluator_id, on create
        await httpx_client.post(project_route, json={**body, "evaluator_id": wrong_type}),
    )
    for response in responses:
        assert response.status_code == 422, response.text
        assert response.json()["code"] == "invalid_argument", response.text

    # none of the refused calls above touched the binding created before them
    assert (await httpx_client.get(binding_route)).status_code == 200


async def test_patch_reenabling_drops_queued_work_and_skips_earlier_spans(
    httpx_client: httpx.AsyncClient,
    db: DbSessionFactory,
    correctness_llm_evaluator: models.LLMEvaluator,
) -> None:
    project = await _project(db)
    async with db() as session:
        trace = await _add_trace(session, project)
        spans = [await _add_span(session, trace) for _ in range(3)]
        session.add(models.EvalSpanCursor(id=1, produced_through_id=spans[-1].id))
    created = (
        await httpx_client.post(
            f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators",
            json={
                "name": "reenabled",
                "evaluator_id": str(GlobalID("LLMEvaluator", str(correctness_llm_evaluator.id))),
                "evaluation_target": "SPAN",
                "sampling_rate": 1.0,
            },
        )
    ).json()["data"]
    project_evaluator_id = int(GlobalID.from_id(created["id"]).node_id)
    response = await httpx_client.patch(
        f"v1/project_evaluators/{created['id']}", json={"enabled": False}
    )
    assert response.status_code == 200, response.text
    async with db() as session:
        # Started before these spans, with one of them queued before the disable.
        await session.merge(
            models.ProjectEvaluatorState(
                project_evaluator_id=project_evaluator_id, span_start_rowid=spans[0].id - 1
            )
        )
        session.add(
            models.EvalWorkUnit(span_rowid=spans[0].id, project_evaluator_id=project_evaluator_id)
        )

    response = await httpx_client.patch(
        f"v1/project_evaluators/{created['id']}", json={"enabled": True}
    )
    assert response.status_code == 200, response.text
    await SpanEvaluationProducer(db, catch_up_scan_interval_seconds=0)._tick()

    async with db() as session:
        work = {
            unit.span_rowid: unit.status
            for unit in await session.scalars(
                select(models.EvalWorkUnit).where(
                    models.EvalWorkUnit.project_evaluator_id == project_evaluator_id
                )
            )
        }
    assert work == {spans[0].id: "DROPPED"}


def _result_annotations(binding: dict[str, Any]) -> list[tuple[str, str]]:
    return [(item["name"], item["output_config"]["name"]) for item in binding["result_annotations"]]


async def test_result_annotations_name_each_annotation_the_binding_writes(
    httpx_client: httpx.AsyncClient, db: DbSessionFactory, sandbox_config: models.SandboxConfig
) -> None:
    project = await _project(db)

    def code_evaluator(config_names: list[str]) -> models.CodeEvaluator:
        return models.CodeEvaluator(
            name=Identifier(f"code-{token_hex(4)}"),
            description=None,
            metadata_={},
            language=sandbox_config.language,
            sandbox_config_id=sandbox_config.id,
            input_mapping=InputMapping(literal_mapping={}, path_mapping={}),
            output_configs=[_continuous_config(name) for name in config_names],
            versions=[models.CodeEvaluatorVersion(source_code="def evaluate(output): ...")],
        )

    evaluators = {
        "single": code_evaluator(["depth"]),
        "several": code_evaluator(["depth", "clarity"]),
        "decision": await _decision_evaluator(db, questions=decision_questions()[:1]),
    }
    async with db() as session:
        session.add_all(evaluators.values())
        await session.flush()
    for binding_name, evaluator in evaluators.items():
        created = await httpx_client.post(
            f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators",
            json={
                "name": binding_name,
                "evaluator_id": str(
                    GlobalID(
                        "DecisionEvaluator" if binding_name == "decision" else "CodeEvaluator",
                        str(evaluator.id),
                    )
                ),
                "evaluation_target": "SPAN",
                "sampling_rate": 1.0,
                "input_mapping": {"literal_mapping": {}, "path_mapping": {}},
            },
        )
        assert created.status_code == 201, created.text
        assert _result_annotations(created.json()["data"]) == _result_annotations(
            (
                await httpx_client.get(f"v1/project_evaluators/{created.json()['data']['id']}")
            ).json()["data"]
        )

    response = await httpx_client.get(
        f"v1/projects/{GlobalID('Project', str(project.id))}/evaluators"
    )
    assert response.status_code == 200, response.text
    assert {
        binding["name"]: _result_annotations(binding) for binding in response.json()["data"]
    } == {
        "single": [("single", "depth")],
        "several": [("several.depth", "depth"), ("several.clarity", "clarity")],
        "decision": [("decision.correct", "correct")],
    }
