import { type ReactNode, useState } from "react";
import { graphql, useMutation, useRelayEnvironment } from "react-relay";
import { useRevalidator } from "react-router";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/approval";
import type { AnnotationConfig } from "@phoenix/components/annotation/types";
import { useTimeRange } from "@phoenix/components/datetime";
import {
  DECISION_EVALUATOR_DRAFT_INSTANCE_ID,
  DecisionEvaluatorDraftProvider,
} from "@phoenix/components/evaluators/decision/DecisionEvaluatorDraftProvider";
import {
  commitAsync,
  type DecisionEvaluatorData,
} from "@phoenix/components/evaluators/decision/decisionEvaluatorUtils";
import { deriveDecisionOutputConfigs } from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import {
  type DecisionEvaluatorDraft,
  useDecisionEvaluatorDraft,
} from "@phoenix/components/evaluators/decision/useDecisionEvaluatorDraft";
import {
  DecisionEvaluatorValidationError,
  useDecisionEvaluatorSave,
} from "@phoenix/components/evaluators/decision/useDecisionEvaluatorSave";
import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { EvaluatorRecordInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";
import {
  type DecisionEvaluatorDraftSnapshot,
  type EvaluatorKindSharedFields,
  pickEvaluatorKindSharedFields,
  readDecisionEvaluatorDraft,
} from "@phoenix/components/evaluators/evaluatorKindSwitch";
import { EvaluatorModelTypeSwitchProvider } from "@phoenix/components/evaluators/EvaluatorModelTypeSwitchContext";
import { EvaluatorPreviewOutputConfigsProvider } from "@phoenix/components/evaluators/EvaluatorPreviewOutputConfigsContext";
import { EvaluatorValidationBanner } from "@phoenix/components/evaluators/EvaluatorValidationBanner";
import {
  type EvaluatorPreviewDecision,
  selectPreviewEvaluatorName,
  toDecisionPreview,
} from "@phoenix/components/evaluators/testBench/useEvaluatorPreviewRuns";
import type { ModelMenuValue } from "@phoenix/components/generative";
import { EVALUATOR_FILTER_PARAM } from "@phoenix/constants/searchParams";
import {
  useEvaluatorStore,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import { useNotifySuccess } from "@phoenix/contexts/NotificationContext";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import { useFilterSearchParam } from "@phoenix/hooks";
import type { ProjectDecisionEvaluatorDialogContentCreateMutation } from "@phoenix/pages/project/evaluators/__generated__/ProjectDecisionEvaluatorDialogContentCreateMutation.graphql";
import type { ProjectDecisionEvaluatorDialogContentUpdateMutation } from "@phoenix/pages/project/evaluators/__generated__/ProjectDecisionEvaluatorDialogContentUpdateMutation.graphql";
import { ProjectDecisionEvaluatorFormSections } from "@phoenix/pages/project/evaluators/ProjectEvaluatorFormSections";
import { ProjectEvaluatorScopePanel } from "@phoenix/pages/project/evaluators/ProjectEvaluatorScopePanel";
import {
  getProjectEvaluatorSubmitRefusal,
  useProjectEvaluatorFilterValidity,
  type ProjectEvaluatorSubmitGateInput,
  useProjectEvaluatorSubmitGate,
} from "@phoenix/pages/project/evaluators/projectEvaluatorSubmitGate";
import {
  toEvaluationDelayInput,
  toEvaluatorRecordKind,
  type ProjectEvaluatorScope,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import { refetchProjectEvaluators } from "@phoenix/pages/project/evaluators/refetchProjectEvaluators";
import {
  type EvaluatorFormDirtyCheck,
  useEvaluatorFormDirtyCheck,
} from "@phoenix/pages/project/evaluators/useEvaluatorFormDirtyCheck";
import { useProjectDecisionEvaluatorDraftRegistration } from "@phoenix/pages/project/evaluators/useProjectDecisionEvaluatorDraftRegistration";
import { selectPlaygroundInstanceDecisionPrompt } from "@phoenix/store/playground/selectors";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

type ScopeProps = {
  projectId: string;
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
};

type DialogProps = ScopeProps & {
  title: string;
  onSuccess: () => void;
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
};

const createMutation = graphql`
  mutation ProjectDecisionEvaluatorDialogContentCreateMutation(
    $input: CreateProjectDecisionEvaluatorInput!
  ) {
    createProjectDecisionEvaluator(input: $input) {
      evaluator {
        id
        name
        evaluationTarget
        filterCondition
        samplingRate
        enabled
        tracingEnabled
        evaluator {
          kind
        }
      }
    }
  }
`;

function getBindingFields(scope: ProjectEvaluatorScope) {
  return {
    evaluationTarget: scope.targetType,
    samplingRate: scope.samplingRate,
    filterCondition: scope.filterCondition,
    ...toEvaluationDelayInput(scope),
    tracingEnabled: scope.tracingEnabled,
  };
}

type SubmitKind = "create" | "update";

const SUBMIT_LABELS: Record<SubmitKind, string> = {
  create: "Create",
  update: "Update",
};

/** Why a form whose Decision version is still loading cannot save yet. */
function getDecisionPendingReason(
  draft: DecisionEvaluatorDraft
): string | null {
  return draft.isLoading || !draft.isVersionReady
    ? "the form is still loading its Decision version; try again in a moment."
    : null;
}

const ERROR_TITLES: Record<SubmitKind, string> = {
  create: "Failed to create evaluator",
  update: "Failed to update evaluator",
};

function ProjectDecisionEvaluatorLayout({
  title,
  submitLabel,
  projectId,
  scope,
  variables,
  definition,
  decision,
  outputConfigs,
  isSubmitting,
  submitGate,
  error,
  showValidationError = false,
  onSubmit,
}: {
  title: string;
  submitLabel: SubmitKind;
  projectId: string;
  scope: ProjectEvaluatorScope;
  variables: readonly string[];
  definition: ReactNode;
  decision: EvaluatorPreviewDecision;
  /** What the bench colours results against: the draft's derived outputs. */
  outputConfigs: AnnotationConfig[];
  isSubmitting: boolean;
  /**
   * What the save button waits on. The form holds it, so the submit it hands
   * PXI is held by the same gate.
   */
  submitGate: ProjectEvaluatorSubmitGateInput;
  error?: string;
  showValidationError?: boolean;
  onSubmit: () => void;
}) {
  const gate = useProjectEvaluatorSubmitGate(submitGate);
  const recordKind = toEvaluatorRecordKind(scope.targetType);
  // The bench names a draft's results the way it names its preview runs.
  const evaluatorName = useEvaluatorStore(selectPreviewEvaluatorName);
  return (
    <EvaluatorPreviewOutputConfigsProvider
      value={{ outputConfigs, evaluatorName }}
    >
      <EvaluatorFormDialogContent
        title={title}
        submitLabel={SUBMIT_LABELS[submitLabel]}
        onSubmit={onSubmit}
        isSubmitting={isSubmitting}
        isSubmitDisabled={gate.isSubmitDisabled}
        submitHint={gate.submitHint}
        error={error}
        errorTitle={ERROR_TITLES[submitLabel]}
        banner={showValidationError ? <EvaluatorValidationBanner /> : null}
        renderInputVariables={(form) => (
          <EvaluatorInputVariablesProvider variables={[...variables]}>
            {form}
          </EvaluatorInputVariablesProvider>
        )}
        left={definition}
        leftDock={
          <EvaluatorRecordInputMappingDock
            recordKind={recordKind}
            evaluatorKind="decision"
            canDescribeInputs={false}
          />
        }
        right={
          <ProjectEvaluatorScopePanel
            projectId={projectId}
            scope={scope}
            decision={decision}
          />
        }
      />
    </EvaluatorPreviewOutputConfigsProvider>
  );
}

export function CreateProjectDecisionEvaluatorDialogContent(
  props: DialogProps & {
    sourceEvaluator?: DecisionEvaluatorData;
    /** Starts the form on this draft and scoring instead of the starter. */
    initialDraft?: DecisionEvaluatorDraftSnapshot;
    /**
     * Called when an LLM is picked for the draft. Without it, the model menu
     * offers only decision models.
     */
    onSwitchToLlm?: (args: {
      draft: DecisionEvaluatorDraftSnapshot;
      fields: EvaluatorKindSharedFields;
      model: ModelMenuValue;
    }) => void;
  }
) {
  return (
    <DecisionEvaluatorDraftProvider
      surface="project"
      initialDraft={props.initialDraft}
    >
      <CreateProjectDecisionEvaluatorForm {...props} />
    </DecisionEvaluatorDraftProvider>
  );
}

function CreateProjectDecisionEvaluatorForm({
  title,
  projectId,
  scope,
  onScopeChange,
  onSuccess,
  registerDirtyCheck,
  sourceEvaluator,
  initialDraft,
  onSwitchToLlm,
}: Parameters<typeof CreateProjectDecisionEvaluatorDialogContent>[0]) {
  const store = useEvaluatorStoreInstance();
  const playground = usePlaygroundStore();
  const environment = useRelayEnvironment();
  const { timeRange } = useTimeRange();
  const [filter] = useFilterSearchParam(EVALUATOR_FILTER_PARAM);
  const draft = useDecisionEvaluatorDraft({
    sourceEvaluator,
    initialPolicy: initialDraft?.policy ?? undefined,
  });
  const { buildCreateInput } = useDecisionEvaluatorSave(draft);
  const [create] =
    useMutation<ProjectDecisionEvaluatorDialogContentCreateMutation>(
      createMutation
    );
  const filterValidity = useProjectEvaluatorFilterValidity();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string>();
  const [showValidationError, setShowValidationError] = useState(false);
  const [hasLoaded, setHasLoaded] = useState(false);
  if (!hasLoaded && draft.isVersionReady) {
    setHasLoaded(true);
  }
  const submitGate: ProjectEvaluatorSubmitGateInput = {
    targetType: scope.targetType,
    filterValidity,
    variables: draft.variables,
    submitLabel: "create",
    pendingReason: getDecisionPendingReason(draft),
  };

  const onSubmit = async (): Promise<EvaluatorSubmitResult> => {
    setSubmitError(undefined);
    setShowValidationError(false);
    const refusal = await getProjectEvaluatorSubmitRefusal({
      gate: submitGate,
      store,
    });
    if (refusal) {
      return refusal;
    }
    try {
      const input = await buildCreateInput(
        store.getState().evaluator.globalName
      );
      setIsSubmitting(true);
      const response = await commitAsync(create, {
        input: {
          ...input,
          projectId,
          ...getBindingFields(scope),
          enabled: true,
        },
      });
      await refetchProjectEvaluators({
        environment,
        projectId,
        filter,
        timeRange,
      });
      onSuccess();
      const { evaluator } = response.createProjectDecisionEvaluator;
      return {
        ok: true,
        acceptedBy: "user",
        evaluator: { id: evaluator.id, name: evaluator.name },
      };
    } catch (error) {
      return handleSubmitError(error);
    } finally {
      setIsSubmitting(false);
    }
  };
  const handleSubmitError = (error: unknown): EvaluatorSubmitResult => {
    if (error instanceof DecisionEvaluatorValidationError) {
      setShowValidationError(true);
      return {
        ok: false,
        error: `The form refused to save: ${error.message}`,
      };
    }
    const message = getMutationErrorMessage(error);
    setSubmitError(message);
    return { ok: false, error: message };
  };
  useProjectDecisionEvaluatorDraftRegistration({
    mode: "create",
    evaluatorNodeId: null,
    draft,
    submit: onSubmit,
  });
  const switchToLlm = onSwitchToLlm
    ? (model: ModelMenuValue) =>
        onSwitchToLlm({
          draft: readDecisionEvaluatorDraft({
            playgroundState: playground.getState(),
            policy: draft.policy,
          }),
          fields: pickEvaluatorKindSharedFields(store.getState().evaluator),
          model,
        })
    : null;

  return (
    <EvaluatorModelTypeSwitchProvider value={switchToLlm}>
      {hasLoaded ? (
        <DecisionDirtyCheck
          draft={draft}
          scope={scope}
          registerDirtyCheck={registerDirtyCheck}
        />
      ) : null}
      <ProjectDecisionEvaluatorLayout
        title={title}
        submitLabel="create"
        projectId={projectId}
        scope={scope}
        variables={draft.variables}
        decision={toDecisionPreview(draft)}
        outputConfigs={deriveDecisionOutputConfigs(
          draft.questions,
          draft.policy
        )}
        isSubmitting={isSubmitting}
        submitGate={submitGate}
        error={submitError ?? draft.loadError}
        showValidationError={showValidationError}
        onSubmit={() => void onSubmit()}
        definition={
          <ProjectDecisionEvaluatorFormSections
            projectId={projectId}
            scope={scope}
            onScopeChange={onScopeChange}
            onFilterValidityChange={filterValidity.onFilterValidityChange}
            draft={draft}
            isDisabled={isSubmitting}
          />
        }
      />
    </EvaluatorModelTypeSwitchProvider>
  );
}

export function EditProjectDecisionEvaluatorDialogContent(
  props: DialogProps & {
    projectEvaluatorId: string;
    evaluator: DecisionEvaluatorData;
    onClose: () => void;
  }
) {
  return (
    <DecisionEvaluatorDraftProvider surface="project">
      <EditProjectDecisionEvaluatorDraft {...props} />
    </DecisionEvaluatorDraftProvider>
  );
}

function EditProjectDecisionEvaluatorDraft(
  props: Parameters<typeof EditProjectDecisionEvaluatorDialogContent>[0]
) {
  const draft = useDecisionEvaluatorDraft({
    initialEvaluator: props.evaluator,
  });
  const [hasLoaded, setHasLoaded] = useState(false);
  if (!hasLoaded && draft.isVersionReady) {
    setHasLoaded(true);
  }
  return (
    <EditProjectDecisionEvaluatorForm
      {...props}
      draft={draft}
      isDirtyCheckReady={hasLoaded}
    />
  );
}

function EditProjectDecisionEvaluatorForm({
  title,
  projectId,
  projectEvaluatorId,
  scope,
  onScopeChange,
  registerDirtyCheck,
  onClose,
  draft,
  isDirtyCheckReady,
}: Parameters<typeof EditProjectDecisionEvaluatorDialogContent>[0] & {
  draft: DecisionEvaluatorDraft;
  isDirtyCheckReady: boolean;
}) {
  const store = useEvaluatorStoreInstance();
  const notifySuccess = useNotifySuccess();
  const { revalidate } = useRevalidator();
  const { buildUpdateInput } = useDecisionEvaluatorSave(draft);
  const [update] =
    useMutation<ProjectDecisionEvaluatorDialogContentUpdateMutation>(graphql`
      mutation ProjectDecisionEvaluatorDialogContentUpdateMutation(
        $input: UpdateProjectDecisionEvaluatorInput!
      ) {
        updateProjectDecisionEvaluator(input: $input) {
          evaluator {
            id
            name
            evaluationTarget
            filterCondition
            samplingRate
            enabled
            tracingEnabled
          }
        }
      }
    `);
  const filterValidity = useProjectEvaluatorFilterValidity();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string>();
  const [showValidationError, setShowValidationError] = useState(false);
  const submitGate: ProjectEvaluatorSubmitGateInput = {
    targetType: scope.targetType,
    filterValidity,
    variables: draft.variables,
    submitLabel: "update",
    pendingReason: getDecisionPendingReason(draft),
  };

  const onSubmit = async (): Promise<EvaluatorSubmitResult> => {
    setSubmitError(undefined);
    setShowValidationError(false);
    const refusal = await getProjectEvaluatorSubmitRefusal({
      gate: submitGate,
      store,
    });
    if (refusal) {
      return refusal;
    }
    try {
      const input = await buildUpdateInput(
        store.getState().evaluator.globalName
      );
      setIsSubmitting(true);
      const response = await commitAsync(update, {
        input: {
          ...input,
          projectEvaluatorId,
          ...getBindingFields(scope),
        },
      });
      notifySuccess({ title: "Evaluator updated" });
      void revalidate();
      onClose();
      const { evaluator } = response.updateProjectDecisionEvaluator;
      return {
        ok: true,
        acceptedBy: "user",
        evaluator: { id: evaluator.id, name: evaluator.name },
      };
    } catch (error) {
      if (error instanceof DecisionEvaluatorValidationError) {
        setShowValidationError(true);
        return {
          ok: false,
          error: `The form refused to save: ${error.message}`,
        };
      }
      const message = getMutationErrorMessage(error);
      setSubmitError(message);
      return { ok: false, error: message };
    } finally {
      setIsSubmitting(false);
    }
  };
  useProjectDecisionEvaluatorDraftRegistration({
    mode: "edit",
    evaluatorNodeId: draft.initialEvaluator?.id ?? null,
    draft,
    submit: onSubmit,
  });

  return (
    <>
      {isDirtyCheckReady ? (
        <DecisionDirtyCheck
          draft={draft}
          scope={scope}
          registerDirtyCheck={registerDirtyCheck}
        />
      ) : null}
      <ProjectDecisionEvaluatorLayout
        title={title}
        submitLabel="update"
        projectId={projectId}
        scope={scope}
        variables={draft.variables}
        decision={toDecisionPreview(draft)}
        outputConfigs={deriveDecisionOutputConfigs(
          draft.questions,
          draft.policy
        )}
        isSubmitting={isSubmitting}
        submitGate={submitGate}
        error={submitError ?? draft.loadError}
        showValidationError={showValidationError}
        onSubmit={() => void onSubmit()}
        definition={
          <ProjectDecisionEvaluatorFormSections
            projectId={projectId}
            scope={scope}
            onScopeChange={onScopeChange}
            onFilterValidityChange={filterValidity.onFilterValidityChange}
            isTargetDisabled
            draft={draft}
            isDisabled={isSubmitting}
          />
        }
      />
    </>
  );
}

/** Mounted once the starting version has loaded, so loading it is not an edit. */
function DecisionDirtyCheck({
  draft,
  scope,
  registerDirtyCheck,
}: {
  draft: DecisionEvaluatorDraft;
  scope: ProjectEvaluatorScope;
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
}) {
  const store = useEvaluatorStoreInstance();
  const model = usePlaygroundContext((state) => state.instances[0].model);
  const decisionPrompt = usePlaygroundContext(
    selectPlaygroundInstanceDecisionPrompt(DECISION_EVALUATOR_DRAFT_INSTANCE_ID)
  );
  const templateFormat = usePlaygroundContext((state) => state.templateFormat);
  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
    scope,
    localState: {
      model,
      decisionPrompt,
      templateFormat,
      versionId: draft.loadedVersionId,
      tag: draft.selectedTagName,
      policy: draft.policy,
    },
  });
  trackStoreForDirtyCheck(store);
  return null;
}
