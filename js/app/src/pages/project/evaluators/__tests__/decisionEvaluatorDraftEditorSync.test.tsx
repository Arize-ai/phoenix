import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import type * as ReactRelay from "react-relay";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { DecisionPromptEditor } from "@phoenix/components/decision/DecisionPromptEditor";
import { DECISION_EVALUATOR_DRAFT_INSTANCE_ID } from "@phoenix/components/evaluators/decision/DecisionEvaluatorDraftProvider";
import type { DecisionEvaluatorDraft } from "@phoenix/components/evaluators/decision/useDecisionEvaluatorDraft";
import {
  createDecisionDraft,
  createDecisionQuestion,
  createDecisionStateDraft,
} from "@phoenix/components/playground/decisionUtils";
import { AgentContext } from "@phoenix/contexts/AgentContext";
import { EvaluatorStoreProvider } from "@phoenix/contexts/EvaluatorContext";
import { PlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import { useProjectDecisionEvaluatorDraftRegistration } from "@phoenix/pages/project/evaluators/useProjectDecisionEvaluatorDraftRegistration";
import { createAgentStore } from "@phoenix/store/agentStore";
import { DEFAULT_DECISION_EVALUATOR_STORE_VALUES } from "@phoenix/store/evaluatorStore";
import {
  createDecisionTaskInstance,
  createPlaygroundStore,
} from "@phoenix/store/playground/playgroundStore";

vi.mock("react-relay", async (importOriginal) => ({
  ...(await importOriginal<typeof ReactRelay>()),
  useRelayEnvironment: () => ({}),
}));

// jsdom has no layout; CodeMirror measures ranges when it draws the cursor.
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => new DOMRect();

installTestStorage();

const LOADED_DRAFT = {
  isLoading: false,
  isVersionReady: true,
  loadError: undefined,
  policy: null,
  setPolicy: () => {},
} as unknown as DecisionEvaluatorDraft;

function Registration() {
  useProjectDecisionEvaluatorDraftRegistration({
    mode: "create",
    evaluatorNodeId: null,
    draft: LOADED_DRAFT,
    submit: async () => ({ ok: false, error: "not under test" }),
  });
  return null;
}

/**
 * PXI writes the open form's draft without changing its id, while the state
 * and question editors only read their text when they mount.
 */
describe("PXI edits to the open decision-evaluator form", () => {
  let container: HTMLDivElement;
  let root: Root;
  let agentStore: ReturnType<typeof createAgentStore>;

  beforeEach(async () => {
    const playgroundStore = createPlaygroundStore({
      modelConfigByProvider: {},
      instances: [
        {
          ...createDecisionTaskInstance(),
          id: DECISION_EVALUATOR_DRAFT_INSTANCE_ID,
          decisionPrompt: {
            ...createDecisionDraft(),
            state: createDecisionStateDraft({
              text: "Request: {{input}} Response: {{output}}",
            }),
            questions: [
              createDecisionQuestion({
                name: "refund",
                instructions: "Is the user upset?",
              }),
            ],
          },
        },
      ],
    });
    agentStore = createAgentStore();
    agentStore.getState().setPermissions({ edits: "bypass" });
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
          <AgentContext.Provider value={agentStore}>
            <EvaluatorStoreProvider
              initialState={DEFAULT_DECISION_EVALUATOR_STORE_VALUES}
            >
              <PlaygroundContext.Provider value={playgroundStore}>
                <Registration />
                <DecisionPromptEditor
                  playgroundInstanceId={DECISION_EVALUATOR_DRAFT_INSTANCE_ID}
                />
              </PlaygroundContext.Provider>
            </EvaluatorStoreProvider>
          </AgentContext.Provider>
        </ThemeContext.Provider>
      )
    );
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  const editText = (label: string) =>
    container.querySelector(`[aria-label="${label}"]`)?.textContent;

  const runEdit = async (operations: unknown[]) => {
    const edit =
      agentStore.getState().registeredClientActions["evaluators.decision.edit"];
    let result: unknown;
    await act(async () => {
      result = await edit({ operations }, { callId: "call", sessionId: null });
    });
    expect(result).toMatchObject({ ok: true });
  };

  it("shows a state template PXI wrote", async () => {
    await runEdit([
      {
        type: "set_state",
        template: "{{#turns}}User: {{input}} Agent: {{output}}{{/turns}}",
      },
    ]);

    expect(editText("Decision state")).toBe(
      "{{#turns}}User: {{input}} Agent: {{output}}{{/turns}}"
    );
  });

  it("shows instructions and criteria PXI wrote for a question it kept", async () => {
    await runEdit([
      {
        type: "set_questions",
        questions: [
          {
            name: "refund",
            type: "predicate",
            instructions: "Does the user ask for a refund?",
            trueDescription: "a refund is requested",
          },
        ],
      },
    ]);

    expect(editText("Instructions for refund")).toBe(
      "Does the user ask for a refund?"
    );
    expect(editText("True when")).toBe("a refund is requested");
  });
});
