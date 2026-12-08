import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import type * as ReactRelay from "react-relay";
import type * as RelayRuntime from "relay-runtime";

import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";
import { AgentProvider } from "@phoenix/contexts/AgentContext";
import {
  EvaluatorStoreProvider,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import {
  DEFAULT_CODE_EVALUATOR_STORE_VALUES,
  EVALUATOR_MAPPING_SOURCE_DEFAULT,
  type EvaluatorStore,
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

type SubscriptionConfig = {
  variables: { input: { subjects: PreviewSubject[] } };
  onNext: (response: object) => void;
  onCompleted: () => void;
};

const scored = (key: string) => ({
  evaluatorPreview: {
    key,
    error: null,
    results: [
      {
        evaluatorName: "exact-match",
        error: null,
        annotation: {
          name: "exact-match",
          label: null,
          score: 1,
          explanation: null,
          decision: null,
        },
      },
    ],
  },
});

let evaluatorStore: { getState: () => EvaluatorStore };

function CaptureEvaluatorStore({
  onCapture,
}: {
  onCapture: (store: typeof evaluatorStore) => void;
}) {
  onCapture(useEvaluatorStoreInstance());
  return null;
}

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
                <CaptureEvaluatorStore
                  onCapture={(store) => (evaluatorStore = store)}
                />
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
  const subscription = (index: number) =>
    subscribe.mock.calls[index][0] as SubscriptionConfig;
  const testedSubjects = (index = 0): PreviewSubject[] =>
    subscription(index).variables.input.subjects;
  const countStaleRows = () =>
    document.querySelectorAll("tbody [data-stale='true']").length;
  async function testAllAndScore() {
    await click("Test all 2");
    const stream = subscription(0);
    await act(async () => {
      stream.onNext(scored("example-1"));
      stream.onNext(scored("example-2"));
      stream.onCompleted();
    });
  }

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

  it("marks every example's result stale when the shared task output changes", async () => {
    await testAllAndScore();
    expect(countStaleRows()).toBe(0);
    await click("Edit output");
    expect(countStaleRows()).toBe(2);
  });

  it("marks only the focused example's result stale when its own data changes", async () => {
    await testAllAndScore();
    await click("Edit reference");
    expect(countStaleRows()).toBe(1);
  });

  it("shows and tests the payload PXI set on the focused example", async () => {
    const payload = {
      input: { question: "3 + 3" },
      output: { answer: "6" },
      reference: { answer: "6" },
      metadata: { topic: "math" },
    };
    await act(async () => evaluatorStore.getState().setTestPayload(payload));
    await click("Test all 2");
    const [first, second] = testedSubjects();
    expect(first).toEqual({ key: "example-1", context: payload });
    expect(second.context).toMatchObject({
      input: { question: "capital of France" },
      output: { answer: "6" },
    });
  });
});
