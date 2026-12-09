"""Unit tests for _default_eval_scorer: the canonical evaluator-result normalizer.

These lock in the return-shape contract for ``create_evaluator``-wrapped functions, the
shared scorer also used by ``run_experiment``. A 2-tuple is (score, label) and a 3-tuple is
(score, label, explanation) — changing the 2-tuple mapping is a breaking change for existing
``run_experiment`` evaluators, so it stays put.
"""

from __future__ import annotations

import numpy as np
import pytest

from phoenix.client.resources.experiments.evaluators import (
    _default_eval_scorer,  # pyright: ignore[reportPrivateUsage]
    create_evaluator,
)
from phoenix.client.resources.experiments.types import (
    ExperimentEvaluation,
    is_evaluation_result,
    is_score_result,
)


class TestDefaultEvalScorer:
    def test_bool_is_score_and_label(self) -> None:
        assert _default_eval_scorer(True) == {"score": 1.0, "label": "True"}

    def test_float_is_score(self) -> None:
        assert _default_eval_scorer(0.75) == {"score": 0.75}

    def test_int_is_score(self) -> None:
        assert _default_eval_scorer(1) == {"score": 1.0}

    def test_str_is_label(self) -> None:
        assert _default_eval_scorer("positive") == {"label": "positive"}

    def test_empty_str_is_label(self) -> None:
        assert _default_eval_scorer("") == {"label": ""}

    def test_create_evaluator_empty_str_returns_label(self) -> None:
        @create_evaluator(name="labeler")
        def labeler(output: str) -> str:
            return ""

        assert labeler.evaluate(output="hello") == {"label": ""}

    def test_two_tuple_is_score_and_label(self) -> None:
        # Regression guard: a 2-tuple is (score, label). This is shared with run_experiment;
        # remapping the second element to "explanation" silently breaks existing evaluators.
        assert _default_eval_scorer((0.9, "close enough")) == {
            "score": 0.9,
            "label": "close enough",
        }

    def test_three_tuple_is_score_label_explanation(self) -> None:
        assert _default_eval_scorer((1.0, "pass", "exact match")) == {
            "score": 1.0,
            "label": "pass",
            "explanation": "exact match",
        }

    def test_dict_passes_through(self) -> None:
        result = {"name": "correctness", "score": 1.0, "label": "pass"}
        assert _default_eval_scorer(result) == result

    def test_list_of_dicts_passes_through(self) -> None:
        result = [{"score": 1.0}, {"score": 0.0}]
        assert _default_eval_scorer(result) == result

    def test_unsupported_type_raises(self) -> None:
        with pytest.raises(ValueError):
            _default_eval_scorer(object())

    @pytest.mark.parametrize(
        "result, expected",
        [
            pytest.param(np.bool_(True), {"score": 1.0, "label": "True"}, id="bool"),
            pytest.param(np.bool_(False), {"score": 0.0, "label": "False"}, id="false-bool"),
            pytest.param(np.int64(3), {"score": 3.0}, id="int64"),
            pytest.param(np.float32(0.5), {"score": 0.5}, id="float32"),
            pytest.param(np.longdouble(0.5), {"score": 0.5}, id="longdouble"),
            pytest.param({"score": np.float32(0.5)}, {"score": 0.5}, id="dict-score"),
        ],
    )
    def test_numpy_scalars_are_python_values(
        self, result: object, expected: ExperimentEvaluation
    ) -> None:
        scored = _default_eval_scorer(result)
        assert isinstance(scored, dict)
        assert scored == expected
        assert type(scored.get("score")) is float

    def test_numpy_scores_in_list_of_dicts_are_python_values(self) -> None:
        scored = _default_eval_scorer([{"score": np.float32(0.5)}, {"score": np.int64(3)}])
        assert not isinstance(scored, dict)
        assert scored == [{"score": 0.5}, {"score": 3}]
        assert [type(item.get("score")) for item in scored] == [float, int]

    @pytest.mark.parametrize(
        "result",
        [
            pytest.param(np.array([0.5, 0.25]), id="one-dimensional"),
            pytest.param(np.array(0.5), id="zero-dimensional"),
            pytest.param({"score": np.array(0.5)}, id="zero-dimensional-dict-score"),
        ],
    )
    def test_numpy_array_is_unsupported(self, result: object) -> None:
        with pytest.raises(ValueError, match="Unsupported evaluation result type"):
            _default_eval_scorer(result)

    @pytest.mark.parametrize(
        "result",
        [
            pytest.param(b"", id="empty-bytes"),
            pytest.param(bytearray(), id="empty-bytearray"),
            pytest.param(memoryview(b""), id="empty-memoryview"),
            pytest.param(range(0), id="empty-range"),
        ],
    )
    def test_empty_non_result_sequences_are_unsupported(self, result: object) -> None:
        with pytest.raises(ValueError, match="Unsupported evaluation result type"):
            _default_eval_scorer(result)

    @pytest.mark.parametrize(
        "value",
        [
            pytest.param("", id="empty-str"),
            pytest.param(b"", id="empty-bytes"),
            pytest.param(bytearray(), id="empty-bytearray"),
            pytest.param(memoryview(b""), id="empty-memoryview"),
            pytest.param(range(0), id="empty-range"),
        ],
    )
    def test_type_guards_reject_empty_non_result_sequences(self, value: object) -> None:
        assert not is_score_result(value)
        assert not is_evaluation_result(value)
