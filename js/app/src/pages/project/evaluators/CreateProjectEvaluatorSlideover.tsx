import { useState } from "react";
import type { ModalOverlayProps } from "react-aria-components";
import { graphql, useRelayEnvironment } from "react-relay";
import invariant from "tiny-invariant";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/llmEvaluatorDraft";
import { useTimeRange } from "@phoenix/components/datetime";
import { createDefaultFreeformOutputConfig } from "@phoenix/components/evaluators/CodeEvaluatorAnnotationSection";
import type { DecisionEvaluatorData } from "@phoenix/components/evaluators/decision/decisionEvaluatorUtils";
import {
  getSpanEvaluatorDefaultMessages,
  type StartingLlmModel,
} from "@phoenix/components/evaluators/EvaluatorChatTemplate/utils";
import { getCreateEvaluatorTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
import {
  type EvaluatorDuplicateKind,
  getDuplicateEvaluatorTitle,
} from "@phoenix/components/evaluators/evaluatorDuplicate";
import {
  EvaluatorRecordInputMappingDock,
  InputMappingDockExpansionProvider,
} from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { useLLMEvaluatorVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useLLMEvaluatorVariables";
import {
  type EvaluatorKindSharedFields,
  type EvaluatorKindSwitch,
  type LlmEvaluatorDraftSnapshot,
  pickEvaluatorKindSharedFields,
  readLlmEvaluatorDraft,
  switchToDecisionEvaluator,
  switchToLlmEvaluator,
} from "@phoenix/components/evaluators/evaluatorKindSwitch";
import { EvaluatorModelTypeSwitchProvider } from "@phoenix/components/evaluators/EvaluatorModelTypeSwitchContext";
import { EvaluatorPlaygroundProvider } from "@phoenix/components/evaluators/EvaluatorPlaygroundProvider";
import {
  buildInputSchemaInput,
  createLLMEvaluatorPayload,
  getOutputConfigValidationErrors,
} from "@phoenix/components/evaluators/utils";
import type { ModelMenuValue } from "@phoenix/components/generative";
import type { TemplateFormat } from "@phoenix/components/templateEditor/types";
import { EVALUATOR_FILTER_PARAM } from "@phoenix/constants/searchParams";
import {
  EvaluatorStoreProvider,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import { useNotifySuccess } from "@phoenix/contexts/NotificationContext";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import { useFilterSearchParam } from "@phoenix/hooks";
import type { CreateProjectEvaluatorSlideoverAddCodeMutation } from "@phoenix/pages/project/evaluators/__generated__/CreateProjectEvaluatorSlideoverAddCodeMutation.graphql";
import { CreateProjectCodeEvaluatorDialogContent } from "@phoenix/pages/project/evaluators/CreateProjectCodeEvaluatorDialogContent";
import { createProjectLlmEvaluator } from "@phoenix/pages/project/evaluators/createProjectLlmEvaluator";
import { ProjectCodeEvaluatorDialogContent } from "@phoenix/pages/project/evaluators/ProjectCodeEvaluatorDialogContent";
import { CreateProjectDecisionEvaluatorDialogContent } from "@phoenix/pages/project/evaluators/ProjectDecisionEvaluatorDialogContent";
import { ProjectLlmEvaluatorFormSections } from "@phoenix/pages/project/evaluators/ProjectEvaluatorFormSections";
import { ProjectEvaluatorScopePanel } from "@phoenix/pages/project/evaluators/ProjectEvaluatorScopePanel";
import { ProjectEvaluatorSlideover } from "@phoenix/pages/project/evaluators/ProjectEvaluatorSlideover";
import {
  ATTACH_MAP_WITH,
  getProjectEvaluatorSubmitRefusal,
  type ProjectEvaluatorFilterValidity,
  useProjectEvaluatorFilterValidity,
  type ProjectEvaluatorSubmitGateInput,
} from "@phoenix/pages/project/evaluators/projectEvaluatorSubmitGate";
import {
  DEFAULT_EVALUATION_DELAY_SECONDS,
  getDefaultProjectEvaluatorFilterCondition,
  isSameInputMapping,
  toEvaluationDelayInput,
  toEvaluatorRecordKind,
  type ProjectEvaluatorScope,
  type ProjectEvaluatorTarget,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import { ProjectLlmEvaluatorDialogContent } from "@phoenix/pages/project/evaluators/ProjectLlmEvaluatorDialogContent";
import { refetchProjectEvaluators } from "@phoenix/pages/project/evaluators/refetchProjectEvaluators";
import { useAttachProjectEvaluator } from "@phoenix/pages/project/evaluators/useAttachProjectEvaluator";
import {
  useEvaluatorFormDirtyCheck,
  type EvaluatorFormDirtyCheck,
} from "@phoenix/pages/project/evaluators/useEvaluatorFormDirtyCheck";
import { useProjectEvaluatorAttachRegistration } from "@phoenix/pages/project/evaluators/useProjectEvaluatorAttachRegistration";
import { generateMessageId, type PlaygroundChatTemplate } from "@phoenix/store";
import {
  DEFAULT_DECISION_EVALUATOR_STORE_VALUES,
  DEFAULT_LLM_EVALUATOR_STORE_VALUES,
  defaultEvaluatorMappingSourceState,
  type AnnotationConfig,
  type EvaluatorStoreProps,
} from "@phoenix/store/evaluatorStore";
import type {
  CodeEvaluatorLanguage,
  EvaluatorInputMapping,
} from "@phoenix/types";
import type { ProjectEvaluatorRecordKind } from "@phoenix/types/evaluators";
import { assertUnreachable } from "@phoenix/typeUtils";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

type SeededLlmEvaluatorInitialState = {
  name: string;
  description: string;
  outputConfigs: AnnotationConfig[];
  defaultMessages: PlaygroundChatTemplate["messages"];
  templateFormat: TemplateFormat;
  includeExplanation: boolean;
  /** What each prompt variable should hold, keyed by variable name. */
  inputDescriptions: Record<string, string>;
};

type CopiedLlmEvaluatorInitialState = SeededLlmEvaluatorInitialState & {
  copyName: string;
};

type TemplateLlmEvaluatorInitialState = SeededLlmEvaluatorInitialState & {
  targetType: ProjectEvaluatorTarget;
  /** The template's own filter, or the target's default when it has none. */
  filterCondition: string;
  inputMapping: EvaluatorInputMapping;
};

type SeededCodeEvaluatorInitialState = {
  name: string;
  copyName: string;
  description: string;
  outputConfigs: AnnotationConfig[];
  language: CodeEvaluatorLanguage;
  sourceCode: string;
  sandboxConfigId: string | null;
  inputMapping: EvaluatorInputMapping;
  /** What each `evaluate` parameter should hold, keyed by parameter name. */
  inputDescriptions: Record<string, string>;
};

type DuplicateEvaluatorInitialState = {
  /** The name of the project evaluator duplicated. */
  sourceName: string;
  sourceKind: EvaluatorDuplicateKind;
  /** The duplicated project evaluator's own scope. */
  scope: ProjectEvaluatorScope;
  /** The draft the duplicate starts from, as the kind it is created as. */
  seed: EvaluatorKindSwitch;
};

type CopiedDecisionEvaluatorInitialState = {
  copyName: string;
  description: string;
  /** Supplies the copy's decision version and scoring. */
  evaluator: DecisionEvaluatorData;
};

export type ProjectEvaluatorCreationMode =
  | { kind: "scratch" }
  | { kind: "newCode" }
  | { kind: "newDecision" }
  | {
      kind: "copyDecision";
      initialState: CopiedDecisionEvaluatorInitialState;
    }
  | {
      kind: "copyLlm";
      initialState: CopiedLlmEvaluatorInitialState;
    }
  | {
      kind: "copyCode";
      initialState: SeededCodeEvaluatorInitialState;
    }
  | {
      kind: "template";
      initialState: TemplateLlmEvaluatorInitialState;
    }
  | {
      kind: "duplicate";
      initialState: DuplicateEvaluatorInitialState;
    }
  | {
      kind: "code";
      evaluatorId: string;
      name: string;
      description: string;
      outputConfigs: AnnotationConfig[];
      variables: string[];
      requiredVariables: string[];
      /** What the project reads through while it sets no mapping of its own. */
      inputMapping: EvaluatorInputMapping;
      /** What each parameter should hold, as the evaluator's author described it. */
      inputDescriptions: Record<string, string>;
    };

/** Whether an evaluator created this way can switch between LLM and decision. */
function canSwitchEvaluatorKind(
  creationMode: ProjectEvaluatorCreationMode
): boolean {
  switch (creationMode.kind) {
    case "scratch":
    case "newDecision":
    case "copyLlm":
    case "copyDecision":
    case "duplicate":
    case "template":
      return true;
    case "newCode":
    case "copyCode":
    case "code":
      return false;
    default:
      return assertUnreachable(creationMode);
  }
}

/** The heading of a creation flow whose evaluator switched to `kind`. */
function getSwitchedEvaluatorCreationTitle({
  creationMode,
  kind,
}: {
  creationMode: ProjectEvaluatorCreationMode;
  kind: EvaluatorKindSwitch["kind"];
}): string {
  const kindLabel = kind === "LLM" ? "LLM" : "decision";
  if (creationMode.kind === "duplicate") {
    return getDuplicateEvaluatorTitle({ ...creationMode.initialState, kind });
  }
  if (creationMode.kind === "copyLlm") {
    return `Copy “${creationMode.initialState.name}” as a ${kindLabel} evaluator`;
  }
  if (creationMode.kind === "copyDecision") {
    return `Copy “${creationMode.initialState.evaluator.name}” as a ${kindLabel} evaluator`;
  }
  if (creationMode.kind === "template") {
    return `Create “${creationMode.initialState.name}” evaluator`;
  }
  return `Create new ${kindLabel} evaluator`;
}

/** The slideover heading: the flow, and the kind of evaluator it creates. */
function getProjectEvaluatorCreationTitle({
  creationMode,
  kindSwitch,
}: {
  creationMode: ProjectEvaluatorCreationMode;
  kindSwitch: EvaluatorKindSwitch | null;
}): string {
  if (kindSwitch) {
    return getSwitchedEvaluatorCreationTitle({
      creationMode,
      kind: kindSwitch.kind,
    });
  }
  if (creationMode.kind === "scratch") {
    return getCreateEvaluatorTitle("LLM");
  }
  if (creationMode.kind === "newCode") {
    return getCreateEvaluatorTitle("code");
  }
  if (creationMode.kind === "newDecision") {
    return getCreateEvaluatorTitle("decision");
  }
  if (creationMode.kind === "copyDecision") {
    return `Copy decision evaluator “${creationMode.initialState.evaluator.name}”`;
  }
  if (creationMode.kind === "copyLlm") {
    return `Copy LLM evaluator “${creationMode.initialState.name}”`;
  }
  if (creationMode.kind === "copyCode") {
    return `Copy code evaluator “${creationMode.initialState.name}”`;
  }
  if (creationMode.kind === "template") {
    return `Create “${creationMode.initialState.name}” evaluator`;
  }
  if (creationMode.kind === "duplicate") {
    return `Duplicate “${creationMode.initialState.sourceName}”`;
  }
  return `Add code evaluator “${creationMode.name}”`;
}

export const CreateProjectEvaluatorSlideover = ({
  projectId,
  creationMode,
  onCreated,
  ...props
}: {
  projectId: string;
  creationMode: ProjectEvaluatorCreationMode;
  /** Called once the evaluator exists, in place of `onOpenChange(false)`. */
  onCreated: () => void;
} & Omit<ModalOverlayProps, "children">) => {
  const [kindSwitch, setKindSwitch] = useState<EvaluatorKindSwitch | null>(() =>
    creationMode.kind === "duplicate" ? creationMode.initialState.seed : null
  );
  return (
    <ProjectEvaluatorSlideover
      {...props}
      title={getProjectEvaluatorCreationTitle({ creationMode, kindSwitch })}
    >
      {(close, registerDirtyCheck) => (
        <CreateProjectEvaluatorDialog
          onClose={close}
          onCreated={onCreated}
          projectId={projectId}
          creationMode={creationMode}
          registerDirtyCheck={registerDirtyCheck}
          kindSwitch={kindSwitch}
          onKindSwitch={
            canSwitchEvaluatorKind(creationMode) ? setKindSwitch : undefined
          }
        />
      )}
    </ProjectEvaluatorSlideover>
  );
};

/** The messages and format an LLM evaluator created this way starts with. */
function getLlmEvaluatorStartingTemplate({
  creationMode,
  kindSwitch,
}: {
  creationMode: ProjectEvaluatorCreationMode;
  kindSwitch: EvaluatorKindSwitch | null;
}): {
  defaultMessages?: PlaygroundChatTemplate["messages"];
  templateFormat?: TemplateFormat;
  defaultModel?: StartingLlmModel;
} {
  if (kindSwitch?.kind === "LLM") {
    return {
      defaultMessages: kindSwitch.draft.messages.map((message) => ({
        ...message,
        id: generateMessageId(),
      })),
      templateFormat: kindSwitch.draft.templateFormat,
      defaultModel: kindSwitch.draft.model,
    };
  }
  if (creationMode.kind === "copyLlm" || creationMode.kind === "template") {
    return {
      defaultMessages: creationMode.initialState.defaultMessages,
      templateFormat: creationMode.initialState.templateFormat,
    };
  }
  return { defaultMessages: getSpanEvaluatorDefaultMessages() };
}

/** The store an evaluator that switched kind starts with. */
function getSwitchedEvaluatorStoreValues({
  kindSwitch,
  recordKind,
}: {
  kindSwitch: EvaluatorKindSwitch;
  recordKind: ProjectEvaluatorRecordKind;
}): EvaluatorStoreProps {
  const evaluatorMappingSource = defaultEvaluatorMappingSourceState(recordKind);
  if (kindSwitch.kind === "DECISION") {
    return {
      ...DEFAULT_DECISION_EVALUATOR_STORE_VALUES,
      evaluator: {
        ...DEFAULT_DECISION_EVALUATOR_STORE_VALUES.evaluator,
        ...kindSwitch.fields,
      },
      evaluatorMappingSource,
    };
  }
  return {
    ...DEFAULT_LLM_EVALUATOR_STORE_VALUES,
    evaluator: {
      ...DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator,
      ...kindSwitch.fields,
      includeExplanation: kindSwitch.draft.includeExplanation,
    },
    outputConfigs: kindSwitch.draft.outputConfigs,
    evaluatorMappingSource,
  };
}

/** Which form the dialog shows: the switched kind's, else the creation mode's. */
function getCreationFormKind({
  creationMode,
  kindSwitch,
}: {
  creationMode: ProjectEvaluatorCreationMode;
  kindSwitch: EvaluatorKindSwitch | null;
}): "LLM" | "DECISION" | "CODE" {
  if (kindSwitch) {
    return kindSwitch.kind;
  }
  switch (creationMode.kind) {
    case "scratch":
    case "copyLlm":
    case "template":
      return "LLM";
    case "newDecision":
    case "copyDecision":
      return "DECISION";
    case "duplicate":
      return creationMode.initialState.seed.kind;
    case "newCode":
    case "copyCode":
    case "code":
      return "CODE";
    default:
      return assertUnreachable(creationMode);
  }
}

const CreateProjectEvaluatorDialog = ({
  onClose,
  onCreated,
  projectId,
  creationMode,
  registerDirtyCheck,
  kindSwitch,
  onKindSwitch,
}: {
  onClose: () => void;
  onCreated: () => void;
  projectId: string;
  creationMode: ProjectEvaluatorCreationMode;
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
  /** The kind the evaluator switched to, and the draft it starts from. */
  kindSwitch: EvaluatorKindSwitch | null;
  /** Switches the evaluator's kind; left out when it can't switch. */
  onKindSwitch?: (kindSwitch: EvaluatorKindSwitch) => void;
}) => {
  const notifySuccess = useNotifySuccess();
  const [kindSwitchRevision, setKindSwitchRevision] = useState(0);
  const templateState =
    creationMode.kind === "template" ? creationMode.initialState : null;
  const initialTargetType = templateState?.targetType ?? "SPAN";
  const [scope, setScope] = useState<ProjectEvaluatorScope>(() =>
    creationMode.kind === "duplicate"
      ? creationMode.initialState.scope
      : {
          targetType: initialTargetType,
          filterCondition:
            templateState?.filterCondition ??
            getDefaultProjectEvaluatorFilterCondition(initialTargetType),
          samplingRate: 1,
          evaluationDelaySeconds: DEFAULT_EVALUATION_DELAY_SECONDS,
          tracingEnabled: true,
        }
  );

  // oxlint-disable-next-line complexity
  const initialState = (() => {
    if (kindSwitch) {
      return getSwitchedEvaluatorStoreValues({
        kindSwitch,
        recordKind: toEvaluatorRecordKind(scope.targetType),
      });
    }
    if (
      creationMode.kind === "newDecision" ||
      creationMode.kind === "copyDecision"
    ) {
      const copiedState =
        creationMode.kind === "copyDecision" ? creationMode.initialState : null;
      return {
        ...DEFAULT_DECISION_EVALUATOR_STORE_VALUES,
        evaluator: {
          ...DEFAULT_DECISION_EVALUATOR_STORE_VALUES.evaluator,
          globalName: copiedState?.copyName ?? "",
          description: copiedState?.description ?? "",
        },
        evaluatorMappingSource: defaultEvaluatorMappingSourceState(
          toEvaluatorRecordKind(scope.targetType)
        ),
      } satisfies EvaluatorStoreProps;
    }
    if (creationMode.kind === "newCode" || creationMode.kind === "copyCode") {
      const copiedState =
        creationMode.kind === "copyCode" ? creationMode.initialState : null;
      return {
        ...DEFAULT_LLM_EVALUATOR_STORE_VALUES,
        evaluator: {
          ...DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator,
          globalName: copiedState?.copyName ?? "",
          description: copiedState?.description ?? "",
          inputMapping: copiedState?.inputMapping ?? {
            pathMapping: {},
            literalMapping: {},
          },
          inputDescriptions: copiedState?.inputDescriptions ?? {},
          kind: "CODE",
        },
        outputConfigs: copiedState?.outputConfigs ?? [
          createDefaultFreeformOutputConfig(""),
        ],
        evaluatorMappingSource: defaultEvaluatorMappingSourceState(
          toEvaluatorRecordKind(scope.targetType)
        ),
      } satisfies EvaluatorStoreProps;
    }
    const seededState =
      creationMode.kind === "copyLlm" || creationMode.kind === "template"
        ? creationMode.initialState
        : undefined;
    const defaultEvaluatorName =
      creationMode.kind === "copyLlm"
        ? creationMode.initialState.copyName
        : creationMode.kind === "template"
          ? creationMode.initialState.name
          : creationMode.kind === "code"
            ? creationMode.name
            : DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator.globalName;
    const outputConfigs =
      creationMode.kind === "code"
        ? creationMode.outputConfigs
        : (seededState?.outputConfigs ??
          DEFAULT_LLM_EVALUATOR_STORE_VALUES.outputConfigs);
    return {
      ...DEFAULT_LLM_EVALUATOR_STORE_VALUES,
      evaluator: {
        ...DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator,
        globalName: defaultEvaluatorName,
        description:
          creationMode.kind === "code"
            ? creationMode.description
            : (seededState?.description ?? ""),
        inputMapping:
          creationMode.kind === "code"
            ? creationMode.inputMapping
            : (templateState?.inputMapping ?? {
                pathMapping: {},
                literalMapping: {},
              }),
        inputDescriptions:
          creationMode.kind === "code"
            ? creationMode.inputDescriptions
            : (seededState?.inputDescriptions ?? {}),
        kind: creationMode.kind === "code" ? "CODE" : "LLM",
        includeExplanation:
          seededState?.includeExplanation ??
          DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator.includeExplanation,
      },
      outputConfigs:
        seededState || creationMode.kind === "code"
          ? outputConfigs
          : outputConfigs[0]
            ? [{ ...outputConfigs[0], name: defaultEvaluatorName }]
            : [],
      evaluatorMappingSource: defaultEvaluatorMappingSourceState(
        toEvaluatorRecordKind(scope.targetType)
      ),
    } satisfies EvaluatorStoreProps;
  })();

  const finishCreation = () => {
    onCreated();
    notifySuccess({ title: "Evaluator created" });
  };

  // The same pure derivation the slideover used to name the dialog, so the
  // heading below and the accessible name are always the same string.
  const title = getProjectEvaluatorCreationTitle({ creationMode, kindSwitch });

  const switchKind = (nextKindSwitch: EvaluatorKindSwitch) => {
    setKindSwitchRevision((revision) => revision + 1);
    onKindSwitch?.(nextKindSwitch);
  };
  // A form remounts when the evaluator switches kind, so its own check starts
  // clean; the switch itself is an edit to keep.
  const registerFormDirtyCheck = (check: EvaluatorFormDirtyCheck) =>
    registerDirtyCheck(kindSwitchRevision > 0 ? () => true : check);
  const formKind = getCreationFormKind({ creationMode, kindSwitch });

  return (
    <InputMappingDockExpansionProvider>
      <EvaluatorStoreProvider
        key={kindSwitchRevision}
        initialState={initialState}
      >
        {formKind === "DECISION" ? (
          <CreateProjectDecisionEvaluatorDialogContent
            title={title}
            projectId={projectId}
            scope={scope}
            onScopeChange={setScope}
            onSuccess={finishCreation}
            registerDirtyCheck={registerFormDirtyCheck}
            sourceEvaluator={
              !kindSwitch && creationMode.kind === "copyDecision"
                ? creationMode.initialState.evaluator
                : undefined
            }
            initialDraft={
              kindSwitch?.kind === "DECISION" ? kindSwitch.draft : undefined
            }
            onSwitchToLlm={
              onKindSwitch
                ? ({ draft, fields, model }) =>
                    switchKind(
                      switchToLlmEvaluator({
                        draft,
                        fields,
                        model,
                        origin:
                          kindSwitch?.kind === "DECISION"
                            ? kindSwitch.origin
                            : null,
                      })
                    )
                : undefined
            }
          />
        ) : formKind === "LLM" ? (
          <EvaluatorPlaygroundProvider
            {...getLlmEvaluatorStartingTemplate({ creationMode, kindSwitch })}
          >
            <CreateLlmProjectEvaluatorDialog
              title={title}
              projectId={projectId}
              scope={scope}
              onScopeChange={setScope}
              onClose={onClose}
              onSuccess={finishCreation}
              registerDirtyCheck={registerFormDirtyCheck}
              onSwitchToDecision={
                onKindSwitch
                  ? ({ draft, fields, model }) =>
                      switchKind(
                        switchToDecisionEvaluator({
                          draft,
                          fields,
                          model,
                          origin:
                            kindSwitch?.kind === "LLM"
                              ? kindSwitch.origin
                              : null,
                        })
                      )
                  : undefined
              }
            />
          </EvaluatorPlaygroundProvider>
        ) : creationMode.kind === "newCode" ||
          creationMode.kind === "copyCode" ? (
          <CreateProjectCodeEvaluatorDialogContent
            title={title}
            projectId={projectId}
            scope={scope}
            onScopeChange={setScope}
            onSuccess={finishCreation}
            registerDirtyCheck={registerDirtyCheck}
            initialValues={
              creationMode.kind === "copyCode"
                ? {
                    language: creationMode.initialState.language,
                    sourceCode: creationMode.initialState.sourceCode,
                    sandboxConfigId: creationMode.initialState.sandboxConfigId,
                  }
                : undefined
            }
          />
        ) : creationMode.kind === "code" ? (
          <AttachCodeProjectEvaluatorDialog
            title={title}
            projectId={projectId}
            creationMode={creationMode}
            scope={scope}
            onScopeChange={setScope}
            onSuccess={finishCreation}
            registerDirtyCheck={registerDirtyCheck}
          />
        ) : null}
      </EvaluatorStoreProvider>
    </InputMappingDockExpansionProvider>
  );
};

function AttachCodeProjectEvaluatorDialog({
  title,
  projectId,
  creationMode,
  scope,
  onScopeChange,
  onSuccess,
  registerDirtyCheck,
}: {
  title: string;
  projectId: string;
  creationMode: Extract<ProjectEvaluatorCreationMode, { kind: "code" }>;
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
  onSuccess: () => void;
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
}) {
  const store = useEvaluatorStoreInstance();
  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
    scope,
  });
  trackStoreForDirtyCheck(store);
  const filterValidity = useProjectEvaluatorFilterValidity();
  const submitGate: ProjectEvaluatorSubmitGateInput = {
    targetType: scope.targetType,
    filterValidity,
    variables: creationMode.variables,
    requiredVariables: creationMode.requiredVariables,
    submitLabel: "add",
    mapWith: ATTACH_MAP_WITH,
  };
  const {
    attach,
    isAttaching: isAddingCodeEvaluator,
    error,
  } = useAttachProjectEvaluator<CreateProjectEvaluatorSlideoverAddCodeMutation>(
    {
      mutation: graphql`
        mutation CreateProjectEvaluatorSlideoverAddCodeMutation(
          $input: AddProjectCodeEvaluatorInput!
        ) {
          addProjectCodeEvaluator(input: $input) {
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
      `,
      projectId,
      evaluatorId: creationMode.evaluatorId,
      onSuccess,
    }
  );
  const attachEvaluator = () =>
    attach({
      input: {
        projectId,
        evaluatorId: creationMode.evaluatorId,
        name: creationMode.name,
        samplingRate: scope.samplingRate,
        evaluationTarget: scope.targetType,
        filterCondition: scope.filterCondition,
        ...toEvaluationDelayInput(scope),
        tracingEnabled: scope.tracingEnabled,
        enabled: true,
        // Left as it was, the project keeps reading through the
        // evaluator's own mapping, and follows it if that changes.
        inputMapping: isSameInputMapping(
          store.getState().evaluator.inputMapping,
          creationMode.inputMapping
        )
          ? null
          : store.getState().evaluator.inputMapping,
      },
    });
  useProjectEvaluatorAttachRegistration({
    target: {
      evaluatorId: creationMode.evaluatorId,
      name: creationMode.name,
      kind: "CODE",
      variables: creationMode.variables,
      requiredVariables: creationMode.requiredVariables,
      inputDescriptions: creationMode.inputDescriptions,
    },
    submit: async (): Promise<EvaluatorSubmitResult> => {
      const refusal = await getProjectEvaluatorSubmitRefusal({
        gate: submitGate,
        store,
      });
      if (refusal) {
        return refusal;
      }
      const result = await attachEvaluator();
      if (!result.ok) {
        return result;
      }
      const saved = result.response.addProjectCodeEvaluator.evaluator;
      return {
        ok: true,
        acceptedBy: "auto",
        evaluator: { id: saved.id, name: saved.name },
      };
    },
  });
  return (
    <ProjectCodeEvaluatorDialogContent
      title={title}
      projectId={projectId}
      evaluatorId={creationMode.evaluatorId}
      evaluatorName={creationMode.name}
      variables={creationMode.variables}
      requiredVariables={creationMode.requiredVariables}
      canDescribeInputs={false}
      scope={scope}
      onScopeChange={onScopeChange}
      submitGate={submitGate}
      onFilterValidityChange={filterValidity.onFilterValidityChange}
      isSubmitting={isAddingCodeEvaluator}
      error={error}
      onSubmit={() => void attachEvaluator()}
    />
  );
}

function CreateLlmProjectEvaluatorDialog({
  title,
  projectId,
  scope,
  onScopeChange,
  onClose,
  onSuccess,
  registerDirtyCheck,
  onSwitchToDecision,
}: {
  title: string;
  projectId: string;
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
  onClose: () => void;
  onSuccess: () => void;
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
  /**
   * Called when a decision model is picked for the draft. Without it, the
   * model menu offers only LLMs.
   */
  onSwitchToDecision?: (args: {
    draft: LlmEvaluatorDraftSnapshot;
    fields: EvaluatorKindSharedFields;
    model: ModelMenuValue;
  }) => void;
}) {
  const store = useEvaluatorStoreInstance();
  const environment = useRelayEnvironment();
  const { timeRange } = useTimeRange();
  const [filter] = useFilterSearchParam(EVALUATOR_FILTER_PARAM);
  const playgroundStore = usePlaygroundStore();
  const instanceId = usePlaygroundContext((state) => state.instances[0].id);
  invariant(instanceId != null, "instanceId is required");
  // The same names the mapping rows show, so an f-string `{reference.label}`
  // sends its description under `reference`.
  const variables = useLLMEvaluatorVariables({ instanceId });
  const [error, setError] = useState<string>();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const filterValidity = useProjectEvaluatorFilterValidity();
  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
    scope,
    playgroundStore,
  });
  trackStoreForDirtyCheck(store);

  const submit = async (): Promise<EvaluatorSubmitResult> => {
    setError(undefined);
    const state = store.getState();
    const validationErrors = getOutputConfigValidationErrors(
      state.outputConfigs
    );
    if (validationErrors.length) {
      const message = validationErrors.join("\n");
      setError(message);
      return { ok: false, error: message };
    }
    setIsSubmitting(true);
    try {
      const payload = createLLMEvaluatorPayload({
        playgroundStore,
        instanceId,
        name: state.evaluator.globalName,
        description: state.evaluator.description,
        outputConfigs: state.outputConfigs,
        inputMapping: state.evaluator.inputMapping,
        includeExplanation: state.evaluator.includeExplanation,
        datasetId: "",
      });
      const { datasetId: _datasetId, ...llmInput } = payload;
      const evaluator = await createProjectLlmEvaluator({
        environment,
        input: {
          ...llmInput,
          inputMapping: state.evaluator.inputMapping,
          inputSchema: buildInputSchemaInput({
            variables,
            inputDescriptions: state.evaluator.inputDescriptions,
          }),
          projectId,
          evaluationTarget: scope.targetType,
          samplingRate: scope.samplingRate,
          filterCondition: scope.filterCondition,
          ...toEvaluationDelayInput(scope),
          tracingEnabled: scope.tracingEnabled,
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
      return { ok: true, acceptedBy: "user", evaluator };
    } catch (submissionError) {
      const message = getMutationErrorMessage(submissionError);
      setError(message);
      return { ok: false, error: message };
    } finally {
      setIsSubmitting(false);
    }
  };

  const switchToDecision = onSwitchToDecision
    ? (model: ModelMenuValue) => {
        const evaluatorState = store.getState();
        onSwitchToDecision({
          draft: readLlmEvaluatorDraft({
            playgroundState: playgroundStore.getState(),
            evaluatorState,
          }),
          fields: pickEvaluatorKindSharedFields(evaluatorState.evaluator),
          model,
        });
      }
    : null;

  return (
    <EvaluatorModelTypeSwitchProvider value={switchToDecision}>
      <ScratchLlmDialogContent
        title={title}
        projectId={projectId}
        scope={scope}
        onScopeChange={onScopeChange}
        filterValidity={filterValidity}
        onClose={onClose}
        onSubmit={submit}
        isSubmitting={isSubmitting}
        error={error}
      />
    </EvaluatorModelTypeSwitchProvider>
  );
}

const ScratchLlmDialogContent = ({
  title,
  projectId,
  scope,
  onScopeChange,
  filterValidity,
  onClose,
  onSubmit,
  isSubmitting,
  error,
}: {
  title: string;
  projectId: string;
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
  filterValidity: ProjectEvaluatorFilterValidity;
  onClose: () => void;
  onSubmit: () => Promise<EvaluatorSubmitResult>;
  isSubmitting: boolean;
  error?: string;
}) => {
  return (
    <ProjectLlmEvaluatorDialogContent
      targetType={scope.targetType}
      filterValidity={filterValidity}
      title={title}
      onClose={onClose}
      onSubmit={onSubmit}
      isSubmitting={isSubmitting}
      mode="create"
      error={error}
      formLeftPanel={
        <ProjectLlmEvaluatorFormSections
          projectId={projectId}
          scope={scope}
          onScopeChange={onScopeChange}
          onFilterValidityChange={filterValidity.onFilterValidityChange}
        />
      }
      formLeftDock={
        <EvaluatorRecordInputMappingDock
          recordKind={toEvaluatorRecordKind(scope.targetType)}
          evaluatorKind="prompt"
        />
      }
      formRightPanel={
        <ProjectEvaluatorScopePanel projectId={projectId} scope={scope} />
      }
    />
  );
};
