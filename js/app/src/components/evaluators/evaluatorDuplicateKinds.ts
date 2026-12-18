import type { EvaluatorDuplicateKind } from "@phoenix/components/evaluators/evaluatorDuplicate";
import type { EvaluatorKind } from "@phoenix/types";

/**
 * The kinds an evaluator can be duplicated as: its own, and the other of LLM
 * and decision. Null for kinds that can't be duplicated.
 */
export function getEvaluatorDuplicateKinds(evaluatorKind: EvaluatorKind): {
  sameKind: EvaluatorDuplicateKind;
  otherKind: EvaluatorDuplicateKind;
} | null {
  switch (evaluatorKind) {
    case "LLM":
      return { sameKind: "LLM", otherKind: "DECISION" };
    case "DECISION":
      return { sameKind: "DECISION", otherKind: "LLM" };
    default:
      return null;
  }
}

/** The menu label of the action that duplicates an evaluator as `kind`. */
export function getDuplicateAsKindLabel(kind: EvaluatorDuplicateKind): string {
  return kind === "LLM"
    ? "Duplicate as LLM evaluator"
    : "Duplicate as decision evaluator";
}
