"""Experiments store each dataset binding's results under the binding's own name."""

from datetime import datetime, timezone
from typing import Any, cast
from unittest.mock import MagicMock

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import select
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.server.api.input_types.GenerativeCredentialInput import GenerativeCredentialInput
from phoenix.server.daemons.experiment_runner import (
    EvalWorkItem,
    ExperimentRunner,
    RunningExperiment,
)
from phoenix.server.types import DbSessionFactory
from phoenix.tracers import Tracer
from tests.unit.server.daemons.test_experiment_runner import _make_running_experiment

# Both bindings inherit the built-in evaluator's single output config, named "contains".
_INHERITED_CONFIG_NAME = "contains"
_WORDS_BY_BINDING = {"check-a": "done", "check-b": "missing"}


def _make_tracer() -> Tracer:
    return Tracer(span_cost_calculator=cast(Any, MagicMock()))


async def _bind_contains_twice(
    *, db: DbSessionFactory, httpx_client: httpx.AsyncClient
) -> list[int]:
    """Binds the built-in `contains` evaluator twice to dataset 1, without output configs."""
    async with db() as session:
        builtin_evaluator_id = await session.scalar(
            select(models.BuiltinEvaluator.id).where(models.BuiltinEvaluator.key == "contains")
        )
    assert builtin_evaluator_id is not None
    binding_ids = []
    for binding_name, words in _WORDS_BY_BINDING.items():
        response = await httpx_client.post(
            f"v1/datasets/{GlobalID('Dataset', '1')}/evaluators",
            json={
                "name": binding_name,
                "evaluator_id": str(GlobalID("BuiltInEvaluator", str(builtin_evaluator_id))),
                "input_mapping": {
                    "literal_mapping": {"words": words, "text": "done"},
                    "path_mapping": {},
                },
            },
        )
        assert response.status_code == 201, response.text
        binding_ids.append(int(GlobalID.from_id(response.json()["data"]["id"]).node_id))
    return binding_ids


async def _create_experiment_with_run(
    *, db: DbSessionFactory, binding_ids: list[int], recorded_names: list[str]
) -> tuple[int, int]:
    """Creates an eval-only experiment with one finished run and the given annotations,
    each recorded without a trace."""
    now = datetime.now(timezone.utc)
    async with db() as session:
        experiment = models.Experiment(
            dataset_id=1, dataset_version_id=1, name="names", repetitions=1, metadata_={}
        )
        session.add(experiment)
        await session.flush()
        session.add(models.ExperimentEvalOnlyConfig(id=experiment.id))
        for binding_id in binding_ids:
            session.add(
                models.ExperimentDatasetEvaluator(
                    experiment_id=experiment.id, dataset_evaluator_id=binding_id
                )
            )
        session.add(
            models.ExperimentDatasetExample(
                experiment_id=experiment.id, dataset_example_id=1, dataset_example_revision_id=1
            )
        )
        run = models.ExperimentRun(
            experiment_id=experiment.id,
            dataset_example_id=1,
            repetition_number=1,
            output={"task_output": "done"},
            start_time=now,
            end_time=now,
        )
        session.add(run)
        await session.flush()
        for annotation_name in recorded_names:
            session.add(
                models.ExperimentRunAnnotation(
                    experiment_run_id=run.id,
                    name=annotation_name,
                    annotator_kind="CODE",
                    label="true",
                    score=1.0,
                    explanation=None,
                    trace_id=None,
                    error=None,
                    metadata_={},
                    start_time=now,
                    end_time=now,
                )
            )
        return experiment.id, run.id


async def _resume(*, db: DbSessionFactory, experiment_id: int) -> RunningExperiment:
    """Loads the experiment the way the runner does on resume and queues its missing results."""
    runner = ExperimentRunner(
        db,
        decrypt=lambda value: value,
        tracer_factory=_make_tracer,
        sandbox_session_manager=cast(Any, MagicMock(replica_id="replica-1")),
        sandbox_runtime=cast(Any, MagicMock()),
    )
    async with db() as session:
        _, _, specs, _, _ = await runner._load_experiment_config(
            session,
            experiment_id,
            credentials=[
                GenerativeCredentialInput(env_var_name="TYPESAFE_API_KEY", value=SecretStr("test"))
            ],
        )
    assert {spec.name: spec.annotation_names for spec in specs} == {
        "check-a": ["check-a"],
        "check-b": ["check-b"],
    }
    running = _make_running_experiment(experiment_id, evaluator_run_specs=specs)
    running._db = db
    running._tracer_factory = _make_tracer
    running._task_db_exhausted = True
    running._eval_db_exhausted = False
    await running._ensure_eval_buffer()
    return running


async def test_bindings_sharing_an_output_config_name_store_separate_results(
    db: DbSessionFactory,
    httpx_client: httpx.AsyncClient,
    empty_dataset: None,
    synced_builtin_evaluators: None,
) -> None:
    """A row under the shared config name, written before results were named after their
    binding and recorded without a trace, cannot show which binding wrote it. Resume
    evaluates both bindings again under their own names and leaves the old row in place."""
    binding_ids = await _bind_contains_twice(db=db, httpx_client=httpx_client)
    experiment_id, run_id = await _create_experiment_with_run(
        db=db, binding_ids=binding_ids, recorded_names=[_INHERITED_CONFIG_NAME]
    )

    running = await _resume(db=db, experiment_id=experiment_id)
    work_items = [item for item in running._eval_queue if isinstance(item, EvalWorkItem)]
    assert sorted(item.annotation_names[0] for item in work_items) == ["check-a", "check-b"]
    for work_item in work_items:
        await work_item.execute()

    async with db() as session:
        annotations = (
            await session.scalars(
                select(models.ExperimentRunAnnotation).where(
                    models.ExperimentRunAnnotation.experiment_run_id == run_id
                )
            )
        ).all()
    assert {annotation.name: annotation.label for annotation in annotations} == {
        "check-a": "true",
        "check-b": "false",
        _INHERITED_CONFIG_NAME: "true",
    }


@pytest.mark.parametrize(
    "recorded_names, queued_names",
    [
        pytest.param([], ["check-a", "check-b"], id="nothing-recorded"),
        pytest.param(["check-a", "check-b"], [], id="both-recorded-under-their-binding"),
        pytest.param(["check-a"], ["check-b"], id="one-recorded-under-its-binding"),
        pytest.param(
            [_INHERITED_CONFIG_NAME, "check-a"], ["check-b"], id="old-name-is-not-a-result"
        ),
    ],
)
async def test_resume_queues_bindings_without_a_result_under_their_name(
    db: DbSessionFactory,
    httpx_client: httpx.AsyncClient,
    empty_dataset: None,
    synced_builtin_evaluators: None,
    recorded_names: list[str],
    queued_names: list[str],
) -> None:
    binding_ids = await _bind_contains_twice(db=db, httpx_client=httpx_client)
    experiment_id, _ = await _create_experiment_with_run(
        db=db, binding_ids=binding_ids, recorded_names=recorded_names
    )

    running = await _resume(db=db, experiment_id=experiment_id)

    work_items = [item for item in running._eval_queue if isinstance(item, EvalWorkItem)]
    assert sorted(item.annotation_names[0] for item in work_items) == queued_names
