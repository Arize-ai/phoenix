import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import type * as ReactRelay from "react-relay";
import type * as RelayRuntime from "relay-runtime";

import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";
import { AgentProvider } from "@phoenix/contexts/AgentContext";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import {
  DEFAULT_CODE_EVALUATOR_STORE_VALUES,
  EVALUATOR_MAPPING_SOURCE_DEFAULT,
} from "@phoenix/store/evaluatorStore";
import type { DatasetEvaluatorMappingSource } from "@phoenix/types";

const { subscribe } = vi.hoisted(() => ({ subscribe: vi.fn() }));
vi.mock("react-relay", async (importOriginal) => ({
  ...(await importOriginal<typeof ReactRelay>()),
  useRelayEnvironment: () => ({}),
  useLazyLoadQuery: () => ({
    dataset: { name: "golden", exampleCount: 2 },
  }),
  usePaginationFragment: () => ({
    data: {
      examples: {
        edges: [
          {
            example: {
              id: "example-1",
              externalId: null,
              revision: {
                input: { question: "2 + 2" },
                output: { answer: "4" },
                metadata: { topic: "math" },
              },
            },
          },
          {
            example: {
              id: "example-2",
              externalId: null,
              revision: {
                input: { question: "capital of France" },
                output: { answer: "Paris" },
                metadata: { topic: "geography" },
              },
            },
          },
        ],
      },
    },
    hasNext: false,
    isLoadingNext: false,
    loadNext: vi.fn(),
  }),
}));
vi.mock("relay-runtime", async (importOriginal) => ({
  ...(await importOriginal<typeof RelayRuntime>()),
  readInlineData: (_fragment: unknown, fragmentRef: unknown) => fragmentRef,
  requestSubscription: (_environment: unknown, config: object) => {
    subscribe(config);
    return { dispose: vi.fn() };
  },
}));
vi.mock("@phoenix/contexts/CredentialsContext", () => ({
  useCredentialsContext: (selector: (state: object) => unknown) => selector({}),
}));
vi.mock("@phoenix/components/evaluators/EvaluatorMappingSourceEditor", () => ({
  EvaluatorMappingSourceEditor: ({
    onFieldChange,
  }: {
    onFieldChange: (field: string, value: Record<string, unknown>) => void;
  }) => (
    <>
      <button onClick={() => onFieldChange("output", { answer: "5" })}>
        Edit output
      </button>
      <button onClick={() => onFieldChange("reference", { answer: "four" })}>
        Edit reference
      </button>
    </>
  ),
}));

type PreviewSubject = { key: string; context: DatasetEvaluatorMappingSource };

describe("DatasetEvaluatorTestBench", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(async () => {
    vi.clearAllMocks();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    await act(async () =>
      root.render(
        <ThemeContext.Provider
          value={{
            theme: "light",
            themeMode: "light",
            systemTheme: "light",
            setThemeMode: vi.fn(),
          }}
        >
          <AgentProvider>
            <EvaluatorStoreProvider
              initialState={{
                ...DEFAULT_CODE_EVALUATOR_STORE_VALUES,
                evaluator: {
                  ...DEFAULT_CODE_EVALUATOR_STORE_VALUES.evaluator,
                  inputMapping: {
                    pathMapping: {
                      expected: "reference.answer",
                      actual: "output",
                    },
                    literalMapping: {},
                  },
                },
                dataset: {
                  id: "dataset-1",
                  readonly: false,
                  selectedExampleId: null,
                  selectedSplitIds: [],
                },
              }}
            >
              <EvaluatorInputVariablesProvider
                variables={["expected", "actual"]}
              >
                <DatasetEvaluatorTestBench builtInEvaluatorId="exact-match" />
              </EvaluatorInputVariablesProvider>
            </EvaluatorStoreProvider>
          </AgentProvider>
        </ThemeContext.Provider>
      )
    );
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });
  async function click(label: string) {
    const button = Array.from(document.querySelectorAll("button")).find(
      (candidate) => candidate.textContent?.trim() === label
    );
    expect(button, label).toBeDefined();
    await act(async () => button?.click());
  }
  const testedSubjects = (): PreviewSubject[] =>
    subscribe.mock.calls[0][0].variables.input.subjects;

  it("tests each example's own data against the sample task output", async () => {
    await click("Test all 2");
    expect(testedSubjects()).toEqual([
      {
        key: "example-1",
        context: {
          input: { question: "2 + 2" },
          output: EVALUATOR_MAPPING_SOURCE_DEFAULT.output,
          reference: { answer: "4" },
          metadata: { topic: "math" },
        },
      },
      {
        key: "example-2",
        context: {
          input: { question: "capital of France" },
          output: EVALUATOR_MAPPING_SOURCE_DEFAULT.output,
          reference: { answer: "Paris" },
          metadata: { topic: "geography" },
        },
      },
    ]);
  });

  it("shares a task output edit across examples and keeps other edits to the focused one", async () => {
    await click("Edit output");
    await click("Edit reference");
    await click("Test all 2");
    const [first, second] = testedSubjects();
    expect(first.context).toMatchObject({
      output: { answer: "5" },
      reference: { answer: "four" },
    });
    expect(second.context).toMatchObject({
      output: { answer: "5" },
      reference: { answer: "Paris" },
    });
  });
});
