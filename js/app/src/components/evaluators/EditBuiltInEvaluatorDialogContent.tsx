import { useState } from "react";

import { CodeEvaluatorForm } from "@phoenix/components/evaluators/CodeEvaluatorForm";
import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { CodeEvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/CodeEvaluatorInputVariablesProvider";
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import { EvaluatorValidationBanner } from "@phoenix/components/evaluators/EvaluatorValidationBanner";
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
    <EvaluatorFormDialogContent
      title={
        mode === "create"
          ? "Create Built-in Code Evaluator"
          : "Edit Built-in Code Evaluator"
      }
      submitLabel={mode === "create" ? "Create" : "Update"}
      onSubmit={() => void handleSubmit()}
      isSubmitting={isSubmitting}
      error={error}
      errorTitle={
        mode === "create"
          ? "Failed to create evaluator"
          : "Failed to update evaluator"
      }
      banner={showValidationError ? <EvaluatorValidationBanner /> : null}
      submitButtonProps={{
        "data-testid": "builtin-evaluator-form-submit-button",
        "data-mode": mode,
      }}
      renderInputVariables={(form) => (
        <CodeEvaluatorInputVariablesProvider
          evaluatorInputSchema={evaluatorInputSchema}
        >
          {form}
        </CodeEvaluatorInputVariablesProvider>
      )}
      left={
        <>
          <EvaluatorNameAndDescriptionFields />
          <CodeEvaluatorForm />
        </>
      }
      right={
        <DatasetEvaluatorTestBench
          builtInEvaluatorId={builtInEvaluatorId}
          requiredVariables={requiredVariables}
        />
      }
    />
  );
};
