import { act } from "react";
import type { Root } from "react-dom/client";
import { createRoot } from "react-dom/client";
import type * as ReactRelay from "react-relay";
import { MemoryRouter } from "react-router";
import type * as RelayRuntime from "relay-runtime";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { AgentProvider } from "@phoenix/contexts/AgentContext";
import { PlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { PreferencesProvider } from "@phoenix/contexts/PreferencesContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import { createPlaygroundStore } from "@phoenix/store/playground";
import { selectSessionUsageTotals } from "@phoenix/store/playground/selectors";

import {
  PlaygroundExampleEditingProvider,
  usePlaygroundExampleEditStore,
} from "../examplesEditing/PlaygroundExampleEditingContext";
import { PlaygroundDatasetExamplesTable } from "../PlaygroundDatasetExamplesTable";
import { PlaygroundDatasetExamplesTableProvider } from "../PlaygroundDatasetExamplesTableContext";
import { PlaygroundDatasetExamplesTablePreferencesProvider } from "../PlaygroundDatasetExamplesTablePreferences";
import { PlaygroundOutput } from "../PlaygroundOutput";

const mocks = vi.hoisted(() => {
  const credentials = {};
  // Stable objects, so the run effects do not restart on every render.
  const dataset = { exampleCount: 2 };
  const examples = {
    data: { examples: { edges: [] } },
    loadNext: () => {},
    hasNext: false,
    isLoadingNext: false,
    refetch: () => {},
  };
  const expectedOutputs = [
    { allExamples: { pageInfo: { hasNextPage: false }, edges: [] } },
    () => {},
  ];
  return {
    requestSubscription: vi.fn(),
    credentials,
    environment: {},
    dataset,
    examples,
    expectedOutputs,
  };
});
vi.mock("relay-runtime", async (importOriginal) => ({
  ...(await importOriginal<typeof RelayRuntime>()),
  requestSubscription: mocks.requestSubscription,
}));
vi.mock("react-relay", async (importOriginal) => ({
  ...(await importOriginal<typeof ReactRelay>()),
  useRelayEnvironment: () => mocks.environment,
  useLazyLoadQuery: () => ({ dataset: mocks.dataset }),
  usePaginationFragment: () => mocks.examples,
  useRefetchableFragment: () => mocks.expectedOutputs,
}));
vi.mock("@phoenix/contexts/CredentialsContext", () => ({
  useCredentialsContext: () => mocks.credentials,
}));
vi.mock("../playgroundUtils", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  getChatCompletionInput: () => ({}),
}));
vi.mock("../experimentsOverDatasetInput", () => ({
  getExperimentsOverDatasetInput: () => ({}),
}));
vi.mock("../RunMetadataFooter", () => ({ RunMetadataFooter: () => null }));

installTestStorage();

function span(id: string, tokenCountTotal: number) {
  return {
    id,
    tokenCountTotal,
    latencyMs: 1,
    costSummary: { total: { cost: 0.25 } },
  };
}

describe("session usage recording", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.clearAllMocks();
    mocks.requestSubscription.mockReturnValue({ dispose: vi.fn() });
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  function createRunningStore() {
    const store = createPlaygroundStore({ modelConfigByProvider: {} });
    store.getState().runPlaygroundInstances();
    return { store, instanceId: store.getState().instances[0].id };
  }

  function render(
    store: ReturnType<typeof createPlaygroundStore>,
    children: React.ReactNode
  ) {
    act(() =>
      root.render(
        <ThemeContext.Provider
          value={{
            theme: "dark",
            themeMode: "dark",
            systemTheme: "dark",
            setThemeMode: vi.fn(),
          }}
        >
          <PreferencesProvider>
            <PlaygroundContext.Provider value={store}>
              {children}
            </PlaygroundContext.Provider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );
  }

  function emit(payload: object) {
    const config = mocks.requestSubscription.mock.calls[0][1];
    act(() => config.onNext(payload));
  }

  it("records a chat completion's result and error spans", () => {
    const { store, instanceId } = createRunningStore();
    render(store, <PlaygroundOutput playgroundInstanceId={instanceId} />);

    emit({
      chatCompletion: {
        __typename: "ChatCompletionSubscriptionResult",
        repetitionNumber: 1,
        span: span("span-1", 10),
      },
    });
    emit({
      chatCompletion: {
        __typename: "ChatCompletionSubscriptionError",
        repetitionNumber: 1,
        message: "boom",
        span: span("span-2", 4),
      },
    });

    expect(selectSessionUsageTotals(store.getState())).toMatchObject({
      tokenCountSum: 14,
      costSum: 0.5,
    });
  });

  it("records dataset runs, including ones still queued when the run is stopped", () => {
    function Table() {
      const editStore = usePlaygroundExampleEditStore();
      return (
        <PlaygroundDatasetExamplesTable
          datasetId="dataset-1"
          evaluatorMappings={{}}
          evaluatorOutputConfigs={[]}
          onHasMetadataChange={() => {}}
          editStore={editStore}
        />
      );
    }
    const { store } = createRunningStore();
    render(
      store,
      <MemoryRouter>
        <AgentProvider>
          <PlaygroundExampleEditingProvider>
            <PlaygroundDatasetExamplesTablePreferencesProvider>
              <PlaygroundDatasetExamplesTableProvider>
                <Table />
              </PlaygroundDatasetExamplesTableProvider>
            </PlaygroundDatasetExamplesTablePreferencesProvider>
          </PlaygroundExampleEditingProvider>
        </AgentProvider>
      </MemoryRouter>
    );
    const completeRun = (exampleId: string, runSpan: object) =>
      emit({
        experimentsOverDataset: {
          __typename: "ChatCompletionSubscriptionResult",
          experimentId: "experiment-1",
          datasetExampleId: exampleId,
          repetitionNumber: 1,
          span: runSpan,
          experimentRun: null,
        },
      });

    emit({
      experimentsOverDataset: {
        __typename: "ChatCompletionSubscriptionExperiment",
        experimentId: "experiment-1",
        experiment: { id: "experiment-1" },
      },
    });

    // The first run flushes on the throttle's leading edge.
    completeRun("example-1", span("span-1", 10));
    expect(selectSessionUsageTotals(store.getState()).tokenCountSum).toBe(10);

    // The second waits for the trailing edge, and the run is stopped first.
    completeRun("example-2", span("span-2", 4));
    act(() => store.getState().cancelPlaygroundInstances());

    expect(selectSessionUsageTotals(store.getState()).tokenCountSum).toBe(14);
  });
});
