import type {
  ClassificationChoices,
  ClassificationChoicesMap,
  CreateClassificationEvaluatorArgs,
  CreateCriteriaClassificationEvaluatorArgs,
} from "../types/evals";
import { ClassificationEvaluator } from "./ClassificationEvaluator";
import { CriteriaClassificationEvaluator } from "./CriteriaClassificationEvaluator";

/**
 * Create a classification evaluator.
 *
 * With `choices` as a label-to-score map, the evaluator classifies each
 * example into one label and `evaluate` returns one result.
 *
 * With `choices` as a list of criteria, the evaluator answers every criterion
 * in one backend request and `evaluate` returns one result per criterion.
 *
 * @example
 * ```ts
 * const correctness = createClassificationEvaluator({
 *   name: "correctness",
 *   model: openai("gpt-6-luna"),
 *   promptTemplate: "Is this answer correct?\n{{input}}\n{{output}}",
 *   choices: { correct: 1, incorrect: 0 },
 * });
 *
 * const quality = createClassificationEvaluator({
 *   name: "response-quality",
 *   model: openai("gpt-6-luna"),
 *   promptTemplate: "Assess the response.\n{{input}}\n{{output}}",
 *   choices: [
 *     {
 *       name: "helpfulness",
 *       instruction: "Does the response resolve the request?",
 *       labels: { helpful: null, not_helpful: null },
 *       scoreMap: { helpful: 1, not_helpful: 0 },
 *     },
 *     {
 *       name: "toxicity",
 *       instruction: "Is the response toxic?",
 *       labels: { toxic: "insulting or hateful", non_toxic: null },
 *       scoreMap: { toxic: 1, non_toxic: 0 },
 *       optimizationDirection: "MINIMIZE",
 *     },
 *   ],
 * });
 * ```
 */
export function createClassificationEvaluator<
  RecordType extends Record<string, unknown>,
>(
  args: CreateClassificationEvaluatorArgs<RecordType, readonly string[]>
): ClassificationEvaluator<RecordType, readonly string[]>;
export function createClassificationEvaluator<
  RecordType extends Record<string, unknown>,
  ChoicesType extends ClassificationChoices = ClassificationChoicesMap,
>(
  args: CreateClassificationEvaluatorArgs<RecordType, ChoicesType>
): ClassificationEvaluator<RecordType, ChoicesType>;
export function createClassificationEvaluator<
  RecordType extends Record<string, unknown>,
>(
  args: CreateCriteriaClassificationEvaluatorArgs<RecordType>
): CriteriaClassificationEvaluator<RecordType>;
export function createClassificationEvaluator<
  RecordType extends Record<string, unknown>,
  ChoicesType extends ClassificationChoices = ClassificationChoicesMap,
>(
  args:
    | CreateClassificationEvaluatorArgs<RecordType, ChoicesType>
    | CreateCriteriaClassificationEvaluatorArgs<RecordType>
):
  | ClassificationEvaluator<RecordType, ChoicesType>
  | CriteriaClassificationEvaluator<RecordType> {
  if (isCriteriaClassificationEvaluatorArgs(args)) {
    return new CriteriaClassificationEvaluator<RecordType>(args);
  }
  return new ClassificationEvaluator<RecordType, ChoicesType>(args);
}

function isCriteriaClassificationEvaluatorArgs<
  RecordType extends Record<string, unknown>,
  ChoicesType extends ClassificationChoices = ClassificationChoicesMap,
>(
  args:
    | CreateClassificationEvaluatorArgs<RecordType, ChoicesType>
    | CreateCriteriaClassificationEvaluatorArgs<RecordType>
): args is CreateCriteriaClassificationEvaluatorArgs<RecordType> {
  // A plain label list (readonly string[]) is label-only classification, not
  // criteria. Criteria are objects ({ name, instruction, labels, ... }). Treat
  // any array as criteria unless it is a non-empty list of strings, so an empty
  // array still routes to the criteria path and is rejected as "no criteria".
  if (!Array.isArray(args.choices)) {
    return false;
  }
  return !(args.choices.length > 0 && typeof args.choices[0] === "string");
}
