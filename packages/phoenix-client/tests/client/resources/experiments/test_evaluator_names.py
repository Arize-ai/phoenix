# pyright: reportPrivateUsage=false
from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Optional, Union

import httpx
import opentelemetry.sdk.trace as trace_sdk
import pytest
from openinference.instrumentation import OITracer, TraceConfig
from opentelemetry.sdk.resources import Resource  # type: ignore[attr-defined, unused-ignore]
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from phoenix.client.__generated__ import v1
from phoenix.client.resources.datasets import Dataset
from phoenix.client.resources.experiments import (
    AsyncExperiments,
    Experiments,
    _evaluators_by_name,
)
from phoenix.client.resources.experiments.evaluators import create_evaluator
from phoenix.client.resources.experiments.types import (
    AnnotatorKind,
    BaseEvaluator,
    EvaluationResult,
    RanExperiment,
    ScoreResult,
)

_DATASET_ID = "RGF0YXNldDox"
_EXPERIMENT_ID = "RXhwZXJpbWVudDox"
_EXAMPLE_ID = "RGF0YXNldEV4YW1wbGU6MQ=="
_RUN_ID = "RXhwZXJpbWVudFJ1bjox"

_DATASET_INFO: v1.Dataset = {
    "id": _DATASET_ID,
    "name": "evaluator-names-demo",
    "description": None,
    "metadata": {},
    "created_at": "2026-01-01T00:00:00+00:00",
    "updated_at": "2026-01-01T00:00:00+00:00",
    "example_count": 1,
}
_EXAMPLE: v1.DatasetExample = {
    "id": _EXAMPLE_ID,
    "node_id": _EXAMPLE_ID,
    "input": {"question": "Say hello"},
    "output": {"answer": "hello"},
    "metadata": {},
    "updated_at": "2026-01-01T00:00:00+00:00",
}
_EXAMPLES_DATA: v1.ListDatasetExamplesData = {
    "dataset_id": _DATASET_ID,
    "version_id": "RGF0YXNldFZlcnNpb246MQ==",
    "filtered_splits": [],
    "examples": [_EXAMPLE],
}
_EXPERIMENT: v1.Experiment = {
    "id": _EXPERIMENT_ID,
    "dataset_id": _DATASET_ID,
    "dataset_version_id": "RGF0YXNldFZlcnNpb246MQ==",
    "name": "demo-experiment",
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
_EXPERIMENT_RUN: v1.ExperimentRun = {
    "id": _RUN_ID,
    "experiment_id": _EXPERIMENT_ID,
    "dataset_example_id": _EXAMPLE_ID,
    "output": "hello",
    "repetition_number": 1,
    "start_time": "2026-01-01T00:00:00+00:00",
    "end_time": "2026-01-01T00:00:01+00:00",
}


@dataclass
class _FakeScore:
    name: Optional[str]
    score: Optional[Union[float, int]]
    label: Optional[str] = None
    explanation: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    source: str = "heuristic"
    direction: str = "maximize"


class _RegexEvalsEvaluator:
    """Minimal EvalsEvaluator double mirroring phoenix.evals.metrics.MatchesRegex."""

    input_schema: Any = None
    direction: str = "maximize"
    source: str = "heuristic"

    def __init__(self, pattern: str, *, name: str = "matches_regex") -> None:
        self._pattern = re.compile(pattern)
        self.name = name

    def evaluate(self, input: dict[str, Any]) -> list[_FakeScore]:
        output = str(input["output"])
        matched = bool(self._pattern.search(output))
        return [_FakeScore(name=self.name, score=1.0 if matched else 0.0)]

    async def async_evaluate(self, input: dict[str, Any]) -> list[_FakeScore]:
        return self.evaluate(input)


@dataclass
class _StaticEvalsEvaluator:
    name: str
    source: str
    scores: ScoreResult
    direction: str = "maximize"
    input_schema: Any = None

    def evaluate(self, input: dict[str, Any]) -> ScoreResult:
        return self.scores

    async def async_evaluate(self, input: dict[str, Any]) -> ScoreResult:
        return self.scores


class _NamedBaseEvaluator(BaseEvaluator):
    def __init__(self, *, score: float, kind: AnnotatorKind = AnnotatorKind.CODE) -> None:
        self._name = "shared_base"
        self._kind = kind
        self._score = score

    def evaluate(self, **kwargs: Any) -> EvaluationResult:
        return {"score": self._score}


class _ProtocolEvaluator:
    def __init__(self, *, name: str, kind: str, score: float) -> None:
        self._name = name
        self._kind = kind
        self._score = score

    @property
    def name(self) -> str:
        return self._name

    @property
    def kind(self) -> str:
        return self._kind

    def evaluate(self, **kwargs: Any) -> EvaluationResult:
        return {"score": self._score, "name": self._name}

    async def async_evaluate(self, **kwargs: Any) -> EvaluationResult:
        return self.evaluate(**kwargs)


def _hello_task(input: Any) -> str:
    return "hello"


def _dataset() -> Dataset:
    return Dataset(dataset_info=_DATASET_INFO, examples_data=_EXAMPLES_DATA)


def _ran_experiment() -> RanExperiment:
    return {
        "experiment_id": _EXPERIMENT_ID,
        "dataset_id": _DATASET_ID,
        "dataset_version_id": "RGF0YXNldFZlcnNpb246MQ==",
        "task_runs": [_EXPERIMENT_RUN],
        "evaluation_runs": [],
        "experiment_metadata": {},
        "project_name": None,
    }


@pytest.fixture(autouse=True)
def _in_memory_tracer(monkeypatch: pytest.MonkeyPatch) -> Iterator[InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    provider = trace_sdk.TracerProvider(resource=Resource({}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = OITracer(provider.get_tracer(__name__), config=TraceConfig())
    resource = Resource({})

    def _fake_get_tracer(*_args: Any, **_kwargs: Any) -> tuple[OITracer, Resource]:
        return tracer, resource

    monkeypatch.setattr(
        "phoenix.client.resources.experiments._get_tracer",
        _fake_get_tracer,
    )
    yield exporter
    exporter.clear()


def _mock_transport(
    posted_evaluations: list[dict[str, Any]],
    *,
    incomplete_evaluation_names: Optional[list[str]] = None,
    captured_incomplete_queries: Optional[list[list[str]]] = None,
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "POST" and path == f"/v1/datasets/{_DATASET_ID}/experiments":
            return httpx.Response(200, json={"data": _EXPERIMENT})
        if request.method == "POST" and path == f"/v1/experiments/{_EXPERIMENT_ID}/runs":
            return httpx.Response(200, json={"data": {"id": _RUN_ID}})
        if request.method == "GET" and path == f"/v1/experiments/{_EXPERIMENT_ID}/runs":
            return httpx.Response(200, json={"data": [_EXPERIMENT_RUN], "next_cursor": None})
        if request.method == "GET" and path == f"/v1/experiments/{_EXPERIMENT_ID}":
            return httpx.Response(200, json={"data": _EXPERIMENT})
        if request.method == "GET" and path == f"/v1/datasets/{_DATASET_ID}":
            return httpx.Response(200, json={"data": _DATASET_INFO})
        if request.method == "GET" and path == f"/v1/datasets/{_DATASET_ID}/examples":
            return httpx.Response(200, json={"data": _EXAMPLES_DATA})
        if request.method == "POST" and path == "/v1/experiment_evaluations":
            body = json.loads(request.content)
            posted_evaluations.append(body)
            return httpx.Response(
                200,
                json={"data": {"id": f"ExperimentEvaluation:{len(posted_evaluations)}"}},
            )
        if (
            request.method == "GET"
            and path == f"/v1/experiments/{_EXPERIMENT_ID}/incomplete-evaluations"
        ):
            if captured_incomplete_queries is not None:
                captured_incomplete_queries.append(request.url.params.get_list("evaluation_name"))
            incomplete_items: list[dict[str, Any]] = []
            if incomplete_evaluation_names:
                incomplete_items.append(
                    {
                        "experiment_run": _EXPERIMENT_RUN,
                        "dataset_example": _EXAMPLE,
                        "evaluation_names": incomplete_evaluation_names,
                    }
                )
            return httpx.Response(200, json={"data": incomplete_items, "next_cursor": None})
        raise AssertionError(f"unexpected request: {request.method} {request.url}")

    return httpx.MockTransport(handler)


def test_evaluators_by_name_uses_dict_keys_for_evals_evaluators() -> None:
    has_digit = _RegexEvalsEvaluator(r"\d")
    has_letter = _RegexEvalsEvaluator(r"[a-z]")

    resolved = _evaluators_by_name({"has_digit": has_digit, "has_letter": has_letter})

    assert list(resolved.keys()) == ["has_digit", "has_letter"]
    assert resolved["has_digit"].name == "has_digit"
    assert resolved["has_letter"].name == "has_letter"
    assert resolved["has_digit"].evaluate(output="hello") == {"score": 0.0, "name": "has_digit"}
    assert resolved["has_letter"].evaluate(output="hello") == {"score": 1.0, "name": "has_letter"}
    # Underlying evaluator objects are not mutated.
    assert has_digit.name == "matches_regex"
    assert has_letter.name == "matches_regex"


def test_create_evaluator_name_overrides_evals_evaluator_and_preserves_kind() -> None:
    llm_eval = _StaticEvalsEvaluator(
        name="sentiment",
        source="llm",
        scores=_FakeScore(name="sentiment", score=1.0, label="positive", source="llm"),
    )
    decision_eval = _StaticEvalsEvaluator(
        name="sentiment",
        source="decision",
        scores=_FakeScore(name="sentiment", score=0.0, label="negative", source="decision"),
    )

    renamed_llm = create_evaluator(name="custom_llm")(llm_eval)
    renamed_decision = create_evaluator(name="custom_decision")(decision_eval)

    assert renamed_llm.name == "custom_llm"
    assert renamed_llm.kind == "LLM"
    assert renamed_llm.evaluate(output="great") == {
        "score": 1.0,
        "label": "positive",
        "name": "custom_llm",
    }
    assert renamed_decision.name == "custom_decision"
    assert renamed_decision.kind == "DECISION"
    assert renamed_decision.evaluate(output="bad") == {
        "score": 0.0,
        "label": "negative",
        "name": "custom_decision",
    }


def test_evaluators_by_name_uses_dict_keys_for_decorated_sync_evaluators() -> None:
    @create_evaluator(kind="LLM", name="shared")
    def check_digit(output: str) -> float:
        return 1.0 if any(char.isdigit() for char in output) else 0.0

    @create_evaluator(kind="CODE", name="shared")
    def check_letter(output: str) -> float:
        return 1.0 if any(char.isalpha() for char in output) else 0.0

    resolved = _evaluators_by_name({"has_digit": check_digit, "has_letter": check_letter})

    assert list(resolved.keys()) == ["has_digit", "has_letter"]
    assert resolved["has_digit"].name == "has_digit"
    assert resolved["has_digit"].kind == "LLM"
    assert resolved["has_digit"].evaluate(output="hello") == {"score": 0.0}
    assert resolved["has_letter"].name == "has_letter"
    assert resolved["has_letter"].kind == "CODE"
    assert resolved["has_letter"].evaluate(output="hello") == {"score": 1.0}
    assert check_digit.name == "shared"
    assert check_letter.name == "shared"


async def test_evaluators_by_name_uses_dict_keys_for_decorated_async_evaluators() -> None:
    @create_evaluator(kind="LLM", name="shared")
    async def async_check_digit(output: str) -> float:
        return 1.0 if any(char.isdigit() for char in output) else 0.0

    @create_evaluator(kind="CODE", name="shared")
    async def async_check_letter(output: str) -> float:
        return 1.0 if any(char.isalpha() for char in output) else 0.0

    resolved = _evaluators_by_name(
        {"has_digit": async_check_digit, "has_letter": async_check_letter}
    )

    assert list(resolved.keys()) == ["has_digit", "has_letter"]
    assert resolved["has_digit"].kind == "LLM"
    assert await resolved["has_digit"].async_evaluate(output="hello") == {"score": 0.0}
    assert await resolved["has_letter"].async_evaluate(output="hello") == {"score": 1.0}
    with pytest.raises(NotImplementedError):
        resolved["has_digit"].evaluate(output="hello")


def test_evaluators_by_name_uses_dict_keys_for_base_and_protocol_evaluators() -> None:
    first_base = _NamedBaseEvaluator(score=0.0, kind=AnnotatorKind.LLM)
    second_base = _NamedBaseEvaluator(score=1.0, kind=AnnotatorKind.DECISION)
    first_proto = _ProtocolEvaluator(name="proto", kind="LLM", score=0.25)
    second_proto = _ProtocolEvaluator(name="proto", kind="CODE", score=0.75)

    resolved = _evaluators_by_name(
        {
            "base_a": first_base,
            "base_b": second_base,
            "proto_a": first_proto,
            "proto_b": second_proto,
        }
    )

    assert list(resolved.keys()) == ["base_a", "base_b", "proto_a", "proto_b"]
    assert resolved["base_a"].kind == "LLM"
    assert resolved["base_b"].kind == "DECISION"
    assert resolved["proto_a"].kind == "LLM"
    assert resolved["proto_a"].evaluate(output="hello") == {"score": 0.25, "name": "proto_a"}
    assert resolved["proto_b"].evaluate(output="hello") == {"score": 0.75, "name": "proto_b"}
    assert first_base.name == "shared_base"
    assert first_proto.name == "proto"


def test_renaming_already_wrapped_evals_evaluator_overrides_single_score_name() -> None:
    wrapped_once = create_evaluator()(_RegexEvalsEvaluator(r"\d"))

    renamed = create_evaluator(name="has_digit")(wrapped_once)

    assert renamed.name == "has_digit"
    assert renamed.evaluate(output="hello") == {"score": 0.0, "name": "has_digit"}
    assert wrapped_once.name == "matches_regex"
    assert wrapped_once.evaluate(output="hello") == {"score": 0.0, "name": "matches_regex"}


async def test_multi_score_evals_evaluator_in_dict_preserves_individual_score_names() -> None:
    macro_prf = _StaticEvalsEvaluator(
        name="precision_recall_fscore",
        source="heuristic",
        scores=[
            _FakeScore(name="precision", score=0.5),
            _FakeScore(name="recall", score=0.25),
            _FakeScore(name="f1", score=0.33),
        ],
    )
    micro_prf = _StaticEvalsEvaluator(
        name="precision_recall_fscore",
        source="heuristic",
        scores=[
            _FakeScore(name="precision_micro", score=0.8),
            _FakeScore(name="recall_micro", score=0.7),
            _FakeScore(name="f1_micro", score=0.75),
        ],
    )

    resolved = _evaluators_by_name({"prf_macro": macro_prf, "prf_micro": micro_prf})

    assert list(resolved.keys()) == ["prf_macro", "prf_micro"]
    assert resolved["prf_macro"].evaluate(output="x") == [
        {"score": 0.5, "name": "precision"},
        {"score": 0.25, "name": "recall"},
        {"score": 0.33, "name": "f1"},
    ]
    assert await resolved["prf_micro"].async_evaluate(output="x") == [
        {"score": 0.8, "name": "precision_micro"},
        {"score": 0.7, "name": "recall_micro"},
        {"score": 0.75, "name": "f1_micro"},
    ]


def test_sync_run_experiment_uses_dict_keys_for_evals_evaluators(
    _in_memory_tracer: InMemorySpanExporter,
) -> None:
    posted_evaluations: list[dict[str, Any]] = []
    experiments = Experiments(
        client=httpx.Client(
            base_url="http://127.0.0.1:9",
            transport=_mock_transport(posted_evaluations),
        )
    )

    ran_experiment = experiments.run_experiment(
        dataset=_dataset(),
        task=_hello_task,
        evaluators={
            "has_digit": _RegexEvalsEvaluator(r"\d"),
            "has_letter": _RegexEvalsEvaluator(r"[a-z]"),
        },
        print_summary=False,
    )

    returned_scores = {
        eval_run.name: eval_run.result.get("score")
        for eval_run in ran_experiment["evaluation_runs"]
        if isinstance(eval_run.result, dict)
    }
    posted_scores = {body["name"]: body["result"]["score"] for body in posted_evaluations}
    eval_span_names = [
        span.name
        for span in _in_memory_tracer.get_finished_spans()
        if span.name.startswith("Evaluation:")
    ]

    assert returned_scores == {"has_digit": 0.0, "has_letter": 1.0}
    assert posted_scores == {"has_digit": 0.0, "has_letter": 1.0}
    assert eval_span_names == ["Evaluation: has_digit", "Evaluation: has_letter"]


async def test_async_run_experiment_uses_dict_keys_for_evals_evaluators() -> None:
    posted_evaluations: list[dict[str, Any]] = []
    experiments = AsyncExperiments(
        client=httpx.AsyncClient(
            base_url="http://127.0.0.1:9",
            transport=_mock_transport(posted_evaluations),
        )
    )

    ran_experiment = await experiments.run_experiment(
        dataset=_dataset(),
        task=_hello_task,
        evaluators={
            "has_digit": _RegexEvalsEvaluator(r"\d"),
            "has_letter": _RegexEvalsEvaluator(r"[a-z]"),
        },
        print_summary=False,
    )

    returned_scores = {
        eval_run.name: eval_run.result.get("score")
        for eval_run in ran_experiment["evaluation_runs"]
        if isinstance(eval_run.result, dict)
    }
    posted_scores = {body["name"]: body["result"]["score"] for body in posted_evaluations}

    assert returned_scores == {"has_digit": 0.0, "has_letter": 1.0}
    assert posted_scores == {"has_digit": 0.0, "has_letter": 1.0}


def test_sync_evaluate_experiment_uses_dict_keys_for_decorated_and_evals_evaluators() -> None:
    posted_evaluations: list[dict[str, Any]] = []
    experiments = Experiments(
        client=httpx.Client(
            base_url="http://127.0.0.1:9",
            transport=_mock_transport(posted_evaluations),
        )
    )

    @create_evaluator(name="shared_name")
    def is_long(output: str) -> float:
        return 1.0 if len(output) > 10 else 0.0

    @create_evaluator(name="shared_name")
    def is_nonempty(output: str) -> float:
        return 1.0 if len(output) > 0 else 0.0

    evaluated = experiments.evaluate_experiment(
        experiment=_ran_experiment(),
        evaluators={
            "has_digit": _RegexEvalsEvaluator(r"\d"),
            "has_letter": _RegexEvalsEvaluator(r"[a-z]"),
            "is_long": is_long,
            "is_nonempty": is_nonempty,
        },
        print_summary=False,
    )

    returned_scores = {
        eval_run.name: eval_run.result.get("score")
        for eval_run in evaluated["evaluation_runs"]
        if isinstance(eval_run.result, dict)
    }
    posted_scores = {body["name"]: body["result"]["score"] for body in posted_evaluations}

    expected = {"has_digit": 0.0, "has_letter": 1.0, "is_long": 0.0, "is_nonempty": 1.0}
    assert returned_scores == expected
    assert posted_scores == expected


async def test_async_evaluate_experiment_uses_dict_keys_for_decorated_and_evals_evaluators() -> (
    None
):
    posted_evaluations: list[dict[str, Any]] = []
    experiments = AsyncExperiments(
        client=httpx.AsyncClient(
            base_url="http://127.0.0.1:9",
            transport=_mock_transport(posted_evaluations),
        )
    )

    @create_evaluator(name="shared_name")
    async def is_long(output: str) -> float:
        return 1.0 if len(output) > 10 else 0.0

    @create_evaluator(name="shared_name")
    async def is_nonempty(output: str) -> float:
        return 1.0 if len(output) > 0 else 0.0

    evaluated = await experiments.evaluate_experiment(
        experiment=_ran_experiment(),
        evaluators={
            "has_digit": _RegexEvalsEvaluator(r"\d"),
            "has_letter": _RegexEvalsEvaluator(r"[a-z]"),
            "is_long": is_long,
            "is_nonempty": is_nonempty,
        },
        print_summary=False,
    )

    returned_scores = {
        eval_run.name: eval_run.result.get("score")
        for eval_run in evaluated["evaluation_runs"]
        if isinstance(eval_run.result, dict)
    }
    posted_scores = {body["name"]: body["result"]["score"] for body in posted_evaluations}

    expected = {"has_digit": 0.0, "has_letter": 1.0, "is_long": 0.0, "is_nonempty": 1.0}
    assert returned_scores == expected
    assert posted_scores == expected


def test_sync_resume_evaluation_matches_and_submits_dict_keys() -> None:
    posted_evaluations: list[dict[str, Any]] = []
    captured_queries: list[list[str]] = []
    experiments = Experiments(
        client=httpx.Client(
            base_url="http://127.0.0.1:9",
            transport=_mock_transport(
                posted_evaluations,
                incomplete_evaluation_names=["has_digit"],
                captured_incomplete_queries=captured_queries,
            ),
        )
    )

    experiments.resume_evaluation(
        experiment_id=_EXPERIMENT_ID,
        evaluators={
            "has_digit": _RegexEvalsEvaluator(r"\d"),
            "has_letter": _RegexEvalsEvaluator(r"[a-z]"),
        },
        print_summary=False,
    )

    assert captured_queries == [["has_digit", "has_letter"]]
    assert [(body["name"], body["result"]["score"]) for body in posted_evaluations] == [
        ("has_digit", 0.0)
    ]


async def test_async_resume_evaluation_matches_and_submits_dict_keys() -> None:
    posted_evaluations: list[dict[str, Any]] = []
    captured_queries: list[list[str]] = []
    experiments = AsyncExperiments(
        client=httpx.AsyncClient(
            base_url="http://127.0.0.1:9",
            transport=_mock_transport(
                posted_evaluations,
                incomplete_evaluation_names=["has_digit"],
                captured_incomplete_queries=captured_queries,
            ),
        )
    )

    await experiments.resume_evaluation(
        experiment_id=_EXPERIMENT_ID,
        evaluators={
            "has_digit": _RegexEvalsEvaluator(r"\d"),
            "has_letter": _RegexEvalsEvaluator(r"[a-z]"),
        },
        print_summary=False,
    )

    assert captured_queries == [["has_digit", "has_letter"]]
    assert [(body["name"], body["result"]["score"]) for body in posted_evaluations] == [
        ("has_digit", 0.0)
    ]


def test_sync_run_experiment_preserves_multi_score_names_in_dict() -> None:
    posted_evaluations: list[dict[str, Any]] = []
    experiments = Experiments(
        client=httpx.Client(
            base_url="http://127.0.0.1:9",
            transport=_mock_transport(posted_evaluations),
        )
    )
    macro_prf = _StaticEvalsEvaluator(
        name="precision_recall_fscore",
        source="heuristic",
        scores=[
            _FakeScore(name="precision", score=0.5),
            _FakeScore(name="recall", score=0.25),
            _FakeScore(name="f1", score=0.33),
        ],
    )
    micro_prf = _StaticEvalsEvaluator(
        name="precision_recall_fscore",
        source="heuristic",
        scores=[
            _FakeScore(name="precision_micro", score=0.8),
            _FakeScore(name="recall_micro", score=0.7),
            _FakeScore(name="f1_micro", score=0.75),
        ],
    )

    ran_experiment = experiments.run_experiment(
        dataset=_dataset(),
        task=_hello_task,
        evaluators={"prf_macro": macro_prf, "prf_micro": micro_prf},
        print_summary=False,
    )

    expected_names = [
        "precision",
        "recall",
        "f1",
        "precision_micro",
        "recall_micro",
        "f1_micro",
    ]
    assert [eval_run.name for eval_run in ran_experiment["evaluation_runs"]] == expected_names
    assert [body["name"] for body in posted_evaluations] == expected_names
