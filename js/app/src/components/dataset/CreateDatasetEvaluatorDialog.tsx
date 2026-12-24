import { Suspense, useCallback, useMemo, useState } from "react";
import { graphql, useMutation } from "react-relay";
import invariant from "tiny-invariant";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/llmEvaluatorDraft";
import { Loading } from "@phoenix/components/core/loading";
import type { ViewportModalOverlayProps } from "@phoenix/components/core/overlay";
import type { CreateDatasetEvaluatorDialog_createLLMEvaluatorMutation } from "@phoenix/components/dataset/__generated__/CreateDatasetEvaluatorDialog_createLLMEvaluatorMutation.graphql";
import { DatasetLlmEvaluatorDialogContent } from "@phoenix/components/dataset/DatasetLlmEvaluatorDialogContent";
import { DecisionDatasetEvaluatorForm } from "@phoenix/components/dataset/DecisionDatasetEvaluatorForm";
import { getCreateEvaluatorTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
import { InputMappingDockExpansionProvider } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { useLLMEvaluatorVariables } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/useLLMEvaluatorVariables";
import {
  type DecisionEvaluatorDraftSnapshot,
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
  EvaluatorSlideover,
  type RegisterDirtyCheck,
} from "@phoenix/components/evaluators/EvaluatorSlideover";
import { useEvaluatorFormDirtyCheck } from "@phoenix/components/evaluators/useEvaluatorFormDirtyCheck";
import {
  buildInputSchemaInput,
  createLLMEvaluatorPayload,
  getOutputConfigValidationErrors,
} from "@phoenix/components/evaluators/utils";
import type { ModelMenuValue } from "@phoenix/components/generative";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import { useNotifySuccess } from "@phoenix/contexts/NotificationContext";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import { generateMessageId } from "@phoenix/store";
import {
  DEFAULT_DECISION_EVALUATOR_STORE_VALUES,
  DEFAULT_LLM_EVALUATOR_STORE_VALUES,
  type EvaluatorStoreInstance,
  type EvaluatorStoreProps,
} from "@phoenix/store/evaluatorStore";
import type { ClassificationEvaluatorAnnotationConfig } from "@phoenix/types";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";
import {
  convertPromptVersionMessagesToPlaygroundInstanceMessages,
  type PromptVersionMessageFragments,
} from "@phoenix/utils/promptUtils";

export type CreateLLMDatasetEvaluatorInitialState = {
  name: string;
  description: string;
  outputConfigs: ClassificationEvaluatorAnnotationConfig[];
  promptMessages: PromptVersionMessageFragments;
};

export type DatasetEvaluatorFormKind = "LLM" | "DECISION";

type CreateDatasetEvaluatorProps = {
  datasetId: string;
  updateConnectionIds?: string[];
  onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
};

function getDatasetEvaluatorDialogTitle(
  kind: DatasetEvaluatorFormKind
): string {
  return getCreateEvaluatorTitle(kind === "LLM" ? "LLM" : "decision");
}

function getDatasetEvaluatorStoreDefaults(
  datasetId: string
): Pick<EvaluatorStoreProps, "dataset"> {
  return {
    dataset: {
      readonly: true,
      id: datasetId,
      selectedExampleId: null,
      selectedSplitIds: [],
    },
  };
}

/**
 * The kind a dataset evaluator being created shows, and the draft it
 * switched to. `revision` counts the switches, so each one remounts the form.
 */
export function useDatasetEvaluatorKindSwitch(
  seed: EvaluatorKindSwitch | null = null
) {
  const [state, setState] = useState<{
    kindSwitch: EvaluatorKindSwitch | null;
    revision: number;
  }>({ kindSwitch: seed, revision: 0 });
  const switchKind = (kindSwitch: EvaluatorKindSwitch) =>
    setState(({ revision }) => ({ kindSwitch, revision: revision + 1 }));
  return { ...state, switchKind };
}

/** Creates a dataset LLM or decision evaluator in a slideover. */
export function CreateDatasetEvaluatorSlideover({
  startKind,
  initialState,
  datasetId,
  updateConnectionIds,
  onEvaluatorCreated,
  ...props
}: CreateDatasetEvaluatorProps & {
  startKind: DatasetEvaluatorFormKind;
  initialState?: CreateLLMDatasetEvaluatorInitialState;
} & Omit<ViewportModalOverlayProps, "children">) {
  // Held above the slideover, so its accessible name follows a switch.
  const { kindSwitch, revision, switchKind } = useDatasetEvaluatorKindSwitch();
  return (
    <EvaluatorSlideover
      title={getDatasetEvaluatorDialogTitle(kindSwitch?.kind ?? startKind)}
      {...props}
    >
      {(close, registerDirtyCheck) => (
        <CreateDatasetEvaluatorDialog
          startKind={startKind}
          initialState={initialState}
          kindSwitch={kindSwitch}
          kindSwitchRevision={revision}
          onSwitchKind={switchKind}
          onClose={close}
          registerDirtyCheck={registerDirtyCheck}
          datasetId={datasetId}
          updateConnectionIds={updateConnectionIds}
          onEvaluatorCreated={onEvaluatorCreated}
        />
      )}
    </EvaluatorSlideover>
  );
}

/**
 * The form of a dataset LLM or decision evaluator being created. Picking a
 * model of the other kind in the form's model menu switches the form to that
 * kind and carries the draft over.
 */
export function CreateDatasetEvaluatorDialog({
  startKind,
  initialState,
  kindSwitch,
  kindSwitchRevision,
  onSwitchKind,
  onClose,
  registerDirtyCheck,
  getTitle = getDatasetEvaluatorDialogTitle,
  ...props
}: CreateDatasetEvaluatorProps & {
  startKind: DatasetEvaluatorFormKind;
  initialState?: CreateLLMDatasetEvaluatorInitialState;
  /** The draft the form switched to, or was seeded with, such as a duplicate's. */
  kindSwitch: EvaluatorKindSwitch | null;
  kindSwitchRevision: number;
  onSwitchKind: (kindSwitch: EvaluatorKindSwitch) => void;
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
  /** The heading for the kind the form shows, in place of the create one. */
  getTitle?: (kind: DatasetEvaluatorFormKind) => string;
}) {
  const formKind = kindSwitch?.kind ?? startKind;
  // A form remounts when the evaluator switches kind, so its own check starts
  // clean; the switch itself is an edit to keep.
  const registerFormDirtyCheck: RegisterDirtyCheck = (check) =>
    registerDirtyCheck(kindSwitchRevision > 0 ? () => true : check);
  return (
    <InputMappingDockExpansionProvider>
      <Suspense fallback={<Loading />}>
        {formKind === "LLM" ? (
          <CreateLlmDatasetEvaluator
            key={kindSwitchRevision}
            {...props}
            title={getTitle("LLM")}
            onClose={onClose}
            registerDirtyCheck={registerFormDirtyCheck}
            initialState={kindSwitch ? undefined : initialState}
            switchedDraft={kindSwitch?.kind === "LLM" ? kindSwitch : null}
            onSwitchToDecision={({ draft, fields, model }) =>
              onSwitchKind(
                switchToDecisionEvaluator({
                  draft,
                  fields,
                  model,
                  origin: kindSwitch?.kind === "LLM" ? kindSwitch.origin : null,
                })
              )
            }
          />
        ) : (
          <CreateDecisionDatasetEvaluator
            key={kindSwitchRevision}
            {...props}
            title={getTitle("DECISION")}
            onClose={onClose}
            registerDirtyCheck={registerFormDirtyCheck}
            switchedDraft={kindSwitch?.kind === "DECISION" ? kindSwitch : null}
            onSwitchToLlm={({ draft, fields, model }) =>
              onSwitchKind(
                switchToLlmEvaluator({
                  draft,
                  fields,
                  model,
                  origin:
                    kindSwitch?.kind === "DECISION" ? kindSwitch.origin : null,
                })
              )
            }
          />
        )}
      </Suspense>
    </InputMappingDockExpansionProvider>
  );
}

type SwitchedDraft<TKind extends EvaluatorKindSwitch["kind"]> = Extract<
  EvaluatorKindSwitch,
  { kind: TKind }
>;

function CreateDecisionDatasetEvaluator({
  datasetId,
  switchedDraft,
  ...props
}: CreateDatasetEvaluatorProps & {
  title: string;
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
  switchedDraft: SwitchedDraft<"DECISION"> | null;
  onSwitchToLlm: (args: {
    draft: DecisionEvaluatorDraftSnapshot;
    fields: EvaluatorKindSharedFields;
    model: ModelMenuValue;
  }) => void;
}) {
  const initialState = useMemo(
    () =>
      ({
        ...DEFAULT_DECISION_EVALUATOR_STORE_VALUES,
        evaluator: {
          ...DEFAULT_DECISION_EVALUATOR_STORE_VALUES.evaluator,
          ...switchedDraft?.fields,
        },
        ...getDatasetEvaluatorStoreDefaults(datasetId),
      }) satisfies EvaluatorStoreProps,
    [datasetId, switchedDraft]
  );
  return (
    <EvaluatorStoreProvider initialState={initialState}>
      <DecisionDatasetEvaluatorForm
        {...props}
        datasetId={datasetId}
        onSaved={props.onEvaluatorCreated}
        initialDraft={switchedDraft?.draft}
      />
    </EvaluatorStoreProvider>
  );
}

function CreateLlmDatasetEvaluator({
  initialState,
  switchedDraft,
  ...props
}: CreateDatasetEvaluatorProps & {
  title: string;
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
  initialState?: CreateLLMDatasetEvaluatorInitialState;
  switchedDraft: SwitchedDraft<"LLM"> | null;
  onSwitchToDecision?: (args: {
    draft: LlmEvaluatorDraftSnapshot;
    fields: EvaluatorKindSharedFields;
    model: ModelMenuValue;
  }) => void;
}) {
  const playgroundDefaults = useMemo(() => {
    if (switchedDraft) {
      return {
        defaultMessages: switchedDraft.draft.messages.map((message) => ({
          ...message,
          id: generateMessageId(),
        })),
        templateFormat: switchedDraft.draft.templateFormat,
        defaultModel: switchedDraft.draft.model,
      };
    }
    if (initialState?.promptMessages) {
      return {
        defaultMessages:
          convertPromptVersionMessagesToPlaygroundInstanceMessages({
            promptMessagesRefs: initialState.promptMessages,
          }),
      };
    }
    return {};
  }, [initialState, switchedDraft]);
  return (
    <EvaluatorPlaygroundProvider {...playgroundDefaults}>
      <CreateLlmDatasetEvaluatorForm
        {...props}
        initialState={initialState}
        switchedDraft={switchedDraft}
      />
    </EvaluatorPlaygroundProvider>
  );
}

function getLlmDatasetEvaluatorStoreValues({
  datasetId,
  initialState,
  switchedDraft,
}: {
  datasetId: string;
  initialState?: CreateLLMDatasetEvaluatorInitialState;
  switchedDraft: SwitchedDraft<"LLM"> | null;
}): EvaluatorStoreProps {
  if (switchedDraft) {
    return {
      ...DEFAULT_LLM_EVALUATOR_STORE_VALUES,
      evaluator: {
        ...DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator,
        ...switchedDraft.fields,
        includeExplanation: switchedDraft.draft.includeExplanation,
      },
      outputConfigs: switchedDraft.draft.outputConfigs,
      ...getDatasetEvaluatorStoreDefaults(datasetId),
    };
  }
  const defaultEvaluatorName =
    initialState?.name ??
    DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator.globalName;
  const defaultOutputConfig =
    initialState?.outputConfigs?.[0] ??
    DEFAULT_LLM_EVALUATOR_STORE_VALUES.outputConfigs[0];
  return {
    ...DEFAULT_LLM_EVALUATOR_STORE_VALUES,
    evaluator: {
      ...DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator,
      globalName: defaultEvaluatorName,
      description:
        initialState?.description ??
        DEFAULT_LLM_EVALUATOR_STORE_VALUES.evaluator.description,
    },
    outputConfigs: [{ ...defaultOutputConfig, name: defaultEvaluatorName }],
    ...getDatasetEvaluatorStoreDefaults(datasetId),
  };
}

function CreateLlmDatasetEvaluatorForm({
  title,
  onClose,
  registerDirtyCheck,
  datasetId,
  updateConnectionIds,
  initialState: templateInitialState,
  switchedDraft,
  onEvaluatorCreated,
  onSwitchToDecision,
}: CreateDatasetEvaluatorProps & {
  title: string;
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
  initialState?: CreateLLMDatasetEvaluatorInitialState;
  switchedDraft: SwitchedDraft<"LLM"> | null;
  onSwitchToDecision?: (args: {
    draft: LlmEvaluatorDraftSnapshot;
    fields: EvaluatorKindSharedFields;
    model: ModelMenuValue;
  }) => void;
}) {
  const playgroundStore = usePlaygroundStore();
  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
    playgroundStore,
  });
  const instances = usePlaygroundContext((state) => state.instances);
  const instanceId = useMemo(() => instances[0].id, [instances]);
  const variables = useLLMEvaluatorVariables({ instanceId });
  invariant(instanceId != null, "instanceId is required");
  const notifySuccess = useNotifySuccess();
  const [error, setError] = useState<string | undefined>(undefined);
  const [createLlmEvaluator, isCreating] =
    useMutation<CreateDatasetEvaluatorDialog_createLLMEvaluatorMutation>(
      graphql`
        mutation CreateDatasetEvaluatorDialog_createLLMEvaluatorMutation(
          $input: CreateDatasetLLMEvaluatorInput!
          $connectionIds: [ID!]!
        ) {
          createDatasetLlmEvaluator(input: $input) {
            evaluator
              @appendNode(
                connections: $connectionIds
                edgeTypeName: "DatasetEvaluatorEdge"
              ) {
              id
              # The dataset's Evaluators tab counts its evaluators.
              dataset {
                id
                evaluatorCount
              }
              name
              ...PlaygroundDatasetSection_evaluator
              evaluator {
                ... on LLMEvaluator {
                  prompt {
                    ...PromptVersionsList__main
                  }
                }
              }
              ...DatasetEvaluatorsTable_row
            }
          }
        }
      `
    );
  const initialState = useMemo(
    () =>
      getLlmDatasetEvaluatorStoreValues({
        datasetId,
        initialState: templateInitialState,
        switchedDraft,
      }),
    [datasetId, templateInitialState, switchedDraft]
  );
  const onSubmit = useCallback(
    (store: EvaluatorStoreInstance): Promise<EvaluatorSubmitResult> => {
      const {
        evaluator: {
          globalName,
          description,
          inputMapping,
          inputDescriptions,
          includeExplanation,
        },
        dataset,
        outputConfigs,
      } = store.getState();
      invariant(dataset, "dataset is required");
      invariant(
        outputConfigs && outputConfigs.length > 0,
        "At least one output config is required"
      );

      const validationErrors = getOutputConfigValidationErrors(outputConfigs);
      if (validationErrors.length > 0) {
        const message = validationErrors.join("\n");
        setError(message);
        return Promise.resolve({ ok: false, error: message });
      }

      const input = createLLMEvaluatorPayload({
        playgroundStore,
        instanceId,
        name: globalName,
        description,
        outputConfigs,
        datasetId: dataset.id,
        inputMapping,
        includeExplanation,
      });
      return new Promise<EvaluatorSubmitResult>((resolve) => {
        createLlmEvaluator({
          variables: {
            input: {
              ...input,
              inputSchema: buildInputSchemaInput({
                variables,
                inputDescriptions,
              }),
            },
            connectionIds: updateConnectionIds ?? [],
          },
          onCompleted: (response) => {
            const createdEvaluator =
              response.createDatasetLlmEvaluator.evaluator;
            onEvaluatorCreated?.(createdEvaluator.id);
            onClose();
            notifySuccess({
              title: "Evaluator created",
            });
            resolve({
              ok: true,
              acceptedBy: "user",
              evaluator: {
                id: createdEvaluator.id,
                name: createdEvaluator.name,
              },
            });
          },
          onError: (error) => {
            const message =
              getErrorMessagesFromRelayMutationError(error)?.join("\n") ??
              error.message;
            setError(message);
            resolve({ ok: false, error: message });
          },
        });
      });
    },
    [
      playgroundStore,
      instanceId,
      variables,
      createLlmEvaluator,
      updateConnectionIds,
      onClose,
      notifySuccess,
      onEvaluatorCreated,
    ]
  );
  return (
    <EvaluatorStoreProvider initialState={initialState}>
      {({ store }) => {
        trackStoreForDirtyCheck(store);
        return (
          <EvaluatorModelTypeSwitchProvider
            value={
              onSwitchToDecision
                ? (model: ModelMenuValue) => {
                    const evaluatorState = store.getState();
                    onSwitchToDecision({
                      draft: readLlmEvaluatorDraft({
                        playgroundState: playgroundStore.getState(),
                        evaluatorState,
                      }),
                      fields: pickEvaluatorKindSharedFields(
                        evaluatorState.evaluator
                      ),
                      model,
                    });
                  }
                : null
            }
          >
            <DatasetLlmEvaluatorDialogContent
              title={title}
              onClose={onClose}
              onSubmit={() => onSubmit(store)}
              isSubmitting={isCreating}
              mode="create"
              error={error}
            />
          </EvaluatorModelTypeSwitchProvider>
        );
      }}
    </EvaluatorStoreProvider>
  );
}
