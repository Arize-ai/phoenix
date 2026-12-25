import random
import re
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from typing import Any

import httpx
import pytest

from phoenix.client.__generated__ import v1
from phoenix.client.resources.datasets import Dataset
from phoenix.client.resources.experiments import AsyncExperiments, Experiments
from phoenix.client.resources.experiments.types import ExperimentEvaluationRun

_DATASET_ID = "RGF0YXNldDox"
_NUM_EXAMPLES = 10
_SAMPLE_SIZE = 3
# Selected by the pre-fix code (random.seed(42) + random.sample) over example-0..example-9;
# the fix must keep picking the same examples.
_EXPECTED_SAMPLED_QUESTIONS = ["0", "1", "4"]
_DATASET_INFO: v1.Dataset = {
    "id": _DATASET_ID,
    "name": "qa",
    "description": None,
    "metadata": {},
    "created_at": "2026-01-01T00:00:00+00:00",
    "updated_at": "2026-01-01T00:00:00+00:00",
    "example_count": _NUM_EXAMPLES,
}
_EXAMPLES_DATA: v1.ListDatasetExamplesData = {
    "dataset_id": _DATASET_ID,
    "version_id": "RGF0YXNldFZlcnNpb246MQ==",
    "filtered_splits": [],
    "examples": [
        {
            "id": f"example-{index}",
            "node_id": f"example-{index}",
            "input": {"question": str(index)},
            "output": {"answer": str(index)},
            "metadata": {},
            "updated_at": "2026-01-01T00:00:00+00:00",
        }
        for index in range(_NUM_EXAMPLES)
    ],
}


@pytest.fixture(autouse=True)
def _preserve_random_state() -> Iterator[None]:
    state = random.getstate()
    yield
    random.setstate(state)


def _no_requests(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"dry run made an HTTP request: {request.method} {request.url}")


def _dataset() -> Dataset:
    return Dataset(dataset_info=_DATASET_INFO, examples_data=_EXAMPLES_DATA)


def _task(seen_inputs: list[str]) -> Callable[[Any], str]:
    def task(input: Any) -> str:
        question = str(input["question"])
        seen_inputs.append(question)
        return question

    return task


def test_dry_run_preserves_caller_random_state() -> None:
    seen_inputs: list[str] = []
    with httpx.Client(
        base_url="http://127.0.0.1:9", transport=httpx.MockTransport(_no_requests)
    ) as http_client:
        experiments = Experiments(client=http_client)
        random.seed(1234)
        state_before = random.getstate()
        result = experiments.run_experiment(
            dataset=_dataset(),
            task=_task(seen_inputs),
            dry_run=_SAMPLE_SIZE,
        )
    assert random.getstate() == state_before
    # Tasks execute in dataset order, not sample order.
    assert seen_inputs == _EXPECTED_SAMPLED_QUESTIONS
    assert all(re.fullmatch(r"temp-\d{4}", run["id"]) for run in result["task_runs"])


async def test_async_dry_run_preserves_caller_random_state() -> None:
    seen_inputs: list[str] = []
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:9", transport=httpx.MockTransport(_no_requests)
    ) as http_client:
        experiments = AsyncExperiments(client=http_client)
        random.seed(1234)
        state_before = random.getstate()
        result = await experiments.run_experiment(
            dataset=_dataset(),
            task=_task(seen_inputs),
            dry_run=_SAMPLE_SIZE,
        )
    assert random.getstate() == state_before
    # Async task execution order is not guaranteed; compare as a set.
    assert sorted(seen_inputs) == sorted(_EXPECTED_SAMPLED_QUESTIONS)
    assert all(re.fullmatch(r"temp-\d{4}", run["id"]) for run in result["task_runs"])


def test_dry_run_id_preserves_caller_random_state() -> None:
    random.seed(1234)
    state_before = random.getstate()
    run = ExperimentEvaluationRun(
        experiment_run_id="run-1",
        start_time=datetime.now(timezone.utc),
        end_time=datetime.now(timezone.utc),
        name="evaluator",
        annotator_kind="CODE",
        error="dry run",
    )
    assert run.id.startswith("DRY_RUN_")
    assert random.getstate() == state_before
