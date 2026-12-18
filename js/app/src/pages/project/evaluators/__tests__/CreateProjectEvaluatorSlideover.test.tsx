import { act, type ComponentProps, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import type * as ReactRelay from "react-relay";
import { MemoryRouter } from "react-router";
import invariant from "tiny-invariant";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import type { EvaluatorPlaygroundProviderQuery } from "@phoenix/components/evaluators/__generated__/EvaluatorPlaygroundProviderQuery.graphql";
import { createDefaultFreeformOutputConfig } from "@phoenix/components/evaluators/CodeEvaluatorAnnotationSection";
import { getSpanEvaluatorDefaultMessages } from "@phoenix/components/evaluators/EvaluatorChatTemplate/utils";
import {
  type EvaluatorDraftSource,
  type EvaluatorDuplicateKind,
  seedEvaluatorDuplicate,
} from "@phoenix/components/evaluators/evaluatorDuplicate";
import type { SwitchEvaluatorModelType } from "@phoenix/components/evaluators/EvaluatorModelTypeSwitchContext";
import type { useModelMenuDataQuery } from "@phoenix/components/generative/__generated__/useModelMenuDataQuery.graphql";
import { getDefaultInvocationConfig } from "@phoenix/components/playground/providerAdapters";
import { TemplateFormats } from "@phoenix/components/templateEditor/constants";
import { AgentContext, AgentProvider } from "@phoenix/contexts/AgentContext";
import { CredentialsProvider } from "@phoenix/contexts/CredentialsContext";
import { PreferencesProvider } from "@phoenix/contexts/PreferencesContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import type { CreateProjectCodeEvaluatorDialogContentQuery } from "@phoenix/pages/project/evaluators/__generated__/CreateProjectCodeEvaluatorDialogContentQuery.graphql";
import {
  CreateProjectEvaluatorSlideover,
  type ProjectEvaluatorCreationMode,
} from "@phoenix/pages/project/evaluators/CreateProjectEvaluatorSlideover";
import { ProjectEvaluatorSlideover } from "@phoenix/pages/project/evaluators/ProjectEvaluatorSlideover";
import { createAgentStore } from "@phoenix/store/agentStore";
import { DEFAULT_LLM_EVALUATOR_STORE_VALUES } from "@phoenix/store/evaluatorStore";
import type { PlaygroundStore } from "@phoenix/store/playground";
import {
  selectPlaygroundInstanceDecisionPrompt,
  selectPlaygroundInstanceMessages,
} from "@phoenix/store/playground/selectors";

const {
  failure,
  commitMutation,
  createLlmEvaluator,
  refetch,
  playgroundStoreRef,
  decisionPlaygroundStoreRef,
  modelTypeSwitchRef,
  filterEditor,
} = vi.hoisted(() => ({
  /** The error every create or attach fails with; null lets them succeed. */
  failure: { error: new Error("unset") as Error | null },
  commitMutation: vi.fn(),
  createLlmEvaluator: vi.fn(),
  refetch: vi.fn(() => Promise.resolve()),
  playgroundStoreRef: { current: null as PlaygroundStore | null },
  decisionPlaygroundStoreRef: { current: null as PlaygroundStore | null },
  modelTypeSwitchRef: {
    current: null as SwitchEvaluatorModelType | null,
  },
  filterEditor: {
    onFilterConditionChange: null as ((condition: string) => void) | null,
  },
}));
vi.mock("react-relay", async (importOriginal) => ({
  ...(await importOriginal<typeof ReactRelay>()),
  useMutation: () => [
    (config: {
      onCompleted: (response: object, errors: null) => void;
      onError: (error: Error) => void;
    }) => {
      commitMutation();
      if (failure.error) {
        config.onError(failure.error);
      } else {
        config.onCompleted({}, null);
      }
    },
    false,
  ],
  useLazyLoadQuery: (node: { params: { name: string } }) =>
    queryData[node.params.name],
  useRelayEnvironment: () => ({ commitUpdate: vi.fn() }),
}));
vi.mock("@phoenix/pages/project/evaluators/createProjectLlmEvaluator", () => ({
  createProjectLlmEvaluator: (args: unknown) => {
    createLlmEvaluator(args);
    return failure.error
      ? Promise.reject(failure.error)
      : Promise.resolve({ id: "evaluator-1", name: "correctness" });
  },
}));
vi.mock("@phoenix/components/datetime", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useTimeRange: () => ({ timeRangeISOStrings: {} }),
}));
vi.mock("@phoenix/pages/project/evaluators/refetchProjectEvaluators", () => ({
  refetchProjectEvaluators: refetch,
}));
vi.mock("@phoenix/contexts/NotificationContext", () => ({
  useNotifySuccess: () => vi.fn(),
}));
vi.mock(
  "@phoenix/pages/project/evaluators/ProjectEvaluatorFormSections",
  async (importOriginal) => {
    const { usePlaygroundStore } =
      await import("@phoenix/contexts/PlaygroundContext");
    const { useEvaluatorModelTypeSwitch } =
      await import("@phoenix/components/evaluators/EvaluatorModelTypeSwitchContext");
    const { ProjectEvaluatorScopeFieldGroup } =
      await import("@phoenix/pages/project/evaluators/ProjectEvaluatorScopeFields");
    type ScopeProps = ComponentProps<typeof ProjectEvaluatorScopeFieldGroup>;
    return {
      ...(await importOriginal<object>()),
      // Stands in for the prompt editor, which writes through this store.
      ProjectLlmEvaluatorFormSections: (scopeProps: ScopeProps) => {
        playgroundStoreRef.current = usePlaygroundStore();
        modelTypeSwitchRef.current = useEvaluatorModelTypeSwitch();
        return <ProjectEvaluatorScopeFieldGroup {...scopeProps} />;
      },
      // Stands in for the decision editor, which writes through this store.
      ProjectDecisionEvaluatorFormSections: ({
        projectId,
        scope,
        onScopeChange,
        onFilterValidityChange,
      }: ScopeProps) => {
        decisionPlaygroundStoreRef.current = usePlaygroundStore();
        modelTypeSwitchRef.current = useEvaluatorModelTypeSwitch();
        return (
          <ProjectEvaluatorScopeFieldGroup
            projectId={projectId}
            scope={scope}
            onScopeChange={onScopeChange}
            onFilterValidityChange={onFilterValidityChange}
          />
        );
      },
      ProjectCodeEvaluatorFormSections: ({
        projectId,
        scope,
        onScopeChange,
        onFilterValidityChange,
      }: ScopeProps) => (
        <ProjectEvaluatorScopeFieldGroup
          projectId={projectId}
          scope={scope}
          onScopeChange={onScopeChange}
          onFilterValidityChange={onFilterValidityChange}
        />
      ),
    };
  }
);
vi.mock(
  "@phoenix/components/evaluators/EvaluatorInputMappingDock",
  async (importOriginal) => ({
    ...(await importOriginal<object>()),
    EvaluatorRecordInputMappingDock: () => null,
  })
);
vi.mock("@phoenix/pages/project/evaluators/ProjectEvaluatorScopePanel", () => ({
  ProjectEvaluatorScopePanel: () => null,
}));
// Stands in for the span filter editor, which reports each keystroke here and
// commits a condition only once the server validates it.
vi.mock("@phoenix/pages/project/SpanFilterConditionField", () => ({
  SpanFilterConditionFieldCore: ({
    onFilterConditionChange,
  }: {
    onFilterConditionChange: (condition: string) => void;
  }) => {
    filterEditor.onFilterConditionChange = onFilterConditionChange;
    return null;
  },
}));

installTestStorage();

const queryData: Record<string, unknown> = {
  EvaluatorPlaygroundProviderQuery: {
    modelProviders: [
      { name: "OpenAI", dependenciesInstalled: true, dependencies: [] },
    ],
  } satisfies EvaluatorPlaygroundProviderQuery["response"],
  CreateProjectCodeEvaluatorDialogContentQuery: {
    sandboxProviders: [
      {
        backendType: "WASM",
        supportedLanguages: ["PYTHON"],
        enabled: true,
        configs: [
          {
            id: "sandbox-1",
            name: "Local",
            description: null,
            language: "PYTHON",
            timeout: 30,
            config: { envVars: [], internetAccess: null, dependencies: null },
          },
        ],
      },
    ],
    sandboxBackends: [
      {
        backendType: "WASM",
        status: "AVAILABLE",
        supportsEnvVars: false,
        internetAccess: "NONE",
        supportsDependencies: false,
      },
    ],
  } satisfies CreateProjectCodeEvaluatorDialogContentQuery["response"],
  useModelMenuDataQuery: {
    generativeModelCustomProviders: { edges: [] },
    modelProviders: [],
    playgroundModels: [],
    decisionModels: [],
  } satisfies useModelMenuDataQuery["response"],
};

const SERVER_MESSAGE =
  "A project evaluator with this name already exists for this project";

/** What the Relay network layer throws for a response with GraphQL errors. */
function relayGraphQLError(operation: string, field: string) {
  const errors = [
    {
      message: SERVER_MESSAGE,
      locations: [{ line: 4, column: 3 }],
      path: [field],
    },
  ];
  return new Error(
    `Error fetching GraphQL query '${operation}': ${JSON.stringify(errors)}`
  );
}

// Seeded modes, so the form is valid without typing into the stubbed fields.
const llmTemplate: Extract<ProjectEvaluatorCreationMode, { kind: "template" }> =
  {
    kind: "template",
    initialState: {
      name: "correctness",
      description: "",
      outputConfigs: DEFAULT_LLM_EVALUATOR_STORE_VALUES.outputConfigs,
      defaultMessages: getSpanEvaluatorDefaultMessages(),
      templateFormat: TemplateFormats.Mustache,
      includeExplanation: true,
      inputDescriptions: {},
      targetType: "SPAN",
      filterCondition: "",
      inputMapping: { pathMapping: {}, literalMapping: {} },
    },
  };
const codeCopy: ProjectEvaluatorCreationMode = {
  kind: "copyCode",
  initialState: {
    name: "exact_match",
    copyName: "exact_match_copy",
    description: "",
    outputConfigs: [createDefaultFreeformOutputConfig("score")],
    language: "PYTHON",
    sourceCode: "def evaluate():\n    return 1.0\n",
    sandboxConfigId: "sandbox-1",
    inputMapping: { pathMapping: {}, literalMapping: {} },
    inputDescriptions: {},
  },
};

describe("Creating a project evaluator that fails", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  async function submit(creationMode: ProjectEvaluatorCreationMode) {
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
            <AgentProvider>
              <MemoryRouter>
                <CreateProjectEvaluatorSlideover
                  isOpen
                  projectId="project-1"
                  creationMode={creationMode}
                  onCreated={vi.fn()}
                />
              </MemoryRouter>
            </AgentProvider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );
    const create = Array.from(document.querySelectorAll("button")).find(
      (button) => button.textContent?.trim() === "Create"
    );
    expect(create, "Create button").toBeDefined();
    await act(async () => create?.click());
  }

  /** The text under the "Failed to create evaluator" banner title. */
  function failureBannerText() {
    const title = Array.from(document.querySelectorAll("h5")).find(
      (heading) => heading.textContent === "Failed to create evaluator"
    );
    return title?.nextElementSibling?.textContent;
  }

  it.each([
    {
      name: "an LLM evaluator whose name is taken shows only the server's message",
      creationMode: llmTemplate,
      error: relayGraphQLError(
        "createProjectLlmEvaluatorMutation",
        "createProjectLlmEvaluator"
      ),
      banner: SERVER_MESSAGE,
    },
    {
      name: "a code evaluator whose name is taken shows only the server's message",
      creationMode: codeCopy,
      error: relayGraphQLError(
        "CreateProjectCodeEvaluatorDialogContentMutation",
        "createProjectCodeEvaluator"
      ),
      banner: SERVER_MESSAGE,
    },
    {
      name: "an LLM evaluator that cannot reach the server shows the network error",
      creationMode: llmTemplate,
      error: new Error("Failed to fetch"),
      banner: "Failed to fetch",
    },
    {
      name: "a code evaluator that cannot reach the server shows the network error",
      creationMode: codeCopy,
      error: new Error("Failed to fetch"),
      banner: "Failed to fetch",
    },
  ])("$name", async ({ creationMode, error, banner }) => {
    failure.error = error;
    await submit(creationMode);
    expect(failureBannerText()).toBe(banner);
  });
});

describe("Creating a project evaluator while the list is filtered by name", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    vi.clearAllMocks();
    failure.error = null;
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  it.each([
    { name: "an LLM evaluator", creationMode: llmTemplate, submit: "Create" },
    { name: "a code evaluator", creationMode: codeCopy, submit: "Create" },
    {
      name: "an attached code evaluator",
      creationMode: {
        kind: "code",
        evaluatorId: "evaluator-1",
        name: "exact_match",
        description: "",
        outputConfigs: [createDefaultFreeformOutputConfig("score")],
        variables: [],
        requiredVariables: [],
        inputMapping: { pathMapping: {}, literalMapping: {} },
        inputDescriptions: {},
      } satisfies ProjectEvaluatorCreationMode,
      submit: "Add evaluator",
    },
  ])(
    "$name refetches the list under its name filter",
    async ({ creationMode, submit }) => {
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
              <AgentProvider>
                <MemoryRouter
                  initialEntries={[
                    "/projects/project-1/evaluators/new?evaluatorsFilter=match",
                  ]}
                >
                  <CreateProjectEvaluatorSlideover
                    isOpen
                    projectId="project-1"
                    creationMode={creationMode}
                    onCreated={vi.fn()}
                  />
                </MemoryRouter>
              </AgentProvider>
            </PreferencesProvider>
          </ThemeContext.Provider>
        )
      );
      const button = Array.from(document.querySelectorAll("button")).find(
        (element) => element.textContent?.trim() === submit
      );
      expect(button, submit).toBeDefined();
      await act(async () => button?.click());

      expect(refetch).toHaveBeenCalledWith(
        expect.objectContaining({ projectId: "project-1", filter: "match" })
      );
    }
  );
});

/**
 * PXI submits through the form's own submit, so it must be held by the same
 * gate as the button: a required input with nothing mapped disables the
 * button, and PXI's submit must refuse rather than save it unmapped.
 */
describe("PXI submitting a project evaluator form whose save button is disabled", () => {
  let container: HTMLDivElement;
  let root: Root;
  const agentStore = createAgentStore();
  agentStore.getState().setPermissions({ edits: "bypass" });
  const callOperation = (name: string, input: unknown = {}) => {
    const action = agentStore.getState().registeredClientActions[name];
    expect(action, name).toBeDefined();
    return act(() => action(input, { callId: "call-1", sessionId: null }));
  };
  beforeEach(() => {
    vi.clearAllMocks();
    failure.error = new Error("Failed to fetch");
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });
  const render = (creationMode: ProjectEvaluatorCreationMode) =>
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
            <AgentContext.Provider value={agentStore}>
              <MemoryRouter>
                <CreateProjectEvaluatorSlideover
                  isOpen
                  projectId="project-1"
                  creationMode={creationMode}
                  onCreated={vi.fn()}
                />
              </MemoryRouter>
            </AgentContext.Provider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );

  it("refuses an LLM create while a prompt variable is unmapped, then saves once PXI maps it", async () => {
    const messages = getSpanEvaluatorDefaultMessages();
    const last = messages[messages.length - 1];
    await render({
      ...llmTemplate,
      initialState: {
        ...llmTemplate.initialState,
        name: "faithfulness",
        defaultMessages: [
          ...messages.slice(0, -1),
          { ...last, content: `${last.content}\n{{context}}` },
        ],
      },
    });

    const refused = await callOperation("evaluators.llm.submit");
    expect(refused).toMatchObject({ ok: false });
    expect(refused.ok ? "" : refused.error).toContain(
      "context has no input mapping"
    );
    expect(createLlmEvaluator).not.toHaveBeenCalled();

    await callOperation("evaluators.llm.edit", {
      operations: [
        {
          type: "set_input_mapping",
          inputMapping: {
            pathMapping: { context: "attributes.retrieval.documents" },
            literalMapping: {},
          },
        },
      ],
    });
    await callOperation("evaluators.llm.submit");
    expect(createLlmEvaluator).toHaveBeenCalledTimes(1);
  });

  it("refuses to attach a code evaluator while a required input is unmapped", async () => {
    await render({
      kind: "code",
      evaluatorId: "evaluator-1",
      name: "exact_match",
      description: "",
      outputConfigs: [createDefaultFreeformOutputConfig("score")],
      variables: ["output", "reference"],
      requiredVariables: ["output", "reference"],
      inputMapping: { pathMapping: {}, literalMapping: {} },
      inputDescriptions: {},
    });

    const refused = await callOperation("evaluators.project.attach.submit");
    expect(refused).toMatchObject({ ok: false });
    expect(refused.ok ? "" : refused.error).toContain(
      "reference has no input mapping"
    );
    expect(refused.ok ? "" : refused.error).toContain(
      "evaluators.project.attach.edit"
    );
    expect(commitMutation).not.toHaveBeenCalled();

    await callOperation("evaluators.project.attach.edit", {
      inputMapping: { pathMapping: { reference: "attributes.metadata" } },
    });
    await callOperation("evaluators.project.attach.submit");
    expect(commitMutation).toHaveBeenCalledTimes(1);
  });
});

describe("Closing a project evaluator form", () => {
  let container: HTMLDivElement;
  let root: Root;
  const onOpenChange = vi.fn();
  const agentStore = createAgentStore();
  agentStore.getState().setPermissions({ edits: "bypass" });
  const callOperation = (name: string, input: unknown = {}) => {
    const action = agentStore.getState().registeredClientActions[name];
    expect(action, name).toBeDefined();
    return act(() => action(input, { callId: "call-1", sessionId: null }));
  };
  beforeEach(() => {
    vi.clearAllMocks();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });
  const renderWithProviders = (children: ReactNode) =>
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
            <AgentContext.Provider value={agentStore}>
              <MemoryRouter>{children}</MemoryRouter>
            </AgentContext.Provider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );
  const render = (creationMode: ProjectEvaluatorCreationMode) =>
    renderWithProviders(
      <CreateProjectEvaluatorSlideover
        isOpen
        onOpenChange={onOpenChange}
        projectId="project-1"
        creationMode={creationMode}
        onCreated={vi.fn()}
      />
    );
  const editDescription = () =>
    callOperation("evaluators.llm.edit", {
      operations: [{ type: "set_description", description: "Edited" }],
    });
  /** Types into the first prompt message the way the prompt editor does. */
  const editPromptText = () =>
    act(() => {
      const state = playgroundStoreRef.current?.getState();
      const instance = state?.instances[0];
      invariant(instance?.template.__type === "chat", "a chat prompt");
      const [messageId] = instance.template.messageIds;
      state?.updateMessage({
        instanceId: instance.id,
        messageId,
        patch: { content: "Edited prompt" },
      });
    });
  const pressEscape = () =>
    act(() => {
      document
        .querySelector('[role="dialog"]')
        ?.dispatchEvent(
          new KeyboardEvent("keydown", { key: "Escape", bubbles: true })
        );
    });
  const clickOutside = () =>
    act(() => {
      const underlay = document.querySelector(
        '[data-testid="viewport-modal-overlay"]'
      );
      underlay?.dispatchEvent(
        new PointerEvent("pointerdown", { bubbles: true, button: 0 })
      );
      underlay?.dispatchEvent(
        new MouseEvent("click", { bubbles: true, button: 0 })
      );
    });
  const pressButton = (name: string) => {
    const button = Array.from(document.querySelectorAll("button")).find(
      (candidate) =>
        candidate.textContent?.trim() === name ||
        candidate.getAttribute("data-testid") === name
    );
    expect(button, name).toBeDefined();
    return act(async () => button?.click());
  };
  const isDiscardDialogOpen = () =>
    document.querySelector('[role="dialog"][aria-label="Discard changes"]') !=
    null;

  it("Escape asks before discarding an edit, and Keep editing returns to the form", async () => {
    await render(llmTemplate);
    await editDescription();
    await pressEscape();
    expect(isDiscardDialogOpen()).toBe(true);
    expect(onOpenChange).not.toHaveBeenCalled();

    await pressButton("Keep editing");
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
    expect(isDiscardDialogOpen()).toBe(false);
    expect(onOpenChange).not.toHaveBeenCalled();
    const draft = await callOperation("evaluators.llm.read");
    expect(JSON.stringify(draft)).toContain("Edited");
  });

  it("the close button asks before discarding an edit", async () => {
    await render(llmTemplate);
    await editDescription();
    await pressButton("dialog-close-button");
    expect(isDiscardDialogOpen()).toBe(true);
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("Cancel asks before discarding an edit", async () => {
    await render(llmTemplate);
    await editDescription();
    await pressButton("Cancel");
    expect(isDiscardDialogOpen()).toBe(true);
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("a click outside asks after the prompt text is edited", async () => {
    await render(llmTemplate);
    await editPromptText();
    await clickOutside();
    expect(isDiscardDialogOpen()).toBe(true);
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("Escape asks after the source of a new code evaluator is edited", async () => {
    await render({ kind: "newCode" });
    const edited = await callOperation("evaluators.code.edit", {
      operations: [
        { type: "set_sandbox_config", sandboxConfigId: "sandbox-1" },
        {
          type: "set_source_code",
          sourceCode: "def evaluate():\n    return 0\n",
        },
      ],
    });
    expect(edited).toMatchObject({ ok: true });
    await pressEscape();
    expect(isDiscardDialogOpen()).toBe(true);
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  /** Types into the filter the way its editor does; the text never validates. */
  const typeUnfinishedFilter = () =>
    act(() => filterEditor.onFilterConditionChange?.("span_kind =="));

  it("a new LLM evaluator asks on Escape when its only edit is an unfinished filter", async () => {
    await render({ kind: "scratch" });
    await typeUnfinishedFilter();
    await pressEscape();
    expect(isDiscardDialogOpen()).toBe(true);
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("a new code evaluator asks on a click outside when its only edit is an unfinished filter", async () => {
    await render({ kind: "newCode" });
    await typeUnfinishedFilter();
    await clickOutside();
    expect(isDiscardDialogOpen()).toBe(true);
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it.each([
    { name: "an LLM evaluator", creationMode: llmTemplate },
    {
      name: "a new code evaluator",
      creationMode: { kind: "newCode" } as const,
    },
  ])(
    "$name with no edits closes at once on a click outside",
    async ({ creationMode }) => {
      await render(creationMode);
      await clickOutside();
      expect(isDiscardDialogOpen()).toBe(false);
      expect(onOpenChange).toHaveBeenCalledWith(false);
    }
  );

  it("the close handed to the form skips the check, so closing after a save does not ask", async () => {
    await renderWithProviders(
      <ProjectEvaluatorSlideover
        isOpen
        onOpenChange={onOpenChange}
        title="Edit evaluator"
      >
        {(close, registerDirtyCheck) => {
          registerDirtyCheck(() => true);
          return (
            <button type="button" onClick={close}>
              Saved
            </button>
          );
        }}
      </ProjectEvaluatorSlideover>
    );
    await pressButton("Saved");
    expect(isDiscardDialogOpen()).toBe(false);
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });
});

describe("Switching a new project evaluator between an LLM and a decision model", () => {
  let container: HTMLDivElement;
  let root: Root;
  const onOpenChange = vi.fn();
  beforeEach(() => {
    vi.clearAllMocks();
    modelTypeSwitchRef.current = null;
    decisionPlaygroundStoreRef.current = null;
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });
  const render = (creationMode: ProjectEvaluatorCreationMode) =>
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
                <MemoryRouter>
                  <CreateProjectEvaluatorSlideover
                    isOpen
                    onOpenChange={onOpenChange}
                    projectId="project-1"
                    creationMode={creationMode}
                    onCreated={vi.fn()}
                  />
                </MemoryRouter>
              </AgentProvider>
            </CredentialsProvider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );
  const switchModelType = (model: Parameters<SwitchEvaluatorModelType>[0]) => {
    const switchToModel = modelTypeSwitchRef.current;
    invariant(switchToModel, "the form offers the other kind's models");
    return act(async () => switchToModel(model));
  };
  const correctnessTemplate: Extract<
    ProjectEvaluatorCreationMode,
    { kind: "template" }
  > = {
    ...llmTemplate,
    initialState: {
      ...llmTemplate.initialState,
      defaultMessages: [
        { id: 1, role: "user", content: "Is the answer correct?\n{{output}}" },
      ],
      outputConfigs: [
        {
          name: "correctness",
          optimizationDirection: "MAXIMIZE",
          values: [
            { label: "correct", score: 1 },
            { label: "incorrect", score: 0 },
          ],
        },
      ],
    },
  };

  it("turns a template's prompt and labels into a decision, and restores the prompt when switched back", async () => {
    await render(correctnessTemplate);
    await switchModelType({
      provider: "TYPESAFE",
      modelName: "jev-latest",
      modelType: "DECISION",
    });
    const decisionState = decisionPlaygroundStoreRef.current?.getState();
    invariant(decisionState, "the decision form is open");
    const decisionPrompt = selectPlaygroundInstanceDecisionPrompt(
      decisionState.instances[0].id
    )(decisionState);
    expect(decisionPrompt?.state.text).toBe(
      "Is the answer correct?\n{{output}}"
    );
    expect(decisionPrompt?.questions[0]).toMatchObject({
      type: "choice",
      name: "correctness",
    });
    expect(
      decisionPrompt?.questions[0].choices.map(({ value }) => value)
    ).toEqual(["correct", "incorrect"]);
    expect(decisionState.instances[0].model).toMatchObject({
      provider: "TYPESAFE",
      modelName: "jev-latest",
    });

    await switchModelType({
      provider: "OPENAI",
      modelName: "gpt-4o",
      modelType: "CHAT",
    });
    const llmState = playgroundStoreRef.current?.getState();
    invariant(llmState, "the LLM form is open");
    expect(
      selectPlaygroundInstanceMessages(llmState.instances[0].id)(llmState).map(
        ({ role, content }) => ({ role, content })
      )
    ).toEqual([
      { role: "user", content: "Is the answer correct?\n{{output}}" },
    ]);
  });

  it("asks before discarding a form that switched kind", async () => {
    await render(correctnessTemplate);
    await switchModelType({
      provider: "TYPESAFE",
      modelName: "jev-latest",
      modelType: "DECISION",
    });
    await act(() => {
      document
        .querySelector('[role="dialog"]')
        ?.dispatchEvent(
          new KeyboardEvent("keydown", { key: "Escape", bubbles: true })
        );
    });
    expect(
      document.querySelector('[role="dialog"][aria-label="Discard changes"]')
    ).not.toBeNull();
    expect(onOpenChange).not.toHaveBeenCalled();
  });
});

describe("Duplicating a project evaluator", () => {
  let container: HTMLDivElement;
  let root: Root;
  const onOpenChange = vi.fn();
  beforeEach(() => {
    vi.clearAllMocks();
    failure.error = null;
    modelTypeSwitchRef.current = null;
    playgroundStoreRef.current = null;
    decisionPlaygroundStoreRef.current = null;
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });
  const source: Extract<EvaluatorDraftSource, { kind: "LLM" }> = {
    kind: "LLM",
    fields: {
      globalName: "correctness_copy",
      description: "Whether the answer is correct.",
      inputMapping: {
        pathMapping: { output: "attributes.output.value" },
        literalMapping: {},
      },
      inputDescriptions: {},
    },
    draft: {
      messages: getSpanEvaluatorDefaultMessages().map(({ role, content }) => ({
        role,
        content,
      })),
      templateFormat: TemplateFormats.Mustache,
      outputConfigs: [
        {
          name: "correctness",
          optimizationDirection: "MAXIMIZE",
          values: [
            { label: "correct", score: 1 },
            { label: "incorrect", score: 0 },
          ],
        },
      ],
      includeExplanation: true,
      model: {
        provider: "OPENAI",
        modelName: "gpt-4o",
        customProvider: null,
        invocationParameters: {
          ...getDefaultInvocationConfig("OPENAI"),
          temperature: 0.2,
        },
      },
    },
  };
  const duplicate = (
    kind: EvaluatorDuplicateKind
  ): ProjectEvaluatorCreationMode => ({
    kind: "duplicate",
    initialState: {
      sourceName: "correctness",
      sourceKind: "LLM",
      scope: {
        targetType: "SPAN",
        filterCondition: "",
        samplingRate: 0.5,
        evaluationDelaySeconds: 30,
        tracingEnabled: false,
      },
      seed: seedEvaluatorDuplicate({
        source,
        kind,
        model: {
          provider: "TYPESAFE",
          modelName: "jev-latest",
          modelType: "DECISION",
        },
      }),
    },
  });
  const render = (creationMode: ProjectEvaluatorCreationMode) =>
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
                <MemoryRouter>
                  <CreateProjectEvaluatorSlideover
                    isOpen
                    onOpenChange={onOpenChange}
                    projectId="project-1"
                    creationMode={creationMode}
                    onCreated={vi.fn()}
                  />
                </MemoryRouter>
              </AgentProvider>
            </CredentialsProvider>
          </PreferencesProvider>
        </ThemeContext.Provider>
      )
    );
  const getDialogLabel = () =>
    document.querySelector('[role="dialog"]')?.getAttribute("aria-label");

  it("creates the duplicate with the source's input mapping and scope", async () => {
    await render(duplicate("LLM"));
    expect(getDialogLabel()).toBe("Duplicate “correctness”");
    const create = Array.from(document.querySelectorAll("button")).find(
      (button) => button.textContent?.trim() === "Create"
    );
    invariant(create, "the form can be submitted");
    await act(async () => create.click());
    expect(createLlmEvaluator).toHaveBeenCalledWith(
      expect.objectContaining({
        input: expect.objectContaining({
          name: "correctness_copy",
          inputMapping: {
            pathMapping: { output: "attributes.output.value" },
            literalMapping: {},
          },
          samplingRate: 0.5,
          tracingEnabled: false,
        }),
      })
    );
  });

  it("closes a duplicate that wasn't edited without asking", async () => {
    await render(duplicate("LLM"));
    await act(() => {
      document
        .querySelector('[role="dialog"]')
        ?.dispatchEvent(
          new KeyboardEvent("keydown", { key: "Escape", bubbles: true })
        );
    });
    expect(
      document.querySelector('[role="dialog"][aria-label="Discard changes"]')
    ).toBeNull();
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("opens a duplicate as a decision, and restores the source's prompt and model when switched back", async () => {
    await render(duplicate("DECISION"));
    expect(getDialogLabel()).toBe(
      "Duplicate “correctness” as a decision evaluator"
    );
    const decisionState = decisionPlaygroundStoreRef.current?.getState();
    invariant(decisionState, "the decision form is open");
    expect(
      selectPlaygroundInstanceDecisionPrompt(decisionState.instances[0].id)(
        decisionState
      )?.questions[0].choices.map(({ value }) => value)
    ).toEqual(["correct", "incorrect"]);

    const switchToModel = modelTypeSwitchRef.current;
    invariant(switchToModel, "the form offers LLMs");
    await act(async () =>
      switchToModel({
        provider: "OPENAI",
        modelName: "gpt-4o",
        modelType: "CHAT",
      })
    );
    const llmState = playgroundStoreRef.current?.getState();
    invariant(llmState, "the LLM form is open");
    expect(getDialogLabel()).toBe("Duplicate “correctness”");
    expect(
      selectPlaygroundInstanceMessages(llmState.instances[0].id)(llmState).map(
        ({ role, content }) => ({ role, content })
      )
    ).toEqual(source.draft.messages);
    expect(llmState.instances[0].model.invocationParameters).toMatchObject({
      temperature: 0.2,
    });
  });
});
