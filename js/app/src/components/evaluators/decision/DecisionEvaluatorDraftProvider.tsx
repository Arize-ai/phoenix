import { type ReactNode, useState } from "react";

import {
  getProviderKeyForGenerativeModelSDK,
  isProviderProvisioned,
} from "@phoenix/components/generative/modelProviderUtils";
import {
  type CustomProviderInfo,
  type ModelProviderInfo,
  useModelMenuData,
} from "@phoenix/components/generative/useModelMenuData";
import {
  createDecisionQuestion,
  createDecisionStateDraft,
} from "@phoenix/components/playground/decisionUtils";
import { TemplateFormats } from "@phoenix/components/templateEditor/constants";
import type { TemplateFormat } from "@phoenix/components/templateEditor/types";
import {
  DEFAULT_DECISION_MODEL_NAME,
  DEFAULT_DECISION_MODEL_PROVIDER,
} from "@phoenix/constants/generativeConstants";
import { PlaygroundProvider } from "@phoenix/contexts/PlaygroundContext";
import {
  createDecisionTaskInstance,
  type DecisionPromptDraft,
  type ModelConfig,
} from "@phoenix/store/playground";
import { isModelProvider } from "@phoenix/utils/generativeUtils";

export const DECISION_EVALUATOR_DRAFT_INSTANCE_ID = 1;

/** Where a decision evaluator is bound: a dataset's examples or a project's records. */
type DecisionEvaluatorSurface = "dataset" | "project";

const STARTER_DRAFTS: Record<
  DecisionEvaluatorSurface,
  { state: string; instructions: string }
> = {
  dataset: {
    state: "{{output}}",
    instructions: "Is the output relevant to the request?",
  },
  project: {
    state: "Request:\n{{input}}\n\nResponse:\n{{output}}",
    instructions: "Does the response address the request?",
  },
};

/**
 * The draft a new decision evaluator starts from: a state over variables the
 * surface's records fill without a mapping, and one yes / no question.
 */
function createDefaultDecisionEvaluatorDraft(
  surface: DecisionEvaluatorSurface
): DecisionPromptDraft {
  const { state, instructions } = STARTER_DRAFTS[surface];
  return {
    state: createDecisionStateDraft({ text: state }),
    questions: [
      createDecisionQuestion({
        type: "predicate",
        name: "relevant",
        instructions,
      }),
    ],
  };
}

export type StartingDecisionModel = Pick<
  ModelConfig,
  "provider" | "modelName" | "customProvider"
>;

/** A draft to start from in place of the surface's starter. */
export type InitialDecisionEvaluatorDraft = {
  decisionPrompt: DecisionPromptDraft;
  templateFormat: TemplateFormat;
  model: StartingDecisionModel;
};

const DEFAULT_STARTING_DECISION_MODEL: StartingDecisionModel = {
  provider: DEFAULT_DECISION_MODEL_PROVIDER,
  modelName: DEFAULT_DECISION_MODEL_NAME,
  customProvider: null,
};

/**
 * The model a new draft starts on. Evaluators run on the server, so only
 * credentials set there count: the default decision model when its provider
 * has them, else the first built-in decision model whose provider has them,
 * else the first custom provider's, else the default.
 */
function getStartingDecisionModel({
  providers,
  modelsByProvider,
  customProviders,
}: {
  providers: readonly ModelProviderInfo[];
  modelsByProvider: Map<string, string[]>;
  customProviders: readonly CustomProviderInfo[];
}): StartingDecisionModel {
  const hasCredentials = (provider: ModelProviderInfo) =>
    provider.dependenciesInstalled &&
    isProviderProvisioned({ provider, localCredentials: {} });
  const defaultProvider = providers.find(
    (provider) => provider.key === DEFAULT_DECISION_MODEL_PROVIDER
  );
  if (defaultProvider && hasCredentials(defaultProvider)) {
    return DEFAULT_STARTING_DECISION_MODEL;
  }
  for (const provider of providers) {
    const modelName = modelsByProvider.get(provider.key)?.[0];
    if (
      modelName &&
      isModelProvider(provider.key) &&
      hasCredentials(provider)
    ) {
      return { provider: provider.key, modelName, customProvider: null };
    }
  }
  const customProvider = customProviders.find(
    (provider) => provider.modelNames.length > 0
  );
  if (customProvider) {
    return {
      provider: getProviderKeyForGenerativeModelSDK(customProvider.sdk),
      modelName: customProvider.modelNames[0],
      customProvider: { id: customProvider.id, name: customProvider.name },
    };
  }
  return DEFAULT_STARTING_DECISION_MODEL;
}

/** The decision model a new draft starts on; see {@link getStartingDecisionModel}. */
export function useStartingDecisionModel(): StartingDecisionModel {
  const { visibleProviders, modelsByProvider, customProviders } =
    useModelMenuData({
      credentialSource: "server",
      modelType: "DECISION",
      includeDecisionModels: true,
    });
  return getStartingDecisionModel({
    providers: visibleProviders,
    modelsByProvider,
    customProviders,
  });
}

/**
 * Holds a decision evaluator's draft in a single-instance playground store,
 * so the form edits it with the playground's own decision editors. A new
 * draft starts on a decision model that can run, so it can be tested and
 * saved as soon as it opens.
 */
export function DecisionEvaluatorDraftProvider({
  surface,
  initialDraft,
  children,
}: {
  surface: DecisionEvaluatorSurface;
  initialDraft?: InitialDecisionEvaluatorDraft;
  children: ReactNode;
}) {
  const startingModel = useStartingDecisionModel();
  const [instances] = useState(() => {
    const instance = createDecisionTaskInstance();
    return [
      {
        ...instance,
        id: DECISION_EVALUATOR_DRAFT_INSTANCE_ID,
        model: {
          ...instance.model,
          ...(initialDraft?.model ?? startingModel),
        },
        decisionPrompt:
          initialDraft?.decisionPrompt ??
          createDefaultDecisionEvaluatorDraft(surface),
      },
    ];
  });
  return (
    <PlaygroundProvider
      modelConfigByProvider={{}}
      instances={instances}
      templateFormat={initialDraft?.templateFormat ?? TemplateFormats.Mustache}
    >
      {children}
    </PlaygroundProvider>
  );
}
