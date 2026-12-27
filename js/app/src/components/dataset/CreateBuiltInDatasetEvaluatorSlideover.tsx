import { css } from "@emotion/react";
import { Suspense, useMemo, useState } from "react";
import { graphql, useLazyLoadQuery, useMutation } from "react-relay";
import invariant from "tiny-invariant";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/approval";
import { DialogContent, Flex, Loading } from "@phoenix/components";
import type { ViewportModalOverlayProps } from "@phoenix/components";
import type { CreateBuiltInDatasetEvaluatorSlideover_CreateDatasetBuiltinEvaluatorMutation } from "@phoenix/components/dataset/__generated__/CreateBuiltInDatasetEvaluatorSlideover_CreateDatasetBuiltinEvaluatorMutation.graphql";
import type { CreateBuiltInDatasetEvaluatorSlideover_evaluatorQuery } from "@phoenix/components/dataset/__generated__/CreateBuiltInDatasetEvaluatorSlideover_evaluatorQuery.graphql";
import { EditBuiltInEvaluatorDialogContent } from "@phoenix/components/evaluators/EditBuiltInEvaluatorDialogContent";
import { EvaluatorPlaygroundProvider } from "@phoenix/components/evaluators/EvaluatorPlaygroundProvider";
import {
  EvaluatorSlideover,
  type RegisterDirtyCheck,
} from "@phoenix/components/evaluators/EvaluatorSlideover";
import { useEvaluatorFormDirtyCheck } from "@phoenix/components/evaluators/useEvaluatorFormDirtyCheck";
import {
  buildOutputConfigsInput,
  normalizeInputMapping,
} from "@phoenix/components/evaluators/utils";
import { useNotifySuccess } from "@phoenix/contexts";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import {
  DEFAULT_CODE_EVALUATOR_STORE_VALUES,
  type EvaluatorStoreInstance,
  type EvaluatorStoreProps,
} from "@phoenix/store/evaluatorStore";
import type {
  ClassificationEvaluatorAnnotationConfig,
  ContinuousEvaluatorAnnotationConfig,
} from "@phoenix/types";
import type { Mutable } from "@phoenix/typeUtils";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

export function CreateBuiltInDatasetEvaluatorSlideover({
  evaluatorId,
  updateConnectionIds,
  onEvaluatorCreated,
  datasetId,
  ...props
}: {
  evaluatorId: string | null;
  updateConnectionIds: string[];
  onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
  datasetId: string;
} & Omit<ViewportModalOverlayProps, "children">) {
  return (
    <EvaluatorSlideover title="Add built-in evaluator" {...props}>
      {(close, registerDirtyCheck) => (
        <DialogContent
          css={css`
            min-height: 300px;
          `}
        >
          <Suspense
            fallback={
              <Flex flex={1} alignItems="center">
                <Loading />
              </Flex>
            }
          >
            {evaluatorId && (
              <EvaluatorPlaygroundProvider>
                <CreateBuiltInDatasetEvaluatorSlideoverContent
                  evaluatorId={evaluatorId}
                  onClose={close}
                  registerDirtyCheck={registerDirtyCheck}
                  onEvaluatorCreated={onEvaluatorCreated}
                  datasetId={datasetId}
                  updateConnectionIds={updateConnectionIds}
                />
              </EvaluatorPlaygroundProvider>
            )}
          </Suspense>
        </DialogContent>
      )}
    </EvaluatorSlideover>
  );
}

function CreateBuiltInDatasetEvaluatorSlideoverContent({
  evaluatorId,
  onClose,
  registerDirtyCheck,
  onEvaluatorCreated,
  datasetId,
  updateConnectionIds,
}: {
  evaluatorId: string;
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
  onEvaluatorCreated?: (datasetEvaluatorId: string) => void;
  datasetId: string;
  updateConnectionIds: string[];
}) {
  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
  });
  const notifySuccess = useNotifySuccess();
  const [error, setError] = useState<string | undefined>(undefined);

  const { evaluator } =
    useLazyLoadQuery<CreateBuiltInDatasetEvaluatorSlideover_evaluatorQuery>(
      graphql`
        query CreateBuiltInDatasetEvaluatorSlideover_evaluatorQuery(
          $evaluatorId: ID!
        ) {
          evaluator: node(id: $evaluatorId) {
            id
            ... on Evaluator {
              name
              kind
              isBuiltin
              description
            }
            ... on BuiltInEvaluator {
              inputSchema
              outputConfigs {
                ... on CategoricalAnnotationConfig {
                  name
                  description
                  annotationType
                  optimizationDirection
                  values {
                    label
                    score
                  }
                }
                ... on ContinuousAnnotationConfig {
                  name
                  description
                  annotationType
                  optimizationDirection
                  lowerBound
                  upperBound
                }
              }
            }
          }
        }
      `,
      { evaluatorId }
    );
  invariant(evaluator, "evaluator is required");

  const [createDatasetBuiltInEvaluator, isCreatingDatasetBuiltInEvaluator] =
    useMutation<CreateBuiltInDatasetEvaluatorSlideover_CreateDatasetBuiltinEvaluatorMutation>(
      graphql`
        mutation CreateBuiltInDatasetEvaluatorSlideover_CreateDatasetBuiltinEvaluatorMutation(
          $input: CreateDatasetBuiltinEvaluatorInput!
          $connectionIds: [ID!]!
        ) {
          createDatasetBuiltinEvaluator(input: $input) {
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
              ...PlaygroundDatasetSection_evaluator
              ...DatasetEvaluatorsTable_row
            }
          }
        }
      `
    );

  const initialState = useMemo(() => {
    invariant(evaluator.name, "evaluator name is required");
    if (evaluator.kind === "BUILTIN") {
      const name = evaluator.name;
      // Map all output configs from the evaluator to the store format
      const outputConfigs = (evaluator.outputConfigs ?? []).map(
        (config) =>
          config as Mutable<
            | ContinuousEvaluatorAnnotationConfig
            | ClassificationEvaluatorAnnotationConfig
          >
      );
      return {
        ...DEFAULT_CODE_EVALUATOR_STORE_VALUES,
        dataset: {
          readonly: true,
          id: datasetId,
          selectedExampleId: null,
          selectedSplitIds: [],
        },
        evaluator: {
          ...DEFAULT_CODE_EVALUATOR_STORE_VALUES.evaluator,
          id: evaluator.id,
          globalName: evaluator.name,
          name,
          description: evaluator.description ?? "",
          kind: evaluator.kind,
          isBuiltin: true,
        },
        // Initialize with all output configs from the evaluator
        outputConfigs,
      } satisfies EvaluatorStoreProps;
    }
    return null;
  }, [evaluator, datasetId]);

  if (!initialState) {
    throw new Error(
      `EvaluatorConfigDialogContent: unexpected evaluator kind: ${evaluator?.kind}`
    );
  }

  const onAddEvaluator = (
    store: EvaluatorStoreInstance
  ): Promise<EvaluatorSubmitResult> => {
    setError(undefined);
    const {
      evaluator: { inputMapping, name, description },
      outputConfigs,
    } = store.getState();

    const normalizedDescription = description.trim();

    return new Promise((resolve) =>
      createDatasetBuiltInEvaluator({
        variables: {
          input: {
            datasetId,
            evaluatorId: evaluator.id,
            name,
            inputMapping: normalizeInputMapping(inputMapping),
            outputConfigs: buildOutputConfigsInput(outputConfigs),
            description: normalizedDescription,
          },
          connectionIds: updateConnectionIds,
        },
        onCompleted: (response) => {
          const createdId = response.createDatasetBuiltinEvaluator.evaluator.id;
          onEvaluatorCreated?.(createdId);
          notifySuccess({
            title: "Evaluator created",
          });
          onClose();
          resolve({
            ok: true,
            acceptedBy: "user",
            evaluator: { id: createdId, name },
          });
        },
        onError: (error) => {
          const message =
            getErrorMessagesFromRelayMutationError(error)?.join("\n") ??
            error.message;
          setError(message);
          resolve({ ok: false, error: message });
        },
      })
    );
  };

  return (
    <EvaluatorStoreProvider initialState={initialState}>
      {({ store }) => {
        trackStoreForDirtyCheck(store);
        return (
          <EditBuiltInEvaluatorDialogContent
            onClose={onClose}
            evaluatorInputSchema={evaluator.inputSchema}
            onSubmit={() => onAddEvaluator(store)}
            isSubmitting={isCreatingDatasetBuiltInEvaluator}
            mode="create"
            error={error}
          />
        );
      }}
    </EvaluatorStoreProvider>
  );
}
