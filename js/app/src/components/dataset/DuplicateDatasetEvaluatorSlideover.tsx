import { graphql, useLazyLoadQuery } from "react-relay";
import invariant from "tiny-invariant";

import type { ViewportModalOverlayProps } from "@phoenix/components/core/overlay";
import type {
  DuplicateDatasetEvaluatorSlideoverQuery,
  DuplicateDatasetEvaluatorSlideoverQuery$data,
} from "@phoenix/components/dataset/__generated__/DuplicateDatasetEvaluatorSlideoverQuery.graphql";
import type { DuplicateDatasetEvaluatorSlideoverTakenNamesQuery } from "@phoenix/components/dataset/__generated__/DuplicateDatasetEvaluatorSlideoverTakenNamesQuery.graphql";
import {
  CreateDatasetEvaluatorDialog,
  useDatasetEvaluatorKindSwitch,
} from "@phoenix/components/dataset/CreateDatasetEvaluatorDialog";
import { getEvaluatorCopyName } from "@phoenix/components/evaluators/evaluatorCopyName";
import {
  type EvaluatorDraftSource,
  type EvaluatorDuplicateKind,
  getDuplicateEvaluatorTitle,
  readDecisionEvaluatorDraftSource,
  readLlmEvaluatorDraftSource,
  useEvaluatorDuplicateSeed,
} from "@phoenix/components/evaluators/evaluatorDuplicate";
import type { EvaluatorKindSharedFields } from "@phoenix/components/evaluators/evaluatorKindSwitch";
import {
  EvaluatorSlideover,
  type RegisterDirtyCheck,
} from "@phoenix/components/evaluators/EvaluatorSlideover";
import {
  getInputDescriptionsFromSchema,
  inferIncludeExplanationFromPrompt,
} from "@phoenix/components/evaluators/utils";
import { useFetchedDecisionVersion } from "@phoenix/components/playground/fetchPlaygroundDecision";
import type { AnnotationConfig } from "@phoenix/store/evaluatorStore";

type DuplicateDatasetEvaluatorProps = {
  datasetId: string;
  datasetEvaluatorId: string;
  /** The kind the duplicate is created as. */
  kind: EvaluatorDuplicateKind;
  updateConnectionIds?: string[];
};

type DuplicateDatasetEvaluatorDialogProps = DuplicateDatasetEvaluatorProps & {
  onClose: () => void;
  registerDirtyCheck: RegisterDirtyCheck;
};

/**
 * Creates a duplicate of a dataset evaluator: its definition and input
 * mapping, under a copy of its name, as an LLM or decision evaluator.
 */
export const DuplicateDatasetEvaluatorSlideover = ({
  datasetId,
  datasetEvaluatorId,
  kind,
  updateConnectionIds,
  ...props
}: DuplicateDatasetEvaluatorProps &
  Omit<ViewportModalOverlayProps, "children">) => (
  // The heading names the evaluator duplicated, which loads inside.
  <EvaluatorSlideover title="Duplicate evaluator" {...props}>
    {(close, registerDirtyCheck) => (
      <DuplicateDatasetEvaluator
        datasetId={datasetId}
        datasetEvaluatorId={datasetEvaluatorId}
        kind={kind}
        updateConnectionIds={updateConnectionIds}
        onClose={close}
        registerDirtyCheck={registerDirtyCheck}
      />
    )}
  </EvaluatorSlideover>
);

type DuplicatedDatasetEvaluator = NonNullable<
  NonNullable<
    DuplicateDatasetEvaluatorSlideoverQuery$data["dataset"]
  >["datasetEvaluator"]
>;

function DuplicateDatasetEvaluator({
  datasetId,
  datasetEvaluatorId,
  ...props
}: DuplicateDatasetEvaluatorDialogProps) {
  const data = useLazyLoadQuery<DuplicateDatasetEvaluatorSlideoverQuery>(
    graphql`
      query DuplicateDatasetEvaluatorSlideoverQuery(
        $datasetId: ID!
        $datasetEvaluatorId: ID!
      ) {
        dataset: node(id: $datasetId) {
          ... on Dataset {
            datasetEvaluator(datasetEvaluatorId: $datasetEvaluatorId) {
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
              }
              evaluator {
                __typename
                description
                ... on LLMEvaluator {
                  llmInputSchema: inputSchema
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
                  }
                  promptVersion {
                    templateFormat
                    tools {
                      tools {
                        __typename
                        ... on PromptToolFunction {
                          function {
                            parameters
                          }
                        }
                        ... on PromptToolRaw {
                          raw
                        }
                      }
                    }
                    ...fetchPlaygroundPrompt_promptVersionToInstance_promptVersion
                  }
                }
                ... on DecisionEvaluator {
                  inputSchema
                  scoringConfig {
                    questions {
                      __typename
                      name
                      optimizationDirection
                      ... on DecisionPredicateScoring {
                        threshold
                      }
                      ... on DecisionChoiceScoring {
                        scores {
                          choice
                          score
                        }
                      }
                      ... on DecisionScaleScoring {
                        includeLabel
                      }
                    }
                  }
                  decisionVersion {
                    id
                    decision {
                      id
                    }
                  }
                }
              }
            }
          }
        }
      }
    `,
    { datasetId, datasetEvaluatorId },
    { fetchPolicy: "network-only" }
  );
  const datasetEvaluator = data.dataset.datasetEvaluator;
  invariant(datasetEvaluator, "The dataset evaluator to duplicate is required");
  const { evaluator } = datasetEvaluator;
  if (evaluator.__typename === "DecisionEvaluator") {
    return (
      <DuplicateDecisionDatasetEvaluator
        {...props}
        datasetId={datasetId}
        datasetEvaluator={datasetEvaluator}
      />
    );
  }
  invariant(
    evaluator.__typename === "LLMEvaluator",
    "Only LLM and decision evaluators can be duplicated"
  );
  return (
    <DuplicateLlmDatasetEvaluator
      {...props}
      datasetId={datasetId}
      datasetEvaluator={datasetEvaluator}
    />
  );
}

type DuplicateSourceProps = Omit<
  DuplicateDatasetEvaluatorDialogProps,
  "datasetEvaluatorId"
> & {
  datasetEvaluator: DuplicatedDatasetEvaluator;
};

/** The fields a duplicate keeps of every kind of source, under a copy of its name. */
function useDuplicateSharedFields({
  datasetId,
  datasetEvaluator,
  inputSchema,
}: {
  datasetId: string;
  datasetEvaluator: DuplicatedDatasetEvaluator;
  inputSchema: unknown;
}): EvaluatorKindSharedFields {
  const { name, description, evaluator, inputMapping } = datasetEvaluator;
  const takenNames =
    useLazyLoadQuery<DuplicateDatasetEvaluatorSlideoverTakenNamesQuery>(
      graphql`
        query DuplicateDatasetEvaluatorSlideoverTakenNamesQuery(
          $datasetId: ID!
          $filter: DatasetEvaluatorFilter!
        ) {
          dataset: node(id: $datasetId) {
            ... on Dataset {
              datasetEvaluators(first: 100, filter: $filter) {
                edges {
                  node {
                    name
                  }
                }
              }
            }
          }
        }
      `,
      { datasetId, filter: { col: "name", value: `${name.trim()}_copy` } },
      { fetchPolicy: "network-only" }
    ).dataset.datasetEvaluators?.edges.map(({ node }) => node.name);
  return {
    globalName: getEvaluatorCopyName(name, takenNames ?? []),
    description: description ?? evaluator.description ?? "",
    inputMapping: {
      pathMapping: { ...inputMapping.pathMapping },
      literalMapping: { ...inputMapping.literalMapping },
    },
    inputDescriptions: getInputDescriptionsFromSchema(inputSchema),
  };
}

/** The categorical output configs of a dataset LLM evaluator, as its form holds them. */
function toCategoricalOutputConfigs(
  configs: DuplicatedDatasetEvaluator["outputConfigs"]
): AnnotationConfig[] {
  return configs.flatMap((config) =>
    config.__typename === "CategoricalAnnotationConfig"
      ? [
          {
            name: config.name,
            description: config.description,
            optimizationDirection: config.optimizationDirection,
            values: config.values.map(({ label, score }) => ({
              label,
              score,
            })),
          },
        ]
      : []
  );
}

function DuplicateLlmDatasetEvaluator({
  datasetId,
  datasetEvaluator,
  ...props
}: DuplicateSourceProps) {
  const { evaluator } = datasetEvaluator;
  const fields = useDuplicateSharedFields({
    datasetId,
    datasetEvaluator,
    inputSchema: evaluator.llmInputSchema,
  });
  const { promptVersion } = evaluator;
  invariant(promptVersion, "The LLM evaluator's prompt version is required");
  // The dataset's own output configs override the evaluator's.
  const outputConfigs = toCategoricalOutputConfigs(
    datasetEvaluator.outputConfigs.length > 0
      ? datasetEvaluator.outputConfigs
      : (evaluator.outputConfigs ?? [])
  );
  return (
    <DuplicateDatasetEvaluatorDialog
      {...props}
      datasetId={datasetId}
      sourceName={datasetEvaluator.name}
      source={readLlmEvaluatorDraftSource({
        fields,
        promptVersionRef: promptVersion,
        templateFormat: promptVersion.templateFormat,
        outputConfigs,
        includeExplanation: inferIncludeExplanationFromPrompt(
          promptVersion.tools
        ),
      })}
    />
  );
}

function DuplicateDecisionDatasetEvaluator({
  datasetId,
  datasetEvaluator,
  ...props
}: DuplicateSourceProps) {
  const { evaluator } = datasetEvaluator;
  invariant(
    evaluator.__typename === "DecisionEvaluator" &&
      evaluator.scoringConfig &&
      evaluator.decisionVersion,
    "The decision evaluator's definition is required"
  );
  const fields = useDuplicateSharedFields({
    datasetId,
    datasetEvaluator,
    inputSchema: evaluator.inputSchema,
  });
  const decisionVersion = useFetchedDecisionVersion({
    decisionId: evaluator.decisionVersion.decision.id,
    decisionVersionId: evaluator.decisionVersion.id,
  });
  invariant(decisionVersion, "The decision version no longer exists");
  return (
    <DuplicateDatasetEvaluatorDialog
      {...props}
      datasetId={datasetId}
      sourceName={datasetEvaluator.name}
      source={readDecisionEvaluatorDraftSource({
        fields,
        decisionVersion,
        scoringConfig: evaluator.scoringConfig,
      })}
    />
  );
}

function DuplicateDatasetEvaluatorDialog({
  datasetId,
  sourceName,
  kind,
  updateConnectionIds,
  onClose,
  registerDirtyCheck,
  source,
}: Omit<DuplicateDatasetEvaluatorDialogProps, "datasetEvaluatorId"> & {
  /** The name of the dataset evaluator duplicated. */
  sourceName: string;
  source: EvaluatorDraftSource;
}) {
  const seed = useEvaluatorDuplicateSeed({ source, kind });
  const { kindSwitch, revision, switchKind } =
    useDatasetEvaluatorKindSwitch(seed);
  return (
    <CreateDatasetEvaluatorDialog
      startKind={seed.kind}
      kindSwitch={kindSwitch}
      kindSwitchRevision={revision}
      onSwitchKind={switchKind}
      onClose={onClose}
      registerDirtyCheck={registerDirtyCheck}
      getTitle={(formKind) =>
        getDuplicateEvaluatorTitle({
          sourceName,
          sourceKind: source.kind,
          kind: formKind,
        })
      }
      datasetId={datasetId}
      updateConnectionIds={updateConnectionIds}
    />
  );
}
