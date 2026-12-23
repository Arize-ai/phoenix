import {
  DECISION_EVALUATOR_DRAFT_INSTANCE_ID,
  type StartingDecisionModel,
} from "@phoenix/components/evaluators/decision/DecisionEvaluatorDraftProvider";
import type { DecisionScoringConfigValue } from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import type { StartingLlmModel } from "@phoenix/components/evaluators/EvaluatorChatTemplate/utils";
import {
  convertDecisionEvaluatorToLlm,
  convertLlmEvaluatorToDecision,
  type EvaluatorChatMessage,
  getDecisionContentKey,
  getLlmContentKey,
} from "@phoenix/components/evaluators/evaluatorKindConversion";
import type { ModelMenuValue } from "@phoenix/components/generative";
import { createDecisionDraft } from "@phoenix/components/playground/decisionUtils";
import type { TemplateFormat } from "@phoenix/components/templateEditor/types";
import type {
  AnnotationConfig,
  EvaluatorStoreProps,
} from "@phoenix/store/evaluatorStore";
import type { DecisionPromptDraft } from "@phoenix/store/playground";
import {
  selectPlaygroundInstanceDecisionPrompt,
  selectPlaygroundInstanceMessages,
} from "@phoenix/store/playground/selectors";
import type { PlaygroundState } from "@phoenix/store/playground/types";

/** What an LLM evaluator's form holds, apart from the fields every kind shares. */
export type LlmEvaluatorDraftSnapshot = {
  messages: EvaluatorChatMessage[];
  templateFormat: TemplateFormat;
  outputConfigs: AnnotationConfig[];
  includeExplanation: boolean;
  model: StartingLlmModel;
};

/** What a decision evaluator's form holds, apart from the fields every kind shares. */
export type DecisionEvaluatorDraftSnapshot = {
  decisionPrompt: DecisionPromptDraft;
  templateFormat: TemplateFormat;
  policy: DecisionScoringConfigValue | null;
  model: StartingDecisionModel;
};

/** The fields an evaluator keeps when it switches kind. */
export type EvaluatorKindSharedFields = Pick<
  EvaluatorStoreProps["evaluator"],
  "globalName" | "description" | "inputMapping" | "inputDescriptions"
>;

/**
 * The draft a switch converted from, and the content key of what it was
 * converted into: switching back to a draft whose key still matches restores
 * the original as it was, rather than converting it a second time.
 */
type SwitchOrigin<TDraft> = { draft: TDraft; convertedContentKey: string };

/**
 * The kind an evaluator being created switched to, or was seeded as, and the
 * draft it starts from. `origin` is null when it wasn't converted from the
 * other kind.
 */
export type EvaluatorKindSwitch =
  | {
      kind: "DECISION";
      fields: EvaluatorKindSharedFields;
      draft: DecisionEvaluatorDraftSnapshot;
      origin: SwitchOrigin<LlmEvaluatorDraftSnapshot> | null;
    }
  | {
      kind: "LLM";
      fields: EvaluatorKindSharedFields;
      draft: LlmEvaluatorDraftSnapshot;
      origin: SwitchOrigin<DecisionEvaluatorDraftSnapshot> | null;
    };

export function pickEvaluatorKindSharedFields(
  evaluator: EvaluatorStoreProps["evaluator"]
): EvaluatorKindSharedFields {
  const { globalName, description, inputMapping, inputDescriptions } =
    evaluator;
  return { globalName, description, inputMapping, inputDescriptions };
}

/** Reads an LLM evaluator form's draft from its playground and evaluator stores. */
export function readLlmEvaluatorDraft({
  playgroundState,
  evaluatorState,
}: {
  playgroundState: PlaygroundState;
  evaluatorState: Pick<EvaluatorStoreProps, "evaluator" | "outputConfigs">;
}): LlmEvaluatorDraftSnapshot {
  const instance = playgroundState.instances[0];
  return {
    messages: selectPlaygroundInstanceMessages(instance.id)(
      playgroundState
    ).map(({ role, content }) => ({ role, content })),
    templateFormat: playgroundState.templateFormat,
    outputConfigs: evaluatorState.outputConfigs,
    includeExplanation: evaluatorState.evaluator.includeExplanation,
    model: instance.model,
  };
}

/** Reads a decision evaluator form's draft from its playground store and scoring. */
export function readDecisionEvaluatorDraft({
  playgroundState,
  policy,
}: {
  playgroundState: PlaygroundState;
  policy: DecisionScoringConfigValue | null;
}): DecisionEvaluatorDraftSnapshot {
  const { model } = playgroundState.instances[0];
  return {
    decisionPrompt:
      selectPlaygroundInstanceDecisionPrompt(
        DECISION_EVALUATOR_DRAFT_INSTANCE_ID
      )(playgroundState) ?? createDecisionDraft(),
    templateFormat: playgroundState.templateFormat,
    policy,
    model: {
      provider: model.provider,
      modelName: model.modelName,
      customProvider: model.customProvider ?? null,
    },
  };
}

function isSameModel({
  model,
  picked,
}: {
  model: StartingLlmModel;
  picked: ModelMenuValue;
}): boolean {
  return (
    model.provider === picked.provider &&
    model.modelName === picked.modelName &&
    (model.customProvider?.id ?? null) === (picked.customProvider?.id ?? null)
  );
}

/**
 * Switches an LLM evaluator draft to a decision evaluator on the picked
 * decision model. A draft that is still what an earlier switch converted it
 * into gets that switch's decision back.
 */
export function switchToDecisionEvaluator({
  draft,
  fields,
  model,
  origin,
}: {
  draft: LlmEvaluatorDraftSnapshot;
  fields: EvaluatorKindSharedFields;
  model: ModelMenuValue;
  /** The decision the draft was converted from, if it was. */
  origin: SwitchOrigin<DecisionEvaluatorDraftSnapshot> | null;
}): EvaluatorKindSwitch {
  const decisionModel: StartingDecisionModel = {
    provider: model.provider,
    modelName: model.modelName,
    customProvider: model.customProvider ?? null,
  };
  const isUnchanged =
    origin != null && getLlmContentKey(draft) === origin.convertedContentKey;
  const decisionDraft: DecisionEvaluatorDraftSnapshot = isUnchanged
    ? { ...origin.draft, model: decisionModel }
    : {
        ...convertLlmEvaluatorToDecision({
          messages: draft.messages,
          outputConfigs: draft.outputConfigs,
          evaluatorName: fields.globalName,
        }),
        templateFormat: draft.templateFormat,
        model: decisionModel,
      };
  return {
    kind: "DECISION",
    fields,
    draft: decisionDraft,
    origin: {
      draft,
      convertedContentKey: getDecisionContentKey(decisionDraft),
    },
  };
}

/**
 * Switches a decision evaluator draft to an LLM evaluator on the picked LLM.
 * A draft that is still what an earlier switch converted it into gets that
 * switch's prompt and annotation back, and its model parameters when the
 * same model is picked.
 */
export function switchToLlmEvaluator({
  draft,
  fields,
  model,
  origin,
}: {
  draft: DecisionEvaluatorDraftSnapshot;
  fields: EvaluatorKindSharedFields;
  model: ModelMenuValue;
  /** The LLM evaluator the draft was converted from, if it was. */
  origin: SwitchOrigin<LlmEvaluatorDraftSnapshot> | null;
}): EvaluatorKindSwitch {
  const pickedModel: StartingLlmModel = {
    provider: model.provider,
    modelName: model.modelName,
    customProvider: model.customProvider ?? null,
    modelType: "CHAT",
  };
  const isUnchanged =
    origin != null &&
    getDecisionContentKey(draft) === origin.convertedContentKey;
  const llmDraft: LlmEvaluatorDraftSnapshot = isUnchanged
    ? {
        ...origin.draft,
        model: isSameModel({ model: origin.draft.model, picked: model })
          ? origin.draft.model
          : pickedModel,
      }
    : {
        ...convertDecisionEvaluatorToLlm({
          decisionPrompt: draft.decisionPrompt,
          policy: draft.policy,
          evaluatorName: fields.globalName,
        }),
        templateFormat: draft.templateFormat,
        includeExplanation: true,
        model: pickedModel,
      };
  return {
    kind: "LLM",
    fields,
    draft: llmDraft,
    origin: {
      draft,
      convertedContentKey: getLlmContentKey(llmDraft),
    },
  };
}
