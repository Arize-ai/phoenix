import io
import os
from collections.abc import Iterator
from contextlib import contextmanager, redirect_stdout
from typing import Any

import httpx
import pytest

from phoenix.client.__generated__ import v1
from phoenix.client.resources.datasets import Dataset
from phoenix.client.resources.experiments import AsyncExperiments, Experiments

_DATASET_ID = "RGF0YXNldDox"
_EXPERIMENT_ID = "RXhwZXJpbWVudDox"
_DATASET_INFO: v1.Dataset = {
    "id": _DATASET_ID,
    "name": "qa",
    "description": None,
    "metadata": {},
    "created_at": "2026-01-01T00:00:00+00:00",
    "updated_at": "2026-01-01T00:00:00+00:00",
    "example_count": 1,
}
_EXAMPLES_DATA: v1.ListDatasetExamplesData = {
    "dataset_id": _DATASET_ID,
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
# Every run already succeeded, so resuming only reports that nothing is left to do.
_COMPLETE_EXPERIMENT: v1.Experiment = {
    "id": _EXPERIMENT_ID,
    "dataset_id": _DATASET_ID,
    "dataset_version_id": "RGF0YXNldFZlcnNpb246MQ==",
    "name": "qa-experiment",
    "description": None,
    "repetitions": 1,
    "metadata": {},
    "project_name": None,
    "created_at": "2026-01-01T00:00:00+00:00",
    "updated_at": "2026-01-01T00:00:00+00:00",
    "example_count": 1,
    "successful_run_count": 1,
    "failed_run_count": 0,
    "missing_run_count": 0,
}
_NO_INCOMPLETE_EVALUATIONS: v1.GetIncompleteEvaluationsResponseBody = {
    "data": [],
    "next_cursor": None,
}


def _serve_phoenix(request: httpx.Request) -> httpx.Response:
    routes: dict[str, Any] = {
        f"/v1/datasets/{_DATASET_ID}": {"data": _DATASET_INFO},
        f"/v1/datasets/{_DATASET_ID}/examples": {"data": _EXAMPLES_DATA},
        f"/v1/experiments/{_EXPERIMENT_ID}": {"data": _COMPLETE_EXPERIMENT},
        f"/v1/experiments/{_EXPERIMENT_ID}/incomplete-evaluations": _NO_INCOMPLETE_EVALUATIONS,
    }
    if request.url.path not in routes:
        raise AssertionError(f"unexpected request: {request.method} {request.url}")
    return httpx.Response(200, json=routes[request.url.path])


def _answer(input: Any) -> str:
    return "4"


def _exact_match(output: Any) -> float:
    return 1.0 if output == "4" else 0.0


@contextmanager
def _windows_redirected_stdout(monkeypatch: pytest.MonkeyPatch) -> Iterator[io.TextIOWrapper]:
    # On Windows, a script whose output goes to a file or a CI log writes stdout as cp1252.
    # The patch is scoped so os.name is restored before pytest reports a failure.
    stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    with monkeypatch.context() as windows, redirect_stdout(stdout):
        windows.setattr(os, "name", "nt")
        yield stdout


def _read_back(stdout: io.TextIOWrapper) -> str:
    stdout.seek(0)
    return stdout.read()


def _build_experiments() -> Experiments:
    transport = httpx.MockTransport(_serve_phoenix)
    return Experiments(client=httpx.Client(base_url="http://127.0.0.1:9", transport=transport))


def _build_async_experiments() -> AsyncExperiments:
    transport = httpx.MockTransport(_serve_phoenix)
    return AsyncExperiments(
        client=httpx.AsyncClient(base_url="http://127.0.0.1:9", transport=transport)
    )


def test_dry_run_prints_to_windows_cp1252_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    experiments = _build_experiments()
    with _windows_redirected_stdout(monkeypatch) as stdout:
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
    experiments = _build_async_experiments()
    with _windows_redirected_stdout(monkeypatch) as stdout:
        await experiments.run_experiment(
            dataset=Dataset(dataset_info=_DATASET_INFO, examples_data=_EXAMPLES_DATA),
            task=_answer,
            evaluators=[_exact_match],
            dry_run=True,
        )
    printed = _read_back(stdout)
    assert "Experiment started." in printed
    assert "Evaluation started." in printed


def test_resume_prints_to_windows_cp1252_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    experiments = _build_experiments()
    with _windows_redirected_stdout(monkeypatch) as stdout:
        experiments.resume_experiment(experiment_id=_EXPERIMENT_ID, task=_answer)
        experiments.resume_evaluation(experiment_id=_EXPERIMENT_ID, evaluators=[_exact_match])
    printed = _read_back(stdout)
    assert "No incomplete runs found." in printed
    assert "No incomplete evaluations found." in printed


async def test_async_resume_prints_to_windows_cp1252_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    experiments = _build_async_experiments()
    with _windows_redirected_stdout(monkeypatch) as stdout:
        await experiments.resume_experiment(experiment_id=_EXPERIMENT_ID, task=_answer)
        await experiments.resume_evaluation(experiment_id=_EXPERIMENT_ID, evaluators=[_exact_match])
    printed = _read_back(stdout)
    assert "No incomplete runs found." in printed
    assert "No incomplete evaluations found." in printed
