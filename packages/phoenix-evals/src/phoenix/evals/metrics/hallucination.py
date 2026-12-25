from typing import Any, Union

from pydantic import BaseModel, Field

from ..__generated__.classification_evaluator_configs import (
    HALLUCINATION_CLASSIFICATION_EVALUATOR_CONFIG,
)
from ..decision import DecisionModel
from ..evaluators import ClassificationEvaluator, SmartString
from ..llm import LLM
from ..llm.prompts import PromptTemplate

__all__ = [
    "HallucinationEvaluator",
]


class HallucinationEvaluator(ClassificationEvaluator):
    """
    An evaluator for detecting hallucinations in an assistant's latest response,
    judged against the conversation it was produced in.

    Unlike :class:`FaithfulnessEvaluator`, which grounds a response against a
    specific provided context (e.g. retrieved documents in a RAG pipeline), this
    evaluator grounds the response against the conversation itself — earlier user
    and assistant turns, tool calls, and tool results. Use it when the source of
    truth is the conversation rather than a separately supplied context.

    Args:
        llm (Union[LLM, DecisionModel]): The LLM or decision model to use for the evaluation.
        **kwargs: Additional invocation parameters forwarded to the judge. What is accepted
            depends on the judge: an ``LLM`` accepts generation parameters (e.g.
            ``temperature``, ``max_tokens``); a decision model accepts request options (e.g.
            ``timeout``).

    Notes:
        - ``input`` is the full conversation history the assistant had access to
          (its last message is the user turn being answered), and ``output`` is
          the assistant's latest response. The conversation is the source of
          truth.
        - Returns one `Score` with `label` (grounded or hallucinated), `score`
          (1.0 if hallucinated, 0.0 if grounded), and, when an `LLM` judge is used,
          an `explanation` (decision models return a label and probabilities, not an
          explanation).
        - When backed by an `LLM`, requires one that supports tool calling or structured
          output; decision models answer through a typed choices API, so this does not apply.

    Examples::

        from phoenix.evals.metrics.hallucination import HallucinationEvaluator
        from phoenix.evals import DecisionModel
        llm = DecisionModel(provider="openai", model="gpt-6-luna")

        # Default usage
        hallucination_eval = HallucinationEvaluator(llm=llm)

        # With custom invocation parameters
        hallucination_eval = HallucinationEvaluator(llm=llm, timeout=30)

        eval_input = {
            "input": (
                "User: What's our refund window?\\n"
                "Tool (lookup_policy): Refunds: 30 days from delivery.\\n"
                "Assistant: 30 days from delivery.\\n"
                "User: And for electronics?"
            ),
            "output": "Electronics can be returned within 90 days.",
            }
        scores = hallucination_eval.evaluate(eval_input)
        print(scores)
        [Score(name='hallucination', score=1.0, label='hallucinated',
            metadata={'model': 'gpt-6-luna', 'model_id': 'gpt-6-luna', 'confidence': 0.93,
                'probabilities': {'hallucinated': 0.95, 'grounded': 0.05}},
            kind="llm", direction="minimize")]

    """

    NAME = HALLUCINATION_CLASSIFICATION_EVALUATOR_CONFIG.name
    PROMPT = PromptTemplate(
        template=[
            msg.model_dump() for msg in HALLUCINATION_CLASSIFICATION_EVALUATOR_CONFIG.messages
        ],
    )
    CHOICES = HALLUCINATION_CLASSIFICATION_EVALUATOR_CONFIG.choices
    DIRECTION = HALLUCINATION_CLASSIFICATION_EVALUATOR_CONFIG.optimization_direction

    class HallucinationInputSchema(BaseModel):
        input: SmartString = Field(
            description="The full conversation history the assistant had access to "
            "(prior turns, tool calls, and tool results); its last message is the "
            "user turn being answered."
        )
        output: SmartString = Field(description="The assistant's latest response to classify.")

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
            input_schema=self.HallucinationInputSchema,
            **kwargs,
        )
