import type {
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
  args: CreateClassificationEvaluatorArgs<RecordType>
): ClassificationEvaluator<RecordType>;
export function createClassificationEvaluator<
  RecordType extends Record<string, unknown>,
>(
  args: CreateCriteriaClassificationEvaluatorArgs<RecordType>
): CriteriaClassificationEvaluator<RecordType>;
export function createClassificationEvaluator<
  RecordType extends Record<string, unknown>,
>(
  args:
    | CreateClassificationEvaluatorArgs<RecordType>
    | CreateCriteriaClassificationEvaluatorArgs<RecordType>
):
  | ClassificationEvaluator<RecordType>
  | CriteriaClassificationEvaluator<RecordType> {
  if (isCriteriaClassificationEvaluatorArgs(args)) {
    return new CriteriaClassificationEvaluator<RecordType>(args);
  }
  return new ClassificationEvaluator<RecordType>(args);
}

function isCriteriaClassificationEvaluatorArgs<
  RecordType extends Record<string, unknown>,
>(
  args:
    | CreateClassificationEvaluatorArgs<RecordType>
    | CreateCriteriaClassificationEvaluatorArgs<RecordType>
): args is CreateCriteriaClassificationEvaluatorArgs<RecordType> {
  return Array.isArray(args.choices);
}
