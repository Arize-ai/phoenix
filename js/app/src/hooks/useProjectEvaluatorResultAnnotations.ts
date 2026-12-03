import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import {
  type AnnotationOptimizationConfig,
  toAnnotationOptimizationConfig,
} from "@phoenix/components/annotation/optimizationUtils";

import type { useProjectEvaluatorResultAnnotationsFragment$key } from "./__generated__/useProjectEvaluatorResultAnnotationsFragment.graphql";

export type ProjectEvaluatorResultAnnotation = {
  /** The name the persisted annotations carry. */
  name: string;
  /**
   * The output config behind the annotation, narrowed to its optimization
   * metadata; undefined when the config carries none.
   */
  config: AnnotationOptimizationConfig | undefined;
};

type ResultAnnotationOutputConfig = Parameters<
  typeof toAnnotationOptimizationConfig
>[0];

/**
 * Pure form of {@link useProjectEvaluatorResultAnnotations} for callers that
 * hold plain selected data rather than a fragment ref (e.g. rows read with
 * `readInlineData`).
 */
export function getProjectEvaluatorResultAnnotations({
  resultAnnotations,
}: {
  /** The annotations the server persists for the evaluator, with their configs. */
  resultAnnotations: ReadonlyArray<{
    readonly name: string;
    readonly outputConfig: ResultAnnotationOutputConfig;
  }>;
}): ProjectEvaluatorResultAnnotation[] {
  return resultAnnotations.map(({ name, outputConfig }) => ({
    name,
    config: toAnnotationOptimizationConfig(outputConfig),
  }));
}

/**
 * The annotations this evaluator writes, named the way its runs persist them.
 *
 * The server pairs each stored name with its output config, in config order.
 *
 * Project evaluators have no entry in the evaluated project's
 * `annotationConfigs`; their labels, scores, and optimization direction live on
 * the evaluator itself. Charts of evaluator results read that metadata here
 * rather than from the project, the way charts of human annotations do.
 */
export function useProjectEvaluatorResultAnnotations(
  projectEvaluator: useProjectEvaluatorResultAnnotationsFragment$key
): ReadonlyArray<ProjectEvaluatorResultAnnotation> {
  const data = useFragment(
    graphql`
      fragment useProjectEvaluatorResultAnnotationsFragment on ProjectEvaluator {
        resultAnnotations {
          name
          outputConfig {
            ... on AnnotationConfigBase {
              annotationType
            }
            ... on CategoricalAnnotationConfig {
              optimizationDirection
              values {
                label
                score
              }
            }
            ... on ContinuousAnnotationConfig {
              optimizationDirection
              lowerBound
              upperBound
            }
            ... on FreeformAnnotationConfig {
              optimizationDirection
              threshold
              lowerBound
              upperBound
            }
          }
        }
      }
    `,
    projectEvaluator
  );
  const { resultAnnotations } = data;
  // Memoized because callers pass this into memoized subtrees, where a new
  // array each render would defeat the memo and refetch their charts. Relay
  // data is stable while the store is, so these deps track the evaluator.
  return useMemo(
    () =>
      getProjectEvaluatorResultAnnotations({
        resultAnnotations,
      }),
    [resultAnnotations]
  );
}
