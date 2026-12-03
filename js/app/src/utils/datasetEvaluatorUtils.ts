import type { AnnotationConfig } from "@phoenix/components/annotation";

/**
 * The shape of a dataset evaluator's output config from GraphQL.
 * This is the union of CategoricalAnnotationConfig, ContinuousAnnotationConfig, and FreeformAnnotationConfig.
 */
export type DatasetEvaluatorOutputConfig = {
  readonly __typename: string;
  readonly optimizationDirection?: string;
  readonly values?: readonly {
    readonly label: string;
    readonly score: number | null;
  }[];
  readonly lowerBound?: number | null;
  readonly upperBound?: number | null;
  readonly threshold?: number | null;
};

/**
 * The minimal shape of a dataset evaluator needed for conversion.
 */
export type DatasetEvaluatorForConfig = {
  /**
   * The annotations the evaluator writes: the name each is stored under and
   * the output config that describes it.
   */
  readonly resultAnnotations: readonly {
    readonly name: string;
    readonly outputConfig: DatasetEvaluatorOutputConfig;
  }[];
};

/**
 * Converts a single output config to an AnnotationConfig under the annotation
 * name the server stores its results under.
 */
function outputConfigToAnnotationConfig({
  outputConfig,
  name,
}: {
  outputConfig: DatasetEvaluatorOutputConfig;
  name: string;
}): AnnotationConfig {
  const optimizationDirection = outputConfig.optimizationDirection as
    | "MAXIMIZE"
    | "MINIMIZE"
    | "NONE"
    | undefined;

  switch (outputConfig.__typename) {
    case "CategoricalAnnotationConfig":
      return {
        name,
        optimizationDirection,
        values: outputConfig.values ?? [],
        annotationType: "CATEGORICAL",
      };
    case "ContinuousAnnotationConfig":
      return {
        name,
        optimizationDirection,
        lowerBound: outputConfig.lowerBound,
        upperBound: outputConfig.upperBound,
        annotationType: "CONTINUOUS",
      };
    case "FreeformAnnotationConfig":
      return {
        name,
        annotationType: "FREEFORM",
        optimizationDirection,
        threshold: outputConfig.threshold ?? null,
        lowerBound: outputConfig.lowerBound ?? null,
        upperBound: outputConfig.upperBound ?? null,
      };
    default:
      return {
        name,
        annotationType: "FREEFORM",
        optimizationDirection,
        threshold: outputConfig.threshold ?? null,
        lowerBound: outputConfig.lowerBound ?? null,
        upperBound: outputConfig.upperBound ?? null,
      };
  }
}

/**
 * Converts a single dataset evaluator to an array of AnnotationConfigs, one per
 * annotation it writes.
 */
export function datasetEvaluatorToAnnotationConfigs(
  evaluator: DatasetEvaluatorForConfig
): AnnotationConfig[] {
  return evaluator.resultAnnotations.map(({ name, outputConfig }) =>
    outputConfigToAnnotationConfig({ outputConfig, name })
  );
}

/**
 * Converts an array of dataset evaluators to an array of AnnotationConfigs.
 * Each evaluator can produce multiple configs (for multi-output evaluators).
 */
export function datasetEvaluatorsToAnnotationConfigs(
  evaluators: readonly DatasetEvaluatorForConfig[]
): AnnotationConfig[] {
  return evaluators.flatMap(datasetEvaluatorToAnnotationConfigs);
}

/**
 * Narrows annotation configs to the annotations that have results.
 *
 * Keeps the configs whose name is among `annotationNames`, in config order,
 * then appends a freeform config for each remaining name with no config
 * (e.g. an evaluator that ran from an SDK or was since removed from the
 * dataset), sorted by name.
 */
export function getAnnotationConfigsWithResults({
  annotationConfigs,
  annotationNames,
}: {
  annotationConfigs: readonly AnnotationConfig[];
  /** Names of the annotations that have at least one result */
  annotationNames: Iterable<string>;
}): AnnotationConfig[] {
  const namesWithResults = new Set(annotationNames);
  const configsWithResults = annotationConfigs.filter((config) =>
    namesWithResults.has(config.name)
  );
  const configuredNames = new Set(
    annotationConfigs.map((config) => config.name)
  );
  const unconfiguredConfigs: AnnotationConfig[] = [...namesWithResults]
    .filter((name) => !configuredNames.has(name))
    .sort((a, b) => a.localeCompare(b))
    .map((name) => ({ name, annotationType: "FREEFORM" }));
  return [...configsWithResults, ...unconfiguredConfigs];
}
