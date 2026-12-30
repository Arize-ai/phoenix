import { useState } from "react";

import { useStartingDecisionModel } from "@phoenix/components/evaluators/decision/DecisionEvaluatorDraftProvider";
import {
  type DecisionScoringConfigOutput,
  policyOutputToInput,
} from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import {
  type DecisionEvaluatorDraftSnapshot,
  type EvaluatorKindSharedFields,
  type EvaluatorKindSwitch,
  type LlmEvaluatorDraftSnapshot,
  switchToDecisionEvaluator,
  switchToLlmEvaluator,
} from "@phoenix/components/evaluators/evaluatorKindSwitch";
import type { ModelMenuValue } from "@phoenix/components/generative";
import type { fetchPlaygroundPrompt_promptVersionToInstance_promptVersion$key } from "@phoenix/components/playground/__generated__/fetchPlaygroundPrompt_promptVersionToInstance_promptVersion.graphql";
import type { FetchedDecisionVersion } from "@phoenix/components/playground/fetchPlaygroundDecision";
import { promptVersionToInstance } from "@phoenix/components/playground/fetchPlaygroundPrompt";
import { savedDecisionVersionToDraft } from "@phoenix/components/playground/savedDecisionUtils";
import { TemplateFormats } from "@phoenix/components/templateEditor/constants";
import { isTemplateFormat } from "@phoenix/components/templateEditor/types";
import {
  DEFAULT_DECISION_MODEL_NAME,
  DEFAULT_DECISION_MODEL_PROVIDER,
  DEFAULT_MODEL_NAME,
  DEFAULT_MODEL_PROVIDER,
} from "@phoenix/constants/generativeConstants";
import { usePreferencesContext } from "@phoenix/contexts";
import type { AnnotationConfig } from "@phoenix/store/evaluatorStore";
import type { EvaluatorKind } from "@phoenix/types";
import { assertUnreachable } from "@phoenix/typeUtils";
import { isModelProvider } from "@phoenix/utils/generativeUtils";

/** An existing LLM or decision evaluator's definition, to duplicate. */
export type EvaluatorDraftSource =
  | {
      kind: "LLM";
      fields: EvaluatorKindSharedFields;
      draft: LlmEvaluatorDraftSnapshot;
    }
  | {
      kind: "DECISION";
      fields: EvaluatorKindSharedFields;
      draft: DecisionEvaluatorDraftSnapshot;
    };

export type EvaluatorDuplicateKind = EvaluatorDraftSource["kind"];

/**
 * The kinds an evaluator can be duplicated as: its own, and the other of LLM
 * and decision. Null for kinds that can't be duplicated.
 */
export function getEvaluatorDuplicateKinds(evaluatorKind: EvaluatorKind): {
  sameKind: EvaluatorDuplicateKind;
  otherKind: EvaluatorDuplicateKind;
} | null {
  switch (evaluatorKind) {
    case "LLM":
      return { sameKind: "LLM", otherKind: "DECISION" };
    case "DECISION":
      return { sameKind: "DECISION", otherKind: "LLM" };
    default:
      return null;
  }
}

/** The menu label of the action that duplicates an evaluator as `kind`. */
export function getDuplicateAsKindLabel(kind: EvaluatorDuplicateKind): string {
  return kind === "LLM"
    ? "Duplicate as LLM evaluator"
    : "Duplicate as decision evaluator";
}

/** The heading of a duplicate of `sourceName`, created as `kind`. */
export function getDuplicateEvaluatorTitle({
  sourceName,
  sourceKind,
  kind,
}: {
  sourceName: string;
  sourceKind: EvaluatorDuplicateKind;
  kind: EvaluatorDuplicateKind;
}): string {
  if (kind === sourceKind) {
    return `Duplicate “${sourceName}”`;
  }
  return `Duplicate “${sourceName}” as ${kind === "LLM" ? "an LLM" : "a decision"} evaluator`;
}

/** An LLM evaluator's saved prompt version, as the draft its form holds. */
export function readLlmEvaluatorDraftSource({
  fields,
  promptVersionRef,
  templateFormat,
  outputConfigs,
  includeExplanation,
}: {
  fields: EvaluatorKindSharedFields;
  promptVersionRef: fetchPlaygroundPrompt_promptVersionToInstance_promptVersion$key;
  templateFormat: string;
  outputConfigs: AnnotationConfig[];
  includeExplanation: boolean;
}): EvaluatorDraftSource {
  const { template, model } = promptVersionToInstance({
    promptId: "",
    promptName: "",
    promptVersionRef,
    promptVersionTag: null,
  });
  const messages = template.messages.map(({ role, content }) => ({
    role,
    content,
  }));
  return {
    kind: "LLM",
    fields,
    draft: {
      messages,
      templateFormat: isTemplateFormat(templateFormat)
        ? templateFormat
        : TemplateFormats.Mustache,
      outputConfigs,
      includeExplanation,
      model,
    },
  };
}

/** A decision evaluator's saved decision version and scoring, as the draft its form holds. */
export function readDecisionEvaluatorDraftSource({
  fields,
  decisionVersion,
  scoringConfig,
}: {
  fields: EvaluatorKindSharedFields;
  decisionVersion: FetchedDecisionVersion;
  scoringConfig: DecisionScoringConfigOutput;
}): EvaluatorDraftSource {
  const { version, modelProvider, modelName, customProvider } = decisionVersion;
  return {
    kind: "DECISION",
    fields,
    draft: {
      decisionPrompt: savedDecisionVersionToDraft({
        version,
        templateFormat: version.templateFormat,
      }),
      templateFormat: version.templateFormat,
      policy: policyOutputToInput(scoringConfig),
      model: {
        provider: isModelProvider(modelProvider)
          ? modelProvider
          : DEFAULT_DECISION_MODEL_PROVIDER,
        modelName,
        customProvider,
      },
    },
  };
}

/**
 * The draft a duplicate of `source` starts from, as a `kind` evaluator. A
 * duplicate of the other kind is converted to run on `model`, and keeps the
 * source as its origin, so switching it back restores the source as it was.
 */
export function seedEvaluatorDuplicate({
  source,
  kind,
  model,
}: {
  source: EvaluatorDraftSource;
  kind: EvaluatorDuplicateKind;
  /** The model a duplicate of the other kind runs on. */
  model: ModelMenuValue;
}): EvaluatorKindSwitch {
  switch (source.kind) {
    case "LLM":
      if (kind === "LLM") {
        return { ...source, origin: null };
      }
      return switchToDecisionEvaluator({
        draft: source.draft,
        fields: source.fields,
        model,
        origin: null,
      });
    case "DECISION":
      if (kind === "DECISION") {
        return { ...source, origin: null };
      }
      return switchToLlmEvaluator({
        draft: source.draft,
        fields: source.fields,
        model,
        origin: null,
      });
    default:
      return assertUnreachable(source);
  }
}

/** The model a new LLM evaluator starts on: the default provider's saved model. */
function useStartingLlmModel(): ModelMenuValue {
  const savedModelConfig = usePreferencesContext(
    (state) => state.modelConfigByProvider[DEFAULT_MODEL_PROVIDER]
  );
  return {
    provider: DEFAULT_MODEL_PROVIDER,
    modelName: savedModelConfig?.modelName ?? DEFAULT_MODEL_NAME,
  };
}

/**
 * The draft a duplicate of `source` starts from, as a `kind` evaluator; one
 * of the other kind runs on the model a new evaluator of that kind starts on.
 */
export function useEvaluatorDuplicateSeed({
  source,
  kind,
}: {
  source: EvaluatorDraftSource;
  kind: EvaluatorDuplicateKind;
}): EvaluatorKindSwitch {
  const decisionModel = useStartingDecisionModel();
  const llmModel = useStartingLlmModel();
  const model: ModelMenuValue =
    kind === "DECISION"
      ? {
          provider: decisionModel.provider,
          modelName: decisionModel.modelName ?? DEFAULT_DECISION_MODEL_NAME,
          customProvider: decisionModel.customProvider ?? undefined,
        }
      : llmModel;
  // Seeded once, when the duplicate opens: the dialog starts from it.
  const [seed] = useState(() =>
    seedEvaluatorDuplicate({ source, kind, model })
  );
  return seed;
}
