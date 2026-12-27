import type { CriteriaClassificationEvaluator } from "@arizeai/phoenix-evals";

import { isObject } from "../../utils/isObject";

export type AnyCriteriaClassificationEvaluator =
  CriteriaClassificationEvaluator<Record<string, unknown>>;

/**
 * A structural guard for phoenix-evals criteria classification evaluators,
 * which produce one evaluation per criterion. phoenix-evals is not a runtime
 * dependency, so `instanceof` can't be used.
 *
 * Criteria have an array of criterion objects as `choices`. Label-list
 * classification evaluators also carry an array `choices`, but of plain string
 * labels, so the items must be checked, not just that `choices` is an array.
 */
export function isCriteriaClassificationEvaluator(
  evaluator: unknown
): evaluator is AnyCriteriaClassificationEvaluator {
  return (
    typeof evaluator === "object" &&
    evaluator !== null &&
    "kind" in evaluator &&
    (evaluator.kind === "LLM" || evaluator.kind === "DECISION") &&
    "name" in evaluator &&
    typeof evaluator.name === "string" &&
    "evaluate" in evaluator &&
    typeof evaluator.evaluate === "function" &&
    "choices" in evaluator &&
    Array.isArray(evaluator.choices) &&
    evaluator.choices.every(
      (choice) =>
        isObject(choice) && "name" in choice && "instruction" in choice
    )
  );
}
