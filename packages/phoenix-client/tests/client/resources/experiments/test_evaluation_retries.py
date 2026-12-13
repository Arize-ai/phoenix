# pyright: reportPrivateUsage=false
from __future__ import annotations

import asyncio
from typing import Any

import httpx

from phoenix.client.__generated__ import v1
from phoenix.client.resources.experiments import (
    AsyncExperiments,
    Experiments,
    _evaluators_by_name,
    _get_tracer,
)
from phoenix.client.resources.experiments.types import ExperimentRun

_EXAMPLE: v1.DatasetExample = {
    "id": "RGF0YXNldEV4YW1wbGU6MQ==",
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


def _flaky_evaluator(failures: int) -> tuple[Any, list[int]]:
    calls = [0]

    def judge(output: Any) -> float:
        calls[0] += 1
        if calls[0] <= failures:
            raise _TransientError(f"attempt {calls[0]}")
        return 1.0

    return _evaluators_by_name({"judge": judge})["judge"], calls


def _run_sync(evaluator: Any, retries: int) -> Any:
    tracer, resource = _get_tracer()
    experiments = Experiments(httpx.Client(base_url="http://phoenix.test"))
    return experiments._run_evaluations(
        [(_EXAMPLE, _RUN, evaluator)],
        tracer,
        resource,
        dry_run=True,
        timeout=5,
        rate_limit_errors=None,
        retries=retries,
    )


def _run_async(evaluator: Any, retries: int) -> Any:
    tracer, resource = _get_tracer()
    experiments = AsyncExperiments(httpx.AsyncClient(base_url="http://phoenix.test"))
    return asyncio.run(
        experiments._run_evaluations(
            [(_EXAMPLE, _RUN, evaluator)],
            tracer,
            resource,
            dry_run=True,
            timeout=5,
            rate_limit_errors=None,
            concurrency=1,
            retries=retries,
        )
    )


def test_a_failed_evaluation_is_retried() -> None:
    evaluator, calls = _flaky_evaluator(failures=1)
    eval_runs = _run_sync(evaluator, retries=3)
    assert calls[0] == 2
    assert [(run.result, run.error) for run in eval_runs] == [({"score": 1.0}, None)]


def test_an_evaluation_that_keeps_failing_is_returned_as_errored() -> None:
    evaluator, calls = _flaky_evaluator(failures=10)
    eval_runs = _run_sync(evaluator, retries=2)
    assert calls[0] == 3
    assert [(run.result, run.error) for run in eval_runs] == [
        (None, "_TransientError('attempt 3')")
    ]


def test_a_failed_async_evaluation_is_retried() -> None:
    evaluator, calls = _flaky_evaluator(failures=1)
    eval_runs = _run_async(evaluator, retries=3)
    assert calls[0] == 2
    assert [(run.result, run.error) for run in eval_runs] == [({"score": 1.0}, None)]


def test_an_async_evaluation_that_keeps_failing_is_returned_as_errored() -> None:
    evaluator, calls = _flaky_evaluator(failures=10)
    eval_runs = _run_async(evaluator, retries=2)
    assert calls[0] == 3
    assert [(run.result, run.error) for run in eval_runs] == [
        (None, "_TransientError('attempt 3')")
    ]
