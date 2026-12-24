# type: ignore
import asyncio
import json
import warnings
from typing import Any, Dict, List, Optional, Sequence
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from opentelemetry import trace
from opentelemetry.trace import NoOpTracerProvider
from pydantic import BaseModel

from phoenix.evals._criteria import ClassificationResponse, ClassificationResult
from phoenix.evals.decision import DecisionModel
from phoenix.evals.evaluators import (
    ClassificationEvaluator,
    Criterion,
    EnforcedString,
    Evaluator,
    LLMEvaluator,
    Score,
    SmartString,
    _criterion_label_score_map,
    _validate_criterion,
    async_evaluate_dataframe,
    create_classifier,
    create_evaluator,
    evaluate_dataframe,
    to_thread,
)
from phoenix.evals.llm import LLM, PromptTemplate
from phoenix.evals.llm.types import ObjectGenerationMethod
from phoenix.evals.metrics import PrecisionRecallFScore


# --- Shared Mock Classes ---
class MockLLM(LLM):
    """Mock LLM for testing that uses a valid provider."""

    def __init__(self, model: str = "test-model"):
        # Mock the LLM without calling parent constructor to avoid API key issues
        self.provider = "openai"
        self.model = model

    @staticmethod
    def _first_label(labels):
        return labels[0] if isinstance(labels, list) else next(iter(labels))

    def generate_classifications(self, prompt, criteria, include_explanation=True, method=None):
        return ClassificationResponse(
            results={
                name: ClassificationResult(
                    label=self._first_label(c["labels"]),
                    explanation="This is a good result",
                )
                for name, c in criteria.items()
            }
        )

    async def async_generate_classifications(
        self, prompt, criteria, include_explanation=True, method=None
    ):
        return self.generate_classifications(prompt, criteria, include_explanation, method)


class MockDecisionModel(DecisionModel):
    """Mock DecisionModel judge that skips adapter selection and returns a fixed label."""

    def __init__(self, model: str = "test-decision-model"):
        # Skip the parent constructor to avoid resolving a real provider/adapter.
        self.provider = "typesafe"
        self.model = model

    def generate_classifications(self, prompt, criteria, include_explanation=True, method=None):
        return ClassificationResponse(
            results={
                name: ClassificationResult(label=next(iter(c["labels"])))
                for name, c in criteria.items()
            }
        )

    async def async_generate_classifications(
        self, prompt, criteria, include_explanation=True, method=None
    ):
        return self.generate_classifications(prompt, criteria, include_explanation, method)


class TestScore:
    """Test the Score dataclass functionality."""

    @pytest.mark.parametrize(
        "score_data,expected_name",
        [
            pytest.param({"name": "test_score"}, "test_score", id="Score with name field"),
            pytest.param({"name": None}, None, id="Score with None name"),
            pytest.param({}, None, id="Score with no name field"),
        ],
    )
    def test_score_name_field(self, score_data, expected_name):
        """Test Score name field assignment."""
        score = Score(**score_data)
        assert score.name == expected_name

    @pytest.mark.parametrize(
        "score_data,expected_score",
        [
            pytest.param({"score": 0.8}, 0.8, id="Score with float value"),
            pytest.param({"score": 1}, 1, id="Score with integer value"),
            pytest.param({"score": None}, None, id="Score with None value"),
            pytest.param({}, None, id="Score with no score field"),
        ],
    )
    def test_score_score_field(self, score_data, expected_score):
        """Test Score score field assignment."""
        score = Score(**score_data)
        assert score.score == expected_score

    @pytest.mark.parametrize(
        "score_data,expected_direction",
        [
            pytest.param({"direction": "maximize"}, "maximize", id="Explicit maximize direction"),
            pytest.param({"direction": "minimize"}, "minimize", id="Explicit minimize direction"),
            pytest.param({}, "maximize", id="Default direction value"),
        ],
    )
    def test_score_direction_field(self, score_data, expected_direction):
        """Test Score direction field assignment."""
        score = Score(**score_data)
        assert score.direction == expected_direction

    @pytest.mark.parametrize(
        "score_data,expected_metadata",
        [
            pytest.param(
                {"metadata": {"key": "value"}}, {"key": "value"}, id="Score with metadata"
            ),
            pytest.param({}, {}, id="Score with default empty metadata"),
        ],
    )
    def test_score_metadata_field(self, score_data, expected_metadata):
        """Test Score metadata field assignment."""
        score = Score(**score_data)
        assert score.metadata == expected_metadata

    @pytest.mark.parametrize(
        "score_data,expected_keys,excluded_keys",
        [
            pytest.param(
                {"name": "test", "score": 0.8, "label": None, "explanation": "test"},
                ["name", "score", "explanation", "direction"],
                ["label"],
                id="Score with None values excluded from to_dict",
            ),
            pytest.param(
                {"name": "test", "score": 0.8, "label": "good", "kind": "llm"},
                ["name", "score", "label", "kind", "direction"],
                [],
                id="Score with all non-None values included in to_dict",
            ),
        ],
    )
    def test_score_to_dict_excludes_none_values(self, score_data, expected_keys, excluded_keys):
        """Test that to_dict() excludes None values and includes non-None values."""
        score = Score(**score_data)
        result = score.to_dict()

        for key in expected_keys:
            assert key in result

        for key in excluded_keys:
            assert key not in result

    @patch("phoenix.evals.evaluators.json.dumps")
    def test_score_pretty_print_calls_json_dumps(self, mock_dumps):
        """Test that pretty_print() calls json.dumps correctly."""
        score = Score(name="test", score=0.8)
        score.pretty_print(indent=4)

        mock_dumps.assert_called_once()
        args, kwargs = mock_dumps.call_args
        assert kwargs["indent"] == 4
        assert "name" in args[0]
        assert "score" in args[0]


class TestToThread:
    """Test the to_thread utility function."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "func_args,func_kwargs,expected_result",
        [
            pytest.param((2, 3), {}, 5, id="Basic addition with positional args"),
            pytest.param((10, 5), {}, 15, id="Basic addition with different values"),
            pytest.param((2, 3), {"scale": 10}, 50, id="Positional and keyword arguments"),
        ],
    )
    async def test_to_thread_basic_functionality(self, func_args, func_kwargs, expected_result):
        """Test to_thread wrapper with basic functions."""

        def test_func(x: int, y: int, scale: int = 1) -> int:
            return (x + y) * scale

        wrapped_func = to_thread(test_func)
        result = await wrapped_func(*func_args, **func_kwargs)
        assert result == expected_result

    @pytest.mark.asyncio
    async def test_to_thread_preserves_contextvars(self):
        """Test to_thread propagates caller contextvars to the worker thread."""
        import contextvars

        request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id")
        token = request_id.set("req-123")
        try:
            wrapped_func = to_thread(lambda: request_id.get(None))
            assert await wrapped_func() == "req-123"
        finally:
            request_id.reset(token)

    @pytest.mark.asyncio
    async def test_to_thread_with_exception(self):
        """Test to_thread wrapper with function that raises exception."""

        def test_func() -> None:
            raise ValueError("test error")

        wrapped_func = to_thread(test_func)

        with pytest.raises(ValueError, match="test error"):
            await wrapped_func()


class TestEvaluator:
    """Test the base Evaluator class."""

    class MockEvaluator(Evaluator):
        """Mock evaluator for testing."""

        def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
            return [Score(name=self.name, score=0.8, kind=self.kind)]

    @pytest.mark.parametrize(
        "name,kind,direction,expected_name,expected_kind,expected_direction",
        [
            pytest.param(
                "test_evaluator",
                "llm",
                "minimize",
                "test_evaluator",
                "llm",
                "minimize",
                id="Evaluator initialization with minimize direction",
            ),
            pytest.param(
                "test_evaluator",
                "code",
                "maximize",
                "test_evaluator",
                "code",
                "maximize",
                id="Evaluator initialization with maximize direction",
            ),
            pytest.param(
                "test_evaluator",
                "human",
                "maximize",
                "test_evaluator",
                "human",
                "maximize",
                id="Evaluator initialization defaults",
            ),
        ],
    )
    def test_evaluator_initialization(
        self,
        name,
        kind,
        direction,
        expected_name,
        expected_kind,
        expected_direction,
    ):
        """Test evaluator initialization with various parameters."""
        evaluator = self.MockEvaluator(name=name, kind=kind, direction=direction)

        assert evaluator.name == expected_name
        assert evaluator.kind == expected_kind
        assert evaluator.direction == expected_direction

    @pytest.mark.parametrize(
        "dummy",
        [pytest.param("x", id="inferred")],
    )
    def test_evaluator_required_fields_inferred(self, dummy):
        """Required fields inferred from schema or mapping."""
        from pydantic import create_model

        InputModel = create_model("InputModel", input=(str, ...), output=(str, ...))
        evaluator = self.MockEvaluator(name="test_evaluator", kind="llm", input_schema=InputModel)
        assert evaluator._get_required_fields(None) == {"input", "output"}

        # From mapping when schema absent
        evaluator2 = self.MockEvaluator(name="test_evaluator", kind="llm")
        mapping = {"input": "user_input", "output": "model_output"}
        assert evaluator2._get_required_fields(mapping) == {"input", "output"}

    def test_evaluator_evaluate_success(self):
        """Test successful evaluation."""
        from pydantic import create_model

        InputModel = create_model("InputModel", input=(str, ...))
        evaluator = self.MockEvaluator(
            name="test_evaluator",
            kind="llm",
            input_schema=InputModel,
        )

        result = evaluator.evaluate({"input": "test"})

        assert len(result) == 1
        assert result[0].name == "test_evaluator"

    def test_evaluator_evaluate_with_mapping(self):
        """Test evaluation with input mapping."""
        evaluator = self.MockEvaluator(
            name="test_evaluator",
            kind="llm",
        )

        result = evaluator.evaluate(
            eval_input={"user_input": "test"}, input_mapping={"input": "user_input"}
        )

        assert len(result) == 1
        assert result[0].name == "test_evaluator"

    @pytest.mark.parametrize(
        "eval_input,required_fields,expected_raises",
        [
            pytest.param(
                {"input": "test"},
                {"input", "output"},
                pytest.raises(ValueError, match=r"Path not found"),
                id="Missing required field raises ValueError",
            ),
            pytest.param(
                {"input": None},
                {"input"},
                pytest.raises(ValueError, match="Input validation failed"),
                id="Empty required field raises ValueError",
            ),
        ],
    )
    def test_evaluator_evaluate_error_handling(self, eval_input, required_fields, expected_raises):
        """Test that evaluation errors raise ValueError for validation issues."""
        from pydantic import create_model

        fields = {name: (str, ...) for name in required_fields}
        InputModel = create_model("InputModel", **fields)
        evaluator = self.MockEvaluator(
            name="test_evaluator",
            kind="llm",
            input_schema=InputModel,
        )

        with expected_raises:
            evaluator.evaluate(eval_input)

    @pytest.mark.asyncio
    async def test_evaluator_async_evaluate_success(self):
        """Test successful async evaluation."""
        from pydantic import create_model

        InputModel = create_model("InputModel", input=(str, ...))
        evaluator = self.MockEvaluator(
            name="test_evaluator",
            kind="llm",
            input_schema=InputModel,
        )

        result = await evaluator.async_evaluate(eval_input={"input": "test"})

        assert len(result) == 1
        assert result[0].name == "test_evaluator"


class TestLLMEvaluator:
    """Test the LLMEvaluator class."""

    @pytest.mark.parametrize(
        "prompt_template,expected_required_fields",
        [
            pytest.param(
                "Test template with {input}", {"input"}, id="Template with single variable"
            ),
            pytest.param(
                "Test template with {input} and {output}",
                {"input", "output"},
                id="Template with multiple variables",
            ),
        ],
    )
    def test_llm_evaluator_initialization_with_string_template(
        self, prompt_template, expected_required_fields
    ):
        """Test LLMEvaluator initialization with string template."""
        llm = MockLLM()

        evaluator = LLMEvaluator(name="test_evaluator", llm=llm, prompt_template=prompt_template)

        assert evaluator.name == "test_evaluator"
        assert evaluator.kind == "llm"
        assert evaluator.llm == llm
        assert isinstance(evaluator.prompt_template, PromptTemplate)
        assert evaluator._get_required_fields(None) == expected_required_fields

    def test_llm_evaluator_initialization_with_explicit_required_fields(self):
        """Test LLMEvaluator initialization with explicit required_fields."""
        llm = MockLLM()
        template = "Test template with {input}"
        from pydantic import create_model

        InputModel = create_model("InputModel", input=(str, ...))
        evaluator = LLMEvaluator(
            name="test_evaluator",
            llm=llm,
            prompt_template=template,
            input_schema=InputModel,
        )
        assert evaluator._get_required_fields(None) == {"input"}

    def test_llm_evaluator_initialization_with_prompt_template_instance(self):
        """Test LLMEvaluator accepts PromptTemplate instance."""
        llm = MockLLM()
        prompt_template = PromptTemplate(template="Test template with {input}")

        evaluator = LLMEvaluator(name="test_evaluator", llm=llm, prompt_template=prompt_template)

        assert evaluator.prompt_template is prompt_template
        assert evaluator._get_required_fields(None) == {"input"}


class TestClassificationEvaluator:
    """Test the ClassificationEvaluator class."""

    @pytest.mark.parametrize(
        "choices,expected_labels,expected_score_map",
        [
            pytest.param(
                ["good", "bad"],
                {"good": None, "bad": None},
                None,
                id="List choices with no score mapping",
            ),
            pytest.param(
                {"good": 1.0, "bad": 0.0},
                {"good": None, "bad": None},
                {"good": 1.0, "bad": 0.0},
                id="Dict choices with score mapping",
            ),
            pytest.param(
                {"good": (1.0, "Good result"), "bad": (0.0, "Bad result")},
                {"good": "Good result", "bad": "Bad result"},
                {"good": 1.0, "bad": 0.0},
                id="Dict choices with tuple values (score, description)",
            ),
        ],
    )
    def test_classification_evaluator_initialization_choices(
        self, choices, expected_labels, expected_score_map
    ):
        """Test ClassificationEvaluator initialization with different choice formats."""
        llm = MockLLM()
        template = "Test template with {input}"

        evaluator = ClassificationEvaluator(
            name="test_evaluator", llm=llm, prompt_template=template, choices=choices
        )

        assert evaluator.name == "test_evaluator"
        assert evaluator.criteria[0]["labels"] == expected_labels
        assert _criterion_label_score_map(evaluator.criteria[0]) == expected_score_map
        assert evaluator.include_explanation is True

    @pytest.mark.parametrize(
        "choices,expected_labels,expected_score_map",
        [
            pytest.param(
                ["good", "bad"],
                {"good": None, "bad": None},
                None,
                id="List choices normalize to one criterion",
            ),
            pytest.param(
                {"good": 1.0, "bad": 0.0},
                {"good": None, "bad": None},
                {"good": 1.0, "bad": 0.0},
                id="Score-map choices normalize to one criterion",
            ),
            pytest.param(
                {"good": (1.0, "Good result"), "bad": (0.0, "Bad result")},
                {"good": "Good result", "bad": "Bad result"},
                {"good": 1.0, "bad": 0.0},
                id="Tuple choices: criterion keeps score map, labels keep descriptions",
            ),
        ],
    )
    def test_legacy_choices_normalize_to_single_criterion(
        self, choices, expected_labels, expected_score_map
    ):
        """Legacy formats collapse to one criterion named after the evaluator (parity rule)."""
        evaluator = ClassificationEvaluator(
            name="test_evaluator",
            llm=MockLLM(),
            prompt_template="Test template with {input}",
            choices=choices,
            direction="minimize",
        )

        assert len(evaluator.criteria) == 1
        criterion = evaluator.criteria[0]
        assert criterion["name"] == "test_evaluator"
        assert criterion["instruction"] == ""
        assert criterion["labels"] == expected_labels
        assert criterion.get("direction") == "minimize"  # inherits the evaluator's direction
        if expected_score_map is None:
            # No scores -> the key is omitted, not set to None.
            assert "score_map" not in criterion
        else:
            assert criterion["score_map"] == expected_score_map

    def test_criteria_list_choices_passthrough(self):
        """The new List[Criterion] format passes through, one criterion each."""
        criteria = [
            Criterion(
                name="helpfulness", instruction="How helpful", labels={"poor": None, "good": None}
            ),
            Criterion(
                name="accuracy",
                instruction="How accurate",
                labels={"wrong": None, "right": None},
                score_map={"wrong": 0.0, "right": 1.0},
                direction="minimize",
            ),
        ]
        evaluator = ClassificationEvaluator(
            name="quality",
            llm=MockLLM(),
            prompt_template="Rate this: {input}",
            choices=criteria,
            direction="maximize",
        )

        assert [c["name"] for c in evaluator.criteria] == ["helpfulness", "accuracy"]
        # Missing per-criterion direction inherits the evaluator's; explicit one is kept.
        assert evaluator.criteria[0].get("direction") == "maximize"
        assert evaluator.criteria[1].get("direction") == "minimize"
        assert evaluator.criteria[0]["labels"] == {"poor": None, "good": None}
        assert _criterion_label_score_map(evaluator.criteria[0]) is None

    def test_criteria_list_accepts_plain_dicts(self):
        """Criteria may be given as plain dicts."""
        evaluator = ClassificationEvaluator(
            name="quality",
            llm=MockLLM(),
            prompt_template="Rate this: {input}",
            choices=[
                {
                    "name": "clarity",
                    "instruction": "How clear",
                    "labels": {"no": None, "yes": None},
                    "score_map": {"no": 0, "yes": 1},
                },
            ],
        )

        assert isinstance(evaluator.criteria[0], dict)
        assert evaluator.criteria[0]["name"] == "clarity"
        assert _criterion_label_score_map(evaluator.criteria[0]) == {"no": 0, "yes": 1}

    def test_explicit_method_override_is_forwarded(self, openai_api_key):
        llm = LLM(provider="openai", model="gpt-4o", client="openai")
        llm._sync_adapter = MagicMock()
        llm._sync_adapter.generate_object.return_value = {"quality": {"label": "good"}}

        evaluator = ClassificationEvaluator(
            name="quality",
            llm=llm,
            prompt_template="Rate this: {input}",
            choices=["good", "bad"],
            method=ObjectGenerationMethod.TOOL_CALLING,
        )
        evaluator.evaluate({"input": "some text"})

        _, kwargs = llm._sync_adapter.generate_object.call_args
        assert kwargs["method"] is ObjectGenerationMethod.TOOL_CALLING

    async def test_explicit_method_override_is_forwarded_async(self, openai_api_key):
        llm = LLM(provider="openai", model="gpt-4o", client="openai")
        llm._async_adapter = MagicMock()
        llm._async_adapter.async_generate_object = AsyncMock(
            return_value={"quality": {"label": "good"}}
        )

        evaluator = ClassificationEvaluator(
            name="quality",
            llm=llm,
            prompt_template="Rate this: {input}",
            choices=["good", "bad"],
            method=ObjectGenerationMethod.TOOL_CALLING,
        )
        await evaluator.async_evaluate({"input": "some text"})

        _, kwargs = llm._async_adapter.async_generate_object.call_args
        assert kwargs["method"] is ObjectGenerationMethod.TOOL_CALLING

    @pytest.mark.parametrize(
        "criterion,match",
        [
            pytest.param(
                {"name": "c", "instruction": "d", "labels": {}},
                "at least one label",
                id="empty-labels",
            ),
            pytest.param(
                {"name": "c", "instruction": "d", "labels": ["a", "b"]},
                "labels must be a label->description dict",
                id="list-labels",
            ),
            pytest.param(
                {"name": "c", "instruction": "d", "labels": {"a": None}, "score_map": {"z": 1}},
                "score_map has labels not in labels",
                id="score-map-unknown-label",
            ),
        ],
    )
    def test_criterion_validation(self, criterion, match):
        with pytest.raises(ValueError, match=match):
            _validate_criterion(criterion)

    @pytest.mark.parametrize("choices", [[], {}, None], ids=["empty-list", "empty-dict", "none"])
    def test_classification_evaluator_rejects_empty_choices(self, choices):
        """Invalid choices fail at construction, before any LLM call."""
        with pytest.raises(ValueError, match=r"^Labels must be a non-empty list or dictionary\.$"):
            ClassificationEvaluator(
                name="test_evaluator",
                llm=MockLLM(),
                prompt_template="Test template with {input}",
                choices=choices,
            )

    @pytest.mark.parametrize(
        "choices,label,message",
        [
            pytest.param(
                {"good": "1", "bad": "0"}, "good", "non-numeric score '1'", id="string score"
            ),
            pytest.param(
                {"good": None, "bad": 0.0}, "good", "non-numeric score None", id="None score"
            ),
            pytest.param(
                {"good": ("high", "Good result"), "bad": ("low", "Bad result")},
                "good",
                "non-numeric score 'high'",
                id="string score in tuple",
            ),
            pytest.param(
                {"good": (1.0,), "bad": (0.0,)},
                "good",
                "must be a \\(score, description\\) tuple",
                id="tuple without description",
            ),
            pytest.param(
                {"good": (1.0, "Good result", "extra"), "bad": (0.0, "Bad result", "extra")},
                "good",
                "must be a \\(score, description\\) tuple",
                id="tuple with extra item",
            ),
            pytest.param(
                {"good": (1.0, 5), "bad": (0.0, 6)},
                "good",
                "must be a \\(score, description\\) tuple",
                id="non-string description",
            ),
            pytest.param(
                {"good": 1.0, "bad": "0"},
                "bad",
                "non-numeric score '0'",
                id="string score on a later label",
            ),
            pytest.param(
                {"good": (1.0, "Good result"), "bad": (0.0,)},
                "bad",
                "must be a \\(score, description\\) tuple",
                id="short tuple on a later label",
            ),
        ],
    )
    def test_classification_evaluator_rejects_malformed_choice_values(
        self, choices, label, message
    ):
        """Malformed scores or tuples fail at construction, naming the first bad label."""
        with pytest.raises(ValueError, match=rf"choices\['{label}'\] .*{message}"):
            ClassificationEvaluator(
                name="test_evaluator",
                llm=MockLLM(),
                prompt_template="Test template with {input}",
                choices=choices,
            )

    @pytest.mark.parametrize(
        "choices",
        [
            pytest.param({"good": 1, "bad": 0}, id="int scores"),
            pytest.param({"good": np.float64(1.0), "bad": np.int64(0)}, id="numpy scores"),
            pytest.param({"good": (1, "Good result"), "bad": (0.5, "Bad result")}, id="tuples"),
        ],
    )
    def test_classification_evaluator_accepts_numeric_choice_values(self, choices):
        """Any real-number score is accepted, including NumPy scalars."""
        evaluator = ClassificationEvaluator(
            name="test_evaluator",
            llm=MockLLM(),
            prompt_template="Test template with {input}",
            choices=choices,
        )
        assert _criterion_label_score_map(evaluator.criteria[0]) == {
            label: (value[0] if isinstance(value, tuple) else value)
            for label, value in choices.items()
        }

    def test_classification_evaluator_evaluate_success(self):
        """Test successful classification evaluation."""
        llm = MockLLM()
        template = "Test template with {input}"
        choices = ["good", "bad"]

        evaluator = ClassificationEvaluator(
            name="test_evaluator", llm=llm, prompt_template=template, choices=choices
        )

        result = evaluator._evaluate({"input": "test"})

        assert len(result) == 1
        assert result[0].name == "test_evaluator"

    def test_classification_evaluator_llm_judge_has_llm_kind(self):
        """An LLM-backed classifier tags its evaluator and Scores as kind 'llm'."""
        evaluator = ClassificationEvaluator(
            name="test_evaluator",
            llm=MockLLM(),
            prompt_template="Test template with {input}",
            choices=["good", "bad"],
        )

        assert evaluator.kind == "llm"
        [score] = evaluator._evaluate({"input": "test"})
        assert score.kind == "llm"

    def test_classification_evaluator_decision_judge_has_decision_kind(self):
        """A DecisionModel-backed classifier tags its evaluator and Scores as kind 'decision'."""
        evaluator = ClassificationEvaluator(
            name="test_evaluator",
            llm=MockDecisionModel(),
            prompt_template="Test template with {input}",
            choices=["good", "bad"],
        )

        assert evaluator.kind == "decision"
        [score] = evaluator._evaluate({"input": "test"})
        assert score.kind == "decision"

    def test_classification_evaluator_evaluate_with_score_map(self):
        """Test classification evaluation with score mapping."""
        llm = MockLLM()
        template = "Test template with {input}"
        choices = {"good": 1.0, "bad": 0.0}

        evaluator = ClassificationEvaluator(
            name="test_evaluator", llm=llm, prompt_template=template, choices=choices
        )

        result = evaluator._evaluate({"input": "test"})

        assert len(result) == 1
        assert result[0].score == 1.0

    def test_classification_evaluator_invalid_label(self):
        """An invalid label becomes a failure Score (no score/label), not an exception."""
        llm = MockLLM()
        llm.generate_classifications = MagicMock(
            return_value=ClassificationResponse(
                results={"test_evaluator": ClassificationResult(label="invalid")}
            )
        )

        template = "Test template with {input}"
        choices = ["good", "bad"]

        evaluator = ClassificationEvaluator(
            name="test_evaluator", llm=llm, prompt_template=template, choices=choices
        )

        [score] = evaluator._evaluate({"input": "test"})
        assert score.score is None
        assert score.label is None
        assert "received invalid label" in score.explanation
        assert score.metadata["failure_kind"] == "invalid_label"

    @pytest.mark.asyncio
    async def test_classification_evaluator_async_evaluate_success(self):
        """Test successful async classification evaluation."""
        llm = MockLLM()
        template = "Test template with {input}"
        choices = ["good", "bad"]

        evaluator = ClassificationEvaluator(
            name="test_evaluator", llm=llm, prompt_template=template, choices=choices
        )

        result = await evaluator._async_evaluate({"input": "test"})

        assert len(result) == 1
        assert result[0].name == "test_evaluator"

    def test_classification_evaluator_with_message_list_template(self):
        """Test ClassificationEvaluator with message list template."""
        llm = MockLLM()
        messages = [
            {"role": "system", "content": "You are {role}"},
            {"role": "user", "content": "Classify this: {text}"},
        ]
        choices = ["good", "bad"]  # Use labels that match MockLLM's return value

        evaluator = ClassificationEvaluator(
            name="sentiment", llm=llm, prompt_template=messages, choices=choices
        )

        # Verify the template is stored correctly as PromptTemplate
        assert isinstance(evaluator.prompt_template, PromptTemplate)
        assert set(evaluator.prompt_template.variables) == {"role", "text"}

        # Verify the required fields were extracted correctly
        assert set(evaluator._get_required_fields(None)) == {"role", "text"}

        # Verify evaluation works with message list template
        result = evaluator._evaluate({"role": "a classifier", "text": "hello world"})

        assert len(result) == 1
        assert result[0].name == "sentiment"
        assert result[0].label == "good"  # MockLLM returns "good"

    def test_multiple_criteria_return_one_score_each(self):
        """A List[Criterion] evaluator yields one Score per criterion, each with its own
        name, score map, and direction."""
        evaluator = ClassificationEvaluator(
            name="review",
            llm=MockLLM(),
            prompt_template="review: {text}",
            choices=[
                Criterion(
                    name="helpfulness",
                    instruction="How helpful?",
                    labels={"good": None, "bad": None},
                    score_map={"good": 1, "bad": 0},
                ),
                Criterion(
                    name="accuracy",
                    instruction="How accurate?",
                    labels={"right": None, "wrong": None},
                    direction="minimize",
                ),
            ],
        )

        scores = evaluator._evaluate({"text": "..."})

        assert [s.name for s in scores] == ["helpfulness", "accuracy"]
        # MockLLM returns each criterion's first label.
        assert scores[0].label == "good" and scores[0].score == 1
        assert scores[1].label == "right" and scores[1].score is None
        assert scores[0].direction == "maximize"  # inherited from the evaluator default
        assert scores[1].direction == "minimize"  # per-criterion override
        assert all(s.metadata["model"] == "test-model" for s in scores)

    async def test_multiple_criteria_async(self):
        evaluator = ClassificationEvaluator(
            name="review",
            llm=MockLLM(),
            prompt_template="review: {text}",
            choices=[
                Criterion(name="a", instruction="qa", labels={"x": None, "y": None}),
                Criterion(name="b", instruction="qb", labels={"x": None, "y": None}),
            ],
        )

        scores = await evaluator._async_evaluate({"text": "..."})

        assert [s.name for s in scores] == ["a", "b"]

    def test_multiple_criteria_invalid_label_isolates_the_failure(self):
        """An off-list label for one criterion fails only that criterion; siblings are kept."""
        llm = MockLLM()
        llm.generate_classifications = MagicMock(
            return_value=ClassificationResponse(
                results={
                    "a": ClassificationResult(label="x"),
                    "b": ClassificationResult(label="nope"),  # invalid for criterion b
                }
            )
        )
        evaluator = ClassificationEvaluator(
            name="review",
            llm=llm,
            prompt_template="review: {text}",
            choices=[
                Criterion(name="a", instruction="qa", labels={"x": None, "y": None}),
                Criterion(name="b", instruction="qb", labels={"x": None, "y": None}),
            ],
        )

        scores = {s.name: s for s in evaluator._evaluate({"text": "..."})}
        # Sibling 'a' is a normal Score; 'b' is an isolated failure (no score/label).
        assert scores["a"].label == "x"
        assert scores["b"].score is None
        assert scores["b"].label is None
        assert scores["b"].metadata["failure_kind"] == "invalid_label"
        assert "'b' received invalid label 'nope'" in scores["b"].explanation

    def test_multi_criterion_requires_non_empty_description(self):
        """User-supplied criteria must each carry a non-empty instruction (the question)."""
        with pytest.raises(ValueError, match="non-empty instruction"):
            ClassificationEvaluator(
                name="review",
                llm=MockLLM(),
                prompt_template="review: {text}",
                choices=[Criterion(name="a", instruction="", labels={"x": None, "y": None})],
            )

    def test_criteria_list_forwards_description_and_resolves_method(self, openai_api_key):
        """The List[Criterion] path must send each criterion's ``instruction`` to the backend as
        that property's ``description``, omit the ``explanation`` property when
        ``include_explanation=False``, and pick ``TOOL_CALLING`` for criteria whose choices
        carry descriptions. ``MockLLM`` can't catch these because it ignores both the schema
        and the ``method`` kwarg, so use a real ``LLM`` with only ``generate_object`` stubbed."""
        from phoenix.evals import LLM

        llm = LLM(provider="openai", model="gpt-4o", client="openai")
        llm._sync_adapter = MagicMock()
        llm._sync_adapter.generate_object.return_value = {"relevance": {"label": "relevant"}}

        criterion = Criterion(
            name="relevance",
            instruction="Is the answer relevant to the question?",
            labels={
                "relevant": "The answer addresses the question.",
                "irrelevant": "The answer does not address the question.",
            },
            score_map={"relevant": 1, "irrelevant": 0},
        )
        evaluator = ClassificationEvaluator(
            name="my eval",
            llm=llm,
            prompt_template="judge: {x}",
            choices=[criterion],
            include_explanation=False,
        )

        [score] = evaluator._evaluate({"x": "1"})
        assert score.name == "relevance" and score.label == "relevant" and score.score == 1

        args, kwargs = llm._sync_adapter.generate_object.call_args
        schema = args[1]
        prop = schema["properties"]["relevance"]

        # instruction reaches the backend as the criterion property's description (instructions).
        assert prop["description"] == criterion["instruction"]
        # include_explanation=False => no explanation property on the criterion object.
        assert "explanation" not in prop["properties"]
        # choices carrying descriptions => TOOL_CALLING, not AUTO.
        assert kwargs["method"] == ObjectGenerationMethod.TOOL_CALLING

    def test_choices_list_mixing_criterion_and_string_raises(self):
        """A list mixing a Criterion with plain strings is rejected, not silently filtered."""
        with pytest.raises(ValueError, match="mixing them is not supported"):
            ClassificationEvaluator(
                name="e",
                llm=MockLLM(),
                prompt_template="t {x}",
                choices=[Criterion(name="q", instruction="d", labels={"a": None, "b": None}), "a"],
            )

    def test_legacy_empty_name_evaluator_constructs_and_evaluates(self):
        """Regression: a legacy (non-List[Criterion]) evaluator with an empty name constructed
        and evaluated on ``main``. The refactor wraps legacy choices in an internally-built
        Criterion, so the Criterion name check must not leak onto legacy evaluators."""
        evaluator = ClassificationEvaluator(
            name="",
            llm=MockLLM(),
            prompt_template="t {x}",
            choices=["good", "bad"],
        )
        [score] = evaluator._evaluate({"x": "1"})
        assert score.name == "" and score.label == "good"

    def test_criteria_list_rejects_empty_name(self):
        """The List[Criterion] format still rejects an empty criterion name."""
        with pytest.raises(ValueError, match="Criterion.name must be a non-empty string"):
            ClassificationEvaluator(
                name="e",
                llm=MockLLM(),
                prompt_template="t {x}",
                choices=[Criterion(name="", instruction="d", labels={"a": None, "b": None})],
            )

    def test_multi_criterion_rejects_duplicate_names(self):
        """Two criteria sharing a name would collapse to one question, so it is rejected."""
        with pytest.raises(ValueError, match="names must be unique.*'q'"):
            ClassificationEvaluator(
                name="review",
                llm=MockLLM(),
                prompt_template="review: {text}",
                choices=[
                    Criterion(name="q", instruction="d", labels={"a": None, "b": None}),
                    Criterion(name="q", instruction="d2", labels={"a": None, "c": None}),
                ],
            )


class TestCreateEvaluatorAsync:
    """Test async support in create_evaluator decorator."""

    @pytest.mark.asyncio
    async def test_create_evaluator_with_async_function(self):
        @create_evaluator(name="async_test", kind="code")
        async def async_eval(output: str) -> float:
            return len(output) * 2

        result = await async_eval.async_evaluate({"output": "hello"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "async_test"
        assert score.score == 10
        assert score.kind == "code"

    @pytest.mark.asyncio
    async def test_async_evaluator_call_returns_awaitable(self):
        @create_evaluator(name="async_call_test", kind="code")
        async def async_eval(output: str) -> float:
            return len(output)

        result = await async_eval("test")
        assert result == 4

    @pytest.mark.asyncio
    async def test_async_evaluator_preserves_original_function_behavior(self):
        @create_evaluator(name="async_preserve_test", kind="code")
        async def async_eval(text: str, multiplier: int = 2) -> float:
            return len(text) * multiplier

        result = await async_eval("hello", 3)
        assert result == 15

        result_default = await async_eval("test")
        assert result_default == 8

    def test_async_evaluator_sync_evaluate_raises_error(self):
        @create_evaluator(name="async_error_test", kind="code")
        async def async_eval(output: str) -> float:
            return len(output)

        with pytest.raises(NotImplementedError, match="Async evaluator must use async_evaluate"):
            async_eval.evaluate({"output": "test"})

    @pytest.mark.asyncio
    async def test_async_evaluator_with_score_object(self):
        @create_evaluator(name="async_score_test", kind="llm", direction="minimize")
        async def async_eval(input_text: str) -> Score:
            return Score(score=0.5, label="test", explanation="async result")

        result = await async_eval.async_evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "async_score_test"
        assert score.score == 0.5
        assert score.label == "test"
        assert score.explanation == "async result"
        assert score.kind == "llm"
        assert score.direction == "minimize"

    @pytest.mark.asyncio
    async def test_async_evaluator_with_tuple_return(self):
        @create_evaluator(name="async_tuple_test", kind="code")
        async def async_eval(output: str) -> tuple:
            return (0.8, "good", "This is an async evaluation result")

        result = await async_eval.async_evaluate({"output": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.score == 0.8
        assert score.label == "good"
        assert score.explanation == "This is an async evaluation result"


class TestCreateEvaluatorDecorator:
    """Test the enhanced create_evaluator decorator with various return types."""

    def test_sync_evaluator_call_preserves_original_function(self):
        @create_evaluator(name="sync_call_test", kind="code")
        def sync_eval(text: str, multiplier: int = 2) -> float:
            return len(text) * multiplier

        result = sync_eval("hello", 3)
        assert result == 15

        result_default = sync_eval("test")
        assert result_default == 8

    def test_create_evaluator_with_score_object(self):
        """Test create_evaluator with Score object return."""

        @create_evaluator(name="test_evaluator", kind="code", direction="maximize")
        def test_func(input_text: str) -> Score:
            return Score(score=0.8, label="good", explanation="test explanation")

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "test_evaluator"
        assert score.score == 0.8
        assert score.label == "good"
        assert score.explanation == "test explanation"
        assert score.kind == "code"
        assert score.direction == "maximize"

    def test_create_evaluator_with_number_return(self):
        """Test create_evaluator with number return."""

        @create_evaluator(name="number_evaluator", kind="code")
        def test_func(input_text: str) -> float:
            return 0.75

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "number_evaluator"
        assert score.score == 0.75
        assert score.label is None
        assert score.explanation is None

    def test_create_evaluator_with_boolean_return(self):
        """Test create_evaluator with boolean return."""

        @create_evaluator(name="boolean_evaluator", kind="code")
        def test_func(input_text: str) -> bool:
            return True

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "boolean_evaluator"
        assert score.score == 1.0  # True converted to 1.0
        assert score.label == "True"
        assert score.explanation is None

    def test_create_evaluator_with_short_string_return(self):
        """Test create_evaluator with short string return (≤3 words)."""

        @create_evaluator(name="short_string_evaluator", kind="code")
        def test_func(input_text: str) -> str:
            return "good"

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "short_string_evaluator"
        assert score.score is None
        assert score.label == "good"
        assert score.explanation is None

    def test_create_evaluator_with_long_string_return(self):
        """Test create_evaluator with long string return (≥4 words)."""

        @create_evaluator(name="long_string_evaluator", kind="code")
        def test_func(input_text: str) -> str:
            return "This is a much longer explanation that should go into the explanation field"

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "long_string_evaluator"
        assert score.score is None
        assert score.label is None
        assert (
            score.explanation
            == "This is a much longer explanation that should go into the explanation field"
        )

    def test_create_evaluator_with_dictionary_return(self):
        """Test create_evaluator with dictionary return."""

        @create_evaluator(name="dict_evaluator", kind="code")
        def test_func(input_text: str) -> dict:
            return {
                "score": 0.9,
                "label": "excellent",
                "explanation": "This is a detailed explanation",
            }

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "dict_evaluator"
        assert score.score == 0.9
        assert score.label == "excellent"
        assert score.explanation == "This is a detailed explanation"

    def test_create_evaluator_with_dictionary_return_preserves_metadata(self):
        """Dictionary results keep their metadata, like a returned Score does."""
        metadata = {"probabilities": {"correct": 0, "incorrect": 1}}

        @create_evaluator(name="dict_evaluator", kind="code")
        def test_func(input_text: str) -> dict:
            return {"score": 0, "label": "incorrect", "metadata": metadata}

        score = test_func.evaluate({"input_text": "test"})[0]

        assert score.metadata["probabilities"] == metadata["probabilities"]

    @pytest.mark.asyncio
    async def test_async_create_evaluator_with_dictionary_return_preserves_metadata(self):
        """Async evaluators keep the metadata of dictionary results too."""
        metadata = {"probabilities": {"correct": 0, "incorrect": 1}}

        @create_evaluator(name="dict_evaluator", kind="code")
        async def test_func(input_text: str) -> dict:
            return {"score": 0, "label": "incorrect", "metadata": metadata}

        score = (await test_func.async_evaluate({"input_text": "test"}))[0]

        assert score.metadata["probabilities"] == metadata["probabilities"]

    def test_create_evaluator_with_tuple_return(self):
        """Test create_evaluator with tuple return."""

        @create_evaluator(name="tuple_evaluator", kind="code")
        def test_func(input_text: str) -> tuple:
            return (0.85, "very good", "This is a comprehensive evaluation")

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "tuple_evaluator"
        assert score.score == 0.85
        assert score.label == "very good"
        assert score.explanation == "This is a comprehensive evaluation"

    @pytest.mark.parametrize(
        ("returned", "expected_score", "expected_label"),
        [
            ((0.8, True), 0.8, "True"),
            ((True, 0.8), 0.8, "True"),
            ((False, 0.25), 0.25, "False"),
            ((1, False), 1, "False"),
            ((True,), 1.0, "True"),
            ((True, False), 0.0, "True"),
            ((0.8,), 0.8, None),
        ],
    )
    def test_create_evaluator_tuple_number_and_bool_ignore_order(
        self, returned, expected_score, expected_label
    ):
        """A bool is the label and a number is the score, whichever comes first."""

        @create_evaluator(name="order_evaluator", kind="code")
        def test_func(input_text: str) -> tuple:
            return returned

        score = test_func.evaluate({"input_text": "test"})[0]
        assert score.score == expected_score
        assert score.label == expected_label

    @pytest.mark.parametrize(
        ("returned", "expected_score", "expected_label"),
        [
            pytest.param(np.int64(3), 3, None, id="np.int64"),
            pytest.param(np.float32(0.25), 0.25, None, id="np.float32"),
            pytest.param(np.bool_(True), 1.0, "True", id="np.bool_"),
            pytest.param((np.float32(0.5), "good"), 0.5, "good", id="tuple with np.float32"),
            pytest.param((np.int64(2), "fine"), 2, "fine", id="tuple with np.int64"),
            pytest.param({"score": np.int64(2), "label": "ok"}, 2, "ok", id="dict with np.int64"),
            pytest.param(Score(score=np.int64(2), label="ok"), 2, "ok", id="Score with np.int64"),
        ],
    )
    def test_create_evaluator_with_numpy_scalar_return(
        self, returned: Any, expected_score: float, expected_label: Optional[str]
    ) -> None:
        """NumPy scalars, as returned by NumPy and pandas code, are numbers and booleans."""

        @create_evaluator(name="numpy_scalar_evaluator", kind="code")
        def test_func(input_text: str) -> Any:
            return returned

        (score,) = test_func.evaluate({"input_text": "test"})

        assert score.score == expected_score
        assert type(score.score) in (int, float)
        assert score.label == expected_label
        json.dumps(score.to_dict())

    def test_create_evaluator_with_mixed_tuple_return(self):
        """Test create_evaluator with mixed tuple including nested dict."""

        @create_evaluator(name="mixed_tuple_evaluator", kind="code")
        def test_func(input_text: str) -> tuple:
            return (0.7, {"score": 0.8, "label": "mixed"}, "This is a final explanation")

        with pytest.raises(ValueError):
            test_func.evaluate({"input_text": "test"})

    def test_create_evaluator_with_unsupported_type_raises_error(self):
        """Test create_evaluator raises error for unsupported return types."""

        @create_evaluator(name="unsupported_evaluator", kind="code")
        def test_func(input_text: str) -> list:
            return [1, 2, 3]

        with pytest.raises(ValueError):
            test_func.evaluate({"input_text": "test"})

    def test_create_evaluator_with_unsupported_type_error_message(self):
        """Test create_evaluator provides informative error message for unsupported types."""

        @create_evaluator(name="error_test_evaluator", kind="code")
        def test_func(input_text: str) -> set:
            return {1, 2, 3}

        with pytest.raises(ValueError) as exc_info:
            test_func.evaluate({"input_text": "test"})

        error_message = str(exc_info.value)
        assert "Unsupported return type 'set' for evaluator 'error_test_evaluator'" in error_message
        assert "{1, 2, 3}" in error_message  # Shows the actual value that caused the error

    def test_create_evaluator_with_input_mapping(self):
        """Test create_evaluator with input mapping."""

        @create_evaluator(name="mapping_evaluator", kind="code")
        def test_func(input_text: str) -> float:
            return 0.8

        result = test_func.evaluate(
            {"user_input": "test"}, input_mapping={"input_text": "user_input"}
        )

        assert len(result) == 1
        score = result[0]
        assert score.name == "mapping_evaluator"
        assert score.score == 0.8

    @pytest.mark.parametrize(
        "return_value,expected_score,expected_label,expected_explanation",
        [
            pytest.param(0.5, 0.5, None, None, id="Float number"),
            pytest.param(42, 42, None, None, id="Integer number"),
            pytest.param(False, 0.0, "False", None, id="Boolean False"),
            pytest.param(True, 1.0, "True", None, id="Boolean True"),
            pytest.param("good", None, "good", None, id="Short string"),
            pytest.param("very good", None, "very good", None, id="Two word string"),
            pytest.param("This is a test", None, None, "This is a test", id="Three word string"),
            pytest.param(
                "This is a longer test", None, None, "This is a longer test", id="Four word string"
            ),
        ],
    )
    def test_create_evaluator_various_return_types(
        self, return_value, expected_score, expected_label, expected_explanation
    ):
        """Test create_evaluator with various return types using parametrization."""

        @create_evaluator(name="param_test_evaluator", kind="code")
        def test_func(input_text: str):
            return return_value

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "param_test_evaluator"
        assert score.score == expected_score
        assert score.label == expected_label
        assert score.explanation == expected_explanation

    def test_create_evaluator_preserves_metadata(self):
        """Test that create_evaluator preserves metadata when Score object is returned."""

        @create_evaluator(name="metadata_evaluator", kind="code")
        def test_func(input_text: str) -> Score:
            return Score(
                score=0.8, label="good", explanation="test", metadata={"custom_key": "custom_value"}
            )

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        # Check custom metadata is preserved
        assert score.metadata["custom_key"] == "custom_value"
        # trace_id may be added by tracing if a valid span context exists
        # but we don't require it to be present

    def test_create_evaluator_with_custom_kind_and_direction(self):
        """Test create_evaluator with custom kind and direction."""

        @create_evaluator(name="custom_evaluator", kind="llm", direction="minimize")
        def test_func(input_text: str) -> float:
            return 0.3

        result = test_func.evaluate({"input_text": "test"})

        assert len(result) == 1
        score = result[0]
        assert score.name == "custom_evaluator"
        assert score.kind == "llm"
        assert score.direction == "minimize"
        assert score.score == 0.3


class TestFactoryFunctions:
    """Test factory functions."""

    @pytest.mark.parametrize(
        "choices,expected_labels",
        [
            pytest.param(["good", "bad"], {"good": None, "bad": None}, id="List choices"),
            pytest.param({"good": 1.0, "bad": 0.0}, {"good": None, "bad": None}, id="Dict choices"),
        ],
    )
    def test_create_classifier_basic(self, choices, expected_labels):
        """Test create_classifier factory function."""
        llm = MockLLM()
        template = "Test template with {input}"

        evaluator = create_classifier(
            name="test_classifier", prompt_template=template, llm=llm, choices=choices
        )

        assert isinstance(evaluator, ClassificationEvaluator)
        assert evaluator.name == "test_classifier"
        assert evaluator.criteria[0]["labels"] == expected_labels
        assert evaluator.llm == llm

    @pytest.mark.parametrize("choices", [[], {}, None], ids=["empty-list", "empty-dict", "none"])
    def test_create_classifier_rejects_empty_choices(self, choices):
        """The public factory shares the evaluator's early validation."""
        with pytest.raises(ValueError, match=r"^Labels must be a non-empty list or dictionary\.$"):
            create_classifier(
                name="test_classifier",
                prompt_template="Test template with {input}",
                llm=MockLLM(),
                choices=choices,
            )


class TestIntrospectionAndSchema:
    """Tests for describe() based on input_schema inference."""

    def test_describe_for_simple_decorator(self):
        @create_evaluator(name="simple_eval")
        def simple_eval(output: str, expected: str) -> Score:
            return Score(score=1.0)

        schema = simple_eval.describe()
        assert schema["input_schema"]["type"] == "object"
        assert set(schema["input_schema"]["required"]) == {"output", "expected"}
        assert schema["input_schema"]["properties"]["output"]["type"] == "string"
        assert schema["input_schema"]["properties"]["expected"]["type"] == "string"

    def test_describe_optional_and_defaults(self):
        @create_evaluator(name="opt_eval")
        def opt_eval(a: str, b: str or None = None, k: int = 1) -> Score:
            return Score(score=1.0)

        schema = opt_eval.describe()
        assert set(schema["input_schema"]["properties"].keys()) == {"a", "b", "k"}
        # Only 'a' should be required
        assert set(schema["input_schema"]["required"]) == {"a"}
        assert schema["input_schema"]["properties"]["k"]["type"] in {"integer", "number"}

    def test_describe_criteria_empty_for_non_classification(self):
        @create_evaluator(name="simple_eval", direction="maximize")
        def simple_eval(output: str) -> Score:
            return Score(score=1.0)

        # A non-classification evaluator has no criteria.
        assert simple_eval.describe()["criteria"] == []

    def test_describe_criteria_single_criterion_classifier(self):
        evaluator = ClassificationEvaluator(
            name="relevance",
            llm=MockLLM(),
            prompt_template="judge: {x}",
            choices={"relevant": (1, "addresses it"), "irrelevant": 0},
        )
        [criterion] = evaluator.describe()["criteria"]
        assert criterion["name"] == "relevance"
        assert "kind" not in criterion  # kind is the evaluator's, at the top level only
        # labels is a uniform {label: description|None} map.
        assert criterion["labels"] == {"relevant": "addresses it", "irrelevant": None}
        assert criterion["score_map"] == {"relevant": 1, "irrelevant": 0}

    def test_describe_criteria_multi_criterion_one_entry_each(self):
        evaluator = ClassificationEvaluator(
            name="quality",
            llm=MockLLM(),
            prompt_template="review: {x}",
            direction="maximize",
            choices=[
                Criterion(
                    name="helpfulness",
                    instruction="How helpful?",
                    labels={"poor": None, "good": None},
                ),
                Criterion(
                    name="accuracy",
                    instruction="How accurate?",
                    labels={"wrong": None, "right": None},
                    score_map={"wrong": 0, "right": 1},
                    direction="minimize",
                ),
            ],
        )
        criteria = evaluator.describe()["criteria"]
        assert [c["name"] for c in criteria] == ["helpfulness", "accuracy"]
        # Per-criterion direction is reflected (inherited vs explicit).
        assert criteria[0]["direction"] == "maximize"
        assert criteria[1]["direction"] == "minimize"
        # Bare label list -> all-None label map, no score map.
        assert criteria[0]["labels"] == {"poor": None, "good": None}
        assert criteria[0].get("score_map") is None
        assert criteria[1]["score_map"] == {"wrong": 0, "right": 1}


class TestScoreNames:
    """Covers the score names an evaluator declares and the check on the scores it returns."""

    class DeclaredScoresEvaluator(Evaluator):
        def __init__(self, *, declared_names: Sequence[str], returned_names: List[str]):
            super().__init__(name="custom", kind="code")
            self._declared_names = declared_names
            self._returned_names = returned_names

        @property
        def score_names(self) -> Any:
            return self._declared_names

        def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
            return [Score(name=name, score=1.0) for name in self._returned_names]

    async def _evaluate(self, evaluator: Evaluator, *, run_async: bool) -> List[Score]:
        eval_input = {"text": "hello"}
        input_mapping = {"text": "text"}
        if run_async:
            return await evaluator.async_evaluate(eval_input, input_mapping)
        return evaluator.evaluate(eval_input, input_mapping)

    def test_defaults_to_the_evaluator_name(self):
        @create_evaluator(name="text_length")
        def text_length(text: str) -> int:
            return len(text)

        assert text_length.score_names == ["text_length"]

    def test_single_criterion_classifier_uses_the_evaluator_name(self):
        evaluator = create_classifier(
            name="relevance",
            llm=MockLLM(),
            prompt_template="judge: {text}",
            choices=["relevant", "irrelevant"],
        )
        assert evaluator.score_names == ["relevance"]

    def test_criteria_list_uses_the_criterion_names_in_order(self):
        evaluator = ClassificationEvaluator(
            name="review",
            llm=MockLLM(),
            prompt_template="review: {text}",
            choices=[
                Criterion(name="helpful", instruction="qa", labels={"yes": None, "no": None}),
                Criterion(name="accurate", instruction="qb", labels={"yes": None, "no": None}),
            ],
        )
        assert evaluator.score_names == ["helpful", "accurate"]
        assert [score.name for score in evaluator.evaluate({"text": "hello"})] == [
            "helpful",
            "accurate",
        ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("run_async", [False, True], ids=["sync", "async"])
    @pytest.mark.parametrize(
        "returned_names",
        [
            pytest.param(["first", "second", "third"], id="undeclared"),
            pytest.param(["first"], id="missing"),
            pytest.param(["second", "first"], id="reordered"),
        ],
    )
    async def test_warns_when_returned_scores_do_not_match(
        self, returned_names: List[str], run_async: bool
    ):
        evaluator = self.DeclaredScoresEvaluator(
            declared_names=["first", "second"], returned_names=returned_names
        )
        with pytest.warns(UserWarning, match="score_names") as warning_records:
            scores = await self._evaluate(evaluator, run_async=run_async)

        assert [score.name for score in scores] == returned_names
        [warning_record] = warning_records
        message = str(warning_record.message)
        assert "'custom'" in message
        assert str(returned_names) in message
        assert str(["first", "second"]) in message

    @pytest.mark.asyncio
    @pytest.mark.parametrize("run_async", [False, True], ids=["sync", "async"])
    async def test_warning_for_an_llm_evaluator_points_at_the_caller(self, run_async: bool):
        class CustomLLMEvaluator(LLMEvaluator):
            def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
                return [Score(name="undeclared", score=1.0)]

            async def _async_evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
                return self._evaluate(eval_input)

        evaluator = CustomLLMEvaluator(name="custom", llm=MockLLM(), prompt_template="{text}")
        with pytest.warns(UserWarning, match="score_names") as warning_records:
            await self._evaluate(evaluator, run_async=run_async)

        assert [record.filename for record in warning_records] == [__file__]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("run_async", [False, True], ids=["sync", "async"])
    @pytest.mark.parametrize("declared_names", [["first", "second"], ("first", "second")])
    async def test_does_not_warn_when_returned_scores_match(
        self, declared_names: Sequence[str], run_async: bool
    ):
        evaluator = self.DeclaredScoresEvaluator(
            declared_names=declared_names, returned_names=["first", "second"]
        )
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            await self._evaluate(evaluator, run_async=run_async)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("run_async", [False, True], ids=["sync", "async"])
    @pytest.mark.parametrize(
        "result",
        [
            pytest.param(None, id="none"),
            pytest.param([], id="empty"),
            pytest.param(Score(name="custom", score=1.0), id="bare-score"),
            pytest.param(0.5, id="number"),
            pytest.param([{"name": "custom", "score": 1.0}], id="dicts"),
            pytest.param([Score(name="custom", score=1.0), None], id="score-and-none"),
        ],
    )
    async def test_does_not_enforce_the_return_type_of_evaluate(
        self, result: Any, run_async: bool, monkeypatch: pytest.MonkeyPatch
    ):
        # Adding a trace ID requires a list of scores, and other tests set a global tracer
        # provider.
        monkeypatch.setattr(trace, "get_tracer_provider", NoOpTracerProvider)

        class CustomEvaluator(Evaluator):
            def _evaluate(self, eval_input: Dict[str, Any]) -> Any:
                return result

        evaluator = CustomEvaluator(name="custom", kind="code")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert await self._evaluate(evaluator, run_async=run_async) is result


class TestEvaluatorRequiredFieldsAndBinding:
    """Covers required field inference and binding behavior."""

    class MinimalEvaluator(Evaluator):
        def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
            return [Score(name=self.name, score=1.0, kind=self.kind)]

    def test_required_fields_from_mapping_when_no_schema(self):
        e = self.MinimalEvaluator(name="min", kind="code")
        payload = {"in": {"msg": "hi"}}
        mapping = {"text": lambda row: row["in"]["msg"].upper()}

        # Without mapping and without schema -> error
        with pytest.raises(ValueError, match="Cannot determine input fields"):
            e.evaluate(payload)

        # With mapping keys -> accepted
        scores = e.evaluate(payload, input_mapping=mapping)
        assert len(scores) == 1 and scores[0].score == 1.0

    def test_bound_evaluator_evaluate_and_describe(self):
        @create_evaluator(name="emph")
        def emph(text: str) -> Score:
            return Score(score=float(len(text) > 0))

        mapping = {"text": lambda row: row["raw"]["value"].strip()}
        payload = {"raw": {"value": " hello "}}

        from phoenix.evals.evaluators import bind_evaluator

        be = bind_evaluator(evaluator=emph, input_mapping=mapping)
        # Evaluate through bound mapping
        scores = be.evaluate(payload)
        assert len(scores) == 1 and scores[0].score == 1.0
        # Introspection passthrough
        assert be.describe()["name"] == "emph"


class TestEvaluateDataframe:
    """Test the evaluate_dataframe function with various DataFrame index types."""

    class MockEvaluator(Evaluator):
        """Mock evaluator for testing evaluate_dataframe."""

        def __init__(self, name: str = "mock_evaluator", score_value: float = 0.8):
            from pydantic import create_model

            # Create a simple input schema that accepts any fields
            InputModel = create_model("InputModel", text=(str, ...), reference=(str, ...))
            super().__init__(name=name, kind="code", input_schema=InputModel)
            self.score_value = score_value

        def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
            return [Score(name=self.name, score=self.score_value, explanation="Mock evaluation")]

    @pytest.fixture
    def mock_evaluator(self):
        """Fixture providing a mock evaluator."""
        return self.MockEvaluator()

    @pytest.fixture
    def sample_dataframe(self):
        """Fixture providing a sample DataFrame with continuous numeric index."""
        return pd.DataFrame(
            {
                "text": ["This is a test.", "Another test.", "Third test."],
                "reference": ["This is a test.", "Another test.", "Third test."],
            },
            index=[0, 1, 2],
        )

    def test_evaluate_dataframe_continuous_numeric_index(self, sample_dataframe, mock_evaluator):
        """Test evaluate_dataframe with continuous numeric index (baseline test)."""
        result_df = evaluate_dataframe(dataframe=sample_dataframe, evaluators=[mock_evaluator])

        # Verify original index is preserved
        assert list(result_df.index) == [0, 1, 2]

        # Verify original columns are preserved
        assert "text" in result_df.columns
        assert "reference" in result_df.columns

        # Verify new columns are added
        assert "mock_evaluator_execution_details" in result_df.columns
        assert "mock_evaluator_score" in result_df.columns

        # Verify all rows have scores
        assert result_df["mock_evaluator_score"].notna().all()

    def test_evaluate_dataframe_non_continuous_numeric_index(self, mock_evaluator):
        """Test evaluate_dataframe with non-continuous numeric index."""
        df = pd.DataFrame(
            {
                "text": ["This is a test.", "Another test.", "Third test."],
                "reference": ["This is a test.", "Another test.", "Third test."],
            },
            index=[10, 20, 30],
        )  # Non-continuous indices

        result_df = evaluate_dataframe(dataframe=df, evaluators=[mock_evaluator])

        # Verify original index is preserved
        assert list(result_df.index) == [10, 20, 30]

        # Verify scores are assigned to correct rows
        assert result_df["mock_evaluator_score"].notna().all()
        assert len(result_df) == 3

    def test_evaluate_dataframe_string_index(self, mock_evaluator):
        """Test evaluate_dataframe with string index."""
        df = pd.DataFrame(
            {
                "text": ["This is a test.", "Another test.", "Third test."],
                "reference": ["This is a test.", "Another test.", "Third test."],
            },
            index=["row_a", "row_b", "row_c"],
        )  # String indices

        result_df = evaluate_dataframe(dataframe=df, evaluators=[mock_evaluator])

        # Verify original index is preserved
        assert list(result_df.index) == ["row_a", "row_b", "row_c"]

        # Verify scores are assigned to correct rows
        assert result_df["mock_evaluator_score"].notna().all()
        assert len(result_df) == 3

    def test_evaluate_dataframe_mixed_index_types(self, mock_evaluator):
        """Test evaluate_dataframe with mixed index types."""
        df = pd.DataFrame(
            {
                "text": ["This is a test.", "Another test.", "Third test."],
                "reference": ["This is a test.", "Another test.", "Third test."],
            },
            index=[1, "b", 3.0],
        )  # Mixed types

        result_df = evaluate_dataframe(dataframe=df, evaluators=[mock_evaluator])

        # Verify original index is preserved
        assert list(result_df.index) == [1, "b", 3.0]

        # Verify scores are assigned to correct rows
        assert result_df["mock_evaluator_score"].notna().all()
        assert len(result_df) == 3

    def test_evaluate_dataframe_single_row(self, mock_evaluator):
        """Test evaluate_dataframe with single row DataFrame."""
        df = pd.DataFrame(
            {"text": ["Single test."], "reference": ["Single test."]}, index=[42]
        )  # Single row with non-zero index

        result_df = evaluate_dataframe(dataframe=df, evaluators=[mock_evaluator])

        # Verify original index is preserved
        assert list(result_df.index) == [42]

        # Verify scores are assigned
        assert result_df["mock_evaluator_score"].notna().all()
        assert len(result_df) == 1

    def test_evaluate_dataframe_empty_dataframe(self, mock_evaluator):
        """Test evaluate_dataframe with empty DataFrame."""
        df = pd.DataFrame({"text": [], "reference": []}, index=pd.Index([], dtype="int64"))

        result_df = evaluate_dataframe(dataframe=df, evaluators=[mock_evaluator])

        # Verify original index is preserved (empty)
        assert len(result_df.index) == 0
        assert len(result_df) == 0

        # Verify execution details column is added (scores column won't be added for empty DataFrame)
        assert "mock_evaluator_execution_details" in result_df.columns
        # Score column is not added for empty DataFrames since no evaluations occur

    def test_evaluate_dataframe_multiple_evaluators(self, sample_dataframe):
        """Test evaluate_dataframe with multiple evaluators."""
        evaluator1 = self.MockEvaluator("evaluator1", 0.8)
        evaluator2 = self.MockEvaluator("evaluator2", 0.9)

        result_df = evaluate_dataframe(
            dataframe=sample_dataframe, evaluators=[evaluator1, evaluator2]
        )

        # Verify original index is preserved
        assert list(result_df.index) == [0, 1, 2]

        # Verify both evaluators' columns are added
        assert "evaluator1_execution_details" in result_df.columns
        assert "evaluator1_score" in result_df.columns
        assert "evaluator2_execution_details" in result_df.columns
        assert "evaluator2_score" in result_df.columns

        # Verify scores are assigned correctly
        assert result_df["evaluator1_score"].notna().all()
        assert result_df["evaluator2_score"].notna().all()

    def test_evaluate_dataframe_execution_details_preserved(self, sample_dataframe, mock_evaluator):
        """Test that execution details are properly recorded."""
        result_df = evaluate_dataframe(dataframe=sample_dataframe, evaluators=[mock_evaluator])

        # Verify execution details column exists
        assert "mock_evaluator_execution_details" in result_df.columns

        # Verify execution details are recorded for all rows
        assert result_df["mock_evaluator_execution_details"].notna().all()

        # Verify execution details contain expected fields

        details = result_df["mock_evaluator_execution_details"].iloc[0]
        assert "status" in details
        assert "exceptions" in details
        assert "execution_seconds" in details

    def test_evaluate_dataframe_preserves_original_data(self, sample_dataframe, mock_evaluator):
        """Test that original DataFrame data is preserved."""
        original_text = sample_dataframe["text"].tolist()
        original_reference = sample_dataframe["reference"].tolist()

        result_df = evaluate_dataframe(dataframe=sample_dataframe, evaluators=[mock_evaluator])

        # Verify original data is unchanged
        assert result_df["text"].tolist() == original_text
        assert result_df["reference"].tolist() == original_reference

    def test_evaluate_dataframe_with_custom_parameters(self, sample_dataframe, mock_evaluator):
        """Test evaluate_dataframe with custom tqdm_bar_format and other parameters."""
        result_df = evaluate_dataframe(
            dataframe=sample_dataframe,
            evaluators=[mock_evaluator],
            tqdm_bar_format="Testing: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt}",
            exit_on_error=False,
            max_retries=5,
        )

        # Verify the function still works with custom parameters
        assert list(result_df.index) == [0, 1, 2]
        assert "mock_evaluator_score" in result_df.columns
        assert result_df["mock_evaluator_score"].notna().all()

    def test_evaluate_dataframe_large_dataframe(self, mock_evaluator):
        """Test evaluate_dataframe with a larger DataFrame."""
        # Create a larger DataFrame with non-continuous indices
        data = {
            "text": [f"Test text {i}" for i in range(100)],
            "reference": [f"Reference {i}" for i in range(100)],
        }
        df = pd.DataFrame(data, index=list(range(100, 200)))  # Indices 100-199

        result_df = evaluate_dataframe(dataframe=df, evaluators=[mock_evaluator])

        # Verify original index is preserved
        assert list(result_df.index) == list(range(100, 200))

        # Verify all rows have scores
        assert result_df["mock_evaluator_score"].notna().all()
        assert len(result_df) == 100

    def test_evaluate_dataframe_index_with_duplicates(self, mock_evaluator):
        """Test evaluate_dataframe with duplicate indices (edge case)."""
        df = pd.DataFrame(
            {
                "text": ["First test.", "Second test.", "Third test."],
                "reference": ["First test.", "Second test.", "Third test."],
            },
            index=[1, 1, 2],
        )  # Duplicate indices

        result_df = evaluate_dataframe(dataframe=df, evaluators=[mock_evaluator])

        # Verify original index is preserved (including duplicates)
        assert list(result_df.index) == [1, 1, 2]

        # Verify scores are assigned to all rows
        assert result_df["mock_evaluator_score"].notna().all()
        assert len(result_df) == 3

    def test_evaluate_dataframe_ordering_preservation_with_duplicates(self):
        """Test that evaluate_dataframe preserves exact ordering and assigns scores correctly with duplicate indices."""

        # Create a custom evaluator that returns different scores based on input
        class PositionAwareEvaluator(Evaluator):
            def __init__(self, name="position_aware"):
                from pydantic import create_model

                InputModel = create_model("InputModel", text=(str, ...), reference=(str, ...))
                super().__init__(name=name, kind="code", input_schema=InputModel)

            def _evaluate(self, eval_input):
                # Return a score that includes the text content to verify ordering
                text = eval_input["text"]
                score_value = 0.5 + (0.1 * len(text))  # Different score based on text length
                return [Score(name=self.name, score=score_value, explanation=f"Evaluated: {text}")]

        evaluator = PositionAwareEvaluator()

        # Create DataFrame with duplicate indices and distinct content
        df = pd.DataFrame(
            {
                "text": ["Short", "Medium length", "Very long text here"],
                "reference": ["Ref1", "Ref2", "Ref3"],
            },
            index=[5, 5, 10],  # Duplicate indices with different content
        )

        result_df = evaluate_dataframe(dataframe=df, evaluators=[evaluator])

        # Verify original index is preserved exactly
        assert list(result_df.index) == [
            5,
            5,
            10,
        ], f"Index not preserved: {result_df.index.tolist()}"

        # Verify original data is preserved exactly
        assert result_df["text"].tolist() == ["Short", "Medium length", "Very long text here"]
        assert result_df["reference"].tolist() == ["Ref1", "Ref2", "Ref3"]

        # Verify scores are assigned to correct positions
        scores = result_df["position_aware_score"].tolist()
        assert len(scores) == 3, f"Expected 3 scores, got {len(scores)}"
        assert all(score is not None for score in scores), "Some scores are None"

        # Verify each score corresponds to the correct row
        assert "Evaluated: Short" in scores[0]["explanation"], "First score doesn't match first row"
        assert "Evaluated: Medium length" in scores[1]["explanation"], (
            "Second score doesn't match second row"
        )
        assert "Evaluated: Very long text here" in scores[2]["explanation"], (
            "Third score doesn't match third row"
        )

        # Verify score values are different (based on text length)
        score_values = [score["score"] for score in scores]
        assert score_values[0] != score_values[1] != score_values[2], (
            "Score values should be different"
        )
        assert score_values[0] < score_values[1] < score_values[2], (
            "Scores should increase with text length"
        )

        # Verify execution details are also assigned correctly
        exec_details = result_df["position_aware_execution_details"].tolist()
        assert len(exec_details) == 3, f"Expected 3 execution details, got {len(exec_details)}"
        assert all(detail is not None for detail in exec_details), "Some execution details are None"

    def test_evaluate_dataframe_exact_dataframe_structure(self):
        """Test that the returned DataFrame has the exact expected structure."""

        class TestEvaluator(Evaluator):
            def __init__(self, name="test_eval"):
                from pydantic import create_model

                InputModel = create_model("InputModel", text=(str, ...), reference=(str, ...))
                super().__init__(name=name, kind="code", input_schema=InputModel)

            def _evaluate(self, eval_input):
                return [Score(name=self.name, score=0.8, explanation="Test")]

        evaluator = TestEvaluator()

        # Test with various index types to ensure structure is preserved
        test_cases = [
            # (description, index, expected_index)
            ("continuous_numeric", [0, 1, 2], [0, 1, 2]),
            ("non_continuous_numeric", [10, 20, 30], [10, 20, 30]),
            ("string_index", ["a", "b", "c"], ["a", "b", "c"]),
            ("duplicate_numeric", [1, 1, 2], [1, 1, 2]),
            ("duplicate_string", ["x", "x", "y"], ["x", "x", "y"]),
            ("mixed_types", [1, "b", 3.0], [1, "b", 3.0]),
        ]

        for desc, index, expected_index in test_cases:
            df = pd.DataFrame(
                {
                    "text": ["A", "B", "C"],
                    "reference": ["Ref1", "Ref2", "Ref3"],
                },
                index=index,
            )

            result_df = evaluate_dataframe(dataframe=df, evaluators=[evaluator])

            # Verify exact structure
            assert list(result_df.index) == expected_index, (
                f"Index mismatch for {desc}: {result_df.index.tolist()} != {expected_index}"
            )
            assert result_df["text"].tolist() == ["A", "B", "C"], f"Text data corrupted for {desc}"
            assert result_df["reference"].tolist() == [
                "Ref1",
                "Ref2",
                "Ref3",
            ], f"Reference data corrupted for {desc}"
            assert "test_eval_execution_details" in result_df.columns, (
                f"Execution details column missing for {desc}"
            )
            assert "test_eval_score" in result_df.columns, f"Score column missing for {desc}"
            assert len(result_df) == 3, f"Row count wrong for {desc}: {len(result_df)}"
            assert result_df["test_eval_score"].notna().all(), f"Some scores are None for {desc}"

    @pytest.mark.asyncio
    async def test_async_evaluate_dataframe_duplicate_indices(self):
        """Test async_evaluate_dataframe with duplicate indices to ensure it works correctly."""
        from phoenix.evals.evaluators import async_evaluate_dataframe

        class AsyncTestEvaluator(Evaluator):
            def __init__(self, name="async_test_eval"):
                from pydantic import create_model

                InputModel = create_model("InputModel", text=(str, ...), reference=(str, ...))
                super().__init__(name=name, kind="code", input_schema=InputModel)

            def _evaluate(self, eval_input):
                # Return a score that includes the text content to verify ordering
                text = eval_input["text"]
                score_value = 0.5 + (0.1 * len(text))  # Different score based on text length
                return [
                    Score(name=self.name, score=score_value, explanation=f"Async evaluated: {text}")
                ]

        evaluator = AsyncTestEvaluator()

        # Create DataFrame with duplicate indices and distinct content
        df = pd.DataFrame(
            {
                "text": ["Short", "Medium length", "Very long text here"],
                "reference": ["Ref1", "Ref2", "Ref3"],
            },
            index=[5, 5, 10],  # Duplicate indices with different content
        )

        result_df = await async_evaluate_dataframe(dataframe=df, evaluators=[evaluator])

        # Verify original index is preserved exactly
        assert list(result_df.index) == [
            5,
            5,
            10,
        ], f"Index not preserved: {result_df.index.tolist()}"

        # Verify original data is preserved exactly
        assert result_df["text"].tolist() == ["Short", "Medium length", "Very long text here"]
        assert result_df["reference"].tolist() == ["Ref1", "Ref2", "Ref3"]

        # Verify scores are assigned to correct positions
        scores = result_df["async_test_eval_score"].tolist()
        assert len(scores) == 3, f"Expected 3 scores, got {len(scores)}"
        assert all(score is not None for score in scores), "Some scores are None"

        # Verify each score corresponds to the correct row
        assert "Async evaluated: Short" in scores[0]["explanation"], (
            "First score doesn't match first row"
        )
        assert "Async evaluated: Medium length" in scores[1]["explanation"], (
            "Second score doesn't match second row"
        )
        assert "Async evaluated: Very long text here" in scores[2]["explanation"], (
            "Third score doesn't match third row"
        )

        # Verify score values are different (based on text length)
        score_values = [score["score"] for score in scores]
        assert score_values[0] != score_values[1] != score_values[2], (
            "Score values should be different"
        )
        assert score_values[0] < score_values[1] < score_values[2], (
            "Scores should increase with text length"
        )

        # Verify execution details are also assigned correctly
        exec_details = result_df["async_test_eval_execution_details"].tolist()
        assert len(exec_details) == 3, f"Expected 3 execution details, got {len(exec_details)}"
        assert all(detail is not None for detail in exec_details), "Some execution details are None"

    def test_evaluate_dataframe_with_failures(self):
        """Test evaluate_dataframe handles evaluation failures gracefully without crashing."""

        class FailingEvaluator(Evaluator):
            def __init__(self, name="failing_eval", fail_on_text=None):
                from pydantic import create_model

                InputModel = create_model("InputModel", text=(str, ...), reference=(str, ...))
                super().__init__(name=name, kind="code", input_schema=InputModel)
                self.fail_on_text = fail_on_text

            def _evaluate(self, eval_input):
                text = eval_input["text"]
                if self.fail_on_text and self.fail_on_text in text:
                    raise ValueError(f"Intentional failure for text: {text}")
                return [Score(name=self.name, score=0.8, explanation=f"Success: {text}")]

        evaluator = FailingEvaluator(fail_on_text="FAIL")
        df = pd.DataFrame(
            {"text": ["Success text", "FAIL this one"], "reference": ["Ref1", "Ref2"]},
            index=[1, 2],
        )

        # Should not crash even with failures
        result_df = evaluate_dataframe(
            dataframe=df, evaluators=[evaluator], exit_on_error=False, max_retries=0
        )

        # Verify structure is preserved
        assert list(result_df.index) == [1, 2]
        assert "failing_eval_score" in result_df.columns
        assert "failing_eval_execution_details" in result_df.columns

        # Check scores: success should have score, failure should be None
        scores = result_df["failing_eval_score"].tolist()
        assert scores[0] is not None  # Success
        assert scores[1] is None  # Failure

        # Check execution details: failure should have FAILED status
        exec_details = result_df["failing_eval_execution_details"].tolist()

        assert exec_details[0]["status"] == "COMPLETED"
        assert exec_details[1]["status"] == "FAILED"
        assert len(exec_details[1]["exceptions"]) > 0

    @pytest.mark.asyncio
    @pytest.mark.parametrize("concurrency", [0, -1])
    async def test_async_evaluate_dataframe_rejects_nonpositive_concurrency(
        self, concurrency: int
    ) -> None:
        from phoenix.evals import async_evaluate_dataframe

        @create_evaluator(name="text_length", kind="code")
        def text_length(text: str) -> int:
            return len(text)

        with pytest.raises(ValueError, match="concurrency must be at least 1"):
            await asyncio.wait_for(
                async_evaluate_dataframe(
                    dataframe=pd.DataFrame({"text": ["hello"]}),
                    evaluators=[text_length],
                    concurrency=concurrency,
                    hide_tqdm_bar=True,
                ),
                timeout=1,
            )

    @pytest.mark.asyncio
    async def test_async_evaluate_dataframe_with_failures(self):
        """Test async_evaluate_dataframe handles evaluation failures gracefully without crashing."""
        from phoenix.evals.evaluators import async_evaluate_dataframe

        class AsyncFailingEvaluator(Evaluator):
            def __init__(self, name="async_failing_eval", fail_on_text=None):
                from pydantic import create_model

                InputModel = create_model("InputModel", text=(str, ...), reference=(str, ...))
                super().__init__(name=name, kind="code", input_schema=InputModel)
                self.fail_on_text = fail_on_text

            def _evaluate(self, eval_input):
                text = eval_input["text"]
                if self.fail_on_text and self.fail_on_text in text:
                    raise ValueError(f"Async intentional failure for text: {text}")
                return [Score(name=self.name, score=0.9, explanation=f"Async success: {text}")]

            async def async_evaluate(self, eval_input):
                text = eval_input["text"]
                if self.fail_on_text and self.fail_on_text in text:
                    raise ValueError(f"Async intentional failure for text: {text}")
                return [Score(name=self.name, score=0.9, explanation=f"Async success: {text}")]

        evaluator = AsyncFailingEvaluator(fail_on_text="ASYNC_FAIL")
        df = pd.DataFrame(
            {"text": ["Async success", "ASYNC_FAIL this"], "reference": ["Ref1", "Ref2"]},
            index=[10, 20],
        )

        # Should not crash even with failures
        result_df = await async_evaluate_dataframe(
            dataframe=df, evaluators=[evaluator], exit_on_error=False, max_retries=0
        )

        # Verify structure is preserved
        assert list(result_df.index) == [10, 20]
        assert "async_failing_eval_score" in result_df.columns
        assert "async_failing_eval_execution_details" in result_df.columns

        # Check scores: success should have score, failure should be None
        scores = result_df["async_failing_eval_score"].tolist()
        assert scores[0] is not None  # Success
        assert scores[1] is None  # Failure

        # Check execution details: failure should have FAILED status
        exec_details = result_df["async_failing_eval_execution_details"].tolist()

        assert exec_details[0]["status"] == "COMPLETED"
        assert exec_details[1]["status"] == "FAILED"
        assert len(exec_details[1]["exceptions"]) > 0

    @pytest.mark.asyncio
    @pytest.mark.parametrize("run_async", [False, True], ids=["sync", "async"])
    @pytest.mark.parametrize("fail_all", [True, False], ids=["all_fail", "partial_fail"])
    async def test_rerun_clears_scores_of_failed_rows(self, run_async: bool, fail_all: bool):
        """Re-evaluating a result DataFrame must not keep scores from the previous run."""
        from phoenix.evals import async_evaluate_dataframe

        failing_texts: set[str] = set()

        @create_evaluator(name="rerun_quality", kind="code")
        def quality(text: str) -> float:
            if text in failing_texts:
                raise ValueError(f"cannot evaluate {text}")
            return float(len(text))

        @create_evaluator(name="unrelated", kind="code")
        def unrelated(text: str) -> float:
            return float(len(text) + 10)

        async def evaluate(dataframe: pd.DataFrame, evaluators: List[Evaluator]) -> pd.DataFrame:
            options: Dict[str, Any] = dict(
                dataframe=dataframe,
                evaluators=evaluators,
                exit_on_error=False,
                max_retries=0,
                hide_tqdm_bar=True,
            )
            if run_async:
                return await async_evaluate_dataframe(**options)
            return evaluate_dataframe(**options)

        dataframe = pd.DataFrame({"text": ["first", "second"]}, index=[10, 20])
        first = await evaluate(dataframe, [quality, unrelated])
        assert [score["score"] for score in first["rerun_quality_score"]] == [5.0, 6.0]
        first_snapshot = first.copy(deep=True)

        failing_texts.update(dataframe["text"] if fail_all else ["first"])
        result = await evaluate(first, [quality])

        pd.testing.assert_frame_equal(first, first_snapshot)
        pd.testing.assert_series_equal(result["unrelated_score"], first_snapshot["unrelated_score"])
        statuses = [details["status"] for details in result["rerun_quality_execution_details"]]
        assert statuses == (["FAILED", "FAILED"] if fail_all else ["FAILED", "COMPLETED"])
        for text, score in zip(result["text"], result["rerun_quality_score"]):
            if text in failing_texts:
                assert score is None
            else:
                assert score["score"] == float(len(text))

    @pytest.mark.asyncio
    @pytest.mark.parametrize("run_async", [False, True], ids=["sync", "async"])
    async def test_rerun_clears_criterion_scores_when_every_row_fails(self, run_async: bool):
        """A multi-criteria evaluator's per-criterion score columns are reset on re-evaluation."""
        from phoenix.evals import async_evaluate_dataframe

        llm = MockLLM()
        evaluator = ClassificationEvaluator(
            name="review",
            llm=llm,
            prompt_template="review: {text}",
            choices=[
                Criterion(name="helpful", instruction="qa", labels={"yes": None, "no": None}),
                Criterion(name="accurate", instruction="qb", labels={"yes": None, "no": None}),
            ],
        )

        async def evaluate(dataframe: pd.DataFrame) -> pd.DataFrame:
            options: Dict[str, Any] = dict(
                dataframe=dataframe,
                evaluators=[evaluator],
                exit_on_error=False,
                max_retries=0,
                hide_tqdm_bar=True,
            )
            if run_async:
                return await async_evaluate_dataframe(**options)
            return evaluate_dataframe(**options)

        # The evaluator writes no score under its own name, so this column isn't its to clear.
        first = await evaluate(
            pd.DataFrame({"text": ["first", "second"], "review_score": [4.5, 3.0]})
        )
        assert [score["label"] for score in first["helpful_score"]] == ["yes", "yes"]

        llm.generate_classifications = MagicMock(side_effect=RuntimeError("model unavailable"))
        result = await evaluate(first)

        statuses = [details["status"] for details in result["review_execution_details"]]
        assert statuses == ["FAILED", "FAILED"]
        assert result["helpful_score"].tolist() == [None, None]
        assert result["accurate_score"].tolist() == [None, None]
        assert result["review_score"].tolist() == [4.5, 3.0]

    class MultiScoreEvaluator(Evaluator):
        class InputSchema(BaseModel):
            expected: List[str]
            output: List[str]

        def __init__(self) -> None:
            super().__init__(name="overlap", kind="code", input_schema=self.InputSchema)

        @property
        def score_names(self) -> List[str]:
            return ["shared", "extra"]

        def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
            expected, output = set(eval_input["expected"]), set(eval_input["output"])
            if not output:
                raise ValueError("output must be non-empty")
            return [
                Score(name="shared", score=len(output & expected)),
                Score(name="extra", score=len(output - expected)),
            ]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("run_async", [False, True], ids=["sync", "async"])
    @pytest.mark.parametrize(
        "evaluator, score_columns",
        [
            pytest.param(
                MultiScoreEvaluator(),
                ["shared_score", "extra_score"],
                id="custom",
            ),
            pytest.param(
                PrecisionRecallFScore(),
                ["precision_score", "recall_score", "f1_score"],
                id="precision-recall",
            ),
            pytest.param(
                PrecisionRecallFScore(beta=0.5, average="micro"),
                ["precision_micro_score", "recall_micro_score", "f0_5_micro_score"],
                id="precision-recall-micro",
            ),
        ],
    )
    async def test_rerun_clears_every_declared_score_when_every_row_fails(
        self, evaluator: Evaluator, score_columns: List[str], run_async: bool
    ):
        async def evaluate(dataframe: pd.DataFrame) -> pd.DataFrame:
            options: Dict[str, Any] = dict(
                dataframe=dataframe,
                evaluators=[evaluator],
                exit_on_error=False,
                max_retries=0,
                hide_tqdm_bar=True,
            )
            if run_async:
                return await async_evaluate_dataframe(**options)
            return evaluate_dataframe(**options)

        dataframe = pd.DataFrame(
            {"expected": [["a", "b"], ["a", "a"]], "output": [["a", "a"], ["a", "b"]]}
        )
        first = await evaluate(dataframe)
        assert first[score_columns].notna().all(axis=None)

        first["expected"] = first["output"] = [[], []]
        result = await evaluate(first)

        details = result[f"{evaluator.name}_execution_details"]
        assert [row_details["status"] for row_details in details] == ["FAILED", "FAILED"]
        assert result[score_columns].isna().all(axis=None)


# TODO: Remove this once the deprecated 'source' argument and 'heuristic' KindType are removed.
class TestDeprecatedSourceAndHeuristic:
    """Tests for deprecated 'source' argument and 'heuristic' KindType support."""

    @pytest.mark.parametrize(
        "kwargs,expected_kind,warning_regex",
        [
            pytest.param(
                {"source": "llm"},
                "llm",
                r"'source'\s+is\s+deprecated",
                id="score-source-deprecated",
            ),
            pytest.param(
                {"source": "heuristic"},
                "code",
                r"deprecated",
                id="score-both-deprecated",
            ),
            pytest.param(
                {"kind": "heuristic"},
                "code",
                r"heuristic.*deprecated",
                id="score-heuristic-deprecated",
            ),
            pytest.param({"kind": "code"}, "code", None, id="score-both-new"),
        ],
    )
    def test_score_supports_deprecated_and_new_kinds(self, kwargs, expected_kind, warning_regex):
        """Score should accept deprecated 'source' and convert 'heuristic' to 'code'."""

        if warning_regex:
            with pytest.warns(DeprecationWarning, match=warning_regex):
                s = Score(**kwargs)
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("error", DeprecationWarning)
                s = Score(**kwargs)

        assert s.kind == expected_kind

    @pytest.mark.parametrize(
        "kwargs,expected_kind,warning_regex",
        [
            pytest.param(
                {"source": "human"},
                "human",
                r"'source'\s+is\s+deprecated",
                id="evaluator-source-deprecated",
            ),
            pytest.param(
                {"source": "heuristic"},
                "code",
                r"deprecated",
                id="evaluator-both-deprecated",
            ),
            pytest.param(
                {"kind": "heuristic"},
                "code",
                r"heuristic.*deprecated",
                id="evaluator-heuristic-deprecated",
            ),
            pytest.param(
                {"source": "heuristic"},
                "code",
                r"deprecated",
                id="evaluator-both-deprecated",
            ),
            pytest.param({"kind": "llm"}, "llm", None, id="evaluator-both-new"),
        ],
    )
    def test_evaluator_supports_deprecated_and_new_kinds(
        self, kwargs, expected_kind, warning_regex
    ):
        """Evaluator should accept deprecated 'source' and convert 'heuristic' to 'code'."""

        class _MinimalEvaluator(Evaluator):
            def _evaluate(self, eval_input):
                return [Score(name=self.name, score=1.0, kind=self.kind)]

        evaluator_kwargs = dict(name="min")
        evaluator_kwargs.update(kwargs)

        if warning_regex:
            with pytest.warns(DeprecationWarning, match=warning_regex):
                ev = _MinimalEvaluator(**evaluator_kwargs)
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("error", DeprecationWarning)
                ev = _MinimalEvaluator(**evaluator_kwargs)

        assert ev.kind == expected_kind

    @pytest.mark.parametrize(
        "kwargs,expected_kind,warning_regex",
        [
            pytest.param(
                {"source": "code"},
                "code",
                r"'source'\s+is\s+deprecated",
                id="create-evaluator-source-deprecated",
            ),
            pytest.param(
                {"source": "heuristic"},
                "code",
                r"deprecated",
                id="create-evaluator-both-deprecated",
            ),
            pytest.param(
                {"kind": "heuristic"},
                "code",
                r"heuristic.*deprecated",
                id="create-evaluator-heuristic-deprecated",
            ),
            pytest.param({"kind": "human"}, "human", None, id="create-evaluator-kind-new"),
        ],
    )
    def test_create_evaluator_supports_deprecated_and_new_kinds(
        self, kwargs, expected_kind, warning_regex
    ):
        """create_evaluator should support 'source' and convert 'heuristic' to 'code'."""

        def _fn(text: str) -> float:
            return 1.0

        if warning_regex:
            with pytest.warns(DeprecationWarning, match=warning_regex):
                deco = create_evaluator(name="depr", **kwargs)
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("error", DeprecationWarning)
                deco = create_evaluator(name="depr", **kwargs)

        ev = deco(_fn)
        assert ev.kind == expected_kind

    def test_conflicting_kind_and_source_raise_error_for_score(self):
        """Providing both 'kind' and deprecated 'source' with different values should error."""
        with pytest.raises(
            ValueError, match=r"Provide only one of 'kind' or 'source' \(they differ\). Use 'kind'."
        ):
            Score(kind="llm", source="code")

    def test_conflicting_kind_and_source_raise_error_for_evaluator(self):
        """Evaluator constructor should also error on conflicting 'kind' and 'source'."""

        class _MinimalEvaluator(Evaluator):
            def _evaluate(self, eval_input):
                return [Score(name=self.name, score=1.0, kind=self.kind)]

        with pytest.raises(
            ValueError, match=r"Provide only one of 'kind' or 'source' \(they differ\). Use 'kind'."
        ):
            _MinimalEvaluator(name="min", kind="llm", source="code")

    @pytest.mark.parametrize(
        "kind,source",
        [
            pytest.param("code", "code", id="score-equal-values"),
            pytest.param("llm", "llm", id="score-equal-llm"),
        ],
    )
    def test_equal_kind_and_source_allowed_for_score(self, kind, source):
        """Equal 'kind' and 'source' should pass with deprecation warning and keep kind value."""
        with pytest.warns(DeprecationWarning, match=r"deprecated"):
            s = Score(kind=kind, source=source)
        assert s.kind == kind

    @pytest.mark.parametrize(
        "kind,source",
        [
            pytest.param("code", "code", id="evaluator-equal-code"),
            pytest.param("human", "human", id="evaluator-equal-human"),
        ],
    )
    def test_equal_kind_and_source_allowed_for_evaluator(self, kind, source):
        """Equal 'kind' and 'source' should pass for Evaluator with deprecation warning."""

        class _MinimalEvaluator(Evaluator):
            def _evaluate(self, eval_input):
                return [Score(name=self.name, score=1.0, kind=self.kind)]

        with pytest.warns(DeprecationWarning, match=r"deprecated"):
            ev = _MinimalEvaluator(name="min", kind=kind, source=source)
        assert ev.kind == kind

    def test_conflicting_kind_and_source_raise_error_for_create_evaluator(self):
        """Decorator factory should error when both provided and different."""
        with pytest.raises(
            ValueError, match=r"Provide only one of 'kind' or 'source' \(they differ\). Use 'kind'."
        ):
            create_evaluator(name="conflict", kind="llm", source="code")

    def test_equal_kind_and_source_allowed_for_create_evaluator(self):
        """Decorator factory should allow equal values and emit deprecation warning."""

        def _fn(text: str) -> float:
            return 1.0

        with pytest.warns(DeprecationWarning, match=r"deprecated"):
            deco = create_evaluator(name="equal", kind="code", source="code")
        ev = deco(_fn)
        assert ev.kind == "code"


class TestTracedEvaluator:
    """Test evaluator tracing and trace_id injection."""

    class MockEvaluator(Evaluator):
        """Mock evaluator for testing."""

        def __init__(self, **kwargs):
            from pydantic import BaseModel

            # Create a simple input schema for testing
            class TestInputSchema(BaseModel):
                text: str

            super().__init__(input_schema=TestInputSchema, **kwargs)

        def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
            return [Score(name=self.name, score=0.8, kind=self.kind)]

    def test_trace_id_in_score_metadata_with_tracing_enabled(self):
        """Test that trace_id is added to Score metadata when tracing is enabled."""
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        # Set up in-memory exporter to capture spans
        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        try:
            # Create and run evaluator
            evaluator = self.MockEvaluator(name="test_eval", kind="code")
            result = evaluator.evaluate({"text": "test input"})

            # Verify trace_id is in metadata
            assert len(result) == 1
            assert "trace_id" in result[0].metadata
            assert isinstance(result[0].metadata["trace_id"], str)
            assert len(result[0].metadata["trace_id"]) == 32  # hex trace_id length
        finally:
            # Reset tracer provider
            trace.set_tracer_provider(TracerProvider())

    def test_trace_id_not_present_without_tracing(self):
        """Test that evaluation works without trace_id when tracing is not configured."""
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider

        # Use a basic tracer provider without processors
        trace.set_tracer_provider(TracerProvider())

        try:
            # Create and run evaluator
            evaluator = self.MockEvaluator(name="test_eval", kind="code")
            result = evaluator.evaluate({"text": "test input"})

            # Verify evaluation still works
            assert len(result) == 1
            assert result[0].score == 0.8
            # trace_id might be present but could be None or invalid
            # The important thing is that evaluation doesn't fail
        finally:
            # Reset tracer provider
            trace.set_tracer_provider(TracerProvider())

    @pytest.mark.asyncio
    async def test_async_trace_id_in_score_metadata_with_tracing_enabled(self):
        """Test that trace_id is added to Score metadata in async evaluation."""
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        # Set up in-memory exporter to capture spans
        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        try:
            # Create and run evaluator
            evaluator = self.MockEvaluator(name="test_eval", kind="code")
            result = await evaluator.async_evaluate({"text": "test input"})

            # Verify trace_id is in metadata
            assert len(result) == 1
            assert "trace_id" in result[0].metadata
            assert isinstance(result[0].metadata["trace_id"], str)
            assert len(result[0].metadata["trace_id"]) == 32  # hex trace_id length
        finally:
            # Reset tracer provider
            trace.set_tracer_provider(TracerProvider())

    @pytest.mark.asyncio
    async def test_async_evaluate_sync_evaluator_preserves_span_context(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        """Sync evaluators run via async_evaluate keep the evaluator span as parent."""
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        monkeypatch.setattr(trace, "get_tracer_provider", lambda: provider)

        observed_trace_ids: List[str] = []

        @create_evaluator(name="sync_judge")
        def sync_judge(text: str) -> float:
            current_ctx = trace.get_current_span().get_span_context()
            observed_trace_ids.append(format(current_ctx.trace_id, "032x"))
            with trace.get_tracer(__name__).start_as_current_span("child_span"):
                pass
            return 1.0

        scores = await sync_judge.async_evaluate({"text": "hello"})

        assert len(scores) == 1
        score_trace_id = scores[0].metadata["trace_id"]
        assert observed_trace_ids == [score_trace_id]

        spans = {span.name: span for span in exporter.get_finished_spans()}
        eval_span = spans["sync_judge.async_evaluate"]
        child_span = spans["child_span"]
        assert format(eval_span.context.trace_id, "032x") == score_trace_id
        assert child_span.context.trace_id == eval_span.context.trace_id
        assert child_span.parent is not None
        assert child_span.parent.span_id == eval_span.context.span_id

    @pytest.mark.asyncio
    async def test_async_evaluate_dataframe_sync_evaluator_preserves_span_context(
        self, monkeypatch: pytest.MonkeyPatch
    ):
        """Sync evaluators run via async_evaluate_dataframe keep the evaluator span as parent."""
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        from phoenix.evals import async_evaluate_dataframe

        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        monkeypatch.setattr(trace, "get_tracer_provider", lambda: provider)

        @create_evaluator(name="df_sync_judge")
        def df_sync_judge(text: str) -> float:
            with trace.get_tracer(__name__).start_as_current_span("df_child_span"):
                pass
            return 1.0

        df = pd.DataFrame({"text": ["hello"]})
        result_df = await async_evaluate_dataframe(
            dataframe=df,
            evaluators=[df_sync_judge],
            hide_tqdm_bar=True,
        )

        score_trace_id = result_df.loc[0, "df_sync_judge_score"]["metadata"]["trace_id"]
        spans = {span.name: span for span in exporter.get_finished_spans()}
        eval_span = spans["df_sync_judge.async_evaluate"]
        child_span = spans["df_child_span"]
        assert format(eval_span.context.trace_id, "032x") == score_trace_id
        assert child_span.context.trace_id == eval_span.context.trace_id
        assert child_span.parent is not None
        assert child_span.parent.span_id == eval_span.context.span_id

    def test_evaluation_behavior_unchanged_when_tracing_fails(self):
        """Test that evaluation continues to work even if tracing fails."""
        # Create and run evaluator with NoOp tracing
        evaluator = self.MockEvaluator(name="test_eval", kind="code")
        result = evaluator.evaluate({"text": "test input"})

        # Verify evaluation still works correctly
        assert len(result) == 1
        assert result[0].name == "test_eval"
        assert result[0].score == 0.8
        assert result[0].kind == "code"


# ---------------------------------------------------------------------------
# SmartString coercion
# ---------------------------------------------------------------------------


class TestSmartString:
    """SmartString coerces non-strings to JSON, not Python repr."""

    @pytest.mark.parametrize(
        "value,expected",
        [
            pytest.param("hello", "hello", id="string passthrough"),
            pytest.param("", "", id="empty string passthrough"),
            pytest.param(42, "42", id="integer → JSON number string"),
            pytest.param(3.14, "3.14", id="float → JSON number string"),
            pytest.param(True, "true", id="bool True → JSON 'true'"),
            pytest.param(False, "false", id="bool False → JSON 'false'"),
            pytest.param(
                {"key": "value"},
                '{"key": "value"}',
                id="dict → JSON object (not Python repr)",
            ),
            pytest.param(
                [1, 2, 3],
                "[1, 2, 3]",
                id="list → JSON array (not Python repr)",
            ),
            pytest.param(
                {"nested": {"a": 1}},
                '{"nested": {"a": 1}}',
                id="nested dict → JSON",
            ),
            pytest.param(None, "null", id="None → JSON null"),
        ],
    )
    def test_coercion(self, value: Any, expected: str) -> None:
        from pydantic import BaseModel

        class M(BaseModel):
            v: SmartString

        m = M(v=value)
        assert m.v == expected

    def test_dict_is_json_not_python_repr(self) -> None:
        """Verify SmartString produces valid JSON, unlike EnforcedString (str())."""
        from pydantic import BaseModel

        d = {"key": "value"}

        class S(BaseModel):
            v: SmartString

        class E(BaseModel):
            v: EnforcedString

        assert S(v=d).v == json.dumps(d)  # valid JSON
        assert E(v=d).v == str(d)  # Python repr — different!
        assert S(v=d).v != E(v=d).v


# ---------------------------------------------------------------------------
# LLMEvaluator schema generation — type-aware field definitions
# ---------------------------------------------------------------------------


class TestLLMEvaluatorSchemaGeneration:
    """Auto-generated input_schema uses Any for section vars, SmartString for string vars."""

    def _make_evaluator(self, template: str) -> LLMEvaluator:
        """Create a concrete LLMEvaluator subclass with the given template."""
        llm = MagicMock(spec=LLM)

        class ConcreteEvaluator(LLMEvaluator):
            def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
                return []

        return ConcreteEvaluator(name="test", llm=llm, prompt_template=template)

    def test_string_var_field_coerces_dict_to_json(self) -> None:
        evaluator = self._make_evaluator("Rate: {{query}}")
        schema = evaluator.input_schema
        assert schema is not None
        # Providing a dict for a string var → JSON string
        result = schema.model_validate({"query": {"a": 1}})
        assert result.query == '{"a": 1}'  # type: ignore[attr-defined]

    def test_string_var_field_passes_through_string_unchanged(self) -> None:
        evaluator = self._make_evaluator("Rate: {{query}}")
        schema = evaluator.input_schema
        assert schema is not None
        result = schema.model_validate({"query": "my query"})
        assert result.query == "my query"  # type: ignore[attr-defined]

    def test_section_var_field_passes_through_list(self) -> None:
        evaluator = self._make_evaluator("Docs: {{#docs}}{{.}}{{/docs}}")
        schema = evaluator.input_schema
        assert schema is not None
        docs_list = ["doc1", "doc2"]
        result = schema.model_validate({"docs": docs_list})
        assert result.docs == docs_list  # type: ignore[attr-defined]

    def test_section_var_field_passes_through_dict(self) -> None:
        evaluator = self._make_evaluator("{{#obj}}{{key}}{{/obj}}")
        schema = evaluator.input_schema
        assert schema is not None
        d = {"key": "val"}
        result = schema.model_validate({"obj": d})
        assert result.obj == d  # type: ignore[attr-defined]

    def test_mixed_template_correct_field_types(self) -> None:
        evaluator = self._make_evaluator("Query: {{query}}\n{{#docs}}{{.}}{{/docs}}")
        schema = evaluator.input_schema
        assert schema is not None
        docs = ["d1", "d2"]
        result = schema.model_validate({"query": "what?", "docs": docs})
        assert result.query == "what?"  # type: ignore[attr-defined]
        assert result.docs == docs  # type: ignore[attr-defined]

    def test_explicit_input_schema_still_respected(self) -> None:
        from pydantic import BaseModel

        class MySchema(BaseModel):
            query: str
            docs: List[str]

        llm = MagicMock(spec=LLM)

        class ConcreteEvaluator(LLMEvaluator):
            def _evaluate(self, eval_input: Dict[str, Any]) -> List[Score]:
                return []

        evaluator = ConcreteEvaluator(
            name="test",
            llm=llm,
            prompt_template="{{query}} {{#docs}}{{.}}{{/docs}}",
            input_schema=MySchema,
        )
        assert evaluator.input_schema is MySchema

    def test_backward_compat_string_only_inputs_unchanged(self) -> None:
        """Pure-string inputs behave identically before and after this change."""
        evaluator = self._make_evaluator("{{query}} vs {{reference}}")
        schema = evaluator.input_schema
        assert schema is not None
        result = schema.model_validate({"query": "q", "reference": "r"})
        assert result.query == "q"  # type: ignore[attr-defined]
        assert result.reference == "r"  # type: ignore[attr-defined]

    def test_dotted_mustache_var_uses_root_object_in_schema(self) -> None:
        evaluator = self._make_evaluator("User: {{user.name}}")
        schema = evaluator.input_schema
        assert schema is not None
        assert set(schema.model_fields.keys()) == {"user"}
        result = schema.model_validate({"user": {"name": "Alice"}})
        assert result.user == {"name": "Alice"}  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# End-to-end: section var iterates, string var JSON-serialised in prompt
# ---------------------------------------------------------------------------


class TestLLMEvaluatorStructuredInputEndToEnd:
    """Verify the rendered prompt contains correctly formatted structured inputs."""

    def _render_prompt(self, template: str, eval_input: Dict[str, Any]) -> str:
        """Helper: validate input through schema and render the prompt."""
        llm = MagicMock(spec=LLM)

        class ConcreteEvaluator(LLMEvaluator):
            def _evaluate(self, eval_input_: Dict[str, Any]) -> List[Score]:
                return []

        evaluator = ConcreteEvaluator(name="test", llm=llm, prompt_template=template)
        schema = evaluator.input_schema
        assert schema is not None
        validated = schema.model_validate(eval_input)
        rendered = evaluator.prompt_template.render(validated.model_dump())
        return rendered[0]["content"]

    def test_list_input_to_section_var_iterates(self) -> None:
        """A list passed to a section var is iterated by pystache, not stringified."""
        template = "Docs:\n{{#docs}}- {{.}}\n{{/docs}}"
        rendered = self._render_prompt(template, {"docs": ["alpha", "beta", "gamma"]})
        assert "- alpha" in rendered
        assert "- beta" in rendered
        assert "- gamma" in rendered
        # Should NOT contain Python list repr
        assert "['alpha'" not in rendered

    def test_dict_input_to_string_var_is_json(self) -> None:
        """A dict passed to a string var is JSON-serialised, not Python repr."""
        template = "Context: {{context}}"
        rendered = self._render_prompt(template, {"context": {"key": "val"}})
        assert rendered == 'Context: {"key": "val"}'
        assert "{'key'" not in rendered  # no Python repr

    def test_string_input_to_string_var_unchanged(self) -> None:
        template = "Query: {{query}}"
        rendered = self._render_prompt(template, {"query": "find me"})
        assert rendered == "Query: find me"

    def test_dotted_mustache_var_renders_from_root_object(self) -> None:
        template = "User: {{user.name}}"
        rendered = self._render_prompt(template, {"user": {"name": "Alice"}})
        assert rendered == "User: Alice"

    def test_f_string_format_spec_formats_number(self) -> None:
        template = PromptTemplate(
            template="Similarity: {similarity:.2f} ({similarity}), turn {turn:03d}",
            template_format="f-string",
        )
        rendered = self._render_prompt(template, {"similarity": 0.87654, "turn": 7})
        assert rendered == "Similarity: 0.88 (0.87654), turn 007"

    def test_f_string_conversion_matches_direct_render(self) -> None:
        template = PromptTemplate(template="Doc: {doc!r}", template_format="f-string")
        rendered = self._render_prompt(template, {"doc": {"a": 1}})
        assert rendered == "Doc: {'a': 1}"

    def test_inverted_section_var_reaches_prompt(self) -> None:
        template = "{{^urgent}}Customer: {{customer_name}}{{/urgent}}"
        rendered = self._render_prompt(template, {"urgent": False, "customer_name": "Ada"})
        assert rendered == "Customer: Ada"


class TestClassificationEvaluatorTemplateInputs:
    @pytest.mark.parametrize(
        "template",
        [
            pytest.param("Similarity: {similarity:.2f}", id="float-spec"),
            pytest.param("Turn {turn:03d}", id="int-spec"),
        ],
    )
    def test_f_string_format_spec_evaluates(self, template: str) -> None:
        evaluator = ClassificationEvaluator(
            name="judge",
            llm=MockLLM(),
            prompt_template=PromptTemplate(template=template, template_format="f-string"),
            choices={"good": 1.0, "bad": 0.0},
        )
        scores = evaluator.evaluate({"similarity": 0.87654, "turn": 7})
        assert scores[0].label == "good"

    def test_f_string_string_spec_on_dict_evaluates(self) -> None:
        evaluator = ClassificationEvaluator(
            name="judge",
            llm=MockLLM(),
            prompt_template=PromptTemplate(template="Doc: {doc:>20}", template_format="f-string"),
            choices={"good": 1.0, "bad": 0.0},
        )
        scores = evaluator.evaluate({"doc": {"a": 1}})
        assert scores[0].label == "good"

    def test_inverted_section_var_is_an_input(self) -> None:
        evaluator = ClassificationEvaluator(
            name="judge",
            llm=MockLLM(),
            prompt_template="{{^urgent}}{{customer_name}}{{/urgent}}",
            choices={"good": 1.0, "bad": 0.0},
        )
        assert evaluator._get_required_fields(None) == {"urgent", "customer_name"}
