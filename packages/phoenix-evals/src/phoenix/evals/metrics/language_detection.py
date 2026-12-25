from typing import Any, Union

from pydantic import BaseModel, Field

from ..__generated__.classification_evaluator_configs import (
    LANGUAGE_DETECTION_CLASSIFICATION_EVALUATOR_CONFIG,
)
from ..decision import DecisionModel
from ..evaluators import ClassificationEvaluator, SmartString
from ..llm import LLM
from ..llm.prompts import PromptTemplate

__all__ = [
    "LanguageDetectionEvaluator",
]


class LanguageDetectionEvaluator(ClassificationEvaluator):
    """
    An evaluator that detects the primary natural language of a given source text.

    Args:
        llm (Union[LLM, DecisionModel]): The LLM or decision model to use for the evaluation.
        **kwargs: Additional invocation parameters forwarded to the judge. What is accepted
            depends on the judge: an ``LLM`` accepts generation parameters (e.g.
            ``temperature``, ``max_tokens``); a decision model accepts request options (e.g.
            ``timeout``).

    Notes:
        - Classifies the language that carries the most substantive content, even
          when that share is below half.
        - Labels are ``english``, ``mandarin_chinese``, ``hindi``, ``spanish``,
          ``french``, ``arabic``, ``portuguese``, ``russian``, ``japanese``,
          ``german``, ``korean``, ``italian``, ``indonesian``, ``bengali``, and
          ``turkish``, plus ``mixed`` (several languages approximately equally
          prevalent) and ``other``.
        - ``score`` is ``None``. The result is the label; no language is better
          than another.
        - This metric is descriptive: it does not judge whether the language used
          was correct or expected.
        - An ``LLM`` judge returns an ``explanation``; a decision model returns a
          label with probabilities and no explanation.

    Examples::

        from phoenix.evals.metrics.language_detection import LanguageDetectionEvaluator
        from phoenix.evals import LLM
        llm = LLM(provider="openai", model="gpt-6-luna")

        language_eval = LanguageDetectionEvaluator(llm=llm)

        eval_input = {
            "session": (
                "User: My deploy keeps failing with an out-of-memory error.\\n"
                "Assistant: Lower the build parallelism or raise the memory limit."
            ),
        }
        scores = language_eval.evaluate(eval_input)
        print(scores)
        [Score(name='language_detection', score=None, label='english',
            explanation='Both turns are substantive English.',
            metadata={'model': 'gpt-6-luna'},
            kind="llm", direction="neutral")]

    """

    NAME = LANGUAGE_DETECTION_CLASSIFICATION_EVALUATOR_CONFIG.name
    PROMPT = PromptTemplate(
        template=[
            msg.model_dump() for msg in LANGUAGE_DETECTION_CLASSIFICATION_EVALUATOR_CONFIG.messages
        ],
    )
    CHOICES = LANGUAGE_DETECTION_CLASSIFICATION_EVALUATOR_CONFIG.choices
    DIRECTION = LANGUAGE_DETECTION_CLASSIFICATION_EVALUATOR_CONFIG.optimization_direction

    class LanguageDetectionInputSchema(BaseModel):
        session: SmartString = Field(
            description=(
                "User and assistant turns, in chronological order. Do not include tool results."
            )
        )

    def __init__(
        self,
        llm: Union[LLM, DecisionModel],
        **kwargs: Any,
    ):
        super().__init__(
            name=self.NAME,
            llm=llm,
            prompt_template=self.PROMPT.template,
            choices=self.CHOICES,
            direction=self.DIRECTION,
            input_schema=self.LanguageDetectionInputSchema,
            **kwargs,
        )
