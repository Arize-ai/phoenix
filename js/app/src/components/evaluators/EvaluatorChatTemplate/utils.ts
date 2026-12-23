import { DEFAULT_EVALUATOR_TEMPLATE } from "@phoenix/components/evaluators/templates/defaultEvaluatorTemplate";
import { SPAN_EVALUATOR_TEMPLATE } from "@phoenix/components/evaluators/templates/spanEvaluatorTemplate";
import {
  getDefaultInvocationConfig,
  parseInvocationConfig,
} from "@phoenix/components/playground/providerAdapters";
import {
  DEFAULT_MODEL_NAME,
  DEFAULT_MODEL_PROVIDER,
} from "@phoenix/constants/generativeConstants";
import {
  type InitialPlaygroundState,
  type ModelConfig,
  DEFAULT_INSTANCE_PARAMS,
  generateInstanceId,
  generateMessageId,
  type PlaygroundChatTemplate,
} from "@phoenix/store";
import type { ModelConfigByProvider } from "@phoenix/store/preferencesStore";

const getDefaultMessages: () => PlaygroundChatTemplate["messages"] = () => [
  {
    id: generateMessageId(),
    role: "system",
    content: DEFAULT_EVALUATOR_TEMPLATE.systemPrompt,
  },
  {
    id: generateMessageId(),
    role: "user",
    content: DEFAULT_EVALUATOR_TEMPLATE.userPrompt,
  },
];

export const getSpanEvaluatorDefaultMessages: () => PlaygroundChatTemplate["messages"] =
  () => [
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
  ];

/**
 * The model an LLM evaluator starts on: `model` as given when it carries
 * invocation parameters, otherwise its provider's saved parameters or
 * defaults. Without `model`, the default provider's saved model.
 */
function getStartingLlmModel({
  modelConfigByProvider,
  model,
}: {
  modelConfigByProvider: ModelConfigByProvider;
  model?: StartingLlmModel;
}): ModelConfig {
  const provider = model?.provider ?? DEFAULT_MODEL_PROVIDER;
  const savedModelConfig = modelConfigByProvider[provider];
  const baseModelConfig = model ??
    savedModelConfig ?? { provider, modelName: DEFAULT_MODEL_NAME };
  if (model?.invocationParameters) {
    return {
      ...baseModelConfig,
      invocationParameters: model.invocationParameters,
    };
  }
  const savedInvocationParameters = savedModelConfig?.invocationParameters;
  const invocationParameters =
    savedInvocationParameters != null
      ? parseInvocationConfig(provider, savedInvocationParameters)
      : getDefaultInvocationConfig(provider);
  return { ...baseModelConfig, invocationParameters };
}

/** A model to start an LLM evaluator on, with or without its parameters. */
export type StartingLlmModel = Omit<ModelConfig, "invocationParameters"> &
  Partial<Pick<ModelConfig, "invocationParameters">>;

export const makeLLMEvaluatorInstance = ({
  modelConfigByProvider,
  defaultMessages,
  model,
}: {
  defaultMessages?: PlaygroundChatTemplate["messages"];
  modelConfigByProvider: ModelConfigByProvider;
  model?: StartingLlmModel;
}): InitialPlaygroundState["instances"] => {
  return [
    {
      id: generateInstanceId(),
      activeRunId: null,
      template: {
        __type: "chat",
        messages: defaultMessages ?? getDefaultMessages(),
      },
      tools: [],
      model: getStartingLlmModel({ modelConfigByProvider, model }),
      toolChoice: { type: "ONE_OR_MORE" },
      experiment: null,
      prompt: null,
      repetitions: DEFAULT_INSTANCE_PARAMS().repetitions,
      selectedRepetitionNumber: 1,
      task: { type: "prompt" },
    },
  ];
};
