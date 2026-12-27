import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment } from "relay-test-utils";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { EvaluatorPromptPreview } from "@phoenix/components/evaluators/EvaluatorPromptPreview";
import { ThemeProvider } from "@phoenix/contexts";
import {
  EvaluatorStoreProvider,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import { PlaygroundProvider } from "@phoenix/contexts/PlaygroundContext";
import {
  DEFAULT_STORE_VALUES,
  type EvaluatorStoreInstance,
} from "@phoenix/store/evaluatorStore";

vi.mock("@phoenix/utils/reportClientError", () => ({
  reportClientError: vi.fn(),
}));

installTestMatchMedia();

const PREVIEW_ERROR_TEXT = "Unable to render template preview";

describe("EvaluatorPromptPreview", () => {
  let container: HTMLDivElement;
  let root: Root;
  let environment: ReturnType<typeof createMockEnvironment>;
  let evaluatorStore: EvaluatorStoreInstance;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    environment = createMockEnvironment();
    vi.spyOn(console, "error").mockImplementation(() => {});
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
    vi.restoreAllMocks();
  });

  function CaptureStore({
    onCapture,
  }: {
    onCapture: (store: EvaluatorStoreInstance) => void;
  }) {
    onCapture(useEvaluatorStoreInstance());
    return null;
  }

  const renderPreview = async (pathMapping: Record<string, string>) => {
    await act(async () =>
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ThemeProvider themeMode="light">
            <PlaygroundProvider modelConfigByProvider={{}}>
              <EvaluatorStoreProvider
                initialState={{
                  ...DEFAULT_STORE_VALUES,
                  evaluator: {
                    ...DEFAULT_STORE_VALUES.evaluator,
                    kind: "LLM",
                    isBuiltin: false,
                    inputMapping: { pathMapping, literalMapping: {} },
                  },
                }}
              >
                <CaptureStore onCapture={(store) => (evaluatorStore = store)} />
                <EvaluatorPromptPreview />
              </EvaluatorStoreProvider>
            </PlaygroundProvider>
          </ThemeProvider>
        </RelayEnvironmentProvider>
      )
    );
  };

  it.each([
    { shape: "a trailing dot", path: "input.tools." },
    { shape: "an opened subscript", path: "input.tools[" },
    { shape: "an unclosed index", path: "input.tools[0" },
    { shape: "an unclosed quoted key", path: "metadata['llm.tools" },
  ])("does not query the server for a path with $shape", async ({ path }) => {
    await renderPreview({ tools: path });

    expect(environment.mock.getAllOperations()).toHaveLength(0);
    expect(container.textContent).not.toContain(PREVIEW_ERROR_TEXT);
  });

  it("renders a fresh preview once the mapping changes after the server rejected it", async () => {
    await renderPreview({ tools: "input.tool" });
    await act(async () =>
      environment.mock.rejectMostRecentOperation(
        new Error(
          "JSONPath expression 'input.tool' for key 'tools' did not match any values"
        )
      )
    );
    expect(container.textContent).toContain(PREVIEW_ERROR_TEXT);

    await act(async () =>
      evaluatorStore.getState().setPathMapping({ tools: "input.tools" })
    );
    const operation = environment.mock.getMostRecentOperation();
    expect(operation.request.variables.inputMapping).toEqual({
      pathMapping: { tools: "input.tools" },
      literalMapping: {},
    });
    await act(async () =>
      environment.mock.resolve(operation, {
        data: {
          prompt: {
            messages: [
              {
                role: "USER",
                content: [
                  {
                    __typename: "TextContentPart",
                    text: { text: "Tools: get_weather" },
                  },
                ],
              },
            ],
          },
        },
      })
    );

    expect(container.textContent).toContain("Tools: get_weather");
    expect(container.textContent).not.toContain(PREVIEW_ERROR_TEXT);
  });
});
