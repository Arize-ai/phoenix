from typing import Any, Dict, List, Optional, Union

from ....llm.prompts import PromptLike
from ..._registries import register_provider
from ...types import (
    BaseDecisionAdapter,
    ClassificationCriterion,
    ClassificationFailure,
    ClassificationMetadata,
    ClassificationResponse,
    ClassificationResult,
    Name,
    TokenUsage,
)
from ._factories import create_google_client, get_google_rate_limit_errors

__all__ = [
    "GoogleDecisionAdapter",
]

# The Decisions API rejects a choice question without instructions.
_CHOICE_INSTRUCTIONS = "Select the single best label for the input."


@register_provider(
    provider="google",
    client_factory=create_google_client,
    get_rate_limit_errors=get_google_rate_limit_errors,
    dependencies=["google-genai"],
)
class GoogleDecisionAdapter(BaseDecisionAdapter):
    """Adapter for Google's Gemini Decisions API (e.g. ``gemini-decision-1``).

    Each criterion is routed through a single ``choice`` question whose criteria are the
    labels, so every result carries a label and the label probabilities (as metadata) but no
    explanation, since decision models are decision-only. The API has no roles, so the prompt
    is flattened to a single plain-text ``input`` by the base adapter.

    Gemini reports a safety block for the whole request (a populated ``prompt_feedback``)
    rather than per question, so a block surfaces as a ``refusal`` failure for every criterion.
    """

    @classmethod
    def client_name(cls) -> str:
        return "google"

    @staticmethod
    def _build_choice_question(
        labels: Dict[str, Optional[str]], instructions: Optional[str]
    ) -> Dict[str, Any]:
        # ``criteria`` maps every label to its description, or to "" when it has no description.
        criteria = {label: description or "" for label, description in labels.items()}
        return {
            "type": "choice",
            "instructions": instructions or _CHOICE_INSTRUCTIONS,
            "criteria": criteria,
        }

    @staticmethod
    def _usage(response: Any) -> TokenUsage:
        usage = getattr(response, "usage", None)
        return TokenUsage(
            input_tokens=getattr(usage, "total_input_tokens", 0) or 0,
            output_tokens=getattr(usage, "total_output_tokens", 0) or 0,
        )

    def _answer_to_label_metadata(self, answer: Any) -> Dict[str, Any]:
        # Gemini already reports probabilities as a label -> probability dict, so no
        # normalization is needed. The response carries no model id, so the request model is used.
        metadata: ClassificationMetadata = {
            "probabilities": dict(getattr(answer, "probabilities", None) or {}),
            "model_id": self.model,
        }
        confidence = getattr(answer, "confidence", None)
        if confidence is not None:
            metadata["confidence"] = confidence
        return {"label": answer.choice, "metadata": metadata}

    @staticmethod
    def _blocked_reason(response: Any) -> Optional[str]:
        """Return a refusal reason when the response is a successful-but-blocked safety block.

        A safety block can arrive as a 200 whose ``answers`` is empty and whose
        ``prompt_feedback.block_reason`` is set, rather than as an HTTP 400.
        """
        feedback = getattr(response, "prompt_feedback", None)
        reason = getattr(feedback, "block_reason", None) if feedback is not None else None
        if reason is None:
            return None
        message = getattr(feedback, "block_reason_message", None)
        detail = f": {message}" if message else ""
        return f"The decision model refused to classify (block reason '{reason}'{detail})."

    def _to_results(self, response: Any, names: List[str]) -> ClassificationResponse:
        usage = self._usage(response)
        refusal = self._blocked_reason(response)
        if refusal is not None:
            metadata: ClassificationMetadata = {"model_id": self.model}
            return ClassificationResponse(
                results={
                    name: ClassificationFailure(kind="refusal", reason=refusal, metadata=metadata)
                    for name in names
                },
                usage=usage,
            )
        answers = getattr(response, "answers", None) or {}
        results: Dict[Name, Union[ClassificationResult, ClassificationFailure]] = {}
        for name in names:
            if name not in answers:
                results[name] = ClassificationFailure(
                    kind="error",
                    reason=f"The model returned no answer for criterion '{name}'.",
                    metadata={"model_id": self.model},
                )
                continue
            label_metadata = self._answer_to_label_metadata(answers[name])
            results[name] = ClassificationResult(
                label=label_metadata["label"],
                metadata=label_metadata["metadata"],
            )
        return ClassificationResponse(results=results, usage=usage)

    def generate_classifications(
        self,
        prompt: PromptLike,
        criteria: Dict[Name, ClassificationCriterion],
        **kwargs: Any,
    ) -> ClassificationResponse:
        questions = {
            name: self._build_choice_question(c["labels"], c.get("instruction"))
            for name, c in criteria.items()
        }
        response = self.client.decisions.create(
            model=self.model, input=self._to_input(prompt), questions=questions, **kwargs
        )
        return self._to_results(response, list(criteria))

    async def async_generate_classifications(
        self,
        prompt: PromptLike,
        criteria: Dict[Name, ClassificationCriterion],
        **kwargs: Any,
    ) -> ClassificationResponse:
        questions = {
            name: self._build_choice_question(c["labels"], c.get("instruction"))
            for name, c in criteria.items()
        }
        response = await self.client.aio.decisions.create(
            model=self.model, input=self._to_input(prompt), questions=questions, **kwargs
        )
        return self._to_results(response, list(criteria))
