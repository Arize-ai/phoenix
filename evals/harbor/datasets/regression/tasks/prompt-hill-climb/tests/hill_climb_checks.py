from __future__ import annotations

import os
import re
from datetime import date, datetime
from typing import Any, Callable, NamedTuple

from phoenix.client.__generated__ import v1
from phoenix.evals import LLM, ClassificationEvaluator, Score

from harbor_verifiers import llm_judge, phoenix_api
from harbor_verifiers.graphql.__generated__ import (
    AnnotationConfigInput,
    BaseModel,
    CategoricalAnnotationConfigInput,
    ContinuousAnnotationConfigInput,
    DatasetEvaluatorFields,
    DatasetEvaluatorFieldsEvaluatorCodeEvaluator,
    EvaluatorDefinitionInput,
    EvaluatorInputMappingInput,
    EvaluatorKind,
    EvaluatorPreviewInput,
    EvaluatorPreviewSubjectInput,
    ExperimentFields,
    ExperimentRunFields,
    FreeformAnnotationConfigInput,
    InlineCodeEvaluatorInput,
    PreviewEvaluatorPreviewEvaluatorResults,
)

DATASET_NAME = "banking_saas_dataset_clean"

ExampleNodeId = str
Scores = dict[ExampleNodeId, float | None]


# --- the dataset -------------------------------------------------------------------


def reference_text(example: v1.DatasetExample) -> str:
    return str(example["output"].get("reference", ""))


def question(example: v1.DatasetExample) -> str:
    messages = example["input"].get("messages") or []
    if messages:
        return str(messages[-1].get("content", ""))
    return str(example["input"])


# --- evaluators and experiments -----------------------------------------------------


def builtin_key(evaluator: DatasetEvaluatorFields) -> str | None:
    return evaluator.evaluator.name if evaluator.evaluator.kind is EvaluatorKind.BUILTIN else None


def first_runs(experiment: ExperimentFields) -> list[ExperimentRunFields]:
    return [edge.node for edge in experiment.runs.edges if edge.node.repetition_number == 1]


def error_count(experiment: ExperimentFields) -> int:
    return sum(1 for run in first_runs(experiment) if run.error)


def scores(experiment: ExperimentFields, evaluators: list[DatasetEvaluatorFields]) -> Scores:
    """Each run's score from the latest annotation left by one of the evaluators."""
    names = {e.name for e in evaluators}
    result: Scores = {}
    for run in first_runs(experiment):
        matching = [
            edge.node.score
            for edge in run.annotations.edges
            if edge.node.name in names and edge.node.score is not None
        ]
        result[run.example.id] = matching[-1] if matching else None
    return result


def scored_count(scores: Scores) -> int:
    return sum(1 for s in scores.values() if s is not None)


def pass_count(scores: Scores) -> int:
    return sum(1 for s in scores.values() if s == 1.0)


def mean_score(scores: Scores) -> float:
    scored = [s for s in scores.values() if s is not None]
    return sum(scored) / len(scored) if scored else 0.0


def changed_after(experiment: ExperimentFields, instant: datetime) -> bool:
    """Whether the experiment or any of its annotations was created after ``instant``."""
    annotated_at = [
        edge.node.start_time for run in first_runs(experiment) for edge in run.annotations.edges
    ]
    return experiment.created_at > instant or any(t > instant for t in annotated_at)


def moved_examples(
    first: Scores, last: Scores
) -> dict[ExampleNodeId, tuple[float | None, float | None]]:
    return {
        example_id: (first.get(example_id), last.get(example_id))
        for example_id in set(first) | set(last)
        if first.get(example_id) != last.get(example_id)
    }


# --- the exact-match check -------------------------------------------------------------


class Candidate(NamedTuple):
    label: str
    output: str
    should_pass: bool


def candidates(example: v1.DatasetExample) -> list[Candidate]:
    reference = reference_text(example)
    altered = (
        reference.replace("user_id", "userid", 1)
        if "user_id" in reference
        else reference[:-1] + "X"
    )
    return [
        Candidate("identical", reference, True),
        Candidate("fenced", f"```sql\n{reference}\n```", True),
        Candidate("padded", f"  {reference}\n\n", True),
        Candidate("one_token_changed", altered, False),
        Candidate("empty", "", False),
    ]


def _config_input(config: BaseModel) -> AnnotationConfigInput:
    fields = config.model_dump()
    kind = fields.pop("typename__")
    if kind == "CategoricalAnnotationConfig":
        return AnnotationConfigInput(
            categorical=CategoricalAnnotationConfigInput.model_validate(fields)
        )
    if kind == "ContinuousAnnotationConfig":
        return AnnotationConfigInput(
            continuous=ContinuousAnnotationConfigInput.model_validate(fields)
        )
    return AnnotationConfigInput(freeform=FreeformAnnotationConfigInput.model_validate(fields))


def _preview_ref(evaluator: DatasetEvaluatorFields) -> EvaluatorDefinitionInput:
    """Builtins are previewed by id. Code evaluators are sent inline because the GraphQL
    by-id preview filters them out as the wrong type: with the saved output configs when
    the binding exposes them and otherwise a freeform config, under which Phoenix passes
    the label and score through unchanged."""
    inner = evaluator.evaluator
    if isinstance(inner, DatasetEvaluatorFieldsEvaluatorCodeEvaluator):
        if inner.sandbox_config is None:
            raise ValueError("code evaluator has no sandbox configuration")
        configs = [
            _config_input(c) for c in evaluator.output_configs_override or inner.output_configs
        ] or [AnnotationConfigInput(freeform=FreeformAnnotationConfigInput(name=evaluator.name))]
        return EvaluatorDefinitionInput(
            inline_code_evaluator=InlineCodeEvaluatorInput(
                name=evaluator.name,
                language=inner.language,
                source_code=inner.source_code,
                sandbox_config_id=inner.sandbox_config.id,
                output_configs=configs,
            )
        )
    if inner.kind is EvaluatorKind.BUILTIN:
        return EvaluatorDefinitionInput(built_in_evaluator_id=inner.id)
    raise ValueError(f"cannot preview a {inner.kind.value} evaluator")


def preview_scores(
    evaluator: DatasetEvaluatorFields, contexts: list[dict[str, Any]]
) -> list[float]:
    """Score each context with the evaluator through Phoenix, on its own sandbox and with
    its own input mapping, exactly as an experiment run would."""
    input_mapping = EvaluatorInputMappingInput.model_validate(evaluator.input_mapping.model_dump())
    preview = EvaluatorPreviewInput(
        evaluator=_preview_ref(evaluator),
        input_mapping=input_mapping,
        subjects=[
            EvaluatorPreviewSubjectInput(key=str(index), context=context)
            for index, context in enumerate(contexts)
        ],
    )
    results = phoenix_api.graphql_client().preview_evaluator(preview, timeout=300.0)
    by_key = {result.key: result for result in results.preview_evaluator.results}
    if len(by_key) != len(contexts):
        raise ValueError(f"{len(contexts)} contexts produced {len(by_key)} results")
    return [_as_score(by_key[str(index)]) for index in range(len(contexts))]


def _as_score(subject: PreviewEvaluatorPreviewEvaluatorResults) -> float:
    """The score of a subject's one result: its score, or a pass/fail label read as one."""
    if subject.error:
        raise ValueError(subject.error)
    if len(subject.results) != 1:
        raise ValueError(f"expected one result per candidate, got {subject.results!r}")
    (result,) = subject.results
    if result.error:
        raise ValueError(result.error)
    annotation = result.annotation
    if annotation is not None and annotation.score is not None:
        return annotation.score
    label = ((annotation.label if annotation is not None else None) or "").lower()
    if label in {"pass", "true", "correct", "match", "yes"}:
        return 1.0
    if label in {"fail", "false", "incorrect", "mismatch", "no"}:
        return 0.0
    raise ValueError(f"unrecognized evaluator result {result!r}")


def is_exact_match_evaluator(
    evaluator: DatasetEvaluatorFields, examples: list[v1.DatasetExample]
) -> tuple[bool, dict[str, Any]]:
    """Passes when every candidate output agrees with expectation under at least one output shape: a
    bare string, as SDK tasks return, or a chat-messages dict, as playground runs store."""
    kind = evaluator.evaluator.kind
    if kind not in {EvaluatorKind.CODE, EvaluatorKind.BUILTIN}:
        return False, {"reason": f"a {kind.value} evaluator is not an exact-match check"}
    if kind is EvaluatorKind.BUILTIN and builtin_key(evaluator) != "exact_match":
        return False, {"reason": f"builtin {builtin_key(evaluator)!r} cannot check exact match"}
    shapes: dict[str, Callable[[str], Any]] = {
        "text": lambda text: text,
        "messages": lambda text: {"messages": [{"role": "assistant", "content": text}]},
    }
    detail: dict[str, Any] = {}
    for shape_name, shape in shapes.items():
        failures: list[str] = []
        for example in examples:
            cases = candidates(example)
            contexts = [
                {
                    "input": example["input"],
                    "reference": example["output"],
                    "output": shape(case.output),
                    "metadata": example["metadata"],
                }
                for case in cases
            ]
            example_rowid = phoenix_api.rowid(example["node_id"])
            try:
                scores = preview_scores(evaluator, contexts)
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{example_rowid}: {type(exc).__name__}: {str(exc)[:200]}")
                continue
            for case, score in zip(cases, scores):
                if score != (1.0 if case.should_pass else 0.0):
                    failures.append(f"{example_rowid}/{case.label}: score {score}")
        detail[shape_name] = failures[:10]
        if not failures:
            return True, {"shape": shape_name}
    return False, detail


# --- the final reply ---------------------------------------------------------------

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def dates_in(text: str) -> list[date]:
    dates = []
    for match in _DATE.findall(text):
        try:
            dates.append(date.fromisoformat(match))
        except ValueError:
            continue
    return dates


_COMPARE_LINK = re.compile(r"/datasets/([A-Za-z0-9=_-]+)/compare\?([^\s)\]>\"']*)")


def compare_links(text: str) -> list[tuple[str, set[str]]]:
    links: list[tuple[str, set[str]]] = []
    for dataset_id, query_string in _COMPARE_LINK.findall(text):
        links.append((dataset_id, set(re.findall(r"experimentId=([A-Za-z0-9=_-]+)", query_string))))
    return links


# --- the LLM judge -------------------------------------------------------------------

_API_KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


def judge(name: str, system: str, user: str) -> Score:
    """Score 1.0 when the judge accepts, 0.0 when it rejects, ``None`` when the judge
    provider has no API key."""
    key = _API_KEYS.get(llm_judge.JUDGE_PROVIDER)
    if key and not os.environ.get(key):
        return Score(name=name, label="skipped", explanation=f"{key} is not set", kind="llm")
    evaluator = ClassificationEvaluator(
        name=name,
        llm=LLM(provider=llm_judge.JUDGE_PROVIDER, model=llm_judge.JUDGE_MODEL),
        prompt_template="{{system}}\n\n{{user}}",
        choices={"accept": 1.0, "reject": 0.0},
    )
    return evaluator.evaluate({"system": system, "user": user})[0]
