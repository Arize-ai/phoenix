import type { Meta, StoryObj } from "@storybook/react";
import { useState } from "react";
import { RelayEnvironmentProvider } from "react-relay";
import {
  Environment,
  Network,
  Observable,
  RecordSource,
  Store,
} from "relay-runtime";
import { userEvent, within } from "storybook/test";

import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";
import type {
  EvaluatorPreviewInput,
  EvaluatorPreviewSubjectResult,
} from "@phoenix/components/evaluators/useEvaluatorPreview";
import { AgentProvider } from "@phoenix/contexts/AgentContext";
import { CredentialsProvider } from "@phoenix/contexts/CredentialsContext";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import { DEFAULT_CODE_EVALUATOR_STORE_VALUES } from "@phoenix/store/evaluatorStore";

const DATASET_ID = "RGF0YXNldDox";

const EXAMPLES = [
  {
    question: "How long do I have to return unused merchandise?",
    answer: "30 calendar days after delivery.",
    topic: "returns",
  },
  {
    question: "Is shipping refunded when I return an item?",
    answer: "No. Shipping fees are reviewed separately from the refund.",
    topic: "returns",
  },
  {
    question: "When will order-1001 arrive?",
    answer: "It is in transit; a carrier trace opens after two business days.",
    topic: "shipping",
  },
  {
    question: "Can I change the address on an order that has shipped?",
    answer: "No. Contact the carrier to redirect the package.",
    topic: "shipping",
  },
  {
    question: "How long does a refund take to post?",
    answer: "Three to seven business days after inspection.",
    topic: "refunds",
  },
].map(({ question, answer, topic }, index) => ({
  id: `RGF0YXNldEV4YW1wbGU6${index + 1}`,
  externalId: `support-qa-${String(index + 1).padStart(3, "0")}`,
  input: { question },
  output: { answer },
  metadata: { topic },
}));

const EXAMPLE_COUNT = 24;

const SOURCE_CODE = `def evaluate(output, reference):
    return {"score": float(output == reference)}`;

type PreviewOutputResult = EvaluatorPreviewSubjectResult["results"][number];

function annotationResult({
  score,
  label,
  explanation = null,
}: {
  score: number;
  label: string;
  explanation?: string | null;
}): PreviewOutputResult {
  return {
    evaluatorName: "correctness",
    annotation: {
      id: `annotation-${label}-${score}`,
      name: "correctness",
      score,
      label,
      explanation,
      decision: null,
    },
    error: null,
  };
}

const RESULTS_BY_EXAMPLE_ID: Partial<Record<string, PreviewOutputResult[]>> = {
  [EXAMPLES[0].id]: [annotationResult({ score: 1, label: "correct" })],
  [EXAMPLES[1].id]: [
    annotationResult({
      score: 0,
      label: "incorrect",
      explanation:
        "The output promises a shipping refund the policy rules out.",
    }),
  ],
  [EXAMPLES[2].id]: [
    {
      evaluatorName: "correctness",
      annotation: null,
      error: "ZeroDivisionError: division by zero",
    },
  ],
};

function createDatasetEvaluatorEnvironment() {
  return new Environment({
    network: Network.create(
      async () => ({
        data: {
          dataset: {
            __typename: "Dataset",
            id: DATASET_ID,
            name: "support-qa",
            exampleCount: EXAMPLE_COUNT,
            examples: {
              edges: EXAMPLES.map(
                ({ id, externalId, input, output, metadata }) => ({
                  example: {
                    id,
                    externalId,
                    revision: { input, output, metadata },
                  },
                  cursor: id,
                  node: { __typename: "DatasetExample", id },
                })
              ),
              pageInfo: {
                endCursor: EXAMPLES[EXAMPLES.length - 1].id,
                hasNextPage: true,
              },
            },
          },
        },
      }),
      (_request, variables) =>
        Observable.create((sink) => {
          const { subjects } = variables.input as EvaluatorPreviewInput;
          for (const { key } of subjects) {
            sink.next({
              data: {
                evaluatorPreview: {
                  key,
                  error: null,
                  results: RESULTS_BY_EXAMPLE_ID[key] ?? [
                    annotationResult({ score: 1, label: "correct" }),
                  ],
                },
              },
            });
          }
          sink.complete();
        })
    ),
    store: new Store(new RecordSource()),
  });
}

function CodeEvaluatorTestBench({ variables }: { variables: string[] }) {
  const [environment] = useState(createDatasetEvaluatorEnvironment);
  return (
    <RelayEnvironmentProvider environment={environment}>
      <CredentialsProvider>
        <AgentProvider>
          <EvaluatorStoreProvider
            initialState={{
              ...DEFAULT_CODE_EVALUATOR_STORE_VALUES,
              evaluator: {
                ...DEFAULT_CODE_EVALUATOR_STORE_VALUES.evaluator,
                name: "correctness",
                globalName: "correctness",
              },
              dataset: {
                id: DATASET_ID,
                readonly: false,
                selectedExampleId: null,
                selectedSplitIds: [],
              },
            }}
          >
            <EvaluatorInputVariablesProvider variables={variables}>
              <div
                style={{
                  display: "flex",
                  flexDirection: "column",
                  height: 720,
                }}
              >
                <DatasetEvaluatorTestBench
                  inlineCode={{
                    language: "PYTHON",
                    sourceCode: SOURCE_CODE,
                    sandboxConfigId: "U2FuZGJveENvbmZpZzox",
                  }}
                  agentTest={{ kind: "code", isDraftMounted: () => true }}
                />
              </div>
            </EvaluatorInputVariablesProvider>
          </EvaluatorStoreProvider>
        </AgentProvider>
      </CredentialsProvider>
    </RelayEnvironmentProvider>
  );
}

const meta = {
  title: "Domains/Evaluators/Dataset Evaluator Test Bench",
  component: DatasetEvaluatorTestBench,
  parameters: {
    layout: "padded",
    themeLayout: "column",
    controls: { disable: true },
  },
} satisfies Meta<typeof DatasetEvaluatorTestBench>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {
  tags: ["updated", "incomplete", "unreviewed"],
  render: () => <CodeEvaluatorTestBench variables={["output", "reference"]} />,
};

export const Tested: Story = {
  tags: ["updated", "incomplete", "unreviewed"],
  render: () => <CodeEvaluatorTestBench variables={["output", "reference"]} />,
  play: async ({ canvasElement }) => {
    const testAllButtons = await within(canvasElement).findAllByRole("button", {
      name: /^Test all/,
    });
    for (const testAllButton of testAllButtons) {
      await userEvent.click(testAllButton);
    }
  },
};

export const Unmapped: Story = {
  name: "Unmapped variable",
  tags: ["updated", "incomplete", "unreviewed"],
  render: () => (
    <CodeEvaluatorTestBench variables={["output", "reference", "rubric"]} />
  ),
};
