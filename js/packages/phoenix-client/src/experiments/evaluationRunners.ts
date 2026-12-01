import type { AnnotatorKind } from "../types/annotations";
import type {
  EvaluationResult,
  EvaluatorParams,
  ExperimentEvaluatorLike,
} from "../types/experiments";
import { getExperimentEvaluators } from "./helpers";
import {
  type AnyCriteriaClassificationEvaluator,
  isCriteriaClassificationEvaluator,
} from "./helpers/isCriteriaClassificationEvaluator";

/**
 * One evaluation recorded for an experiment run, keyed by the name it is
 * stored under.
 */
export type NamedEvaluation =
  | { name: string; result: EvaluationResult; error: null }
  | { name: string; result: null; error: string };

/**
 * An evaluator in the form experiments run it: one call per experiment run,
 * producing one or more named evaluations.
 */
export interface EvaluationRunner {
  /**
   * The evaluator's name, used for its span and log lines.
   */
  readonly name: string;
  readonly kind: AnnotatorKind;
  /**
   * The names of the evaluations each call produces: the evaluator's own
   * name, or one name per criterion for a criteria classification evaluator.
   */
  readonly evaluationNames: readonly string[];
  readonly evaluate: (
    params: EvaluatorParams
  ) => Promise<readonly NamedEvaluation[]>;
}

function toCriteriaEvaluationRunner(
  evaluator: AnyCriteriaClassificationEvaluator
): EvaluationRunner {
  return {
    name: evaluator.name,
    kind: evaluator.kind,
    evaluationNames: evaluator.choices.map((criterion) => criterion.name),
    evaluate: async (params) => {
      const criterionResults = await evaluator.evaluate(params);
      return criterionResults.map(
        ({ name, score, label, explanation, metadata, failure }) =>
          failure === undefined
            ? {
                name,
                result: { score, label, explanation, metadata },
                error: null,
              }
            : { name, result: null, error: failure.reason }
      );
    },
  };
}

/**
 * Normalize the evaluators passed to an experiment into runners. Criteria
 * classification evaluators record one evaluation per criterion, named after
 * the criterion; every other evaluator records one evaluation under its own
 * name.
 */
export function getEvaluationRunners(
  evaluators: readonly ExperimentEvaluatorLike[]
): EvaluationRunner[] {
  return evaluators.map((evaluator): EvaluationRunner => {
    if (isCriteriaClassificationEvaluator(evaluator)) {
      return toCriteriaEvaluationRunner(evaluator);
    }
    const [experimentEvaluator] = getExperimentEvaluators([evaluator]);
    if (experimentEvaluator === undefined) {
      throw new Error(`Unsupported evaluator: ${String(evaluator)}`);
    }
    return {
      name: experimentEvaluator.name,
      kind: experimentEvaluator.kind,
      evaluationNames: [experimentEvaluator.name],
      evaluate: async (params) => {
        // Untyped evaluators may return several results at runtime; record
        // each under the evaluator's name, as resumeEvaluation always has.
        const output: EvaluationResult | readonly EvaluationResult[] =
          await experimentEvaluator.evaluate(params);
        const results = Array.isArray(output) ? output : [output];
        return results.map((result: EvaluationResult) => ({
          name: experimentEvaluator.name,
          result,
          error: null,
        }));
      },
    };
  });
}
