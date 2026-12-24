import type { ComponentProps } from "react";

import { EditLLMEvaluatorDialogContent } from "@phoenix/components/evaluators/EditLLMEvaluatorDialogContent";
import { useLLMEvaluatorVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useLLMEvaluatorVariables";
import {
  type EvaluatorSubmitGateInput,
  getEvaluatorSubmitRefusal,
  useEvaluatorSubmitGate,
} from "@phoenix/components/evaluators/evaluatorSubmitGate";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";

/**
 * The LLM evaluator dialog for a dataset, which will not save while a prompt
 * variable has nothing to read on the example. The dialog's submit is also
 * PXI's, so both are held by the same gate.
 */
export const DatasetLlmEvaluatorDialogContent = ({
  onSubmit,
  ...props
}: Omit<
  ComponentProps<typeof EditLLMEvaluatorDialogContent>,
  "isSubmitDisabled" | "submitHint"
>) => {
  const store = useEvaluatorStoreInstance();
  const gateInput: EvaluatorSubmitGateInput = {
    recordKind: "dataset",
    variables: useLLMEvaluatorVariables(),
    submitLabel: props.mode === "create" ? "create" : "update",
  };
  const gate = useEvaluatorSubmitGate(gateInput);
  return (
    <EditLLMEvaluatorDialogContent
      {...props}
      onSubmit={async () =>
        getEvaluatorSubmitRefusal({ gate: gateInput, store }) ?? onSubmit()
      }
      isSubmitDisabled={gate.isSubmitDisabled}
      submitHint={gate.submitHint}
    />
  );
};
