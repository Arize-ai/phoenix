import type { AnnotationOptimizationConfig } from "@phoenix/components/annotation";
import {
  getOptimizationBounds,
  getOptimizationValueFromConfig,
} from "@phoenix/components/annotation";

/**
 * The lowest and highest score an annotation received across a dataset's
 * experiments; a bar's scale when the annotation config sets no bounds.
 */
export type AnnotationScoreRange = {
  minScore: number | null;
  maxScore: number | null;
};

/**
 * The range a score bar spans. Each end comes from the annotation config's
 * bounds, so a bar keeps its meaning across experiments, and falls back to
 * the given value when the config does not set it.
 */
export function getScoreBarScale({
  config,
  fallbackMin,
  fallbackMax,
}: {
  config: AnnotationOptimizationConfig | undefined;
  fallbackMin?: number | null;
  fallbackMax?: number | null;
}): { min: number | null; max: number | null } {
  const { lowerBound, upperBound } = getOptimizationBounds(config);
  return {
    min: lowerBound ?? fallbackMin ?? null,
    max: upperBound ?? fallbackMax ?? null,
  };
}

/**
 * The optimization value for a score that is colored only when it is
 * unfavorable: `-1` when the score is on the unfavorable side of the config's
 * threshold (or of its bounds midpoint), else null. Pass it to
 * `AnnotationScoreText` so a favorable or neutral score keeps the text color.
 */
export function getUnfavorableOptimizationValue({
  config,
  score,
}: {
  config: AnnotationOptimizationConfig | undefined;
  score: number | null | undefined;
}): -1 | null {
  const optimizationValue = getOptimizationValueFromConfig({ config, score });
  return optimizationValue != null && optimizationValue < 0 ? -1 : null;
}
