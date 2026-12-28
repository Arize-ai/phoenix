from typing import Any

import httpx

from phoenix.client.resources.experiments import AsyncExperiments, Experiments


def _annotation(**overrides: Any) -> dict[str, Any]:
    annotation: dict[str, Any] = {
        "name": "correctness",
        "annotator_kind": "LLM",
        "label": None,
        "score": None,
        "explanation": None,
        "error": None,
        "start_time": "2026-12-28T10:00:00+00:00",
        "end_time": "2026-12-28T10:00:01+00:00",
        "trace_id": None,
        "metadata": {},
    }
    annotation.update(overrides)
    return annotation


def _handler(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith("/runs"):
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "run-1",
                        "dataset_example_id": "example-1",
                        "repetition_number": 1,
                    }
                ]
            },
        )
    if request.url.path.endswith("/json"):
        return httpx.Response(
            200,
            json=[
                {
                    "example_id": "example-1",
                    "repetition_number": 1,
                    "annotations": [
                        _annotation(error="evaluator timed out"),
                        _annotation(name="fluency", label="good", score=1.0),
                        _annotation(name="empty"),
                    ],
                }
            ],
        )
    return httpx.Response(
        200,
        json={
            "data": {
                "dataset_id": "dataset-1",
                "dataset_version_id": "version-1",
                "metadata": {},
                "project_name": None,
            }
        },
    )


def _assert_evaluation_runs(evaluation_runs: list[Any]) -> None:
    runs_by_name = {run.name: run for run in evaluation_runs}
    # An annotation carrying only an error (a failed evaluation) must be
    # preserved, with no result.
    assert runs_by_name["correctness"].error == "evaluator timed out"
    assert runs_by_name["correctness"].result is None
    assert runs_by_name["fluency"].result == {
        "label": "good",
        "score": 1.0,
        "explanation": None,
    }
    # An annotation with neither result nor error stays dropped.
    assert "empty" not in runs_by_name


def test_get_experiment_preserves_error_only_annotations() -> None:
    experiments = Experiments(
        client=httpx.Client(transport=httpx.MockTransport(_handler), base_url="http://test")
    )
    experiment = experiments.get_experiment(experiment_id="experiment-1")
    _assert_evaluation_runs(experiment["evaluation_runs"])


async def test_async_get_experiment_preserves_error_only_annotations() -> None:
    experiments = AsyncExperiments(
        client=httpx.AsyncClient(transport=httpx.MockTransport(_handler), base_url="http://test")
    )
    experiment = await experiments.get_experiment(experiment_id="experiment-1")
    _assert_evaluation_runs(experiment["evaluation_runs"])
