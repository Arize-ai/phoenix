import { useMemo } from "react";
import { graphql, useFragment } from "react-relay";

import {
  type AnnotationOptimizationConfig,
  toAnnotationOptimizationConfig,
} from "@phoenix/components/annotation/optimizationUtils";
import { getEvaluatorAnnotationName } from "@phoenix/utils/evaluatorAnnotationNames";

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

/**
 * The output config fields {@link getProjectEvaluatorResultAnnotations} reads:
 * the config's name plus whatever optimization metadata the selection carried.
 */
type ResultAnnotationOutputConfig = {
  readonly name?: string | null;
} & Parameters<typeof toAnnotationOptimizationConfig>[0];

/**
 * Pure form of {@link useProjectEvaluatorResultAnnotations} for callers that
 * hold plain selected data rather than a fragment ref (e.g. rows read with
 * `readInlineData`). Keep the two in sync with the server's naming contract
 * described on the hook.
 */
export function getProjectEvaluatorResultAnnotations({
  name,
  outputConfigs,
}: {
  /** The project evaluator's name. */
  name: string;
  outputConfigs: ReadonlyArray<ResultAnnotationOutputConfig>;
}): ProjectEvaluatorResultAnnotation[] {
  const outputCount = outputConfigs.length;
  if (outputCount > 1) {
    return outputConfigs.flatMap((outputConfig) =>
      outputConfig.name == null
        ? []
        : [
            {
              name: getEvaluatorAnnotationName({
                evaluatorName: name,
                outputName: outputConfig.name,
                outputCount,
              }),
              config: toAnnotationOptimizationConfig(outputConfig),
            },
          ]
    );
  }
  const outputConfig = outputConfigs[0];
  return [
    {
      name: getEvaluatorAnnotationName({
        evaluatorName: name,
        outputName: outputConfig?.name ?? "",
        outputCount,
      }),
      config: outputConfig
        ? toAnnotationOptimizationConfig(outputConfig)
        : undefined,
    },
  ];
}

/**
 * The annotations this evaluator writes, named the way its runs persist them.
 *
 * Mirrors the server's naming contract (`BaseEvaluator.evaluate` in
 * `src/phoenix/server/api/evaluators.py`, enforced by the online-eval
 * executor): a lone output config writes one annotation named after the
 * project evaluator; multiple output configs write one annotation per config,
 * named `"{projectEvaluatorName}.{configName}"`.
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
        name
        evaluator {
          outputConfigs {
            ... on AnnotationConfigBase {
              name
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
  const { name, evaluator } = data;
  // Memoized because callers pass this into memoized subtrees, where a new
  // array each render would defeat the memo and refetch their charts. Relay
  // data is stable while the store is, so these deps track the evaluator.
  return useMemo(
    () =>
      getProjectEvaluatorResultAnnotations({
        name,
        outputConfigs: evaluator.outputConfigs,
      }),
    [evaluator, name]
  );
}
