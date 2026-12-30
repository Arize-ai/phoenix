import type { StateCreator } from "zustand";
import { create } from "zustand";
import { devtools, persist } from "zustand/middleware";

import { SPAN_EVALUATOR_TEMPLATE } from "@phoenix/components/evaluators/templates/spanEvaluatorTemplate";
import { createDecisionDraft } from "@phoenix/components/playground/decisionUtils";
import {
  getDefaultInvocationConfig,
  parseInvocationConfig,
  writeInvocationConfigField,
} from "@phoenix/components/playground/providerAdapters";
import { TemplateFormats } from "@phoenix/components/templateEditor/constants";
import type { TemplateFormat } from "@phoenix/components/templateEditor/types";
import {
  DEFAULT_CHAT_ROLE,
  DEFAULT_MODEL_NAME,
  DEFAULT_MODEL_PROVIDER,
} from "@phoenix/constants/generativeConstants";
import { PLAYGROUND_STORAGE_KEY } from "@phoenix/constants/storageConstants";
import type { PartialOutputToolCall } from "@phoenix/pages/playground/PlaygroundToolCall";

import { convertMessageToolCallsToProvider } from "./playgroundStoreUtils";
import { createPlaygroundEvaluatorTask } from "./playgroundTask";
import { DEFAULT_TEMPLATE_VARIABLES_PATH_BY_MODE } from "./templateVariablesPath";
import {
  type ChatMessage,
  type DecisionPromptDraft,
  type ExperimentScaffold,
  type GenAIOperationType,
  type InitialPlaygroundState,
  type ModelConfig,
  type PlaygroundChatTemplate,
  type PlaygroundError,
  type PlaygroundEvaluatorTaskKind,
  type PlaygroundInstance,
  type PlaygroundInstanceSource,
  type PlaygroundNormalizedChatTemplate,
  type PlaygroundNormalizedInstance,
  type PlaygroundRepetitionStatus,
  type PlaygroundState,
  type PlaygroundStateByDatasetId,
  PlaygroundStateByDatasetIdSchema,
  type PlaygroundMode,
  type PlaygroundTextCompletionTemplate,
} from "./types";

let playgroundInstanceId = 0;
let playgroundRunId = 0;
// This value must be truthy in order for message re-ordering to work
let playgroundMessageId = 1;
let playgroundToolId = 0;
let playgroundDecisionPromptId = 0;

/**
 * Generates a new playground instance ID
 */
export const generateInstanceId = () => playgroundInstanceId++;

/**
 * Generates a new playground message ID
 */
export const generateMessageId = () => playgroundMessageId++;

/**
 * Generates a new playground tool ID
 */
export const generateToolId = () => playgroundToolId++;

/**
 * Generates a new playground decision prompt id
 */
export const generateDecisionPromptId = () => playgroundDecisionPromptId++;

/**
 * Generates a new playground run ID
 */
const generateRunId = () => playgroundRunId++;

/**
 * Resets the playground instance ID to 0
 *
 * NB: This is only used for testing purposes
 */
export const _resetInstanceId = () => {
  playgroundInstanceId = 0;
};

/**
 * Resets the playground message ID to 0
 *
 * NB: This is only used for testing purposes
 */
export const _resetMessageId = () => {
  playgroundMessageId = 0;
};

/**
 * Resets the playground tool ID to 0
 *
 * NB: This is only used for testing purposes
 */
export const _resetToolId = () => {
  playgroundToolId = 0;
};

export const generateChatCompletionTemplate = (): PlaygroundChatTemplate => ({
  __type: "chat",
  messages: [
    {
      id: generateMessageId(),
      role: "system",
      content: "You are a chatbot",
    },
    {
      id: generateMessageId(),
      role: "user",
      content: "{{question}}",
    },
  ],
});

/**
 * The judge prompt a new LLM evaluator draft starts from. An evaluator task
 * judges the dataset example as the span it was converted from, so it opens
 * on the span template (`input` and `output`, no `reference`) rather than the
 * reference-answer rubric the dataset evaluator form opens with.
 */
export const generateJudgeChatTemplate = (): PlaygroundChatTemplate => ({
  __type: "chat",
  messages: [
    {
      id: generateMessageId(),
      role: "system",
      content: SPAN_EVALUATOR_TEMPLATE.systemPrompt,
    },
    {
      id: generateMessageId(),
      role: "user",
      content: SPAN_EVALUATOR_TEMPLATE.userPrompt,
    },
  ],
});

export const normalizeChatTemplate = (template: PlaygroundChatTemplate) => {
  return {
    template: {
      __type: "chat",
      messageIds: template.messages.map((message) => message.id),
    } satisfies PlaygroundNormalizedChatTemplate,
    messages: template.messages.reduce<Record<number, ChatMessage>>(
      (acc, message) => {
        acc[message.id] = message;
        return acc;
      },
      {}
    ),
  };
};

/**
 * Moves an instance's decision prompt out of the instance and under a new
 * decision prompt id, the way {@link normalizeChatTemplate} moves messages.
 * An instance without the field keeps it absent, so merging the result over
 * another instance leaves that instance's decision prompt alone.
 */
function normalizeDecisionPrompt<
  T extends Pick<PlaygroundInstance, "decisionPrompt">,
>(
  instance: T
): {
  instance: Omit<T, "decisionPrompt"> &
    Pick<PlaygroundNormalizedInstance, "decisionPromptId">;
  decisionPrompts: Record<number, DecisionPromptDraft>;
} {
  if (!("decisionPrompt" in instance)) {
    return { instance, decisionPrompts: {} };
  }
  const { decisionPrompt, ...rest } = instance;
  if (decisionPrompt == null) {
    return {
      instance: { ...rest, decisionPromptId: decisionPrompt },
      decisionPrompts: {},
    };
  }
  const decisionPromptId = generateDecisionPromptId();
  return {
    instance: { ...rest, decisionPromptId },
    decisionPrompts: { [decisionPromptId]: decisionPrompt },
  };
}

/**
 * An instance ready for the store, with the messages its template references
 * and its decision prompt.
 */
type NormalizedInstanceInsert = {
  instance: PlaygroundNormalizedInstance;
  messages: Record<number, ChatMessage>;
  decisionPrompts: Record<number, DecisionPromptDraft>;
};

/**
 * Normalizes a denormalized instance into the store's shape under the given
 * id, returning the messages to merge into `allInstanceMessages` and the
 * decision prompt to merge into `allInstanceDecisionPrompts`.
 */
function normalizeInstance(
  instance: Omit<PlaygroundInstance, "id">,
  id: number
): NormalizedInstanceInsert {
  const { instance: withoutDecisionPrompt, decisionPrompts } =
    normalizeDecisionPrompt(instance);

  if (withoutDecisionPrompt.template.__type !== "chat") {
    return {
      instance: {
        ...withoutDecisionPrompt,
        template: withoutDecisionPrompt.template,
        id,
      },
      messages: {},
      decisionPrompts,
    };
  }

  const normalized = normalizeChatTemplate(withoutDecisionPrompt.template);

  return {
    instance: { ...withoutDecisionPrompt, template: normalized.template, id },
    messages: normalized.messages,
    decisionPrompts,
  };
}

const DEFAULT_TEXT_COMPLETION_TEMPLATE: PlaygroundTextCompletionTemplate = {
  __type: "text_completion",
  prompt: "{{question}}",
};

export const DEFAULT_INSTANCE_PARAMS = () =>
  ({
    model: {
      provider: DEFAULT_MODEL_PROVIDER,
      modelName: DEFAULT_MODEL_NAME,
      invocationParameters: getDefaultInvocationConfig(DEFAULT_MODEL_PROVIDER),
    },
    tools: [],
    // Default to auto tool choice as you are probably testing the LLM for it's ability to pick
    toolChoice: { type: "ZERO_OR_MORE" },
    repetitions: {
      1: {
        output: null,
        spanId: null,
        error: null,
        status: "notStarted",
        toolCalls: {},
      },
    },
    activeRunId: null,
    task: { type: "prompt" },
  }) satisfies Partial<PlaygroundInstance>;

/**
 * Creates a new normalized playground instance, and an object of instance messages that can be merged
 * into a normalized store of messages
 *
 * @returns an object containing the instance and the instance messages
 */
export function createNormalizedPlaygroundInstance() {
  const template = generateChatCompletionTemplate();
  const normalizedTemplate = normalizeChatTemplate(template);
  return {
    instance: {
      id: generateInstanceId(),
      template: normalizedTemplate.template,
      ...DEFAULT_INSTANCE_PARAMS(),
      selectedRepetitionNumber: 1,
    } as PlaygroundNormalizedInstance,
    instanceMessages: normalizedTemplate.messages,
  };
}

/**
 * A fresh evaluator draft as a denormalized instance. An LLM draft carries
 * the default judge prompt as its template; a code draft's template is
 * empty because the code, not a prompt, is what runs.
 */
export function createEvaluatorTaskInstance({
  kind,
  model,
}: {
  kind: PlaygroundEvaluatorTaskKind;
  model?: ModelConfig;
}): Omit<PlaygroundInstance, "id"> {
  const params = DEFAULT_INSTANCE_PARAMS();
  const chatModel = model?.modelType === "DECISION" ? undefined : model;

  return {
    ...params,
    model: chatModel ?? params.model,
    template:
      kind === "LLM"
        ? generateJudgeChatTemplate()
        : { __type: "chat", messages: [] },
    // The judge must call its output tool.
    toolChoice: kind === "LLM" ? { type: "ONE_OR_MORE" } : params.toolChoice,
    selectedRepetitionNumber: 1,
    task: {
      type: "evaluator",
      evaluator: createPlaygroundEvaluatorTask({ kind }),
    },
  };
}

/**
 * A fresh decision instance: the default decision prompt, and a decision model the
 * user still has to pick unless the page already holds one. The chat model it
 * replaces is kept, so the model picker can switch back.
 */
export function createDecisionTaskInstance({
  model,
  llmModel,
}: {
  /** The model the page holds; a decision model is kept, a chat one is not. */
  model?: ModelConfig;
  /** The chat model to switch back to; the page's, or the default. */
  llmModel?: ModelConfig;
} = {}): Omit<PlaygroundInstance, "id"> {
  const params = DEFAULT_INSTANCE_PARAMS();
  const chatModel = model?.modelType === "DECISION" ? undefined : model;

  return {
    ...params,
    template: { __type: "chat", messages: [] },
    llmModel: llmModel ?? chatModel ?? params.model,
    model:
      model?.modelType === "DECISION"
        ? model
        : {
            provider: DEFAULT_MODEL_PROVIDER,
            modelName: null,
            modelType: "DECISION",
            invocationParameters: params.model.invocationParameters,
            baseUrl: null,
          },
    decisionPrompt: createDecisionDraft(),
    selectedRepetitionNumber: 1,
    task: { type: "decision" },
  };
}

/**
 * Builds the instance `addInstance` and `replaceInstance` insert for a
 * source, plus its messages. Saved sources come back as drafts of their
 * kind that carry the reference in `loadingSource`; the page fetches the
 * content and lands it with `loadInstance`.
 */
function createInstanceFromSource(
  state: Pick<
    PlaygroundState,
    "instances" | "allInstanceMessages" | "allInstanceDecisionPrompts"
  >,
  source: PlaygroundInstanceSource
): NormalizedInstanceInsert | null {
  const firstInstance = state.instances[0];

  if (source.type === "duplicate") {
    return firstInstance ? duplicateInstance(firstInstance, state) : null;
  }

  // A new task keeps the page's model so comparisons start on equal footing.
  const model = firstInstance?.model;
  const chatModel =
    model?.modelType === "DECISION" ? firstInstance?.llmModel : model;
  const llmModel = firstInstance?.llmModel;

  if (source.type === "new") {
    if (source.taskType === "decision") {
      return normalizeInstance(
        createDecisionTaskInstance({ model, llmModel }),
        generateInstanceId()
      );
    }

    if (source.taskType === "evaluator") {
      return normalizeInstance(
        createEvaluatorTaskInstance({
          kind: source.evaluatorKind,
          model: chatModel,
        }),
        generateInstanceId()
      );
    }

    const { instance, instanceMessages } = createNormalizedPlaygroundInstance();

    return {
      instance: { ...instance, model: chatModel ?? instance.model },
      messages: instanceMessages,
      decisionPrompts: {},
    };
  }

  if (source.type === "decision") {
    return normalizeInstance(
      {
        ...createDecisionTaskInstance({ model, llmModel }),
        loadingSource: source,
      },
      generateInstanceId()
    );
  }

  if (source.type === "prompt") {
    const { instance, instanceMessages } = createNormalizedPlaygroundInstance();

    return {
      instance: {
        ...instance,
        model: chatModel ?? instance.model,
        loadingSource: source,
      },
      messages: instanceMessages,
      decisionPrompts: {},
    };
  }

  // A saved evaluator's kind is only known once fetched; the draft is
  // replaced wholesale when its content lands.
  const draft = createEvaluatorTaskInstance({ kind: "LLM", model: chatModel });

  return normalizeInstance(
    {
      ...draft,
      task: {
        type: "evaluator",
        evaluator: {
          ...createPlaygroundEvaluatorTask({ kind: "LLM" }),
          source: {
            evaluatorId:
              source.type === "evaluator" ? source.evaluatorId : null,
            datasetEvaluatorId:
              source.type === "datasetEvaluator"
                ? source.datasetEvaluatorId
                : null,
            projectEvaluatorId:
              source.type === "projectEvaluator"
                ? source.projectEvaluatorId
                : null,
          },
        },
      },
      loadingSource: source,
    },
    generateInstanceId()
  );
}

/**
 * Today's Compare: a copy of the instance with fresh message and decision
 * prompt ids and no run state.
 */
function duplicateInstance(
  source: PlaygroundNormalizedInstance,
  {
    allInstanceMessages,
    allInstanceDecisionPrompts,
  }: Pick<PlaygroundState, "allInstanceMessages" | "allInstanceDecisionPrompts">
): NormalizedInstanceInsert {
  let template = source.template;
  let messages: Record<number, ChatMessage> = {};

  if (source.template.__type === "chat") {
    const copiedMessages = source.template.messageIds
      .map((id) => allInstanceMessages[id])
      .map((message) => ({ ...message, id: generateMessageId() }));

    template = {
      ...source.template,
      messageIds: copiedMessages.map((message) => message.id),
    };
    messages = copiedMessages.reduce<Record<number, ChatMessage>>(
      (acc, message) => {
        acc[message.id] = message;

        return acc;
      },
      {}
    );
  }

  let decisionPromptId = source.decisionPromptId;
  let decisionPrompts: Record<number, DecisionPromptDraft> = {};
  const decisionPrompt =
    source.decisionPromptId != null
      ? allInstanceDecisionPrompts[source.decisionPromptId]
      : undefined;
  if (decisionPrompt) {
    decisionPromptId = generateDecisionPromptId();
    decisionPrompts = {
      [decisionPromptId]: structuredClone(decisionPrompt),
    };
  }

  return {
    instance: {
      ...source,
      template,
      decisionPromptId,
      id: generateInstanceId(),
      activeRunId: null,
      experiment: null,
      repetitions: {},
    },
    messages,
    decisionPrompts,
  };
}

/**
 * Gets the initial instances for the playground store
 * If the initial props has instances, those will be used.
 * Incoming instances are normalized on entry, and should not be normalized before passing to this function
 * If not a default instance will be created and saved model config defaults will be used if present.
 * @returns a list of {@link PlaygroundNormalizedInstance} instances
 *
 * NB: This function is only exported for testing
 */
export function getInitialInstances(initialProps: InitialPlaygroundState): {
  instances: Array<PlaygroundNormalizedInstance>;
  instanceMessages: Record<number, ChatMessage>;
  instanceDecisionPrompts: Record<number, DecisionPromptDraft>;
} {
  if (initialProps.instances != null && initialProps.instances.length > 0) {
    let initialInstancesMessageMap: Record<number, ChatMessage> = {};
    let initialInstancesDecisionPromptMap: Record<number, DecisionPromptDraft> =
      {};
    const normalizedInstances = initialProps.instances.map((denormalized) => {
      const { instance, decisionPrompts } =
        normalizeDecisionPrompt(denormalized);
      initialInstancesDecisionPromptMap = {
        ...initialInstancesDecisionPromptMap,
        ...decisionPrompts,
      };
      if (instance.template.__type === "chat") {
        const normalizedTemplate = normalizeChatTemplate(instance.template);
        initialInstancesMessageMap = {
          ...initialInstancesMessageMap,
          ...normalizedTemplate.messages,
        };
        return {
          ...instance,
          template: normalizedTemplate.template,
        } satisfies PlaygroundNormalizedInstance;
      }
      return instance as PlaygroundNormalizedInstance;
    });
    return {
      instances: normalizedInstances,
      instanceMessages: initialInstancesMessageMap,
      instanceDecisionPrompts: initialInstancesDecisionPromptMap,
    };
  }
  const { instance, instanceMessages } = createNormalizedPlaygroundInstance();

  const preferredProvider =
    initialProps.defaultModelProvider ?? DEFAULT_MODEL_PROVIDER;
  const preferredModelName =
    initialProps.defaultModelName ?? DEFAULT_MODEL_NAME;
  // Seed the instance with the user's preferred default provider/model so it
  // is used when no saved config exists for that provider.
  instance.model = {
    ...instance.model,
    provider: preferredProvider,
    modelName: preferredModelName,
    invocationParameters: getDefaultInvocationConfig(preferredProvider),
  };

  const savedModelConfigs = Object.values(initialProps.modelConfigByProvider);
  const hasSavedModelConfig = savedModelConfigs.length > 0;
  if (!hasSavedModelConfig) {
    return {
      instances: [instance],
      instanceMessages,
      instanceDecisionPrompts: {},
    };
  }
  // A saved per-provider config (e.g. last-used invocation params for the
  // preferred provider) takes precedence over the bare user preference. When
  // the user has explicitly set a preferred provider but has no saved config
  // for it, keep the bare user preference rather than falling back to an
  // unrelated provider's saved config.
  const savedPreferredProviderConfig = savedModelConfigs.find(
    (config) => config.provider === preferredProvider
  );
  const savedConfigToUse =
    savedPreferredProviderConfig ??
    (initialProps.defaultModelProvider == null
      ? savedModelConfigs[0]
      : undefined);
  if (savedConfigToUse) {
    instance.model = {
      ...instance.model,
      ...savedConfigToUse,
      // A saved default configures the provider; it never turns a chat
      // instance into a decision instance.
      modelType: "CHAT",
      invocationParameters: parseInvocationConfig(
        savedConfigToUse.provider,
        savedConfigToUse.invocationParameters
      ),
    };
  }
  return {
    instances: [instance],
    instanceMessages,
    instanceDecisionPrompts: {},
  };
}

export const createPlaygroundStore = (props: InitialPlaygroundState) => {
  const { instances, instanceMessages, instanceDecisionPrompts } =
    getInitialInstances(props);
  const playgroundStore: StateCreator<
    PlaygroundState,
    [["zustand/devtools", never]]
  > = (set, get) => ({
    streaming: true,
    repetitions: 1,
    recordExperiments: true,
    runExampleIds: null,
    nextExperimentScaffold: null,
    operationType: "chat",
    inputMode: "manual",
    dirtyInstances: {},
    sessionRunUsageBySpanId: {},
    input: {
      // variablesValueCache is used to store the values of variables for the
      // manual input mode. It is indexed by the variable key. It keeps old
      // values when variables are removed or when switching to dataset input so that they can be restored.
      variablesValueCache: {},
    },
    templateFormat: TemplateFormats.Mustache,
    ...props,
    instances,
    allInstanceMessages: instanceMessages,
    externallyUpdatedMessageRevisionById: {},
    externallyUpdatedToolRevisionById: {},
    externallyUpdatedDecisionPromptRevisionById: {},
    allInstanceDecisionPrompts: instanceDecisionPrompts,
    stateByDatasetId: props.stateByDatasetId
      ? props.stateByDatasetId
      : props.datasetId
        ? { [props.datasetId]: createDatasetState() }
        : {},
    initialSelectedDatasetEvaluatorIds:
      props.selectedDatasetEvaluatorIds ?? null,
    datasetId: props.datasetId ?? null,
    setDatasetId: (datasetId: string | null) => {
      set({ datasetId }, false, { type: "setDatasetId" });
      if (!datasetId) {
        return;
      }
      const datasetState = get().stateByDatasetId[datasetId];
      if (datasetState) {
        return;
      }
      // initialize state to defaults when switching to a new dataset
      set(
        {
          stateByDatasetId: {
            ...get().stateByDatasetId,
            [datasetId]: createDatasetState(),
          },
        },
        false,
        { type: "setDatasetId/initialize" }
      );
    },
    setInput: (input) => {
      set({ input }, false, { type: "setInput" });
    },
    setOperationType: (operationType: GenAIOperationType) => {
      if (operationType === "chat") {
        const normalizedInstances: PlaygroundNormalizedInstance[] = [];
        let messageMap: Record<number, ChatMessage> = {};
        get().instances.forEach((instance) => {
          const newMessage = generateChatCompletionTemplate();
          const normalizedTemplate = normalizeChatTemplate(newMessage);
          messageMap = {
            ...messageMap,
            ...normalizedTemplate.messages,
          };
          normalizedInstances.push({
            ...instance,
            template: normalizedTemplate.template,
          });
        });
        set(
          {
            instances: normalizedInstances,
            allInstanceMessages: messageMap,
          },
          false,
          { type: "setOperationType/chat" }
        );
      } else {
        set(
          {
            instances: get().instances.map((instance) => ({
              ...instance,
              template: DEFAULT_TEXT_COMPLETION_TEMPLATE,
            })),
          },
          false,
          { type: "setOperationType/text_completion" }
        );
      }
      set({ operationType }, false, { type: "setOperationType" });
    },
    addInstance: (source) => {
      const created = createInstanceFromSource(get(), source);

      if (!created) {
        return null;
      }

      set(
        {
          allInstanceMessages: {
            ...get().allInstanceMessages,
            ...created.messages,
          },
          allInstanceDecisionPrompts: {
            ...get().allInstanceDecisionPrompts,
            ...created.decisionPrompts,
          },
          instances: [...get().instances, created.instance],
        },
        false,
        { type: "addInstance" }
      );

      return created.instance.id;
    },
    duplicateInstance: (instanceId) => {
      const instances = get().instances;
      const sourceIndex = instances.findIndex(
        (instance) => instance.id === instanceId
      );
      const source = instances[sourceIndex];
      if (!source) return null;
      const created = duplicateInstance(source, get());
      set(
        {
          allInstanceMessages: {
            ...get().allInstanceMessages,
            ...created.messages,
          },
          allInstanceDecisionPrompts: {
            ...get().allInstanceDecisionPrompts,
            ...created.decisionPrompts,
          },
          instances: [
            ...instances.slice(0, sourceIndex + 1),
            created.instance,
            ...instances.slice(sourceIndex + 1),
          ],
        },
        false,
        { type: "duplicateInstance" }
      );
      return created.instance.id;
    },
    replaceInstance: ({ instanceId, source }) => {
      const instances = get().instances;

      if (!instances.some((instance) => instance.id === instanceId)) {
        return null;
      }

      const created = createInstanceFromSource(get(), source);

      if (!created) {
        return null;
      }

      const shouldResetTemplateFormat =
        created.instance.task.type === "evaluator" &&
        created.instance.task.evaluator.kind === "LLM" &&
        get().templateFormat === TemplateFormats.NONE;

      set(
        {
          ...(shouldResetTemplateFormat
            ? { templateFormat: TemplateFormats.Mustache }
            : {}),
          allInstanceMessages: {
            ...get().allInstanceMessages,
            ...created.messages,
          },
          allInstanceDecisionPrompts: {
            ...get().allInstanceDecisionPrompts,
            ...created.decisionPrompts,
          },
          instances: instances.map((instance) =>
            instance.id === instanceId ? created.instance : instance
          ),
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: false,
            [created.instance.id]: false,
          },
        },
        false,
        { type: "replaceInstance" }
      );

      return created.instance.id;
    },
    loadInstance: ({ instanceId, instance }) => {
      const instances = get().instances;

      if (!instances.some((current) => current.id === instanceId)) {
        return;
      }

      const loaded = normalizeInstance(instance, instanceId);
      set(
        {
          allInstanceMessages: {
            ...get().allInstanceMessages,
            ...loaded.messages,
          },
          allInstanceDecisionPrompts: {
            ...get().allInstanceDecisionPrompts,
            ...loaded.decisionPrompts,
          },
          instances: instances.map((current) =>
            current.id === instanceId
              ? { ...current, ...loaded.instance, loadingSource: null }
              : current
          ),
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: false,
          },
        },
        false,
        { type: "loadInstance" }
      );
    },
    updateDecisionPrompt: ({ instanceId, request }) => {
      const instance = get().instances.find(
        (instance) => instance.id === instanceId
      );
      if (!instance) {
        return;
      }
      if (instance.decisionPromptId == null) {
        // The instance's first decision prompt: the only edit that touches instances.
        const decisionPromptId = generateDecisionPromptId();
        set(
          {
            allInstanceDecisionPrompts: {
              ...get().allInstanceDecisionPrompts,
              [decisionPromptId]: request,
            },
            dirtyInstances: { ...get().dirtyInstances, [instanceId]: true },
            instances: get().instances.map((instance) =>
              instance.id === instanceId
                ? { ...instance, decisionPromptId }
                : instance
            ),
          },
          false,
          { type: "updateDecisionPrompt/add" }
        );
        return;
      }
      set(
        {
          allInstanceDecisionPrompts: {
            ...get().allInstanceDecisionPrompts,
            [instance.decisionPromptId]: request,
          },
          dirtyInstances: { ...get().dirtyInstances, [instanceId]: true },
        },
        false,
        { type: "updateDecisionPrompt" }
      );
    },
    syncInvocationParametersWithSpecs: ({
      instanceId,
      modelConfigByProvider,
    }) => {
      const instances = get().instances;
      set(
        {
          instances: instances.map((instance) => {
            if (instance.id === instanceId) {
              const { baseUrl, endpoint, region } =
                modelConfigByProvider[instance.model.provider] ?? {};
              return {
                ...instance,
                model: {
                  ...instance.model,
                  baseUrl: instance.model.baseUrl ?? baseUrl,
                  endpoint: instance.model.endpoint ?? endpoint,
                  region: instance.model.region ?? region,
                },
              };
            }
            return instance;
          }),
        },
        false,
        { type: "syncInvocationParametersWithSpecs" }
      );
    },
    updateProvider: ({ instanceId, provider, modelConfigByProvider }) => {
      const instances = get().instances;
      const instance = instances.find((instance) => instance.id === instanceId);
      if (!instance) {
        return;
      }
      if (instance.model.provider === provider) {
        return;
      }

      const savedProviderConfig = modelConfigByProvider[provider];
      const functionTools = instance.tools.filter(
        (tool) => tool.kind === "function"
      );
      const functionToolNames = new Set(
        functionTools.map((tool) => tool.definition.name)
      );
      const toolChoice =
        functionTools.length === 0
          ? undefined
          : instance.toolChoice?.type === "SPECIFIC_FUNCTION" &&
              !functionToolNames.has(instance.toolChoice.functionName ?? "")
            ? { type: "ZERO_OR_MORE" as const }
            : (instance.toolChoice ?? undefined);

      // Set default baseUrl for OLLAMA if no saved config exists
      const getDefaultBaseUrl = (provider: ModelProvider) => {
        if (provider === "OLLAMA") {
          return "http://localhost:11434/v1";
        }
        return null;
      };

      const patch: Partial<PlaygroundNormalizedInstance> = {
        // A saved provider config wins on provider switch. Without one, start
        // from provider defaults so the new provider owns its own invocation
        // parameter semantics.
        model: (() => {
          // Keep unrelated model fields unless the provider switch below
          // deliberately resets them.
          const baseModel = { ...instance.model };
          // When switching providers without a saved config, start from the new
          // provider's defaults. Cross-provider scalar carry-over would require
          // explicit semantic mapping (e.g. whether a source provider's
          // temperature should apply to the new provider), so do not infer it
          // from shared field names.
          const invocationParameters = savedProviderConfig?.invocationParameters
            ? parseInvocationConfig(
                provider,
                savedProviderConfig.invocationParameters
              )
            : getDefaultInvocationConfig(provider);

          // Routing fields are provider-specific and must be rebuilt for the
          // selected provider.
          const resetFields = {
            modelName: null,
            baseUrl: getDefaultBaseUrl(provider),
            endpoint: null,
            region: null,
            customHeaders: null,
            customProvider: null,
            openaiApiType: null,
          };

          // Merge saved provider fields last, then force the selected provider
          // and normalized invocation parameters.
          const finalModel = {
            ...baseModel,
            ...resetFields,
            ...(savedProviderConfig || {}),
            // A saved default never changes the instance's model type.
            modelType: instance.model.modelType ?? "CHAT",
            invocationParameters,
            // responseFormat is canonical (provider-agnostic) — carry through if present
            ...(instance.model.responseFormat != null
              ? { responseFormat: instance.model.responseFormat }
              : {}),
            provider,
          };

          return finalModel;
        })(),
        toolChoice,
        tools: functionTools,
      };
      const messageMapPatch: Record<number, ChatMessage> = {};
      if (instance.template.__type === "chat") {
        instance.template.messageIds.forEach((messageId) => {
          const message = get().allInstanceMessages[messageId];
          if (message) {
            messageMapPatch[messageId] = {
              ...message,
              toolCalls: convertMessageToolCallsToProvider({
                toolCalls: message.toolCalls,
                provider,
              }),
            };
          }
        });
      }
      set(
        {
          allInstanceMessages: {
            ...get().allInstanceMessages,
            ...messageMapPatch,
          },
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: true,
          },
          instances: instances.map((instance) => {
            if (instance.id === instanceId) {
              return {
                ...instance,
                ...patch,
              };
            }
            return instance;
          }),
        },
        false,
        { type: "updateProvider" }
      );
    },
    updateModel: ({ instanceId, patch }) => {
      const instances = get().instances;
      const instance = instances.find((instance) => instance.id === instanceId);
      if (!instance) {
        return;
      }
      const shouldDropRawTools =
        patch.openaiApiType !== undefined &&
        patch.openaiApiType !== instance.model.openaiApiType;
      const tools = shouldDropRawTools
        ? instance.tools.filter((tool) => tool.kind === "function")
        : instance.tools;
      const functionToolNames = new Set(
        tools
          .filter((tool) => tool.kind === "function")
          .map((tool) => tool.definition.name)
      );
      const toolChoice =
        tools.length === 0
          ? undefined
          : instance.toolChoice?.type === "SPECIFIC_FUNCTION" &&
              !functionToolNames.has(instance.toolChoice.functionName ?? "")
            ? { type: "ZERO_OR_MORE" as const }
            : instance.toolChoice;
      set(
        {
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: true,
          },
          instances: instances.map((instance) => {
            if (instance.id === instanceId) {
              return {
                ...instance,
                tools,
                toolChoice,
                model: {
                  ...instance.model,
                  ...patch,
                  // Decision instances carry no chat invocation parameters,
                  // and their providers have no chat adapter to parse them.
                  invocationParameters:
                    instance.task.type === "decision"
                      ? instance.model.invocationParameters
                      : parseInvocationConfig(
                          instance.model.provider,
                          instance.model.invocationParameters
                        ),
                },
              };
            }
            return instance;
          }),
        },
        false,
        { type: "updateModel" }
      );
    },
    deleteInstance: (instanceId: number) => {
      const instances = get().instances;
      set(
        {
          instances: instances.filter((instance) => instance.id !== instanceId),
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: false,
          },
        },
        false,
        { type: "deleteInstance" }
      );
    },
    addMessage: ({ playgroundInstanceId, messages }) => {
      const instances = get().instances;
      let newMessages: ChatMessage[] = [];
      if (Array.isArray(messages)) {
        newMessages = messages;
      } else if (messages) {
        newMessages = [messages];
      } else {
        newMessages = [
          {
            id: generateMessageId(),
            role: DEFAULT_CHAT_ROLE,
            content: "",
          },
        ];
      }

      // Update the given instance
      set(
        {
          allInstanceMessages: {
            ...get().allInstanceMessages,
            ...newMessages.reduce<Record<number, ChatMessage>>(
              (acc, message) => {
                acc[message.id] = message;
                return acc;
              },
              {}
            ),
          },
          dirtyInstances: {
            ...get().dirtyInstances,
            [playgroundInstanceId]: true,
          },
          instances: instances.map((instance) => {
            if (
              instance.id === playgroundInstanceId &&
              instance?.template &&
              instance?.template.__type === "chat"
            ) {
              return {
                ...instance,
                template: {
                  ...instance.template,
                  messageIds: [
                    ...instance.template.messageIds,
                    ...newMessages.map((message) => message.id),
                  ],
                },
              };
            }
            return instance;
          }),
        },
        false,
        { type: "addMessage" }
      );
    },
    updateMessage: ({ messageId, patch, instanceId }) => {
      const allInstanceMessages = get().allInstanceMessages;
      set(
        {
          allInstanceMessages: {
            ...allInstanceMessages,
            [messageId]: {
              ...allInstanceMessages[messageId],
              ...patch,
            },
          },
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: true,
          },
        },
        false,
        { type: "updateMessage" }
      );
    },
    deleteMessage: ({ instanceId, messageId }) => {
      const instances = get().instances;
      const allInstanceMessages = get().allInstanceMessages;
      set(
        {
          allInstanceMessages: Object.fromEntries(
            Object.entries(allInstanceMessages).filter(
              ([, { id }]) => id !== messageId
            )
          ),
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: true,
          },
          instances: instances.map((instance) => {
            if (
              instance.id === instanceId &&
              instance?.template &&
              instance?.template.__type === "chat"
            ) {
              return {
                ...instance,
                template: {
                  ...instance.template,
                  messageIds: instance.template.messageIds.filter(
                    (id) => id !== messageId
                  ),
                },
              };
            }
            return instance;
          }),
        },
        false,
        { type: "deleteMessage" }
      );
    },
    setSelectedRepetitionNumber: (
      instanceId: number,
      repetitionNumber: number
    ) => {
      const instances = get().instances;
      const instanceIndex = instances.findIndex(
        (instance) => instance.id === instanceId
      );
      if (instanceIndex === -1) {
        return;
      }
      set(
        {
          instances: instances.map((instance, idx) =>
            idx === instanceIndex
              ? { ...instance, selectedRepetitionNumber: repetitionNumber }
              : instance
          ),
        },
        false,
        { type: "setSelectedRepetitionNumber" }
      );
    },

    updateInstance: ({ instanceId, patch, dirty }) => {
      const instances = get().instances;
      set(
        {
          dirtyInstances: {
            ...get().dirtyInstances,
            ...(dirty != null ? { [instanceId]: dirty } : {}),
          },
          instances: instances.map((instance) => {
            if (instance.id === instanceId) {
              return {
                ...instance,
                ...patch,
              };
            }
            return instance;
          }),
        },
        false,
        { type: "updateInstance" }
      );
    },
    markToolsExternallyUpdated: (toolIds) => {
      if (toolIds.length === 0) return;
      set(
        (state) => {
          const next = { ...state.externallyUpdatedToolRevisionById };
          for (const toolId of toolIds) {
            next[toolId] = (next[toolId] ?? 0) + 1;
          }
          return { externallyUpdatedToolRevisionById: next };
        },
        false,
        { type: "markToolsExternallyUpdated" }
      );
    },
    markDecisionPromptExternallyUpdated: (decisionPromptId) => {
      set(
        (state) => ({
          externallyUpdatedDecisionPromptRevisionById: {
            ...state.externallyUpdatedDecisionPromptRevisionById,
            [decisionPromptId]:
              (state.externallyUpdatedDecisionPromptRevisionById[
                decisionPromptId
              ] ?? 0) + 1,
          },
        }),
        false,
        { type: "markDecisionPromptExternallyUpdated" }
      );
    },
    runPlaygroundInstances: (instanceIds, options) => {
      const instances = get().instances;
      const allInstanceDecisionPrompts = get().allInstanceDecisionPrompts;
      const repetitions = get().repetitions;
      set(
        {
          runExampleIds: options?.exampleIds ?? null,
          instances: instances.map((instance) => {
            if (instanceIds != null && !instanceIds.includes(instance.id)) {
              return instance;
            }

            const decisionPrompt =
              instance.decisionPromptId != null
                ? allInstanceDecisionPrompts[instance.decisionPromptId]
                : instance.decisionPromptId;

            return {
              ...instance,
              activeRunId: generateRunId(),
              decisionRunRequest: decisionPrompt
                ? structuredClone(decisionPrompt)
                : decisionPrompt,
              repetitions: Object.fromEntries(
                Array.from({ length: repetitions }, (_, i) => [
                  i + 1,
                  {
                    output: null,
                    spanId: null,
                    error: null,
                    status: "pending",
                    toolCalls: {},
                  },
                ])
              ),
              selectedRepetitionNumber: 1,
            };
          }),
        },
        false,
        { type: "runPlaygroundInstances" }
      );
    },
    cancelPlaygroundInstances: () => {
      const instances = get().instances;
      set(
        {
          runExampleIds: null,
          instances: instances.map((instance) => ({
            ...instance,
            activeRunId: null,
            repetitions: Object.fromEntries(
              Object.entries(instance.repetitions).map(
                ([repetitionNumber, repetition]) => [
                  repetitionNumber,
                  repetition
                    ? {
                        ...repetition,
                        status: "finished",
                      }
                    : undefined,
                ]
              )
            ),
          })),
        },
        false,
        { type: "cancelPlaygroundInstances" }
      );
    },
    markPlaygroundInstanceComplete: (instanceId: number) => {
      const instances = get().instances;
      const nextInstances: PlaygroundNormalizedInstance[] = instances.map(
        (instance) => {
          if (instance.id === instanceId) {
            return {
              ...instance,
              activeRunId: null,
              repetitions: Object.fromEntries(
                Object.entries(instance.repetitions).map(
                  ([repetitionNumber, repetition]) => {
                    return [
                      repetitionNumber,
                      repetition
                        ? {
                            ...repetition,
                            status: "finished",
                          }
                        : undefined,
                    ];
                  }
                )
              ),
            };
          }
          return instance;
        }
      );
      set(
        {
          instances: nextInstances,
          // The run's example scope ends with its last running instance.
          runExampleIds: nextInstances.some(
            (instance) => instance.activeRunId != null
          )
            ? get().runExampleIds
            : null,
        },
        false,
        { type: "markPlaygroundInstanceComplete" }
      );
    },
    setTemplateFormat: (templateFormat: TemplateFormat) => {
      set({ templateFormat }, false, { type: "setTemplateFormat" });
    },
    setVariableValue: (key: string, value: string) => {
      const input = get().input;
      set(
        {
          input: {
            ...input,
            variablesValueCache: { ...input.variablesValueCache, [key]: value },
          },
        },
        false,
        { type: "setVariableValue" }
      );
    },
    setVariableValues: (values: { key: string; value: string }[]) => {
      const input = get().input;
      const variableValues = Object.fromEntries(
        values.map(({ key, value }) => [key, value])
      );
      set(
        {
          input: {
            ...input,
            variablesValueCache: {
              ...input.variablesValueCache,
              ...variableValues,
            },
          },
        },
        false,
        { type: "setVariableValues" }
      );
    },
    setVariableReadAsText: ({
      name,
      isReadAsText,
    }: {
      name: string;
      isReadAsText: boolean;
    }) => {
      const input = get().input;
      set(
        {
          input: {
            ...input,
            variablesReadAsText: {
              ...input.variablesReadAsText,
              [name]: isReadAsText,
            },
          },
        },
        false,
        { type: "setVariableReadAsText" }
      );
    },
    setStreaming: (streaming: boolean) => {
      set({ streaming }, false, { type: "setStreaming" });
    },
    setRepetitions: (repetitions: number) => {
      set({ repetitions }, false, { type: "setRepetitions" });
    },
    setRecordExperiments: (recordExperiments: boolean) => {
      set({ recordExperiments }, false, { type: "setRecordExperiments" });
    },
    setNextExperimentScaffold: (
      nextExperimentScaffold: ExperimentScaffold | null
    ) => {
      set({ nextExperimentScaffold }, false, {
        type: "setNextExperimentScaffold",
      });
    },
    consumeNextExperimentScaffold: () => {
      const { nextExperimentScaffold } = get();
      if (nextExperimentScaffold != null) {
        set({ nextExperimentScaffold: null }, false, {
          type: "consumeNextExperimentScaffold",
        });
      }
      return nextExperimentScaffold;
    },
    setMaxConcurrency: ({
      maxConcurrency,
      datasetId,
    }: {
      maxConcurrency: number;
      datasetId: string;
    }) => {
      set(
        {
          stateByDatasetId: {
            ...get().stateByDatasetId,
            [datasetId]: {
              ...(get().stateByDatasetId[datasetId] ?? createDatasetState()),
              maxConcurrency,
            },
          },
        },
        false,
        { type: "setMaxConcurrency" }
      );
    },
    setExperimentName: ({
      experimentName,
      datasetId,
    }: {
      experimentName: string | null;
      datasetId: string;
    }) => {
      set(
        {
          stateByDatasetId: {
            ...get().stateByDatasetId,
            [datasetId]: {
              ...get().stateByDatasetId[datasetId],
              experimentName,
            },
          },
        },
        false,
        { type: "setExperimentName" }
      );
    },
    setExperimentDescription: ({
      experimentDescription,
      datasetId,
    }: {
      experimentDescription: string | null;
      datasetId: string;
    }) => {
      set(
        {
          stateByDatasetId: {
            ...get().stateByDatasetId,
            [datasetId]: {
              ...get().stateByDatasetId[datasetId],
              experimentDescription,
            },
          },
        },
        false,
        { type: "setExperimentDescription" }
      );
    },
    setAppendedMessagesPath: ({
      path,
      datasetId,
    }: {
      path: string | null;
      datasetId: string;
    }) => {
      set(
        {
          stateByDatasetId: {
            ...get().stateByDatasetId,
            [datasetId]: {
              ...(get().stateByDatasetId[datasetId] ?? createDatasetState()),
              appendedMessagesPath: path,
            },
          },
        },
        false,
        {
          type: "setAppendedMessagesPath",
        }
      );
    },
    setTemplateVariablesPath: ({
      templateVariablesPath,
      datasetId,
      mode,
    }: {
      templateVariablesPath: string | null;
      datasetId: string;
      mode: PlaygroundMode;
    }) => {
      const datasetState =
        get().stateByDatasetId[datasetId] ?? createDatasetState();

      set(
        {
          stateByDatasetId: {
            ...get().stateByDatasetId,
            [datasetId]: {
              ...datasetState,
              templateVariablesPathByMode: {
                ...datasetState.templateVariablesPathByMode,
                [mode]: templateVariablesPath,
              },
            },
          },
        },
        false,
        {
          type: "setTemplateVariablesPath",
        }
      );
    },
    setAvailablePaths: ({
      availablePaths,
      datasetId,
    }: {
      availablePaths: string[];
      datasetId: string;
    }) => {
      set(
        {
          stateByDatasetId: {
            ...get().stateByDatasetId,
            [datasetId]: {
              ...(get().stateByDatasetId[datasetId] ?? createDatasetState()),
              availablePaths,
            },
          },
        },
        false,
        {
          type: "setAvailablePaths",
        }
      );
    },
    updateInstanceModelInvocationParameters: ({
      instanceId,
      invocationParameters,
    }) => {
      const instance = get().instances.find((i) => i.id === instanceId);
      if (!instance) {
        return;
      }
      set(
        {
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: true,
          },
          instances: get().instances.map((instance) => {
            if (instance.id === instanceId) {
              return {
                ...instance,
                model: {
                  ...instance.model,
                  invocationParameters,
                },
              };
            }
            return instance;
          }),
        },
        false,
        { type: "updateInstanceModelInvocationParameters" }
      );
    },
    setInvocationParameterField: ({ instanceId, fieldName, value }) => {
      const instance = get().instances.find((i) => i.id === instanceId);
      if (!instance) {
        return;
      }
      const canonical = writeInvocationConfigField(
        instance.model.provider,
        instance.model.invocationParameters,
        fieldName,
        value
      );
      set(
        {
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: true,
          },
          instances: get().instances.map((instance) => {
            if (instance.id === instanceId) {
              return {
                ...instance,
                model: {
                  ...instance.model,
                  invocationParameters: canonical,
                },
              };
            }
            return instance;
          }),
        },
        false,
        {
          type:
            value === undefined
              ? "setInvocationParameterField/clear"
              : "setInvocationParameterField/set",
        }
      );
    },
    setResponseFormat: ({ instanceId, responseFormat }) => {
      set(
        {
          dirtyInstances: { ...get().dirtyInstances, [instanceId]: true },
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) return instance;
            return {
              ...instance,
              model: { ...instance.model, responseFormat },
            };
          }),
        },
        false,
        { type: "setResponseFormat" }
      );
    },
    deleteResponseFormat: ({ instanceId }) => {
      set(
        {
          dirtyInstances: { ...get().dirtyInstances, [instanceId]: true },
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) return instance;
            const { responseFormat: _removed, ...modelWithout } =
              instance.model;
            return { ...instance, model: modelWithout };
          }),
        },
        false,
        { type: "deleteResponseFormat" }
      );
    },
    setDirty: (instanceId: number, dirty: boolean) => {
      set(
        {
          dirtyInstances: {
            ...get().dirtyInstances,
            [instanceId]: dirty,
          },
        },
        false,
        { type: "setDirty" }
      );
    },
    detachPrompt: (instanceId: number) => {
      get().updateInstance({
        instanceId,
        patch: { prompt: null },
        dirty: null,
      });
    },
    appendRepetitionOutput: (
      instanceId: number,
      repetitionNumber: number,
      content: string
    ) => {
      const instances = get().instances;
      const instance = instances.find((instance) => instance.id === instanceId);
      if (!instance) {
        return;
      }
      set(
        {
          instances: instances.map((instance) => {
            if (instance.id === instanceId) {
              const repetition = instance.repetitions[repetitionNumber];
              return {
                ...instance,
                repetitions: {
                  ...instance.repetitions,
                  [repetitionNumber]: repetition
                    ? {
                        ...repetition,
                        output: (repetition.output || "") + content,
                      }
                    : undefined,
                },
              };
            }
            return instance;
          }),
        },
        false,
        { type: "appendRepetitionOutput" }
      );
    },
    setRepetitionError: (
      instanceId: number,
      repetitionNumber: number,
      error: PlaygroundError
    ) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            const repetition = instance.repetitions[repetitionNumber];
            const updated = {
              ...instance,
              repetitions: {
                ...instance.repetitions,
                [repetitionNumber]: repetition
                  ? {
                      ...repetition,
                      error,
                    }
                  : undefined,
              },
            };
            return updated;
          }),
        },
        false,
        { type: "setRepetitionError" }
      );
    },
    setRepetitionStatus: (
      instanceId: number,
      repetitionNumber: number,
      status: PlaygroundRepetitionStatus
    ) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            const repetition = instance.repetitions[repetitionNumber];
            const updated = {
              ...instance,
              repetitions: {
                ...instance.repetitions,
                [repetitionNumber]: repetition
                  ? {
                      ...repetition,
                      status,
                    }
                  : undefined,
              },
            };
            return updated;
          }),
        },
        false,
        { type: "setRepetitionStatus" }
      );
    },
    addRepetitionPartialToolCall: (
      instanceId: number,
      repetitionNumber: number,
      partialToolCall: PartialOutputToolCall
    ) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            const repetition = instance.repetitions[repetitionNumber];
            const toolCalls = repetition?.toolCalls ?? {};
            const existingToolCall = toolCalls[partialToolCall.id];
            const updatedToolCalls =
              partialToolCall.id in toolCalls
                ? {
                    ...toolCalls,
                    [partialToolCall.id]: {
                      ...existingToolCall,
                      function: {
                        name:
                          existingToolCall.function?.name ??
                          partialToolCall.function.name,
                        arguments:
                          (existingToolCall.function?.arguments ?? "") +
                          partialToolCall.function.arguments,
                      },
                    },
                  }
                : {
                    ...toolCalls,
                    [partialToolCall.id]: partialToolCall,
                  };
            return {
              ...instance,
              repetitions: {
                ...instance.repetitions,
                [repetitionNumber]: repetition
                  ? {
                      ...repetition,
                      toolCalls: updatedToolCalls,
                    }
                  : undefined,
              },
            };
          }),
        },
        false,
        { type: "addRepetitionPartialToolCall" }
      );
    },
    setRepetitionToolCalls: (
      instanceId: number,
      repetitionNumber: number,
      toolCalls: PartialOutputToolCall[]
    ) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            const repetition = instance.repetitions[repetitionNumber];
            const toolCallsById = toolCalls.reduce<
              Record<string, PartialOutputToolCall>
            >((acc, toolCall) => {
              acc[toolCall.id] = toolCall;
              return acc;
            }, {});
            return {
              ...instance,
              repetitions: {
                ...instance.repetitions,
                [repetitionNumber]: repetition
                  ? {
                      ...repetition,
                      toolCalls: toolCallsById,
                    }
                  : undefined,
              },
            };
          }),
        },
        false,
        { type: "setRepetitionToolCalls" }
      );
    },
    clearRepetitions: (instanceId: number) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            return {
              ...instance,
              repetitions: {},
            };
          }),
        },
        false,
        { type: "clearRepetitions" }
      );
    },
    setRepetitionSpanId: (
      instanceId: number,
      repetitionNumber: number,
      spanId: string
    ) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            const repetition = instance.repetitions[repetitionNumber];
            return {
              ...instance,
              repetitions: {
                ...instance.repetitions,
                [repetitionNumber]: repetition
                  ? {
                      ...repetition,
                      spanId,
                    }
                  : undefined,
              },
            };
          }),
        },
        false,
        { type: "setRepetitionSpanId" }
      );
    },
    setRepetitionTraceId: (
      instanceId: number,
      repetitionNumber: number,
      traceId: string
    ) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            const repetition = instance.repetitions[repetitionNumber];
            return {
              ...instance,
              repetitions: {
                ...instance.repetitions,
                [repetitionNumber]: repetition
                  ? {
                      ...repetition,
                      traceId,
                    }
                  : undefined,
              },
            };
          }),
        },
        false,
        { type: "setRepetitionTraceId" }
      );
    },
    recordSessionRunUsages: (runs) => {
      if (runs.length === 0) {
        return;
      }
      const sessionRunUsageBySpanId = { ...get().sessionRunUsageBySpanId };
      for (const { spanId, instanceId, usage } of runs) {
        sessionRunUsageBySpanId[spanId] = {
          instanceId,
          cost: usage.cost,
          tokenCount: usage.tokenCount,
        };
      }
      set({ sessionRunUsageBySpanId }, false, {
        type: "recordSessionRunUsages",
      });
    },
    initExperimentRunProgress: (instanceId, progress) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            return {
              ...instance,
              experimentRunProgress: progress,
            };
          }),
        },
        false,
        { type: "initExperimentRunProgress" }
      );
    },
    incrementRunsCompleted: (instanceId) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId || !instance.experimentRunProgress) {
              return instance;
            }
            return {
              ...instance,
              experimentRunProgress: {
                ...instance.experimentRunProgress,
                runsCompleted: instance.experimentRunProgress.runsCompleted + 1,
              },
            };
          }),
        },
        false,
        { type: "incrementRunsCompleted" }
      );
    },
    incrementRunsFailed: (instanceId) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId || !instance.experimentRunProgress) {
              return instance;
            }
            return {
              ...instance,
              experimentRunProgress: {
                ...instance.experimentRunProgress,
                runsFailed: instance.experimentRunProgress.runsFailed + 1,
              },
            };
          }),
        },
        false,
        { type: "incrementRunsFailed" }
      );
    },
    incrementEvalsCompleted: (instanceId) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId || !instance.experimentRunProgress) {
              return instance;
            }
            return {
              ...instance,
              experimentRunProgress: {
                ...instance.experimentRunProgress,
                evalsCompleted:
                  instance.experimentRunProgress.evalsCompleted + 1,
              },
            };
          }),
        },
        false,
        { type: "incrementEvalsCompleted" }
      );
    },
    incrementEvalsFailed: (instanceId) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId || !instance.experimentRunProgress) {
              return instance;
            }
            return {
              ...instance,
              experimentRunProgress: {
                ...instance.experimentRunProgress,
                evalsFailed: instance.experimentRunProgress.evalsFailed + 1,
              },
            };
          }),
        },
        false,
        { type: "incrementEvalsFailed" }
      );
    },
    clearExperimentRunProgress: (instanceId) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            return {
              ...instance,
              experimentRunProgress: null,
            };
          }),
        },
        false,
        { type: "clearExperimentRunProgress" }
      );
    },
    setInstanceExperiment: (instanceId, experiment) => {
      set(
        {
          instances: get().instances.map((instance) => {
            if (instance.id !== instanceId) {
              return instance;
            }
            return {
              ...instance,
              experiment,
            };
          }),
        },
        false,
        { type: "setInstanceExperiment" }
      );
    },
  });

  return create(
    persist(devtools(playgroundStore, { name: "playgroundStore" }), {
      name: PLAYGROUND_STORAGE_KEY,
      partialize: (state) => {
        // Exclude availablePaths from persistence - it's computed at runtime
        const filteredState: typeof state.stateByDatasetId = {};
        for (const [datasetId, datasetState] of Object.entries(
          state.stateByDatasetId
        )) {
          const { availablePaths: _, ...rest } = datasetState;
          filteredState[datasetId] = rest;
        }
        return {
          stateByDatasetId: filteredState,
          recordExperiments: state.recordExperiments,
        };
      },
      merge: (persistedState, currentState) => {
        try {
          const persisted = persistedState as Record<string, unknown>;
          // Handle both old format (flat record) and new format (object with stateByDatasetId)
          const stateByDatasetId = persisted?.stateByDatasetId
            ? PlaygroundStateByDatasetIdSchema.parse(persisted.stateByDatasetId)
            : PlaygroundStateByDatasetIdSchema.parse(persistedState);
          const merged = {
            ...currentState,
            stateByDatasetId: {
              ...currentState.stateByDatasetId,
              ...stateByDatasetId,
            },
            recordExperiments:
              (persisted?.recordExperiments as boolean) ??
              currentState.recordExperiments,
          };

          return merged;
        } catch {
          return currentState;
        }
      },
    })
  );
};

export const DEFAULT_MAX_CONCURRENCY = 10;

/** A dataset's settings before anyone changes them. */
function createDatasetState(): PlaygroundStateByDatasetId[string] {
  return {
    templateVariablesPathByMode: {
      ...DEFAULT_TEMPLATE_VARIABLES_PATH_BY_MODE,
    },
    maxConcurrency: DEFAULT_MAX_CONCURRENCY,
  };
}

export type PlaygroundStore = ReturnType<typeof createPlaygroundStore>;
