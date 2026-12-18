import type { AnnotationConfig } from "@phoenix/components/annotation";
import type { AnnotationScoreRange } from "@phoenix/components/experiment/experimentScoreUtils";

/**
 * Evaluator configs for experiment score stories: one per scale a score bar
 * meets in production. `relevance` has no config, so its value never turns
 * red and its bar spans its score range across experiments.
 */
export const experimentScoreConfigs: readonly AnnotationConfig[] = [
  {
    name: "correctness",
    annotationType: "CONTINUOUS",
    optimizationDirection: "MAXIMIZE",
    lowerBound: 0,
    upperBound: 1,
  },
  {
    name: "hallucination",
    annotationType: "CONTINUOUS",
    optimizationDirection: "MINIMIZE",
    lowerBound: 0,
    upperBound: 1,
  },
  {
    name: "quality_0_to_100",
    annotationType: "CONTINUOUS",
    optimizationDirection: "MAXIMIZE",
    lowerBound: 0,
    upperBound: 100,
  },
  {
    name: "rating_1_to_5",
    annotationType: "CONTINUOUS",
    optimizationDirection: "MAXIMIZE",
    lowerBound: 1,
    upperBound: 5,
  },
];

/** `rating_1_to_5` as an evaluator that sets no bounds */
export const unboundedRatingConfig: AnnotationConfig = {
  name: "rating_1_to_5",
  annotationType: "CONTINUOUS",
  optimizationDirection: "MAXIMIZE",
};

/** Each annotation's lowest and highest run score across the experiments */
export const experimentScoreRangesByName: Readonly<
  Record<string, AnnotationScoreRange>
> = {
  correctness: { minScore: 0, maxScore: 1 },
  hallucination: { minScore: 0.04, maxScore: 0.91 },
  quality_0_to_100: { minScore: 12.5, maxScore: 100 },
  rating_1_to_5: { minScore: 2, maxScore: 5 },
  relevance: { minScore: 0.21, maxScore: 1 },
};

export const experimentScoreConfigsByName = new Map(
  experimentScoreConfigs.map((config) => [config.name, config])
);

export const experimentScoreAnnotationNames = [
  "correctness",
  "hallucination",
  "quality_0_to_100",
  "rating_1_to_5",
  "relevance",
] as const;

export type ExperimentScoreAnnotationName =
  (typeof experimentScoreAnnotationNames)[number];

export type ExperimentScoreFixture = {
  name: string;
  sequenceNumber: number;
  meanScores: Record<ExperimentScoreAnnotationName, number | null>;
};

/** Four experiments, newest first, with the baseline last */
export const experimentScoreFixtures: readonly ExperimentScoreFixture[] = [
  {
    name: "rag-v2",
    sequenceNumber: 4,
    meanScores: {
      correctness: 0.75,
      hallucination: 0.13,
      quality_0_to_100: 90.92,
      rating_1_to_5: 4.33,
      relevance: 0.88,
    },
  },
  {
    name: "small-model",
    sequenceNumber: 3,
    meanScores: {
      correctness: 0.5,
      hallucination: 0.67,
      quality_0_to_100: 36.77,
      rating_1_to_5: 1.92,
      relevance: 0.32,
    },
  },
  {
    name: "gpt-tuned",
    sequenceNumber: 2,
    meanScores: {
      correctness: 0.91,
      hallucination: 0.24,
      quality_0_to_100: 84.7,
      rating_1_to_5: 4.17,
      relevance: 0.82,
    },
  },
  {
    name: "gpt-baseline",
    sequenceNumber: 1,
    meanScores: {
      correctness: 0.5,
      hallucination: 0.48,
      quality_0_to_100: 63.73,
      rating_1_to_5: 3.08,
      relevance: 0.53,
    },
  },
];

/** The annotation summaries an experiment's column header reads */
export function getExperimentScoreSummaries(
  experiment: ExperimentScoreFixture
): { annotationName: string; meanScore: number | null }[] {
  return experimentScoreAnnotationNames.map((annotationName) => ({
    annotationName,
    meanScore: experiment.meanScores[annotationName],
  }));
}
