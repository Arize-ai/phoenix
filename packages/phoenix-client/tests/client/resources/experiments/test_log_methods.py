"""Happy-path + contract tests for the public log_run / log_evaluation client methods."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx
import numpy as np
import pytest

from phoenix.client.resources.experiments import AsyncExperiments, Experiments, jsonify


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(base_url="http://test", transport=httpx.MockTransport(handler))


def _async_client(handler: Any) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(handler))


def test_log_run_posts_and_returns_server_id() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured["url"] = str(request.url)
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"data": {"id": "ExperimentRun:server-1"}})

    exp = Experiments(client=_client(handler))
    now = datetime.now(timezone.utc)
    run = exp.log_run(
        experiment_id="Experiment:1",
        dataset_example_id="DatasetExample:9",
        output={"answer": "42"},
        start_time=now,
        end_time=now,
        repetition_number=1,
    )
    assert run["id"] == "ExperimentRun:server-1"
    assert captured["url"].endswith("/v1/experiments/Experiment%3A1/runs")
    assert captured["body"]["dataset_example_id"] == "DatasetExample:9"
    assert captured["body"]["output"] == {"answer": "42"}


@pytest.mark.parametrize(
    "value,expected",
    [
        # tolist() returns np.longdouble itself, so it keeps the str() form
        (np.longdouble(1.5), "1.5"),
        (np.array([1.5], dtype=np.longdouble), ["1.5"]),
        # NaN and infinity are not valid JSON and keep the str() form
        (np.float32("nan"), "nan"),
        (np.array([1.0, np.inf]), "[ 1. inf]"),
    ],
)
def test_jsonify_keeps_str_for_numpy_values_without_a_json_form(value: Any, expected: Any) -> None:
    assert jsonify(value) == expected


def test_log_run_posts_numpy_output_as_json_values() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"data": {"id": "ExperimentRun:server-1"}})

    exp = Experiments(client=_client(handler))
    now = datetime.now(timezone.utc)
    exp.log_run(
        experiment_id="Experiment:1",
        dataset_example_id="DatasetExample:9",
        output={
            "label": np.int64(1),
            "score": np.float32(0.5),
            "correct": np.bool_(True),
            "labels": np.array(["cat", "dog"]),
            "embedding": np.zeros(1001),
        },
        start_time=now,
        end_time=now,
    )
    assert captured["body"]["output"] == {
        "label": 1,
        "score": 0.5,
        "correct": True,
        "labels": ["cat", "dog"],
        "embedding": [0.0] * 1001,
    }


def test_log_run_raises_on_409() -> None:
    """A successful run is immutable server-side, so a duplicate post 409s. ``log_run`` surfaces
    that as an ``HTTPStatusError`` (no placeholder run is returned); callers that expect
    duplicates catch it and decide what to do with the already-recorded run."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"detail": "already exists"})

    exp = Experiments(client=_client(handler))
    now = datetime.now(timezone.utc)
    with pytest.raises(httpx.HTTPStatusError) as exc_info:
        exp.log_run(
            experiment_id="Experiment:1",
            dataset_example_id="DatasetExample:9",
            output=None,
            start_time=now,
            end_time=now,
        )
    assert exc_info.value.response.status_code == 409


def test_log_evaluation_requires_result_or_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"id": "x"}})

    exp = Experiments(client=_client(handler))
    with pytest.raises(ValueError):
        exp.log_evaluation(experiment_run_id="ExperimentRun:1", name="pass")


def test_log_evaluation_posts_result() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"data": {"id": "Annotation:1"}})

    exp = Experiments(client=_client(handler))
    evaluation = exp.log_evaluation(
        experiment_run_id="ExperimentRun:1",
        name="pass",
        score=1.0,
        label="pass",
    )
    assert evaluation["id"] == "Annotation:1"
    assert captured["body"]["name"] == "pass"
    assert captured["body"]["result"] == {"score": 1.0, "label": "pass"}


async def test_async_log_run_matches_sync_contract() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": {"id": "ExperimentRun:async-1"}})

    exp = AsyncExperiments(client=_async_client(handler))
    now = datetime.now(timezone.utc)
    run = await exp.log_run(
        experiment_id="Experiment:1",
        dataset_example_id="DatasetExample:9",
        output={"k": "v"},
        start_time=now,
        end_time=now,
    )
    assert run["id"] == "ExperimentRun:async-1"
