"""A Pydantic Evals evaluator that returns several scores at once."""

# docs:start comprehensive
from difflib import SequenceMatcher
from typing import Any, Dict

from pydantic_evals.evaluators import Evaluator, EvaluatorContext


class ComprehensiveEvaluator(Evaluator[str, str]):
    def evaluate(self, ctx: EvaluatorContext[str, str]) -> Dict[str, Any]:
        expected_output = ctx.expected_output or ""

        # Multiple evaluation criteria
        exact_match = expected_output == ctx.output

        # Length similarity
        length_ratio = min(len(ctx.output), len(expected_output)) / max(
            len(ctx.output), len(expected_output), 1
        )

        # Semantic similarity (simplified)
        semantic_score = SequenceMatcher(None, expected_output.lower(), ctx.output.lower()).ratio()

        return {
            "exact_match": exact_match,
            "length_similarity": length_ratio,
            "semantic_similarity": semantic_score,
            "overall_score": (exact_match * 0.5) + (semantic_score * 0.3) + (length_ratio * 0.2),
        }


# docs:end comprehensive
