import io
import os
from contextlib import redirect_stdout

import httpx
import pytest

from phoenix.client.resources.datasets import Dataset
from phoenix.client.resources.experiments import AsyncExperiments, Experiments


def _build_one_example_dataset() -> Dataset:
    return Dataset(
        dataset_info={
            "id": "RGF0YXNldDox",
            "name": "qa",
            "description": None,
            "metadata": {},
            "created_at": "2026-01-01T00:00:00+00:00",
            "updated_at": "2026-01-01T00:00:00+00:00",
            "example_count": 1,
        },
        examples_data={
            "dataset_id": "RGF0YXNldDox",
            "version_id": "RGF0YXNldFZlcnNpb246MQ==",
            "filtered_splits": [],
            "examples": [
                {
                    "id": "RGF0YXNldEV4YW1wbGU6MQ==",
                    "node_id": "RGF0YXNldEV4YW1wbGU6MQ==",
                    "input": {"question": "2+2"},
                    "output": {"answer": "4"},
                    "metadata": {},
                    "updated_at": "2026-01-01T00:00:00+00:00",
                }
            ],
        },
    )


def _simulate_windows_redirected_stdout(monkeypatch: pytest.MonkeyPatch) -> io.TextIOWrapper:
    # On Windows, a script whose output goes to a file or a CI log writes stdout as cp1252.
    monkeypatch.setattr(os, "name", "nt")
    return io.TextIOWrapper(io.BytesIO(), encoding="cp1252")


def test_run_experiment_dry_run_prints_to_windows_cp1252_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stdout = _simulate_windows_redirected_stdout(monkeypatch)
    experiments = Experiments(client=httpx.Client(base_url="http://127.0.0.1:9"))
    with redirect_stdout(stdout):
        experiments.run_experiment(
            dataset=_build_one_example_dataset(),
            task=lambda input: "4",
            dry_run=True,
        )
    stdout.seek(0)
    printed = stdout.read()
    assert "Experiment started." in printed
    assert "Task runs completed." in printed


async def test_async_run_experiment_dry_run_prints_to_windows_cp1252_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stdout = _simulate_windows_redirected_stdout(monkeypatch)
    experiments = AsyncExperiments(client=httpx.AsyncClient(base_url="http://127.0.0.1:9"))
    with redirect_stdout(stdout):
        await experiments.run_experiment(
            dataset=_build_one_example_dataset(),
            task=lambda input: "4",
            dry_run=True,
        )
    stdout.seek(0)
    printed = stdout.read()
    assert "Experiment started." in printed
    assert "Task runs completed." in printed
