import { getUnboundRequiredVariables } from "@phoenix/components/evaluators/evaluatorMappingDiagnostics";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type { EvaluatorRecordKind } from "@phoenix/types";

/**
 * The declared variables that still need a path before the evaluator can be
 * saved. Must be called under an `EvaluatorStoreProvider`.
 */
export const useUnboundRequiredVariables = ({
  variables,
  requiredVariables,
  recordKind,
}: {
  variables: readonly string[];
  requiredVariables?: readonly string[];
  recordKind: EvaluatorRecordKind;
}): string[] => {
  const inputMapping = useEvaluatorStore(
    (state) => state.evaluator.inputMapping
  );
  return getUnboundRequiredVariables({
    variables,
    requiredVariables,
    inputMapping,
    recordKind,
  });
};
