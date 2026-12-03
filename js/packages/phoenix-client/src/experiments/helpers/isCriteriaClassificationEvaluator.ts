import type { CriteriaClassificationEvaluator } from "@arizeai/phoenix-evals";

export type AnyCriteriaClassificationEvaluator =
  CriteriaClassificationEvaluator<Record<string, unknown>>;

/**
 * A structural guard for phoenix-evals criteria classification evaluators,
 * which produce one evaluation per criterion. phoenix-evals is not a runtime
 * dependency, so `instanceof` can't be used.
 */
export function isCriteriaClassificationEvaluator(
  evaluator: unknown
): evaluator is AnyCriteriaClassificationEvaluator {
  return (
    typeof evaluator === "object" &&
    evaluator !== null &&
    "kind" in evaluator &&
    evaluator.kind === "LLM" &&
    "name" in evaluator &&
    typeof evaluator.name === "string" &&
    "evaluate" in evaluator &&
    typeof evaluator.evaluate === "function" &&
    "choices" in evaluator &&
    Array.isArray(evaluator.choices)
  );
}
