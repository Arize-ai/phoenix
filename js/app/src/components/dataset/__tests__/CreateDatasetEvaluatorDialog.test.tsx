import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import type * as ReactRelay from "react-relay";
import { MemoryRouter } from "react-router";
import invariant from "tiny-invariant";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import type { CreateLLMDatasetEvaluatorInitialState } from "@phoenix/components/dataset/CreateDatasetEvaluatorDialog";
import { CreateDecisionDatasetEvaluatorSlideover } from "@phoenix/components/dataset/CreateDecisionDatasetEvaluatorSlideover";
import { CreateLLMDatasetEvaluatorSlideover } from "@phoenix/components/dataset/CreateLLMDatasetEvaluatorSlideover";
import { DuplicateDatasetEvaluatorSlideover } from "@phoenix/components/dataset/DuplicateDatasetEvaluatorSlideover";
import type { EvaluatorPlaygroundProviderQuery } from "@phoenix/components/evaluators/__generated__/EvaluatorPlaygroundProviderQuery.graphql";
import type { DecisionScoringConfigValue } from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import type { SwitchEvaluatorModelType } from "@phoenix/components/evaluators/EvaluatorModelTypeSwitchContext";
import type { useModelMenuDataQuery } from "@phoenix/components/generative/__generated__/useModelMenuDataQuery.graphql";
import { AgentProvider } from "@phoenix/contexts/AgentContext";
import { CredentialsProvider } from "@phoenix/contexts/CredentialsContext";
import { PreferencesProvider } from "@phoenix/contexts/PreferencesContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import type {
  AnnotationConfig,
  EvaluatorStoreInstance,
} from "@phoenix/store/evaluatorStore";
import type { PlaygroundStore } from "@phoenix/store/playground";
import {
  selectPlaygroundInstanceDecisionPrompt,
  selectPlaygroundInstanceMessages,
} from "@phoenix/store/playground/selectors";

const { forms } = vi.hoisted(() => ({
  forms: {
    llm: null as {
      playground: PlaygroundStore;
      evaluator: EvaluatorStoreInstance;
      switchModelType: SwitchEvaluatorModelType | null;
    } | null,
    decision: null as {
      playground: PlaygroundStore;
      evaluator: EvaluatorStoreInstance;
      policy: DecisionScoringConfigValue | null;
      switchModelType: SwitchEvaluatorModelType | null;
    } | null,
  },
}));

vi.mock("react-relay", async (importOriginal) => ({
  ...(await importOriginal<typeof ReactRelay>()),
  useMutation: () => [vi.fn(), false],
  useLazyLoadQuery: (node: { params: { name: string } }) =>
    queryData[node.params.name],
  useRelayEnvironment: () => ({}),
}));
vi.mock("@phoenix/contexts/NotificationContext", () => ({
  useNotifySuccess: () => vi.fn(),
}));
// Stands in for the prompt editor and its model menu.
vi.mock("@phoenix/components/evaluators/LLMEvaluatorForm", async () => {
  const { usePlaygroundStore } =
    await import("@phoenix/contexts/PlaygroundContext");
  const { useEvaluatorStoreInstance } =
    await import("@phoenix/contexts/EvaluatorContext");
  const { useEvaluatorModelTypeSwitch } =
    await import("@phoenix/components/evaluators/EvaluatorModelTypeSwitchContext");
  return {
    LLMEvaluatorForm: () => {
      forms.llm = {
        playground: usePlaygroundStore(),
        evaluator: useEvaluatorStoreInstance(),
        switchModelType: useEvaluatorModelTypeSwitch(),
      };
      return null;
    },
  };
});
// Stands in for the decision editor and its model menu.
vi.mock(
  "@phoenix/components/evaluators/decision/DecisionEvaluatorForm",
  async () => {
    const { usePlaygroundStore } =
      await import("@phoenix/contexts/PlaygroundContext");
    const { useEvaluatorStoreInstance } =
      await import("@phoenix/contexts/EvaluatorContext");
    const { useEvaluatorModelTypeSwitch } =
      await import("@phoenix/components/evaluators/EvaluatorModelTypeSwitchContext");
    return {
      DecisionEvaluatorForm: ({
        draft,
      }: {
        draft: { policy: DecisionScoringConfigValue | null };
      }) => {
        forms.decision = {
          playground: usePlaygroundStore(),
          evaluator: useEvaluatorStoreInstance(),
          policy: draft.policy,
          switchModelType: useEvaluatorModelTypeSwitch(),
        };
        return null;
      },
    };
  }
);
vi.mock(
  "@phoenix/components/evaluators/DatasetEvaluatorTestBench",
  async (importOriginal) => ({
    ...(await importOriginal<object>()),
    DatasetEvaluatorTestBench: () => null,
  })
);
vi.mock("@phoenix/components/evaluators/EvaluatorRecordInputMapping", () => ({
  EvaluatorRecordInputMapping: () => null,
}));

installTestStorage();

const queryData: Record<string, unknown> = {
  EvaluatorPlaygroundProviderQuery: {
    modelProviders: [
      { name: "OpenAI", dependenciesInstalled: true, dependencies: [] },
    ],
  } satisfies EvaluatorPlaygroundProviderQuery["response"],
  useModelMenuDataQuery: {
    generativeModelCustomProviders: { edges: [] },
    modelProviders: [],
    playgroundModels: [],
    decisionModels: [],
  } satisfies useModelMenuDataQuery["response"],
  // A decision evaluator to duplicate, with two questions.
  DuplicateDatasetEvaluatorSlideoverQuery: {
    dataset: {
      datasetEvaluator: {
        name: "correctness",
        description: "Whether the answer is correct.",
        inputMapping: {
          pathMapping: { output: "output.answer" },
          literalMapping: {},
        },
        outputConfigs: [],
        evaluator: {
          __typename: "DecisionEvaluator",
          description: null,
          id: "evaluator-1",
          name: "correctness",
          inputSchema: { type: "object", properties: { output: {} } },
          scoringConfig: {
            questions: [
              {
                __typename: "DecisionChoiceScoring",
                name: "correctness",
                optimizationDirection: "MAXIMIZE",
                scores: [
                  { choice: "correct", score: 1 },
                  { choice: "incorrect", score: 0 },
                ],
              },
              {
                __typename: "DecisionScaleScoring",
                name: "confidence",
                optimizationDirection: "NONE",
                includeLabel: true,
              },
            ],
          },
          decisionVersion: {
            id: "version-1",
            decision: { id: "decision-1", name: "correctness" },
            questions: [],
          },
        },
      },
    },
  },
  DuplicateDatasetEvaluatorSlideoverTakenNamesQuery: {
    dataset: {
      datasetEvaluators: { edges: [{ node: { name: "correctness_copy" } }] },
    },
  },
  fetchPlaygroundDecisionQuery: {
    decision: {
      id: "decision-1",
      name: "correctness",
      version: {
        id: "version-1",
        modelProvider: "TYPESAFE",
        modelName: "jev-latest",
        customProvider: null,
        templateFormat: "MUSTACHE",
        state: { __typename: "DecisionTextState", text: "{{output}}" },
        questions: [
          {
            __typename: "DecisionChoiceQuestion",
            name: "correctness",
            instructions: "Is the answer correct?",
            choices: [
              { value: "correct", description: null },
              { value: "incorrect", description: null },
            ],
          },
          {
            __typename: "DecisionScaleQuestion",
            name: "confidence",
            instructions: "How sure are you?",
            levels: [
              { label: "low", description: null },
              { label: "high", description: null },
            ],
          },
        ],
      },
    },
  },
};

function listAnnotationLabels(outputConfigs: AnnotationConfig[]): string[] {
  const [outputConfig] = outputConfigs;
  invariant(
    outputConfig && "values" in outputConfig,
    "the evaluator records a categorical annotation"
  );
  return outputConfig.values.map(({ label }) => label);
}

const DECISION_MODEL = {
  provider: "TYPESAFE",
  modelName: "jev-latest",
  modelType: "DECISION",
} as const;
const LLM_MODEL = {
  provider: "OPENAI",
  modelName: "gpt-4o",
  modelType: "CHAT",
} as const;

describe("Switching a new dataset evaluator between an LLM and a decision model", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    forms.llm = null;
    forms.decision = null;
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });
  const render = (slideover: React.ReactNode) =>
    act(async () =>
      root.render(
        <ThemeContext.Provider
          value={{
            theme: "light",
            themeMode: "light",
            systemTheme: "light",
            setThemeMode: vi.fn(),
          }}
        >
          <PreferencesProvider>
            <CredentialsProvider>
              <AgentProvider>
                <MemoryRouter>{slideover}</MemoryRouter>
              </AgentProvider>
            </CredentialsProvider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );
  const switchModelType = ({
    switchModelType,
    model,
  }: {
    switchModelType: SwitchEvaluatorModelType | null | undefined;
    model: Parameters<SwitchEvaluatorModelType>[0];
  }) => {
    invariant(switchModelType, "the form offers the other kind's models");
    return act(async () => switchModelType(model));
  };
  const getDialogLabel = () =>
    document.querySelector('[role="dialog"]')?.getAttribute("aria-label");

  it("turns an LLM evaluator's prompt and labels into a decision, and restores the prompt when switched back", async () => {
    await render(
      <CreateLLMDatasetEvaluatorSlideover isOpen datasetId="dataset-1" />
    );
    invariant(forms.llm, "the LLM form is open");
    const llmPlayground = forms.llm.playground.getState();
    const llmInstanceId = llmPlayground.instances[0].id;
    await act(async () => {
      forms.llm?.evaluator.getState().setEvaluatorGlobalName("correctness");
      const [firstMessage, ...otherMessages] =
        selectPlaygroundInstanceMessages(llmInstanceId)(llmPlayground);
      otherMessages.forEach(({ id }) =>
        llmPlayground.deleteMessage({
          instanceId: llmInstanceId,
          messageId: id,
        })
      );
      llmPlayground.updateMessage({
        instanceId: llmInstanceId,
        messageId: firstMessage.id,
        patch: { role: "user", content: "Is the answer correct?\n{{output}}" },
      });
    });
    const labels = listAnnotationLabels(
      forms.llm.evaluator.getState().outputConfigs
    );

    await switchModelType({
      switchModelType: forms.llm.switchModelType,
      model: DECISION_MODEL,
    });
    invariant(forms.decision, "the decision form is open");
    const decisionState = forms.decision.playground.getState();
    const decisionPrompt = selectPlaygroundInstanceDecisionPrompt(
      decisionState.instances[0].id
    )(decisionState);
    expect(getDialogLabel()).toBe("Create new decision evaluator");
    expect(forms.decision.evaluator.getState().evaluator.globalName).toBe(
      "correctness"
    );
    expect(decisionPrompt?.state.text).toBe(
      "Is the answer correct?\n{{output}}"
    );
    expect(decisionPrompt?.questions[0]).toMatchObject({
      type: "choice",
      name: "correctness",
    });
    expect(
      decisionPrompt?.questions[0].choices.map(({ value }) => value)
    ).toEqual(labels);
    expect(forms.decision.policy).not.toBeNull();
    expect(decisionState.instances[0].model).toMatchObject({
      provider: "TYPESAFE",
      modelName: "jev-latest",
    });

    await switchModelType({
      switchModelType: forms.decision.switchModelType,
      model: LLM_MODEL,
    });
    const restoredState = forms.llm?.playground.getState();
    invariant(restoredState, "the LLM form is open again");
    expect(getDialogLabel()).toBe("Create new LLM evaluator");
    expect(
      selectPlaygroundInstanceMessages(restoredState.instances[0].id)(
        restoredState
      ).map(({ role, content }) => ({ role, content }))
    ).toEqual([
      { role: "user", content: "Is the answer correct?\n{{output}}" },
    ]);
    expect(
      listAnnotationLabels(forms.llm?.evaluator.getState().outputConfigs ?? [])
    ).toEqual(labels);
  });

  it("keeps the input mapping dock collapsed when the evaluator switches kind", async () => {
    await render(
      <CreateLLMDatasetEvaluatorSlideover isOpen datasetId="dataset-1" />
    );
    const getDockTrigger = (title: string) => {
      const trigger = [...document.querySelectorAll("button")].find(
        (button) => button.textContent === title
      );
      invariant(trigger, `the ${title} dock is shown`);
      return trigger;
    };
    await act(async () => getDockTrigger("Map Prompt Variables").click());
    expect(
      getDockTrigger("Map Prompt Variables").getAttribute("aria-expanded")
    ).toBe("false");

    await switchModelType({
      switchModelType: forms.llm?.switchModelType,
      model: DECISION_MODEL,
    });
    expect(getDockTrigger("Input Mapping").getAttribute("aria-expanded")).toBe(
      "false"
    );

    await switchModelType({
      switchModelType: forms.decision?.switchModelType,
      model: LLM_MODEL,
    });
    expect(
      getDockTrigger("Map Prompt Variables").getAttribute("aria-expanded")
    ).toBe("false");
  });

  it("turns a new decision evaluator into an LLM evaluator", async () => {
    await render(
      <CreateDecisionDatasetEvaluatorSlideover isOpen datasetId="dataset-1" />
    );
    invariant(forms.decision, "the decision form is open");
    await act(async () =>
      forms.decision?.evaluator.getState().setEvaluatorGlobalName("relevance")
    );
    await switchModelType({
      switchModelType: forms.decision.switchModelType,
      model: LLM_MODEL,
    });
    invariant(forms.llm, "the LLM form is open");
    expect(forms.llm.evaluator.getState().evaluator.globalName).toBe(
      "relevance"
    );
    expect(forms.llm.playground.getState().instances[0].model).toMatchObject({
      provider: "OPENAI",
      modelName: "gpt-4o",
    });
  });

  it("offers decision models for an evaluator started from a template", async () => {
    const completenessTemplate: CreateLLMDatasetEvaluatorInitialState = {
      name: "completeness",
      description: "",
      outputConfigs: [],
      promptMessages: [],
    };
    await render(
      <CreateLLMDatasetEvaluatorSlideover
        isOpen
        datasetId="dataset-1"
        initialState={completenessTemplate}
      />
    );
    expect(forms.llm).not.toBeNull();
    expect(forms.llm?.switchModelType).not.toBeNull();
  });
});

describe("Duplicating a dataset evaluator", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    forms.llm = null;
    forms.decision = null;
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  it("opens a decision evaluator's duplicate as an LLM evaluator, and restores every question when switched back", async () => {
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
          <PreferencesProvider>
            <CredentialsProvider>
              <AgentProvider>
                <MemoryRouter>
                  <DuplicateDatasetEvaluatorSlideover
                    isOpen
                    datasetId="dataset-1"
                    datasetEvaluatorId="dataset-evaluator-1"
                    kind="LLM"
                  />
                </MemoryRouter>
              </AgentProvider>
            </CredentialsProvider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );
    const listDialogHeadings = () =>
      Array.from(
        document.querySelectorAll('[role="dialog"] h1, [role="dialog"] h2')
      ).map((heading) => heading.textContent);
    invariant(forms.llm, "the LLM form is open");
    expect(listDialogHeadings()).toContain(
      "Duplicate “correctness” as an LLM evaluator"
    );
    const { evaluator, outputConfigs } = forms.llm.evaluator.getState();
    expect(evaluator.globalName).toBe("correctness_copy_1");
    expect(evaluator.description).toBe("Whether the answer is correct.");
    expect(evaluator.inputMapping).toEqual({
      pathMapping: { output: "output.answer" },
      literalMapping: {},
    });
    expect(listAnnotationLabels(outputConfigs)).toEqual([
      "correct",
      "incorrect",
    ]);

    const switchToDecision = forms.llm.switchModelType;
    invariant(switchToDecision, "the form offers decision models");
    await act(async () => switchToDecision(DECISION_MODEL));
    invariant(forms.decision, "the decision form is open");
    expect(listDialogHeadings()).toContain("Duplicate “correctness”");
    const decisionState = forms.decision.playground.getState();
    expect(
      selectPlaygroundInstanceDecisionPrompt(decisionState.instances[0].id)(
        decisionState
      )?.questions.map(({ name }) => name)
    ).toEqual(["correctness", "confidence"]);
    expect(forms.decision.policy?.questions).toHaveLength(2);
  });
});
