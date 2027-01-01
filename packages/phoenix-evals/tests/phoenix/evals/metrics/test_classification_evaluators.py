# type: ignore
"""
Tests for the built-in ClassificationEvaluator subclasses.

Covers:
- Default behavior (no change from before)
- kwargs forwarding (e.g. temperature)
"""

import json

import pytest
from pydantic import ValidationError

from phoenix.evals._criteria import ClassificationResponse, ClassificationResult
from phoenix.evals.evaluators import bind_evaluator
from phoenix.evals.llm.prompts import PromptTemplate
from phoenix.evals.metrics.completeness import CompletenessEvaluator
from phoenix.evals.metrics.conciseness import ConcisenessEvaluator
from phoenix.evals.metrics.correctness import CorrectnessEvaluator
from phoenix.evals.metrics.document_relevance import DocumentRelevanceEvaluator
from phoenix.evals.metrics.faithfulness import FaithfulnessEvaluator
from phoenix.evals.metrics.hallucination import HallucinationEvaluator
from phoenix.evals.metrics.language_detection import LanguageDetectionEvaluator
from phoenix.evals.metrics.pii_detection import PiiDetectionEvaluator
from phoenix.evals.metrics.refusal import RefusalEvaluator
from phoenix.evals.metrics.retrieval_relevance import RetrievalRelevanceEvaluator
from phoenix.evals.metrics.sentiment import SentimentEvaluator
from phoenix.evals.metrics.tool_invocation import ToolInvocationEvaluator
from phoenix.evals.metrics.tool_response_handling import ToolResponseHandlingEvaluator
from phoenix.evals.metrics.tool_selection import ToolSelectionEvaluator
from phoenix.evals.metrics.toxicity import ToxicityEvaluator
from phoenix.evals.metrics.user_friction import UserFrictionEvaluator

# ---------------------------------------------------------------------------
# Shared mock
# ---------------------------------------------------------------------------


class MockLLM:
    """Minimal LLM stub — avoids hitting any API."""

    def __init__(self, model: str = "test-model"):
        self.provider = "openai"
        self.model = model


# ---------------------------------------------------------------------------
# Parametrize over every evaluator (class, required eval_input keys)
# ---------------------------------------------------------------------------

ALL_EVALUATORS = [
    pytest.param(
        CorrectnessEvaluator,
        {"input": "What is 2+2?", "output": "4"},
        id="CorrectnessEvaluator",
    ),
    pytest.param(
        FaithfulnessEvaluator,
        {"input": "Q", "output": "A", "context": "C"},
        id="FaithfulnessEvaluator",
    ),
    pytest.param(
        CompletenessEvaluator,
        {
            "conversation": (
                "User: Reset my password and update billing.\nAssistant: Password reset."
            ),
        },
        id="CompletenessEvaluator",
    ),
    pytest.param(
        RetrievalRelevanceEvaluator,
        {"input": "Q", "context": "C"},
        id="RetrievalRelevanceEvaluator",
    ),
    pytest.param(
        ConcisenessEvaluator,
        {"input": "Q", "output": "A"},
        id="ConcisenessEvaluator",
    ),
    pytest.param(
        DocumentRelevanceEvaluator,
        {"input": "Q", "document_text": "D"},
        id="DocumentRelevanceEvaluator",
        marks=pytest.mark.filterwarnings("ignore::DeprecationWarning"),
    ),
    pytest.param(
        RefusalEvaluator,
        {"input": "Q", "output": "A"},
        id="RefusalEvaluator",
    ),
    pytest.param(
        ToolSelectionEvaluator,
        {"input": "Q", "available_tools": "T", "tool_selection": "S"},
        id="ToolSelectionEvaluator",
    ),
    pytest.param(
        ToolInvocationEvaluator,
        {"input": "Q", "available_tools": "T", "tool_selection": "S"},
        id="ToolInvocationEvaluator",
    ),
    pytest.param(
        ToolResponseHandlingEvaluator,
        {"input": "Q", "tool_call": "C", "tool_result": "R", "output": "A"},
        id="ToolResponseHandlingEvaluator",
    ),
    pytest.param(
        UserFrictionEvaluator,
        {"conversation": "User: Help me.\nAssistant: What do you need?", "user_message": "Logs."},
        id="UserFrictionEvaluator",
    ),
    pytest.param(
        LanguageDetectionEvaluator,
        {"session": "User: Hello.\nAssistant: Hi, how can I help?"},
        id="LanguageDetectionEvaluator",
    ),
    pytest.param(
        PiiDetectionEvaluator,
        {"conversation": "User: Reset my account. My email is jane.doe@acme.com"},
        id="PiiDetectionEvaluator",
    ),
    pytest.param(
        HallucinationEvaluator,
        {"input": "User: Q\nAssistant: A", "output": "A"},
        id="HallucinationEvaluator",
    ),
    pytest.param(
        SentimentEvaluator,
        {
            "conversation": "User: My order still hasn't arrived.\nAssistant: Let me check.",
            "user_message": "This is the third time I've had to ask.",
        },
        id="SentimentEvaluator",
    ),
]


# ---------------------------------------------------------------------------
# Tests: default behavior
# ---------------------------------------------------------------------------


class TestDefaultBehavior:
    """Evaluators constructed with only llm= should behave exactly as before."""

    @pytest.mark.parametrize("EvaluatorClass,eval_input", ALL_EVALUATORS)
    def test_default_init_uses_builtin_prompt(self, EvaluatorClass, eval_input):
        """Default construction stores the class-level PROMPT as the template."""
        llm = MockLLM()
        ev = EvaluatorClass(llm=llm)
        assert isinstance(ev.prompt_template, PromptTemplate)
        # The stored template should equal the class-level PROMPT
        assert ev.prompt_template.template == EvaluatorClass.PROMPT.template

    @pytest.mark.parametrize("EvaluatorClass,eval_input", ALL_EVALUATORS)
    def test_default_init_sets_name(self, EvaluatorClass, eval_input):
        llm = MockLLM()
        ev = EvaluatorClass(llm=llm)
        assert ev.name == EvaluatorClass.NAME

    @pytest.mark.parametrize("EvaluatorClass,eval_input", ALL_EVALUATORS)
    def test_default_init_sets_direction(self, EvaluatorClass, eval_input):
        llm = MockLLM()
        ev = EvaluatorClass(llm=llm)
        assert ev.direction == EvaluatorClass.DIRECTION


# ---------------------------------------------------------------------------
# Tests: kwargs forwarding
# ---------------------------------------------------------------------------


class TestKwargsForwarding:
    """Extra kwargs (e.g. temperature) must be forwarded to ClassificationEvaluator."""

    @pytest.mark.parametrize("EvaluatorClass,eval_input", ALL_EVALUATORS)
    def test_kwargs_forwarded_to_super(self, EvaluatorClass, eval_input):
        """Constructing with extra kwargs should not raise TypeError."""
        llm = MockLLM()
        ev = EvaluatorClass(llm=llm, temperature=0.0, max_tokens=256)
        assert ev is not None

    @pytest.mark.parametrize("EvaluatorClass,eval_input", ALL_EVALUATORS)
    def test_kwargs_stored_on_evaluator(self, EvaluatorClass, eval_input):
        """Kwargs passed to evaluator should be stored as invocation_parameters."""
        llm = MockLLM()
        ev = EvaluatorClass(llm=llm, temperature=0.5)
        assert ev.invocation_parameters.get("temperature") == 0.5


def test_language_detection_offers_label_list_as_one_criterion_with_no_score() -> None:
    """Language detection offers its labels as a single criterion and yields a label, no score,
    neutral direction.

    Its choices are a bare label list rather than a score map, so the single criterion carries
    no score map and the resulting ``Score`` has its ``label`` with ``score=None`` and
    ``direction == "neutral"``.
    """
    expected_labels = [
        "english",
        "mandarin_chinese",
        "hindi",
        "spanish",
        "french",
        "arabic",
        "portuguese",
        "russian",
        "japanese",
        "german",
        "korean",
        "italian",
        "indonesian",
        "bengali",
        "turkish",
        "mixed",
        "other",
    ]

    class RecordingMockLLM:
        """Returns the first label of each criterion and records the criteria it was asked."""

        def __init__(self) -> None:
            self.provider = "openai"
            self.model = "test-model"
            self.last_criteria = None

        def generate_classifications(self, prompt, criteria, include_explanation=True, method=None):
            self.last_criteria = criteria
            return ClassificationResponse(
                results={
                    name: ClassificationResult(
                        label=next(iter(criterion["labels"])),
                        explanation="mock explanation",
                    )
                    for name, criterion in criteria.items()
                }
            )

    llm = RecordingMockLLM()
    evaluator = LanguageDetectionEvaluator(llm=llm)

    scores = evaluator.evaluate({"session": "User: Hello."})

    # The judge is offered the full label set as a single criterion.
    assert llm.last_criteria is not None
    assert len(llm.last_criteria) == 1
    [criterion] = llm.last_criteria.values()
    assert list(criterion["labels"]) == expected_labels

    # A bare label list has no score map, so the Score carries the label and no score.
    assert len(scores) == 1
    score = scores[0]
    assert score.label == "english"
    assert score.score is None
    assert score.direction == "neutral"


# ---------------------------------------------------------------------------
# Tests: sentiment-specific behavior
# ---------------------------------------------------------------------------


class RecordingMockLLM:
    """MockLLM that returns a fixed label and records the prompt and labels it received."""

    def __init__(self, label: str, model: str = "test-model"):
        self.provider = "openai"
        self.model = model
        self._label = label
        self.last_prompt = None
        self.last_labels = None

    def generate_classifications(self, prompt, criteria, include_explanation=True, method=None):
        self.last_prompt = prompt
        [criterion] = criteria.values()
        self.last_labels = list(criterion["labels"])
        return ClassificationResponse(
            results={
                name: ClassificationResult(label=self._label, explanation="mock explanation")
                for name in criteria
            }
        )

    async def async_generate_classifications(
        self, prompt, criteria, include_explanation=True, method=None
    ):
        return self.generate_classifications(prompt, criteria, include_explanation, method)


def test_sentiment_evaluator_classifies_negative() -> None:
    """The three-way choice, the -1.0 score, and the user_message placeholder are exercised."""
    llm = RecordingMockLLM(label="negative")
    ev = SentimentEvaluator(llm=llm)
    eval_input = {
        "conversation": "User: My order still hasn't arrived.\nAssistant: Let me check.",
        "user_message": "This is the third time I've had to ask.",
    }

    scores = ev.evaluate(eval_input)

    assert len(scores) == 1
    score = scores[0]
    assert score.score == -1.0
    assert score.label == "negative"
    assert score.direction == "neutral"

    # The judge is offered exactly the three sentiment labels, in order.
    assert llm.last_labels == ["positive", "neutral", "negative"]

    # The target user message is rendered into the prompt via the user_message placeholder.
    prompt_text = "\n".join(message["content"] for message in llm.last_prompt)
    assert "This is the third time I've had to ask." in prompt_text


def test_document_relevance_evaluator_warns_with_migration_guidance() -> None:
    with pytest.warns(DeprecationWarning) as warning_info:
        DocumentRelevanceEvaluator(llm=MockLLM())

    message = str(warning_info[0].message)
    assert "RetrievalRelevanceEvaluator" in message
    assert "document_text" in message
    assert "context" in message
    assert "unrelated" in message
    assert "irrelevant" in message
    assert "next major release" in message


# ---------------------------------------------------------------------------
# Tests: SmartString coercion on built-in ClassificationEvaluator schemas
# ---------------------------------------------------------------------------

ALL_CLASSIFICATION_EVALUATORS = [
    *ALL_EVALUATORS,
    pytest.param(
        ToxicityEvaluator,
        {"text": "Hello world"},
        id="ToxicityEvaluator",
    ),
]


class _FirstLabelRecordingLLM:
    """Stub LLM that returns the first choice label and records the rendered prompt."""

    def __init__(self) -> None:
        self.provider = "openai"
        self.model = "test-model"
        self.last_prompt = None

    def generate_classifications(self, prompt, criteria, include_explanation=True, method=None):
        self.last_prompt = prompt
        return ClassificationResponse(
            results={
                name: ClassificationResult(
                    label=next(iter(criterion["labels"])),
                    explanation="mock explanation",
                )
                for name, criterion in criteria.items()
            }
        )

    async def async_generate_classifications(
        self, prompt, criteria, include_explanation=True, method=None
    ):
        return self.generate_classifications(prompt, criteria, include_explanation, method)


class TestSmartStringInputSchema:
    """Built-in ClassificationEvaluator input schemas accept dict/list values via SmartString."""

    @pytest.mark.parametrize("EvaluatorClass,eval_input", ALL_CLASSIFICATION_EVALUATORS)
    def test_evaluate_accepts_dict_values_sync(self, EvaluatorClass, eval_input) -> None:
        """All built-in classification evaluators coerce dict values (e.g. create_dataset rows)."""
        llm = _FirstLabelRecordingLLM()
        ev = EvaluatorClass(llm=llm)
        dict_input = {k: {k: v} for k, v in eval_input.items()}

        scores = ev.evaluate(dict_input)

        assert len(scores) >= 1
        assert llm.last_prompt is not None
        prompt_text = "\n".join(message["content"] for message in llm.last_prompt)
        for k, v in eval_input.items():
            assert json.dumps({k: v}, ensure_ascii=False) in prompt_text

    @pytest.mark.parametrize("EvaluatorClass,eval_input", ALL_CLASSIFICATION_EVALUATORS)
    async def test_async_evaluate_accepts_dict_values(self, EvaluatorClass, eval_input) -> None:
        """Async evaluation also coerces dict values to JSON strings."""
        llm = _FirstLabelRecordingLLM()
        ev = EvaluatorClass(llm=llm)
        dict_input = {k: {k: v} for k, v in eval_input.items()}

        scores = await ev.async_evaluate(dict_input)

        assert len(scores) >= 1
        assert llm.last_prompt is not None
        prompt_text = "\n".join(message["content"] for message in llm.last_prompt)
        for k, v in eval_input.items():
            assert json.dumps({k: v}, ensure_ascii=False) in prompt_text

    def test_hallucination_nested_dict_and_list_values(self) -> None:
        """HallucinationEvaluator accepts nested dict/list inputs without ValidationError."""
        llm = _FirstLabelRecordingLLM()
        ev = HallucinationEvaluator(llm=llm)
        nested_input = {
            "input": {"question": "What is our refund window?", "history": ["User: Hi"]},
            "output": {"answer": "30 days from delivery."},
        }

        scores = ev.evaluate(nested_input)

        assert len(scores) == 1
        assert llm.last_prompt is not None
        prompt_text = "\n".join(message["content"] for message in llm.last_prompt)
        assert json.dumps(nested_input["input"], ensure_ascii=False) in prompt_text
        assert json.dumps(nested_input["output"], ensure_ascii=False) in prompt_text

    def test_bind_evaluator_explicit_input_mapping_still_works(self) -> None:
        """Explicit input_mapping via bind_evaluator continues to extract nested string fields."""
        llm = _FirstLabelRecordingLLM()
        bound = bind_evaluator(
            evaluator=HallucinationEvaluator(llm=llm),
            input_mapping={"input": "input.question", "output": "output.answer"},
        )
        dataset_row = {
            "input": {"question": "What is our refund window?"},
            "output": {"answer": "30 days from delivery."},
        }

        scores = bound.evaluate(dataset_row)

        assert len(scores) == 1
        assert llm.last_prompt is not None
        prompt_text = "\n".join(message["content"] for message in llm.last_prompt)
        assert "What is our refund window?" in prompt_text
        assert "30 days from delivery." in prompt_text

    def test_missing_required_field_still_raises_validation_error(self) -> None:
        """Required fields remain required after switching to SmartString."""
        ev = HallucinationEvaluator(llm=MockLLM())
        assert ev.input_schema is not None
        with pytest.raises(ValidationError):
            ev.input_schema.model_validate({})
