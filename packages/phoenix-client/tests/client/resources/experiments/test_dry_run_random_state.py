"""Regression tests ensuring experiment dry runs do not reset global random state."""

from __future__ import annotations

import random
from typing import Any

import httpx
import pytest

from phoenix.client import AsyncClient, Client
from phoenix.client.__generated__ import v1
from phoenix.client.resources.datasets import Dataset


def _make_dataset(num_examples: int = 5) -> Dataset:
    dataset_info = v1.DatasetWithExampleCount(
        id="dataset-1",
        name="Dry Run Random State Dataset",
        description="Test dataset for dry run sampling",
        metadata={},
        created_at="2026-01-01T00:00:00+00:00",
        updated_at="2026-01-01T00:00:00+00:00",
        example_count=num_examples,
    )
    examples_data = v1.ListDatasetExamplesData(
        dataset_id="dataset-1",
        version_id="version-1",
        examples=[
            v1.DatasetExample(
                id=f"ex-{i}",
                node_id=f"ex-{i}",
                input={"idx": i},
                output={"expected": i},
                metadata={},
                updated_at="2026-01-01T00:00:00+00:00",
            )
            for i in range(num_examples)
        ],
    )
    return Dataset(dataset_info, examples_data)


def _fail_on_http(request: httpx.Request) -> httpx.Response:
    raise AssertionError(
        f"Dry run must not issue HTTP requests, got {request.method} {request.url}"
    )


@pytest.mark.parametrize(("dry_run", "expected_size"), [(2, 2), (True, 1)])
def test_sync_dry_run_does_not_reset_global_random_state(
    monkeypatch: pytest.MonkeyPatch,
    dry_run: bool | int,
    expected_size: int,
) -> None:
    dataset = _make_dataset(5)
    expected_ids = {
        ex["id"] for ex in random.Random(42).sample(list(dataset.examples), expected_size)
    }

    http_client = httpx.Client(
        base_url="http://test",
        transport=httpx.MockTransport(_fail_on_http),
    )
    client = Client(http_client=http_client)

    seed_calls: list[Any] = []
    real_seed = random.seed

    def spy_seed(*args: Any, **kwargs: Any) -> None:
        seed_calls.append((args, kwargs))
        real_seed(*args, **kwargs)

    seen_by_run: list[list[int]] = []
    post_run_values: list[float] = []

    for initial_seed in (1, 2026):
        real_seed(initial_seed)
        seen_indices: list[int] = []

        def task(input: dict[str, Any], _seen: list[int] = seen_indices) -> int:
            idx = int(input["idx"])
            _seen.append(idx)
            return idx

        monkeypatch.setattr(random, "seed", spy_seed)
        result = client.experiments.run_experiment(
            dataset=dataset,
            task=task,
            dry_run=dry_run,
            print_summary=False,
        )
        monkeypatch.undo()

        post_run_values.append(random.random())
        seen_by_run.append(seen_indices)
        assert {run["dataset_example_id"] for run in result["task_runs"]} == expected_ids

    assert seed_calls == []
    assert post_run_values[0] != post_run_values[1]
    assert {f"ex-{i}" for i in seen_by_run[0]} == expected_ids
    assert {f"ex-{i}" for i in seen_by_run[1]} == expected_ids


@pytest.mark.parametrize(("dry_run", "expected_size"), [(2, 2), (True, 1)])
async def test_async_dry_run_does_not_reset_global_random_state(
    monkeypatch: pytest.MonkeyPatch,
    dry_run: bool | int,
    expected_size: int,
) -> None:
    dataset = _make_dataset(5)
    expected_ids = {
        ex["id"] for ex in random.Random(42).sample(list(dataset.examples), expected_size)
    }

    http_client = httpx.AsyncClient(
        base_url="http://test",
        transport=httpx.MockTransport(_fail_on_http),
    )
    client = AsyncClient(http_client=http_client)

    seed_calls: list[Any] = []
    real_seed = random.seed

    def spy_seed(*args: Any, **kwargs: Any) -> None:
        seed_calls.append((args, kwargs))
        real_seed(*args, **kwargs)

    seen_by_run: list[list[int]] = []
    post_run_values: list[float] = []

    for initial_seed in (1, 2026):
        real_seed(initial_seed)
        seen_indices: list[int] = []

        async def task(input: dict[str, Any], _seen: list[int] = seen_indices) -> int:
            idx = int(input["idx"])
            _seen.append(idx)
            return idx

        monkeypatch.setattr(random, "seed", spy_seed)
        result = await client.experiments.run_experiment(
            dataset=dataset,
            task=task,
            dry_run=dry_run,
            print_summary=False,
        )
        monkeypatch.undo()

        post_run_values.append(random.random())
        seen_by_run.append(seen_indices)
        assert {run["dataset_example_id"] for run in result["task_runs"]} == expected_ids

    assert seed_calls == []
    assert post_run_values[0] != post_run_values[1]
    assert {f"ex-{i}" for i in seen_by_run[0]} == expected_ids
    assert {f"ex-{i}" for i in seen_by_run[1]} == expected_ids
