import { useState } from "react";

import { Flex, Text } from "@phoenix/components";
import {
  type BuiltInEvaluatorFormParts,
  getBuiltInEvaluatorFormParts,
} from "@phoenix/components/evaluators/builtInEvaluatorFormParts";
import { BuiltInEvaluatorFormProvider } from "@phoenix/components/evaluators/BuiltInEvaluatorFormProvider";
import { BuiltInEvaluatorOutputConfig } from "@phoenix/components/evaluators/BuiltInEvaluatorOutputConfig";
import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { getEditEvaluatorTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { EvaluatorInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { CodeEvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/CodeEvaluatorInputVariablesProvider";
import { useEvaluatorInputVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useEvaluatorInputVariables";
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import { EvaluatorSectionHeader } from "@phoenix/components/evaluators/EvaluatorSectionHeader";
import { EvaluatorValidationBanner } from "@phoenix/components/evaluators/EvaluatorValidationBanner";
import { useUnboundRequiredVariables } from "@phoenix/components/evaluators/useUnboundRequiredVariables";
import {
  useEvaluatorStore,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import { jsonSchemaZodSchema } from "@phoenix/schemas";

export const EditBuiltInEvaluatorDialogContent = ({
  onSubmit,
  isSubmitting,
  mode,
  error,
  evaluatorInputSchema,
}: {
  onClose: () => void;
  onSubmit: () => void;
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
  const formParts = getBuiltInEvaluatorFormParts(builtInEvaluatorName);
  const [savedName] = useState(() => store.getState().evaluator.name);
  const { Settings, CodeBlock } = formParts;
  const requiredVariables =
    jsonSchemaZodSchema.safeParse(evaluatorInputSchema).data?.required ?? [];
  const [showValidationError, setShowValidationError] = useState(false);
  const handleSubmit = async () => {
    const isValid = await store.getState().validateAll();
    if (!isValid) {
      setShowValidationError(true);
      return;
    }
    setShowValidationError(false);
    onSubmit();
  };
  return (
    <BuiltInEvaluatorFormProvider>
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
          <CodeEvaluatorInputVariablesProvider
            variables={[...formParts.inputVariableNames]}
          >
            {form}
          </CodeEvaluatorInputVariablesProvider>
        )}
        left={
          <>
            <EvaluatorNameAndDescriptionFields isNameRequired />
            <Flex direction="column" gap="size-200">
              <EvaluatorSectionHeader
                title="Evaluator Settings"
                description="Options passed to the built-in evaluator on every run."
              />
              <Flex direction="column" gap="size-100">
                <Settings />
              </Flex>
              <BuiltInEvaluatorOutputConfig />
              <CodeBlock />
            </Flex>
          </>
        }
        leftDock={
          <BuiltInEvaluatorInputMappingDock
            formParts={formParts}
            requiredVariables={requiredVariables}
          />
        }
        right={
          <DatasetEvaluatorTestBench
            builtInEvaluatorId={builtInEvaluatorId}
            requiredVariables={requiredVariables}
          />
        }
      />
    </BuiltInEvaluatorFormProvider>
  );
};

/**
 * The inputs a built-in evaluator reads from the example, in the same docked
 * Input Mapping section as the other evaluator forms.
 */
const BuiltInEvaluatorInputMappingDock = ({
  formParts: { Inputs },
  requiredVariables,
}: {
  formParts: BuiltInEvaluatorFormParts;
  requiredVariables: readonly string[];
}) => {
  const variables = useEvaluatorInputVariables();
  const unboundVariables = useUnboundRequiredVariables({
    variables,
    requiredVariables,
    recordKind: "dataset",
  });
  return (
    <EvaluatorInputMappingDock
      title="Input Mapping"
      unboundCount={unboundVariables.length}
      testId="evaluator-mapping-dock"
    >
      <Text size="S" color="text-500">
        Map each input to a path on the example, or switch it to Text to pass
        the same value for every example.
      </Text>
      <Flex direction="column" gap="size-100">
        <Inputs />
      </Flex>
    </EvaluatorInputMappingDock>
  );
};
