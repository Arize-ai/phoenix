from typing import Any, Union

from pydantic import BaseModel, Field

from ..__generated__.classification_evaluator_configs import (
    SENTIMENT_CLASSIFICATION_EVALUATOR_CONFIG,
)
from ..decision import DecisionModel
from ..evaluators import ClassificationEvaluator, SmartString
from ..llm import LLM
from ..llm.prompts import PromptTemplate

__all__ = [
    "SentimentEvaluator",
]


class SentimentEvaluator(ClassificationEvaluator):
    """
    An evaluator for classifying the sentiment a user expresses in a message.

    Args:
        llm (Union[LLM, DecisionModel]): The LLM or decision model to use for the evaluation.
        **kwargs: Additional invocation parameters forwarded to the judge. What is accepted
            depends on the judge: an ``LLM`` accepts generation parameters (e.g.
            ``temperature``, ``max_tokens``); a decision model accepts request options (e.g.
            ``timeout``).

    Notes:
        - Labels the user's own expressed affect, not the assistant's tone and
          not whether the topic is inherently pleasant or unpleasant.
        - The conversation must contain the history before the target user
          message. The target message is supplied separately as
          ``user_message`` so the judge cannot confuse it with earlier turns.
        - Returns one `Score` with `label` (positive, neutral, or negative),
          `score` (1.0 if positive, 0.0 if neutral, -1.0 if negative), and, when an
          `LLM` judge is used, an `explanation` (decision models return a label and
          probabilities, not an explanation).
        - Sentiment is descriptive, not a quality signal: the score has no
          preferred direction (`direction="neutral"`). A plain question or a
          routine "thanks" is neutral; weak or ambiguous evidence defaults to
          neutral.
        - When backed by an `LLM`, requires one that supports tool calling or structured
          output; decision models answer through a typed choices API, so this does not apply.

    Examples::

        from phoenix.evals.metrics.sentiment import SentimentEvaluator
        from phoenix.evals import LLM
        llm = LLM(provider="openai", model="gpt-6-luna")

        # Default usage
        sentiment_eval = SentimentEvaluator(llm=llm)

        # With custom invocation parameters
        sentiment_eval = SentimentEvaluator(llm=llm, temperature=0.0)

        eval_input = {
            "conversation": (
                "User: My order still hasn't arrived.\\n"
                "Assistant: I'm sorry, let me check on that."
            ),
            "user_message": "This is the third time I've had to ask.",
            }
        scores = sentiment_eval.evaluate(eval_input)
        print(scores)
        [Score(name='sentiment', score=-1.0, label='negative',
            explanation='The user expresses frustration at having to repeat the request.',
            metadata={'model': 'gpt-4o-mini'},
            kind="llm", direction="neutral")]

    """

    NAME = SENTIMENT_CLASSIFICATION_EVALUATOR_CONFIG.name
    PROMPT = PromptTemplate(
        template=[
            message.model_dump() for message in SENTIMENT_CLASSIFICATION_EVALUATOR_CONFIG.messages
        ],
    )
    CHOICES = SENTIMENT_CLASSIFICATION_EVALUATOR_CONFIG.choices
    DIRECTION = SENTIMENT_CLASSIFICATION_EVALUATOR_CONFIG.optimization_direction

    class SentimentInputSchema(BaseModel):
        conversation: SmartString = Field(
            description="The conversation before the target user message."
        )
        user_message: SmartString = Field(description="The latest user message to classify.")

    def __init__(self, llm: Union[LLM, DecisionModel], **kwargs: Any):
        super().__init__(
            name=self.NAME,
            llm=llm,
            prompt_template=self.PROMPT.template,
            choices=self.CHOICES,
            direction=self.DIRECTION,
            input_schema=self.SentimentInputSchema,
            **kwargs,
        )
