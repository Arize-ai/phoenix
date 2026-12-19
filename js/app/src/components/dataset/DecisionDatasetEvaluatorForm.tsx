import { useState } from "react";
import { graphql, useMutation } from "react-relay";

import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { DecisionEvaluatorDraftProvider } from "@phoenix/components/evaluators/decision/DecisionEvaluatorDraftProvider";
import { DecisionEvaluatorForm } from "@phoenix/components/evaluators/decision/DecisionEvaluatorForm";
import {
  commitAsync,
  type DecisionEvaluatorData,
} from "@phoenix/components/evaluators/decision/decisionEvaluatorUtils";
import { deriveDecisionOutputConfigs } from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import { useDecisionEvaluatorDraft } from "@phoenix/components/evaluators/decision/useDecisionEvaluatorDraft";
import {
  DecisionEvaluatorValidationError,
  useDecisionEvaluatorSave,
} from "@phoenix/components/evaluators/decision/useDecisionEvaluatorSave";
import { useDatasetEvaluatorDialogTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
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
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import { EvaluatorPreviewOutputConfigsProvider } from "@phoenix/components/evaluators/EvaluatorPreviewOutputConfigsContext";
import { EvaluatorValidationBanner } from "@phoenix/components/evaluators/EvaluatorValidationBanner";
import { toDecisionPreview } from "@phoenix/components/evaluators/testBench/useEvaluatorPreviewRuns";
import type { ModelMenuValue } from "@phoenix/components/generative";
import {
  useEvaluatorStore,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import { useNotifySuccess } from "@phoenix/contexts/NotificationContext";
import { usePlaygroundStore } from "@phoenix/contexts/PlaygroundContext";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

import type { DecisionDatasetEvaluatorForm_createMutation } from "./__generated__/DecisionDatasetEvaluatorForm_createMutation.graphql";
import type { DecisionDatasetEvaluatorForm_updateMutation } from "./__generated__/DecisionDatasetEvaluatorForm_updateMutation.graphql";

type Props = {
  datasetId: string;
  datasetEvaluatorId?: string;
  initialEvaluator?: DecisionEvaluatorData;
  otherBindingCount?: number;
  updateConnectionIds?: string[];
  onClose: () => void;
  onSaved?: (id: string) => void;
  /** Starts a new evaluator on this draft and scoring instead of the starter. */
  initialDraft?: DecisionEvaluatorDraftSnapshot;
  /** A heading in place of the one for creating or editing an evaluator. */
  title?: string;
  /**
   * Called when an LLM is picked for a new evaluator's draft. Without it, the
   * model menu offers only decision models.
   */
  onSwitchToLlm?: (args: {
    draft: DecisionEvaluatorDraftSnapshot;
    fields: EvaluatorKindSharedFields;
    model: ModelMenuValue;
  }) => void;
};

export function DecisionDatasetEvaluatorForm(props: Props) {
  return (
    <DecisionEvaluatorDraftProvider
      surface="dataset"
      initialDraft={props.initialDraft}
    >
      <DecisionDatasetEvaluatorFormContent {...props} />
    </DecisionEvaluatorDraftProvider>
  );
}

function DecisionDatasetEvaluatorFormContent({
  datasetId,
  datasetEvaluatorId,
  initialEvaluator,
  otherBindingCount = 0,
  updateConnectionIds = [],
  onClose,
  onSaved,
  initialDraft,
  onSwitchToLlm,
  title: titleOverride,
}: Props) {
  const notifySuccess = useNotifySuccess();
  const store = useEvaluatorStoreInstance();
  const playgroundStore = usePlaygroundStore();
  const bindingName = useEvaluatorStore((state) =>
    datasetEvaluatorId ? state.evaluator.name : state.evaluator.globalName
  );
  const draft = useDecisionEvaluatorDraft({
    initialEvaluator,
    initialPolicy: initialDraft?.policy ?? undefined,
  });
  const isDraftReady = !draft.isLoading && draft.isVersionReady;
  const { buildCreateInput, buildUpdateInput } =
    useDecisionEvaluatorSave(draft);
  const [submitError, setSubmitError] = useState<string | undefined>();
  const [showValidationError, setShowValidationError] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isEditing = !!initialEvaluator;

  const [create] =
    useMutation<DecisionDatasetEvaluatorForm_createMutation>(graphql`
      mutation DecisionDatasetEvaluatorForm_createMutation(
        $input: CreateDatasetDecisionEvaluatorInput!
        $connectionIds: [ID!]!
      ) {
        createDatasetDecisionEvaluator(input: $input) {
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
            ...DatasetEvaluatorsTable_row
          }
        }
      }
    `);
  const [update] =
    useMutation<DecisionDatasetEvaluatorForm_updateMutation>(graphql`
      mutation DecisionDatasetEvaluatorForm_updateMutation(
        $input: UpdateDatasetDecisionEvaluatorInput!
      ) {
        updateDatasetDecisionEvaluator(input: $input) {
          evaluator {
            id
            name
            description
            inputMapping {
              literalMapping
              pathMapping
            }
            ...DatasetEvaluatorsTable_row
          }
        }
      }
    `);

  const defaultTitle = useDatasetEvaluatorDialogTitle({
    mode: isEditing ? "update" : "create",
    kindLabel: "decision",
  });
  const title = titleOverride ?? defaultTitle;

  const onSubmit = async () => {
    if (!isDraftReady) return;
    setSubmitError(undefined);
    setShowValidationError(false);
    try {
      let id: string;
      if (datasetEvaluatorId) {
        const input = await buildUpdateInput(bindingName);
        setIsSubmitting(true);
        const result = await commitAsync(update, {
          input: { ...input, datasetEvaluatorId },
        });
        id = result.updateDatasetDecisionEvaluator.evaluator.id;
      } else {
        const input = await buildCreateInput(bindingName);
        setIsSubmitting(true);
        const result = await commitAsync(create, {
          input: { ...input, datasetId },
          connectionIds: updateConnectionIds,
        });
        id = result.createDatasetDecisionEvaluator.evaluator.id;
      }
      notifySuccess({
        title: isEditing ? "Evaluator updated" : "Evaluator created",
      });
      onSaved?.(id);
      onClose();
    } catch (error) {
      if (error instanceof DecisionEvaluatorValidationError) {
        setShowValidationError(true);
      } else {
        setSubmitError(getMutationErrorMessage(error));
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const switchToLlm =
    onSwitchToLlm && !isEditing
      ? (model: ModelMenuValue) =>
          onSwitchToLlm({
            draft: readDecisionEvaluatorDraft({
              playgroundState: playgroundStore.getState(),
              policy: draft.policy,
            }),
            fields: pickEvaluatorKindSharedFields(store.getState().evaluator),
            model,
          })
      : null;

  return (
    <EvaluatorModelTypeSwitchProvider value={switchToLlm}>
      <EvaluatorPreviewOutputConfigsProvider
        value={{
          outputConfigs: deriveDecisionOutputConfigs(
            draft.questions,
            draft.policy
          ),
        }}
      >
        <EvaluatorFormDialogContent
          title={title}
          submitLabel={isEditing ? "Update" : "Create"}
          onSubmit={() => void onSubmit()}
          isSubmitting={isSubmitting}
          isSubmitDisabled={!isDraftReady}
          error={submitError ?? draft.loadError}
          errorTitle={
            isEditing
              ? "Failed to update evaluator"
              : "Failed to create evaluator"
          }
          banner={showValidationError ? <EvaluatorValidationBanner /> : null}
          left={
            <>
              <EvaluatorNameAndDescriptionFields isNameRequired />
              <DecisionEvaluatorForm
                draft={draft}
                isDisabled={isSubmitting}
                scoringDescription="Turn each answer into the score this dataset records, and which answers are good."
                sharedEvaluatorNote={`${otherBindingCount > 0 ? `${otherBindingCount} other dataset evaluators use it. ` : ""}Input mappings apply only to this dataset.`}
              />
            </>
          }
          leftDock={
            <EvaluatorRecordInputMappingDock
              recordKind="dataset"
              evaluatorKind="decision"
              canDescribeInputs={false}
            />
          }
          right={
            <DatasetEvaluatorTestBench decision={toDecisionPreview(draft)} />
          }
          renderInputVariables={(form) => (
            <EvaluatorInputVariablesProvider variables={draft.variables}>
              {form}
            </EvaluatorInputVariablesProvider>
          )}
          submitButtonProps={{
            "data-testid": "decision-evaluator-form-submit-button",
            "data-mode": isEditing ? "update" : "create",
          }}
        />
      </EvaluatorPreviewOutputConfigsProvider>
    </EvaluatorModelTypeSwitchProvider>
  );
}
