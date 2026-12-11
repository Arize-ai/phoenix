import { type ComponentProps, useState } from "react";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/approval";
import { Flex } from "@phoenix/components";
import { getBuiltInEvaluatorFormParts } from "@phoenix/components/evaluators/builtInEvaluatorFormParts";
import { BuiltInEvaluatorFormProvider } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { BuiltInEvaluatorOutputConfig } from "@phoenix/components/evaluators/BuiltInEvaluatorOutputConfig";
import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { getEditEvaluatorTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import { EvaluatorSectionHeader } from "@phoenix/components/evaluators/EvaluatorSectionHeader";
import { EvaluatorValidationBanner } from "@phoenix/components/evaluators/EvaluatorValidationBanner";
import { useBuiltInEvaluatorDraftRegistration } from "@phoenix/components/evaluators/useBuiltInEvaluatorDraftRegistration";
import { EVALUATOR_VALIDATION_MESSAGE } from "@phoenix/constants";
import {
  useEvaluatorStore,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import { jsonSchemaZodSchema } from "@phoenix/schemas";

export const EditBuiltInEvaluatorDialogContent = (
  props: ComponentProps<typeof BuiltInEvaluatorDialogLayout>
) => (
  <BuiltInEvaluatorFormProvider>
    <BuiltInEvaluatorDialogLayout {...props} />
  </BuiltInEvaluatorFormProvider>
);

const BuiltInEvaluatorDialogLayout = ({
  onSubmit,
  isSubmitting,
  mode,
  error,
  evaluatorInputSchema,
}: {
  onClose: () => void;
  onSubmit: () => Promise<EvaluatorSubmitResult>;
  isSubmitting: boolean;
  mode: "create" | "update";
  error?: string;
  evaluatorInputSchema: unknown;
}) => {
  const store = useEvaluatorStoreInstance();
  const builtInEvaluatorId = useEvaluatorStore((state) => state.evaluator.id);
  const builtInEvaluatorName = useEvaluatorStore(
    (state) => state.evaluator.globalName
  );
  const inputMappingRevision = useEvaluatorStore(
    (state) => state.inputMappingRevision
  );
  const formParts = getBuiltInEvaluatorFormParts(builtInEvaluatorName);
  const [savedName] = useState(() => store.getState().evaluator.name);
  const { Arguments, CodeBlock } = formParts;
  const inputSchema = jsonSchemaZodSchema.safeParse(evaluatorInputSchema).data;
  const requiredVariables = inputSchema?.required ?? [];
  const [showValidationError, setShowValidationError] = useState(false);
  const handleSubmit = async (): Promise<EvaluatorSubmitResult> => {
    const isValid = await store.getState().validateAll();
    if (!isValid) {
      setShowValidationError(true);
      return { ok: false, error: EVALUATOR_VALIDATION_MESSAGE };
    }
    setShowValidationError(false);
    return onSubmit();
  };
  useBuiltInEvaluatorDraftRegistration({
    mode,
    inputs: Object.keys(inputSchema?.properties ?? {}),
    requiredInputs: requiredVariables,
    submit: handleSubmit,
  });
  return (
    <EvaluatorFormDialogContent
      title={
        mode === "create"
          ? `Add built-in evaluator “${savedName}”`
          : getEditEvaluatorTitle({ kindLabel: "built-in", name: savedName })
      }
      submitLabel={mode === "create" ? "Add evaluator" : "Update"}
      onSubmit={() => void handleSubmit()}
      isSubmitting={isSubmitting}
      error={error}
      errorTitle={
        mode === "create"
          ? "Failed to add evaluator"
          : "Failed to update evaluator"
      }
      banner={showValidationError ? <EvaluatorValidationBanner /> : null}
      submitButtonProps={{
        "data-testid": "builtin-evaluator-form-submit-button",
        "data-mode": mode,
      }}
      renderInputVariables={(form) => (
        <EvaluatorInputVariablesProvider
          variables={[...formParts.inputVariableNames]}
        >
          {form}
        </EvaluatorInputVariablesProvider>
      )}
      left={
        <>
          <EvaluatorNameAndDescriptionFields isNameRequired />
          <Flex direction="column" gap="size-200">
            <EvaluatorSectionHeader
              title="Evaluator Arguments"
              description="Map each input to a path on the example or a fixed value, and choose how the evaluator compares them."
            />
            <Flex key={inputMappingRevision} direction="column" gap="size-100">
              <Arguments />
            </Flex>
            <BuiltInEvaluatorOutputConfig />
            <CodeBlock />
          </Flex>
        </>
      }
      right={
        <DatasetEvaluatorTestBench
          builtInEvaluatorId={builtInEvaluatorId}
          requiredVariables={requiredVariables}
          agentTest={{ kind: "builtin" }}
        />
      }
    />
  );
};
