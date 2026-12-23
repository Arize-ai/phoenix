import { useState } from "react";
import { graphql, useLazyLoadQuery, useMutation } from "react-relay";
import invariant from "tiny-invariant";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/codeEvaluatorDraft";
import { Empty, Flex } from "@phoenix/components";
import type { ViewportModalOverlayProps } from "@phoenix/components";
import type { EditCodeDatasetEvaluatorSlideover_createCodeEvaluatorVersionMutation } from "@phoenix/components/dataset/__generated__/EditCodeDatasetEvaluatorSlideover_createCodeEvaluatorVersionMutation.graphql";
import type { EditCodeDatasetEvaluatorSlideover_datasetEvaluatorQuery } from "@phoenix/components/dataset/__generated__/EditCodeDatasetEvaluatorSlideover_datasetEvaluatorQuery.graphql";
import type { EditCodeDatasetEvaluatorSlideover_patchCodeEvaluatorMutation } from "@phoenix/components/dataset/__generated__/EditCodeDatasetEvaluatorSlideover_patchCodeEvaluatorMutation.graphql";
import type { EditCodeDatasetEvaluatorSlideover_updateDatasetCodeEvaluatorMutation } from "@phoenix/components/dataset/__generated__/EditCodeDatasetEvaluatorSlideover_updateDatasetCodeEvaluatorMutation.graphql";
import { createDefaultFreeformOutputConfig } from "@phoenix/components/evaluators/CodeEvaluatorAnnotationSection";
import { mapSandboxConfigOptions } from "@phoenix/components/evaluators/CodeEvaluatorLanguageSandboxFields";
import { extractCodeEvaluatorVariables } from "@phoenix/components/evaluators/codeEvaluatorUtils";
import { EditCodeEvaluatorDialogContent } from "@phoenix/components/evaluators/EditCodeEvaluatorDialogContent";
import {
  EvaluatorSlideover,
  type RegisterDirtyCheck,
} from "@phoenix/components/evaluators/EvaluatorSlideover";
import {
  buildInputSchemaInput,
  buildOutputConfigsInput,
  getInputDescriptionsFromSchema,
  normalizeInputMapping,
} from "@phoenix/components/evaluators/utils";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import { useNotifySuccess } from "@phoenix/contexts/NotificationContext";
import {
  EVALUATOR_MAPPING_SOURCE_DEFAULT,
  type EvaluatorStoreInstance,
  type EvaluatorStoreProps,
} from "@phoenix/store/evaluatorStore";
import type {
  ClassificationEvaluatorAnnotationConfig,
  ContinuousEvaluatorAnnotationConfig,
  FreeformEvaluatorAnnotationConfig,
} from "@phoenix/types";
import type { Mutable } from "@phoenix/typeUtils";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

type EditCodeDatasetEvaluatorSlideoverProps = {
  datasetEvaluatorId?: string | null;
  datasetId: string;
  updateConnectionIds?: string[];
  onUpdate?: () => void;
} & Omit<ViewportModalOverlayProps, "children">;

export function EditCodeDatasetEvaluatorSlideover({
  datasetEvaluatorId,
  datasetId,
  updateConnectionIds,
  onUpdate,
  ...props
}: EditCodeDatasetEvaluatorSlideoverProps) {
  return (
    <EvaluatorSlideover title="Edit code evaluator" {...props}>
      {(close, registerDirtyCheck) =>
        datasetEvaluatorId && (
          <EditCodeDatasetEvaluatorSlideoverContent
            datasetEvaluatorId={datasetEvaluatorId}
            onClose={close}
            registerDirtyCheck={registerDirtyCheck}
            datasetId={datasetId}
            updateConnectionIds={updateConnectionIds}
            onUpdate={onUpdate}
          />
        )
      }
    </EvaluatorSlideover>
  );
}

function EditCodeDatasetEvaluatorSlideoverContent({
  datasetEvaluatorId,
  onClose,
  registerDirtyCheck,
  datasetId,
  updateConnectionIds,
  onUpdate,
}: {
  datasetEvaluatorId: string;
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
  datasetId: string;
  updateConnectionIds?: string[];
  onUpdate?: () => void;
}) {
  const notifySuccess = useNotifySuccess();
  const [error, setError] = useState<string | undefined>();
  const data =
    useLazyLoadQuery<EditCodeDatasetEvaluatorSlideover_datasetEvaluatorQuery>(
      graphql`
        query EditCodeDatasetEvaluatorSlideover_datasetEvaluatorQuery(
          $datasetEvaluatorId: ID!
          $datasetId: ID!
        ) {
          dataset: node(id: $datasetId) {
            id
            ... on Dataset {
              datasetEvaluator(datasetEvaluatorId: $datasetEvaluatorId) {
                id
                name
                description
                inputMapping {
                  literalMapping
                  pathMapping
                }
                outputConfigs {
                  __typename
                  ... on CategoricalAnnotationConfig {
                    name
                    description
                    optimizationDirection
                    values {
                      label
                      score
                    }
                  }
                  ... on ContinuousAnnotationConfig {
                    name
                    description
                    optimizationDirection
                    lowerBound
                    upperBound
                  }
                  ... on FreeformAnnotationConfig {
                    name
                    description
                    optimizationDirection
                    threshold
                    lowerBound
                    upperBound
                  }
                }
                evaluator {
                  id
                  kind
                  ... on CodeEvaluator {
                    name
                    description
                    codeInputSchema: inputSchema
                    language
                    sandboxConfig {
                      id
                    }
                    outputConfigs {
                      __typename
                      ... on CategoricalAnnotationConfig {
                        name
                        description
                        optimizationDirection
                        values {
                          label
                          score
                        }
                      }
                      ... on ContinuousAnnotationConfig {
                        name
                        description
                        optimizationDirection
                        lowerBound
                        upperBound
                      }
                      ... on FreeformAnnotationConfig {
                        name
                        description
                        optimizationDirection
                        threshold
                        lowerBound
                        upperBound
                      }
                    }
                    currentVersion {
                      sourceCode
                    }
                  }
                }
              }
            }
          }
          sandboxProviders {
            backendType
            supportedLanguages
            enabled
            configs {
              id
              name
              description
              language
              timeout
              config {
                envVars {
                  name
                  secretKey
                }
                internetAccess {
                  mode
                }
                dependencies {
                  packages
                }
              }
            }
          }
          sandboxBackends {
            backendType
            status
            supportsEnvVars
            internetAccess
            supportsDependencies
          }
        }
      `,
      { datasetEvaluatorId, datasetId },
      { fetchPolicy: "network-only" }
    );
  const { dataset, sandboxProviders, sandboxBackends } = data;
  invariant(dataset, "dataset is required");
  const datasetEvaluator = dataset.datasetEvaluator;
  invariant(datasetEvaluator, "dataset evaluator is required");
  const evaluator = datasetEvaluator.evaluator;
  invariant(evaluator.kind === "CODE", "expected code evaluator");
  const sandboxConfigs = mapSandboxConfigOptions(
    sandboxProviders,
    sandboxBackends
  );
  const initialSandboxConfigId = evaluator.sandboxConfig?.id ?? null;

  const [patchCodeEvaluator, isPatchingCodeEvaluator] =
    useMutation<EditCodeDatasetEvaluatorSlideover_patchCodeEvaluatorMutation>(
      graphql`
        mutation EditCodeDatasetEvaluatorSlideover_patchCodeEvaluatorMutation(
          $input: PatchCodeEvaluatorInput!
        ) {
          patchCodeEvaluator(input: $input) {
            evaluator {
              id
            }
          }
        }
      `
    );
  const [createCodeEvaluatorVersion, isCreatingCodeEvaluatorVersion] =
    useMutation<EditCodeDatasetEvaluatorSlideover_createCodeEvaluatorVersionMutation>(
      graphql`
        mutation EditCodeDatasetEvaluatorSlideover_createCodeEvaluatorVersionMutation(
          $input: CreateCodeEvaluatorVersionInput!
        ) {
          createCodeEvaluatorVersion(input: $input) {
            evaluator {
              id
              ... on CodeEvaluator {
                currentVersion {
                  id
                }
              }
            }
          }
        }
      `
    );
  const [updateDatasetCodeEvaluator, isUpdatingDatasetCodeEvaluator] =
    useMutation<EditCodeDatasetEvaluatorSlideover_updateDatasetCodeEvaluatorMutation>(
      graphql`
        mutation EditCodeDatasetEvaluatorSlideover_updateDatasetCodeEvaluatorMutation(
          $input: UpdateDatasetCodeEvaluatorInput!
          $connectionIds: [ID!]!
        ) {
          updateDatasetCodeEvaluator(input: $input) {
            evaluator
              @appendNode(
                connections: $connectionIds
                edgeTypeName: "DatasetEvaluatorEdge"
              ) {
              ...DatasetEvaluatorsTable_row
              ...PlaygroundDatasetSection_evaluator
              ...CodeDatasetEvaluatorDetails_datasetEvaluator
              id
            }
          }
        }
      `
    );

  // currentVersion is nullable on the schema (a CodeEvaluator can exist
  // without any version: fixtures, backfills, partial-commit recovery.
  // Render a bounded missing-version state instead of throwing.
  const currentVersion = evaluator.currentVersion;
  if (!currentVersion || !currentVersion.sourceCode) {
    return (
      <Flex flex={1} alignItems="center" justifyContent="center">
        <Empty message="This code evaluator has no current version yet." />
      </Flex>
    );
  }
  invariant(evaluator.language, "code evaluator language is required");
  const evaluatorLanguage = evaluator.language;
  const evaluatorSourceCode = currentVersion.sourceCode;

  const loadedOutputConfigs = (
    datasetEvaluator.outputConfigs?.length
      ? datasetEvaluator.outputConfigs
      : evaluator.outputConfigs?.length
        ? evaluator.outputConfigs
        : [createDefaultFreeformOutputConfig(datasetEvaluator.name ?? "")]
  ) as Mutable<
    | ContinuousEvaluatorAnnotationConfig
    | ClassificationEvaluatorAnnotationConfig
    | FreeformEvaluatorAnnotationConfig
  >[];
  const initialInputDescriptions = getInputDescriptionsFromSchema(
    evaluator.codeInputSchema
  );
  const initialState: EvaluatorStoreProps = {
    evaluator: {
      id: evaluator.id,
      globalName: evaluator.name ?? datasetEvaluator.name ?? "",
      name: datasetEvaluator.name ?? evaluator.name ?? "",
      description: datasetEvaluator.description ?? evaluator.description ?? "",
      inputMapping: datasetEvaluator.inputMapping,
      kind: "CODE",
      isBuiltin: false,
      includeExplanation: false,
      inputDescriptions: initialInputDescriptions,
    },
    datasetEvaluator: {
      id: datasetEvaluatorId,
    },
    outputConfigs: loadedOutputConfigs,
    dataset: {
      readonly: true,
      id: datasetId,
      selectedExampleId: null,
      selectedSplitIds: [],
    },
    evaluatorMappingSource: {
      recordKind: "dataset",
      source: EVALUATOR_MAPPING_SOURCE_DEFAULT,
    },
    showPromptPreview: false,
  };

  const onSubmit = (
    store: EvaluatorStoreInstance,
    payload: {
      language: "PYTHON" | "TYPESCRIPT";
      sourceCode: string;
      sandboxConfigId?: string | null;
    }
  ): Promise<EvaluatorSubmitResult> => {
    setError(undefined);
    const {
      evaluator: {
        name,
        globalName,
        description,
        inputMapping,
        inputDescriptions,
        id: evaluatorId,
      },
      outputConfigs,
    } = store.getState();
    const variables = extractCodeEvaluatorVariables({
      language: payload.language,
      sourceCode: payload.sourceCode,
    });
    const inputSchema = buildInputSchemaInput({ variables, inputDescriptions });
    const isInputSchemaChanged =
      JSON.stringify(inputSchema) !==
      JSON.stringify(
        buildInputSchemaInput({
          variables,
          inputDescriptions: initialInputDescriptions,
        })
      );
    invariant(evaluatorId, "evaluator id is required");
    const normalizedName = name.trim();
    const normalizedGlobalName = globalName.trim();
    const normalizedDescription = description.trim() || undefined;
    const normalizedInputMapping = normalizeInputMapping(inputMapping);

    return new Promise<EvaluatorSubmitResult>((resolve) => {
      const fail = (mutationError: Error) => {
        const flattened =
          getErrorMessagesFromRelayMutationError(mutationError)?.join("\n") ??
          mutationError.message;
        setError(flattened);
        resolve({ ok: false, error: flattened });
      };
      // Sandbox rebinding lives exclusively on patchCodeEvaluator; the version
      // row carries no sandbox snapshot.
      patchCodeEvaluator({
        variables: {
          input: {
            id: evaluatorId,
            name: normalizedGlobalName,
            description: normalizedDescription,
            outputConfigs: buildOutputConfigsInput(outputConfigs),
            inputMapping: normalizedInputMapping,
            ...(payload.sandboxConfigId !== undefined
              ? { sandboxConfigId: payload.sandboxConfigId }
              : {}),
          },
        },
        onCompleted: () => {
          createCodeEvaluatorVersion({
            variables: {
              input: {
                codeEvaluatorId: evaluatorId,
                sourceCode: payload.sourceCode,
              },
            },
            onCompleted: () => {
              const bindToDataset = () =>
                updateDatasetCodeEvaluator({
                  variables: {
                    input: {
                      datasetEvaluatorId,
                      name: normalizedName,
                      description: normalizedDescription,
                      outputConfigs: buildOutputConfigsInput(outputConfigs),
                      inputMapping: normalizedInputMapping,
                    },
                    connectionIds: updateConnectionIds ?? [],
                  },
                  onCompleted: () => {
                    notifySuccess({ title: "Evaluator updated" });
                    onClose();
                    onUpdate?.();
                    resolve({
                      ok: true,
                      acceptedBy: "user",
                      evaluator: {
                        id: datasetEvaluatorId,
                        name: normalizedName,
                      },
                    });
                  },
                  onError: fail,
                });
              if (!isInputSchemaChanged) {
                bindToDataset();
                return;
              }
              // Described after the new version, which may add the parameters
              // being described.
              patchCodeEvaluator({
                variables: { input: { id: evaluatorId, inputSchema } },
                onCompleted: () => {
                  bindToDataset();
                },
                onError: fail,
              });
            },
            onError: fail,
          });
        },
        onError: fail,
      });
    });
  };

  return (
    <EvaluatorStoreProvider initialState={initialState}>
      {({ store }) => (
        <EditCodeEvaluatorDialogContent
          onSubmit={(payload) => onSubmit(store, payload)}
          registerDirtyCheck={registerDirtyCheck}
          isSubmitting={
            isCreatingCodeEvaluatorVersion ||
            isPatchingCodeEvaluator ||
            isUpdatingDatasetCodeEvaluator
          }
          mode="update"
          error={error}
          initialLanguage={evaluatorLanguage}
          initialSourceCode={evaluatorSourceCode}
          sandboxConfigs={sandboxConfigs}
          initialSandboxConfigId={initialSandboxConfigId}
          codeEvaluatorNodeId={evaluator.id}
        />
      )}
    </EvaluatorStoreProvider>
  );
}
