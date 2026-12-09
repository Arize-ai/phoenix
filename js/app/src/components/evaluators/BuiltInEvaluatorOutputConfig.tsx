import { Flex } from "@phoenix/components";
import { EvaluatorSectionHeader } from "@phoenix/components/evaluators/EvaluatorSectionHeader";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";

import { ReadOnlyCategoricalConfig } from "./ReadOnlyCategoricalConfig";
import { ReadOnlyContinuousConfig } from "./ReadOnlyContinuousConfig";

/**
 * A store-connected wrapper for displaying evaluator output configuration
 * in built-in evaluator forms. Uses read-only display for name and values/bounds,
 * but allows editing the optimization direction.
 */
export const BuiltInEvaluatorOutputConfig = () => {
  const outputConfig = useEvaluatorStore((state) => state.outputConfigs[0]);

  if (!outputConfig) {
    return null;
  }

  const isCategorical = "values" in outputConfig;

  return (
    <Flex direction="column" gap="size-100">
      <EvaluatorSectionHeader
        title="Evaluator Annotation"
        description="The annotation that this evaluator will create."
      />
      {isCategorical ? (
        <ReadOnlyCategoricalConfig />
      ) : (
        <ReadOnlyContinuousConfig />
      )}
    </Flex>
  );
};
