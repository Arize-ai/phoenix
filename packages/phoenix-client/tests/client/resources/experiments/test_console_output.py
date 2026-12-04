import io
import os
from contextlib import redirect_stdout
from typing import Any

import httpx
import pytest

from phoenix.client.__generated__ import v1
from phoenix.client.resources.datasets import Dataset
from phoenix.client.resources.experiments import AsyncExperiments, Experiments

_DATASET_INFO: v1.Dataset = {
    "id": "RGF0YXNldDox",
    "name": "qa",
    "description": None,
    "metadata": {},
    "created_at": "2026-01-01T00:00:00+00:00",
    "updated_at": "2026-01-01T00:00:00+00:00",
    "example_count": 1,
}
_EXAMPLES_DATA: v1.ListDatasetExamplesData = {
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
}


def _serve_dataset(request: httpx.Request) -> httpx.Response:
    # A dry run with evaluators reads the dataset back; nothing else may reach the server.
    if request.url.path == "/v1/datasets/RGF0YXNldDox":
        return httpx.Response(200, json={"data": _DATASET_INFO})
    if request.url.path == "/v1/datasets/RGF0YXNldDox/examples":
        return httpx.Response(200, json={"data": _EXAMPLES_DATA})
    raise AssertionError(f"unexpected request: {request.method} {request.url}")


def _answer(input: Any) -> str:
    return "4"


def _exact_match(output: Any) -> float:
    return 1.0 if output == "4" else 0.0


def _new_cp1252_stdout() -> io.TextIOWrapper:
    # On Windows, a script whose output goes to a file or a CI log writes stdout as cp1252.
    return io.TextIOWrapper(io.BytesIO(), encoding="cp1252")


def _read_back(stdout: io.TextIOWrapper) -> str:
    stdout.seek(0)
    return stdout.read()


def test_dry_run_prints_to_windows_cp1252_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    experiments = Experiments(
        client=httpx.Client(
            base_url="http://127.0.0.1:9", transport=httpx.MockTransport(_serve_dataset)
        )
    )
    stdout = _new_cp1252_stdout()
    # Scoped so os.name is restored before pytest reports a failure.
    with monkeypatch.context() as windows, redirect_stdout(stdout):
        windows.setattr(os, "name", "nt")
        experiments.run_experiment(
            dataset=Dataset(dataset_info=_DATASET_INFO, examples_data=_EXAMPLES_DATA),
            task=_answer,
            evaluators=[_exact_match],
            dry_run=True,
        )
    printed = _read_back(stdout)
    assert "Experiment started." in printed
    assert "Evaluation started." in printed


async def test_async_dry_run_prints_to_windows_cp1252_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    experiments = AsyncExperiments(
        client=httpx.AsyncClient(
            base_url="http://127.0.0.1:9", transport=httpx.MockTransport(_serve_dataset)
        )
    )
    stdout = _new_cp1252_stdout()
    # Scoped so os.name is restored before pytest reports a failure.
    with monkeypatch.context() as windows, redirect_stdout(stdout):
        windows.setattr(os, "name", "nt")
        await experiments.run_experiment(
            dataset=Dataset(dataset_info=_DATASET_INFO, examples_data=_EXAMPLES_DATA),
            task=_answer,
            evaluators=[_exact_match],
            dry_run=True,
        )
    printed = _read_back(stdout)
    assert "Experiment started." in printed
    assert "Evaluation started." in printed
