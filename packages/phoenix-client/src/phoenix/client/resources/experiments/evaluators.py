import copy
import functools
import inspect
import sys
from collections.abc import Callable
from typing import Any, Optional, SupportsFloat, SupportsInt, Union, cast

from phoenix.client.resources.experiments.types import (
    AnnotatorKind,
    BaseEvaluator,
    EvalsEvaluator,
    EvaluationResult,
    EvaluationScore,
    Evaluator,
    EvaluatorKind,
    ExampleProxy,
    ExperimentEvaluation,
    ExperimentEvaluator,
    ScoreResult,
    is_evaluation_result,
    is_score_result,
)

__all__ = [
    "create_evaluator",
]


def _score_to_experiment_evaluation(score: EvaluationScore) -> ExperimentEvaluation:
    result: ExperimentEvaluation = {}
    s = getattr(score, "score", None)
    if s is not None:
        result["score"] = float(s)
    if label := getattr(score, "label", None):
        result["label"] = label
    if explanation := getattr(score, "explanation", None):
        result["explanation"] = explanation
    if name := getattr(score, "name", None):
        result["name"] = name
    if metadata := getattr(score, "metadata", None):
        result["metadata"] = metadata
    return result


def _score_result_to_evaluation_result(score: ScoreResult) -> EvaluationResult:
    if isinstance(score, EvaluationScore):
        return _score_to_experiment_evaluation(score)
    else:
        return [_score_to_experiment_evaluation(s) for s in score]


def _evals_scores_to_evaluation_result(
    scores: ScoreResult, evaluator_name: str
) -> EvaluationResult:
    if not isinstance(scores, EvaluationScore):
        if not scores:
            raise ValueError(f"Evaluator {evaluator_name!r} returned no scores")
        if len(scores) == 1:
            return _score_to_experiment_evaluation(scores[0])
    return _score_result_to_evaluation_result(scores)


def get_func_name(fn: Callable[..., Any]) -> str:
    """
    Makes a best-effort attempt to get the name of the function.
    """
    if isinstance(fn, functools.partial):
        return fn.func.__qualname__
    if hasattr(fn, "__qualname__") and not fn.__qualname__.endswith("<lambda>"):
        return fn.__qualname__.split(".<locals>.")[-1]
    return str(fn)


def validate_evaluator_signature(sig: inspect.Signature) -> None:
    """Check that the wrapped function has a valid signature for use as an evaluator."""
    params = sig.parameters
    valid_named_params = {
        "input",
        "output",
        "expected",
        "reference",
        "metadata",
        "example",
        "trace_id",
    }
    if len(params) == 0:
        raise ValueError("Evaluation function must have at least one parameter.")
    if len(params) > 1:
        for not_found in set(params) - valid_named_params:
            param = params[not_found]
            if (
                param.kind is inspect.Parameter.VAR_KEYWORD
                or param.default is not inspect.Parameter.empty
            ):
                continue
            raise ValueError(
                f"Invalid parameter names in evaluation function: {not_found}. "
                "Parameter names for multi-argument functions must be "
                f"any of: {', '.join(valid_named_params)}."
            )


def _bind_evaluator_signature(sig: inspect.Signature, **kwargs: Any) -> inspect.BoundArguments:
    """Bind evaluator function parameters with provided arguments."""
    if (example := kwargs.get("example")) is not None:
        example_proxy: Union[ExampleProxy, None] = ExampleProxy(example)
    else:
        example_proxy = None

    parameter_mapping = {
        "input": copy.deepcopy(kwargs.get("input")),
        "output": copy.deepcopy(kwargs.get("output")),
        "expected": copy.deepcopy(kwargs.get("expected")),
        # `reference` is an alias for `expected`
        "reference": copy.deepcopy(kwargs.get("reference")),
        "metadata": copy.deepcopy(kwargs.get("metadata")),
        "example": example_proxy,
        "trace_id": kwargs.get("trace_id"),
    }

    params = sig.parameters
    if len(params) == 1:
        parameter_name = next(iter(params))
        if parameter_name in parameter_mapping:
            return sig.bind(parameter_mapping[parameter_name])
        else:
            return sig.bind(parameter_mapping["output"])
    return sig.bind_partial(
        **{name: parameter_mapping[name] for name in set(parameter_mapping).intersection(params)}
    )


def _convert_numpy_scalar(value: object) -> Union[bool, int, float, None]:
    numpy_scalar_type: object = getattr(sys.modules.get("numpy"), "generic", None)
    if not isinstance(numpy_scalar_type, type) or not isinstance(value, numpy_scalar_type):
        return None
    kind: object = getattr(getattr(value, "dtype", None), "kind", None)
    if kind == "b":
        return bool(value)
    if kind in ("i", "u"):
        return int(cast(SupportsInt, value))
    if kind == "f":
        return float(cast(SupportsFloat, value))
    return None


def _convert_numpy_score(result: object) -> object:
    if not isinstance(result, dict):
        return result
    data = cast(dict[object, object], result)
    score = _convert_numpy_scalar(data.get("score"))
    return {**data, "score": score} if score is not None else data


def _default_eval_scorer(result: object) -> EvaluationResult:
    """Convert function result to EvaluationResult."""
    scalar = _convert_numpy_scalar(result)
    if scalar is not None:
        result = scalar
    elif isinstance(result, list):
        result = [_convert_numpy_score(item) for item in cast(list[object], result)]
    else:
        result = _convert_numpy_score(result)
    if is_score_result(result):
        return _score_result_to_evaluation_result(result)

    if is_evaluation_result(result):
        return result
    elif isinstance(result, bool):
        return {"score": float(result), "label": str(result)}
    elif isinstance(result, (int, float)):
        return {"score": float(result)}
    elif isinstance(result, str):
        return {"label": result}
    elif isinstance(result, tuple) and len(result) >= 2:  # pyright: ignore[reportUnknownArgumentType]
        # Handle tuple results like (score, label) or (score, label, explanation)
        score_val = result[0]  # pyright: ignore[reportUnknownVariableType]
        label_val = result[1]  # pyright: ignore[reportUnknownVariableType]
        score = float(score_val) if score_val is not None else None  # pyright: ignore[reportUnknownArgumentType]
        label = str(label_val) if label_val is not None else None  # pyright: ignore[reportUnknownArgumentType]
        explanation = str(result[2]) if len(result) > 2 and result[2] is not None else None  # pyright: ignore[reportUnknownArgumentType, reportUnknownArgumentType]

        result_dict: dict[str, Any] = {}
        if score is not None:
            result_dict["score"] = score
        if label is not None:
            result_dict["label"] = label
        if explanation is not None:
            result_dict["explanation"] = explanation
        return cast(EvaluationResult, result_dict)
    else:
        raise ValueError(f"Unsupported evaluation result type: {type(result)}")  # pyright: ignore[reportUnknownArgumentType]

    # Default case - convert to string label
    return {"label": str(result)}  # pyright: ignore[reportUnknownArgumentType]


def create_evaluator(
    kind: Union[str, AnnotatorKind] = AnnotatorKind.CODE,
    name: Optional[str] = None,
    scorer: Optional[Callable[[Any], EvaluationResult]] = None,
) -> Callable[[ExperimentEvaluator], Evaluator]:
    """
    A decorator that configures a sync or async function to be used as an experiment evaluator.

    If the `evaluator` is a function of one argument then that argument will be
    bound to the `output` of an experiment task. Alternatively, the `evaluator` can be a function
    of any combination of specific argument names that will be bound to special values:
        `input`: The input field of the dataset example
        `output`: The output of an experiment task
        `expected`: The expected or reference output of the dataset example
        `reference`: An alias for `expected`
        `metadata`: Metadata associated with the dataset example
        `example`: The dataset `Example` object with all associated fields
        `trace_id`: The trace ID from the experiment task run, if available

    Args:
        kind (str | AnnotatorKind): Broadly indicates how the evaluator scores an experiment run.
            Valid kinds are: "CODE", "LLM", "DECISION". Defaults to "CODE".
        name (str, optional): The name of the evaluator. If not provided, the name of the function
            will be used.
        scorer (callable, optional): An optional function that converts the output of the wrapped
            function into an `EvaluationResult`. This allows configuring the evaluation
            payload by setting a label, score and explanation. By default, numeric outputs will
            be recorded as scores, boolean outputs will be recorded as scores and labels, and
            string outputs will be recorded as labels. A 2-tuple is recorded as (score, label);
            a 3-tuple is recorded as (score, label, explanation).

    Examples:
        Configuring an evaluator that returns a boolean

        .. code-block:: python
            @create_evaluator(kind="CODE", name="exact-match")
            def match(output: str, expected: str) -> bool:
                return output == expected

        Configuring an evaluator that returns a label

        .. code-block:: python
            client = openai.Client()

            @create_evaluator(kind="LLM")
            def label(output: str) -> str:
                res = client.chat.completions.create(
                    model = "gpt-4",
                    messages = [
                        {
                            "role": "user",
                            "content": (
                                "in one word, characterize the sentiment of the following customer "
                                f"request: {output}"
                            )
                        },
                    ],
                )
                label = res.choices[0].message.content
                return label

        Configuring an evaluator that returns a score, label, and explanation

        .. code-block:: python
            from textdistance import levenshtein

            @create_evaluator(kind="CODE", name="levenshtein-distance")
            def ld(output: str, expected: str) -> tuple[float, str, str]:
                distance = levenshtein(output, expected)
                return (
                    distance,
                    "match" if distance == 0 else "mismatch",
                    f"Levenshtein distance between {output} and {expected}",
                )
    """
    if scorer is None:
        scorer = _default_eval_scorer

    if isinstance(kind, str):
        kind = AnnotatorKind(kind.upper())

    def wrapper(obj: ExperimentEvaluator) -> Evaluator:
        nonlocal name
        if isinstance(obj, EvalsEvaluator):
            return wrap_phoenix_evals_evaluator(obj, name=name)
        elif isinstance(obj, Evaluator):
            return _RenamedEvaluator(obj, name=name) if name else obj

        if not name:
            name = get_func_name(obj)
        assert name is not None

        wrapped_signature = inspect.signature(obj)
        validate_evaluator_signature(wrapped_signature)

        if inspect.iscoroutinefunction(obj):
            return _wrap_coroutine_evaluation_function(name, kind, wrapped_signature, scorer)(obj)
        else:
            return _wrap_sync_evaluation_function(name, kind, wrapped_signature, scorer)(obj)

    return wrapper


def _override_single_evaluation_name(
    result: EvaluationResult,
    *,
    name: str,
) -> EvaluationResult:
    # Single-score evaluators (such as phoenix-evals metrics) embed their own default name
    # in the returned dict, which otherwise shadows an explicit name override in the runner.
    # Multi-score sequences keep their individual score names (e.g. precision/recall/f1).
    if isinstance(result, dict) and isinstance(result.get("name"), str):
        return {**result, "name": name}
    return result


class _RenamedEvaluator(BaseEvaluator):
    def __init__(self, evaluator: Evaluator, *, name: str) -> None:
        self._evaluator = evaluator
        self._name = name

    @property
    def kind(self) -> EvaluatorKind:
        return self._evaluator.kind

    def evaluate(self, **kwargs: Any) -> EvaluationResult:
        return _override_single_evaluation_name(
            self._evaluator.evaluate(**kwargs),
            name=self._name,
        )

    async def async_evaluate(self, **kwargs: Any) -> EvaluationResult:
        return _override_single_evaluation_name(
            await self._evaluator.async_evaluate(**kwargs),
            name=self._name,
        )


def wrap_phoenix_evals_evaluator(
    evaluator: EvalsEvaluator,
    *,
    name: Optional[str] = None,
) -> Evaluator:
    class PhoenixEvalsEvaluator(BaseEvaluator):
        def __init__(self) -> None:
            self._name = name or evaluator.name
            if evaluator.source == "llm":
                self._kind = AnnotatorKind.LLM
            elif evaluator.source == "decision":
                self._kind = AnnotatorKind.DECISION
            else:
                self._kind = AnnotatorKind.CODE

        def evaluate(self, **kwargs: Any) -> EvaluationResult:
            result = _evals_scores_to_evaluation_result(evaluator.evaluate(kwargs), self._name)
            return _override_single_evaluation_name(result, name=name) if name else result

        async def async_evaluate(self, **kwargs: Any) -> EvaluationResult:
            scores = await evaluator.async_evaluate(kwargs)
            result = _evals_scores_to_evaluation_result(scores, self._name)
            return _override_single_evaluation_name(result, name=name) if name else result

    return PhoenixEvalsEvaluator()


def _wrap_coroutine_evaluation_function(
    name: str,
    annotator_kind: AnnotatorKind,
    sig: inspect.Signature,
    convert_to_score: Callable[[Any], EvaluationResult],
) -> Callable[[Callable[..., Any]], "Evaluator"]:
    def wrapper(func: Callable[..., Any]) -> "Evaluator":
        # Import here to avoid circular import
        from phoenix.client.resources.experiments.types import BaseEvaluator

        class AsyncEvaluator(BaseEvaluator):
            def __init__(self) -> None:
                self._name = name
                self._kind = annotator_kind

            @functools.wraps(func)
            async def __call__(self, *args: Any, **kwargs: Any) -> Any:
                return await func(*args, **kwargs)

            def evaluate(self, **kwargs: Any) -> EvaluationResult:
                raise NotImplementedError("Async evaluator must use async_evaluate")

            async def async_evaluate(self, **kwargs: Any) -> EvaluationResult:
                bound_signature = _bind_evaluator_signature(sig, **kwargs)
                result = await func(*bound_signature.args, **bound_signature.kwargs)
                return convert_to_score(result)

        return AsyncEvaluator()

    return wrapper


def _wrap_sync_evaluation_function(
    name: str,
    annotator_kind: AnnotatorKind,
    sig: inspect.Signature,
    convert_to_score: Callable[[Any], EvaluationResult],
) -> Callable[[Callable[..., Any]], "Evaluator"]:
    def wrapper(func: Callable[..., Any]) -> "Evaluator":
        # Import here to avoid circular import
        from phoenix.client.resources.experiments.types import BaseEvaluator

        class SyncEvaluator(BaseEvaluator):
            def __init__(self) -> None:
                self._name = name
                self._kind = annotator_kind

            @functools.wraps(func)
            def __call__(self, *args: Any, **kwargs: Any) -> Any:
                return func(*args, **kwargs)

            def evaluate(self, **kwargs: Any) -> EvaluationResult:
                bound_signature = _bind_evaluator_signature(sig, **kwargs)
                result = func(*bound_signature.args, **bound_signature.kwargs)
                return convert_to_score(result)

            async def async_evaluate(self, **kwargs: Any) -> EvaluationResult:
                return self.evaluate(**kwargs)

        return SyncEvaluator()

    return wrapper
