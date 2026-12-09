import { getUnboundRequiredVariables } from "@phoenix/components/evaluators/evaluatorMappingDiagnostics";
import { useEvaluatorStore } from "@phoenix/contexts/EvaluatorContext";
import type { EvaluatorRecordKind } from "@phoenix/types";

/**
 * The required variables with nothing to read: no path or text of their own,
 * and no field of the same name to fall back to. Must be called under an
 * `EvaluatorStoreProvider`.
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
