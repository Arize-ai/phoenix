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
 * the given value when the config does not set it. A missing end reads as 0
 * for the minimum and 1 for the maximum, as the bar's percentile does. When a
 * config sets only one bound and the resulting range does not increase, the
 * fallback range alone is used, so the bar never runs backward.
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
  const min = lowerBound ?? fallbackMin ?? null;
  const max = upperBound ?? fallbackMax ?? null;
  if ((min ?? 0) < (max ?? 1)) {
    return { min, max };
  }
  return { min: fallbackMin ?? null, max: fallbackMax ?? null };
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
