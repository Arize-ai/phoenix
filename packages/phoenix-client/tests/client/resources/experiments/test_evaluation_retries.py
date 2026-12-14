# pyright: reportPrivateUsage=false
from __future__ import annotations

import asyncio
import json
from typing import Any, Optional
from unittest import mock

import httpx
import pytest

from phoenix.client.__generated__ import v1
from phoenix.client.resources.experiments import (
    AsyncExperiments,
    Experiments,
    _evaluators_by_name,
    _get_tracer,
)
from phoenix.client.resources.experiments.types import (
    Evaluator,
    ExperimentEvaluation,
    ExperimentEvaluationRun,
    ExperimentRun,
    RateLimitErrors,
)

_EXAMPLE: v1.DatasetExample = {
    "id": "RGF0YXNldEV4YW1wbGU6MQ==",
    "node_id": "RGF0YXNldEV4YW1wbGU6MQ==",
    "input": {"question": "q"},
    "output": {"answer": "a"},
    "metadata": {},
    "updated_at": "2026-12-01T00:00:00+00:00",
}
_RUN: ExperimentRun = {
    "dataset_example_id": "RGF0YXNldEV4YW1wbGU6MQ==",
    "output": "a",
    "repetition_number": 1,
    "start_time": "2026-12-01T00:00:00+00:00",
    "end_time": "2026-12-01T00:00:01+00:00",
    "id": "RXhwZXJpbWVudFJ1bjox",
    "experiment_id": "RXhwZXJpbWVudDox",
}


class _TransientError(Exception):
    pass


def _flaky_evaluator(failures: int) -> tuple[Evaluator, list[int]]:
    num_calls = [0]

    def judge(output: Any) -> float:
        num_calls[0] += 1
        if num_calls[0] <= failures:
            raise _TransientError(f"attempt {num_calls[0]}")
        return 1.0

    return _evaluators_by_name({"judge": judge})["judge"], num_calls


def _flaky_multi_output_evaluator(failures: int) -> tuple[Evaluator, list[int]]:
    num_calls = [0]

    def judge(output: Any) -> list[ExperimentEvaluation]:
        num_calls[0] += 1
        if num_calls[0] <= failures:
            raise _TransientError(f"attempt {num_calls[0]}")
        return [{"score": 1.0}, {"score": 0.5}]

    return _evaluators_by_name({"judge": judge})["judge"], num_calls


def _recording_transport(posted_bodies: list[dict[str, Any]]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        body: dict[str, Any] = json.loads(request.content.decode("utf-8"))
        posted_bodies.append(body)
        eval_id = f"eval-{len(posted_bodies)}"
        return httpx.Response(200, json={"data": {"id": eval_id}})

    return httpx.MockTransport(handler)


def _run_sync(
    *,
    evaluator: Evaluator,
    retries: int,
    dry_run: bool = True,
    rate_limit_errors: Optional[RateLimitErrors] = None,
    posted_bodies: Optional[list[dict[str, Any]]] = None,
) -> list[ExperimentEvaluationRun]:
    tracer, resource = _get_tracer()
    transport = _recording_transport(posted_bodies) if posted_bodies is not None else None
    client = httpx.Client(base_url="http://phoenix.test", transport=transport)
    experiments = Experiments(client)
    return experiments._run_evaluations(
        [(_EXAMPLE, _RUN, evaluator)],
        tracer,
        resource,
        dry_run=dry_run,
        timeout=5,
        rate_limit_errors=rate_limit_errors,
        retries=retries,
    )


def _run_async(
    *,
    evaluator: Evaluator,
    retries: int,
    dry_run: bool = True,
    rate_limit_errors: Optional[RateLimitErrors] = None,
    posted_bodies: Optional[list[dict[str, Any]]] = None,
) -> list[ExperimentEvaluationRun]:
    tracer, resource = _get_tracer()
    transport = _recording_transport(posted_bodies) if posted_bodies is not None else None
    client = httpx.AsyncClient(base_url="http://phoenix.test", transport=transport)
    experiments = AsyncExperiments(client)
    return asyncio.run(
        experiments._run_evaluations(
            [(_EXAMPLE, _RUN, evaluator)],
            tracer,
            resource,
            dry_run=dry_run,
            timeout=5,
            rate_limit_errors=rate_limit_errors,
            concurrency=1,
            retries=retries,
        )
    )


def test_a_failed_evaluation_is_retried() -> None:
    evaluator, num_calls = _flaky_evaluator(failures=1)
    eval_runs = _run_sync(evaluator=evaluator, retries=3)
    assert num_calls[0] == 2
    assert [(run.result, run.error) for run in eval_runs] == [({"score": 1.0}, None)]


def test_an_evaluation_that_keeps_failing_posts_once_and_returns_errored() -> None:
    evaluator, num_calls = _flaky_evaluator(failures=10)
    posted_bodies: list[dict[str, Any]] = []
    eval_runs = _run_sync(
        evaluator=evaluator,
        retries=2,
        dry_run=False,
        posted_bodies=posted_bodies,
    )
    assert num_calls[0] == 3
    assert [(run.id, run.result, run.error) for run in eval_runs] == [
        ("eval-1", None, "_TransientError('attempt 3')")
    ]
    assert [(body["name"], body.get("error")) for body in posted_bodies] == [
        ("judge", "_TransientError('attempt 3')")
    ]


def test_a_failed_async_evaluation_is_retried() -> None:
    evaluator, num_calls = _flaky_evaluator(failures=1)
    eval_runs = _run_async(evaluator=evaluator, retries=3)
    assert num_calls[0] == 2
    assert [(run.result, run.error) for run in eval_runs] == [({"score": 1.0}, None)]


def test_an_async_evaluation_that_keeps_failing_posts_once_and_returns_errored() -> None:
    evaluator, num_calls = _flaky_evaluator(failures=10)
    posted_bodies: list[dict[str, Any]] = []
    eval_runs = _run_async(
        evaluator=evaluator,
        retries=2,
        dry_run=False,
        posted_bodies=posted_bodies,
    )
    assert num_calls[0] == 3
    assert [(run.id, run.result, run.error) for run in eval_runs] == [
        ("eval-1", None, "_TransientError('attempt 3')")
    ]
    assert [(body["name"], body.get("error")) for body in posted_bodies] == [
        ("judge", "_TransientError('attempt 3')")
    ]


def test_multi_output_retry_does_not_post_orphan_error_row() -> None:
    sync_evaluator, sync_calls = _flaky_multi_output_evaluator(failures=1)
    sync_posts: list[dict[str, Any]] = []
    sync_runs = _run_sync(
        evaluator=sync_evaluator,
        retries=3,
        dry_run=False,
        posted_bodies=sync_posts,
    )
    assert sync_calls[0] == 2
    assert [(run.name, run.result, run.error) for run in sync_runs] == [
        ("judge-1", {"score": 1.0}, None),
        ("judge-2", {"score": 0.5}, None),
    ]
    assert [(body["name"], body.get("error")) for body in sync_posts] == [
        ("judge-1", None),
        ("judge-2", None),
    ]

    async_evaluator, async_calls = _flaky_multi_output_evaluator(failures=1)
    async_posts: list[dict[str, Any]] = []
    async_runs = _run_async(
        evaluator=async_evaluator,
        retries=3,
        dry_run=False,
        posted_bodies=async_posts,
    )
    assert async_calls[0] == 2
    assert [(run.name, run.result, run.error) for run in async_runs] == [
        ("judge-1", {"score": 1.0}, None),
        ("judge-2", {"score": 0.5}, None),
    ]
    assert [(body["name"], body.get("error")) for body in async_posts] == [
        ("judge-1", None),
        ("judge-2", None),
    ]


def test_rate_limit_errors_throttles_and_retries_evaluation() -> None:
    evaluator, num_calls = _flaky_evaluator(failures=1)
    with mock.patch("time.sleep") as mock_sleep:
        eval_runs = _run_sync(
            evaluator=evaluator,
            retries=3,
            rate_limit_errors=_TransientError,
        )
    assert num_calls[0] == 2
    assert mock_sleep.called
    assert [(run.result, run.error) for run in eval_runs] == [({"score": 1.0}, None)]


def test_rate_limit_errors_throttles_and_retries_async_evaluation() -> None:
    evaluator, num_calls = _flaky_evaluator(failures=1)

    async def instant_sleep(_delay: float) -> None:
        return None

    with mock.patch("asyncio.sleep", side_effect=instant_sleep) as mock_sleep:
        eval_runs = _run_async(
            evaluator=evaluator,
            retries=3,
            rate_limit_errors=_TransientError,
        )
    assert num_calls[0] == 2
    assert mock_sleep.called
    assert [(run.result, run.error) for run in eval_runs] == [({"score": 1.0}, None)]


def test_async_evaluation_cancellation_propagates() -> None:
    async def cancelled_judge(output: Any) -> float:
        raise asyncio.CancelledError()

    evaluator = _evaluators_by_name({"judge": cancelled_judge})["judge"]
    with pytest.raises(asyncio.CancelledError):
        _run_async(evaluator=evaluator, retries=3)
