import type { EvaluatorBase } from "../core/EvaluatorBase";
import {
  computePrecisionRecallFScore,
  formatBetaForMetricName,
  getAverageMetricNameSuffix,
} from "./classificationMetrics";
import type {
  ClassificationExample,
  ClassificationLabel,
  PrecisionRecallFScoreOptions,
  PrecisionRecallFScoreResult,
} from "./classificationMetrics";
import { createClassificationMetricEvaluator } from "./createClassificationMetricEvaluator";
import type { ClassificationMetricComputer } from "./createClassificationMetricEvaluator";

export interface PrecisionRecallFScoreEvaluators<
  RecordType extends ClassificationExample,
> {
  precision: EvaluatorBase<RecordType>;
  recall: EvaluatorBase<RecordType>;
  fScore: EvaluatorBase<RecordType>;
}

/**
 * Wraps `computePrecisionRecallFScore` so repeated calls with the same
 * `expected` and `output` arrays (by reference) reuse the first computed
 * result, instead of recomputing the full confusion matrix once per evaluator.
 * The cache is keyed on the arrays rather than the example object because a
 * bound input mapping gives each evaluator its own remapped example.
 */
function createCachedComputer(): ClassificationMetricComputer {
  const cache = new WeakMap<
    ClassificationLabel[],
    WeakMap<ClassificationLabel[], PrecisionRecallFScoreResult>
  >();
  return (example, options) => {
    const { expected, output } = example;
    const cachedByOutput = cache.get(expected);
    const cached = cachedByOutput?.get(output);
    if (cached) {
      return cached;
    }
    const result = computePrecisionRecallFScore(example, options);
    if (cachedByOutput) {
      cachedByOutput.set(output, result);
    } else {
      cache.set(expected, new WeakMap([[output, result]]));
    }
    return result;
  };
}

/**
 * Creates matching precision, recall, and F-beta evaluators from a single set
 * of options, so all three are computed with the same `average`, `beta`,
 * `positiveLabel`, and `zeroDivision` settings. When all three evaluators
 * receive the same `expected` and `output` arrays, whether passed directly or
 * picked from the same record by a bound input mapping, the underlying
 * confusion matrix is only computed once and shared across them.
 *
 * @example
 * ```typescript
 * const { precision, recall, fScore } = createPrecisionRecallFScoreEvaluators({
 *   average: "weighted",
 * });
 * ```
 */
export function createPrecisionRecallFScoreEvaluators<
  RecordType extends ClassificationExample = ClassificationExample,
>(
  options: PrecisionRecallFScoreOptions = {}
): PrecisionRecallFScoreEvaluators<RecordType> {
  const { beta = 1 } = options;
  const suffix = getAverageMetricNameSuffix(options);
  const compute = createCachedComputer();
  return {
    precision: createClassificationMetricEvaluator<RecordType>(
      `precision${suffix}`,
      "precision",
      options,
      compute
    ),
    recall: createClassificationMetricEvaluator<RecordType>(
      `recall${suffix}`,
      "recall",
      options,
      compute
    ),
    fScore: createClassificationMetricEvaluator<RecordType>(
      `${formatBetaForMetricName(beta)}${suffix}`,
      "fScore",
      options,
      compute
    ),
  };
}
