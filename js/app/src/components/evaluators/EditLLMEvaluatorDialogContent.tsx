import { type ReactNode, useMemo, useRef, useState } from "react";

import { useAdvertiseAgentContext } from "@phoenix/agent/context/useAdvertiseAgentContext";
import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/llmEvaluatorDraft";
import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { useDatasetEvaluatorDialogTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { EvaluatorRecordInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { LLMEvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/LLMEvaluatorInputVariablesProvider";
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import { EvaluatorValidationBanner } from "@phoenix/components/evaluators/EvaluatorValidationBanner";
import { LLMEvaluatorForm } from "@phoenix/components/evaluators/LLMEvaluatorForm";
import { useLlmEvaluatorDraftRegistration } from "@phoenix/components/evaluators/useLlmEvaluatorDraftRegistration";
import { EVALUATOR_VALIDATION_MESSAGE } from "@phoenix/constants";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import { usePlaygroundStore } from "@phoenix/contexts/PlaygroundContext";

export const EditLLMEvaluatorDialogContent = ({
  onSubmit,
  isSubmitting,
  isSubmitDisabled = false,
  submitHint,
  mode,
  error,
  llmEvaluatorNodeId,
  title,
  formLeftPanel,
  formLeftDock,
  formRightPanel,
}: {
  onClose: () => void;
  onSubmit: () => Promise<EvaluatorSubmitResult>;
  isSubmitting: boolean;
  isSubmitDisabled?: boolean;
  submitHint?: ReactNode;
  mode: "create" | "update";
  error?: string;
  llmEvaluatorNodeId?: string | null;
  title?: string;
  /**
   * Replaces the form's left panel. Without it the form is a dataset
   * evaluator's: name, description, prompt and annotation, with the mapping
   * to dataset example fields docked under them.
   */
  formLeftPanel?: ReactNode;
  /**
   * Pinned to the bottom of the left panel, outside its scroll region.
   */
  formLeftDock?: ReactNode;
  /**
   * Replaces the form's right (test) panel.
   */
  formRightPanel?: ReactNode;
}) => {
  const store = useEvaluatorStoreInstance();
  const datasetEvaluatorTitle = useDatasetEvaluatorDialogTitle({
    mode,
    kindLabel: "LLM",
  });
  const playgroundStore = usePlaygroundStore();

  useAdvertiseAgentContext(
    useMemo(
      () => ({
        type: "llm_evaluator" as const,
        evaluatorNodeId: llmEvaluatorNodeId ?? null,
      }),
      [llmEvaluatorNodeId]
    )
  );

  const [showValidationError, setShowValidationError] = useState(false);
  const handleSubmit = async (): Promise<EvaluatorSubmitResult> => {
    const isValid = await store.getState().validateAll();
    if (!isValid) {
      setShowValidationError(true);
      return {
        ok: false,
        error: EVALUATOR_VALIDATION_MESSAGE,
      };
    }
    setShowValidationError(false);
    return onSubmit();
  };

  const handleSubmitRef = useRef(handleSubmit);
  // eslint-disable-next-line react/refs
  handleSubmitRef.current = handleSubmit;

  useLlmEvaluatorDraftRegistration({
    mode,
    llmEvaluatorNodeId,
    handleSubmitRef,
  });
  return (
    <EvaluatorFormDialogContent
      title={title ?? datasetEvaluatorTitle}
      submitLabel={mode === "create" ? "Create" : "Update"}
      onSubmit={handleSubmit}
      isSubmitting={isSubmitting}
      isSubmitDisabled={isSubmitDisabled}
      submitHint={submitHint}
      error={error}
      errorTitle={
        mode === "create"
          ? "Failed to create evaluator"
          : "Failed to update evaluator"
      }
      banner={showValidationError ? <EvaluatorValidationBanner /> : null}
      submitButtonProps={{
        "data-testid": "llm-evaluator-form-submit-button",
        "data-mode": mode,
      }}
      renderInputVariables={(form) => (
        <LLMEvaluatorInputVariablesProvider>
          {form}
        </LLMEvaluatorInputVariablesProvider>
      )}
      left={
        formLeftPanel ?? (
          <>
            <EvaluatorNameAndDescriptionFields isNameRequired />
            <LLMEvaluatorForm />
          </>
        )
      }
      leftDock={
        formLeftDock ??
        (formLeftPanel == null ? (
          <EvaluatorRecordInputMappingDock
            recordKind="dataset"
            evaluatorKind="prompt"
            canDescribeInputs={false}
          />
        ) : undefined)
      }
      right={
        formRightPanel ?? (
          <DatasetEvaluatorTestBench
            playgroundStore={playgroundStore}
            agentTest={{ kind: "llm" }}
          />
        )
      }
    />
  );
};
