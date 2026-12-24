import type { ReactNode } from "react";

import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { EvaluatorRecordInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";
import type { EvaluatorPreviewInlineCode } from "@phoenix/components/evaluators/testBench/useEvaluatorPreviewRuns";
import { ProjectCodeEvaluatorFormSections } from "@phoenix/pages/project/evaluators/ProjectEvaluatorFormSections";
import { ProjectEvaluatorScopePanel } from "@phoenix/pages/project/evaluators/ProjectEvaluatorScopePanel";
import {
  type ProjectEvaluatorSubmitGateInput,
  useProjectEvaluatorSubmitGate,
} from "@phoenix/pages/project/evaluators/projectEvaluatorSubmitGate";
import {
  type ProjectEvaluatorScope,
  toEvaluatorRecordKind,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";

export const ProjectCodeEvaluatorDialogContent = ({
  title,
  projectId,
  evaluatorId,
  evaluatorName,
  variables,
  requiredVariables,
  codeDefinition,
  inlineCode,
  scope,
  onScopeChange,
  submitGate,
  onFilterValidityChange,
  onFieldChange,
  onSubmit,
  isSubmitting,
  error,
  banner,
  mode = "create",
  canDescribeInputs,
}: {
  title: string;
  projectId: string;
  evaluatorId: string;
  evaluatorName: string;
  /** The evaluator's declared parameters, extracted from its source code. */
  variables: string[];
  /** The evaluator parameters that must resolve before execution. */
  requiredVariables: string[];
  codeDefinition?: ReactNode;
  inlineCode?: EvaluatorPreviewInlineCode;
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
  /**
   * What the save button waits on. The parent holds it, so the submit it
   * hands PXI is held by the same gate.
   */
  submitGate: ProjectEvaluatorSubmitGateInput;
  onFilterValidityChange: (isValid: boolean) => void;
  /** Fires when the name or description changes, so stale error banners can be cleared. */
  onFieldChange?: () => void;
  onSubmit: () => void;
  isSubmitting: boolean;
  error?: string;
  banner?: ReactNode;
  mode?: "create" | "update";
  /**
   * Off when adding an existing evaluator: input descriptions belong to its
   * definition, which that flow doesn't save.
   */
  canDescribeInputs?: boolean;
}) => {
  const gate = useProjectEvaluatorSubmitGate(submitGate);
  return (
    <EvaluatorFormDialogContent
      title={title}
      submitLabel={mode === "create" ? "Add evaluator" : "Update"}
      onSubmit={onSubmit}
      isSubmitting={isSubmitting}
      isSubmitDisabled={gate.isSubmitDisabled}
      submitHint={gate.submitHint}
      error={error}
      banner={banner}
      errorTitle={
        mode === "create"
          ? "Failed to add evaluator"
          : "Failed to update evaluator"
      }
      renderInputVariables={(form) => (
        <EvaluatorInputVariablesProvider variables={variables}>
          {form}
        </EvaluatorInputVariablesProvider>
      )}
      left={
        <ProjectCodeEvaluatorFormSections
          projectId={projectId}
          scope={scope}
          onScopeChange={onScopeChange}
          onFilterValidityChange={onFilterValidityChange}
          isTargetDisabled={mode === "update"}
          codeEvaluatorName={evaluatorName}
          codeDefinition={codeDefinition}
          onFieldChange={onFieldChange}
        />
      }
      leftDock={
        <EvaluatorRecordInputMappingDock
          recordKind={toEvaluatorRecordKind(scope.targetType)}
          requiredVariables={requiredVariables}
          evaluatorKind="code"
          canDescribeInputs={canDescribeInputs}
        />
      }
      right={
        <ProjectEvaluatorScopePanel
          projectId={projectId}
          scope={scope}
          codeEvaluatorId={inlineCode ? undefined : evaluatorId}
          inlineCode={inlineCode}
          requiredVariables={requiredVariables}
        />
      }
    />
  );
};
