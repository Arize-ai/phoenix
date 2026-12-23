import { Experimental_DecisionRefusalError, experimental_decide } from "ai";

import { getTelemetryOptions } from "../telemetry";
import type {
  ClassificationCriterion,
  ClassificationOutcome,
} from "../types/evals";
import type { TelemetryConfig } from "../types/otel";
import type { WithPrompt } from "../types/prompts";
import type { DecisionModel } from "../utils/isDecisionModel";
import { promptToDecisionState } from "./decisionPrompt";
import { getDecisionConfidence } from "./getDecisionConfidence";

/**
 * Classify several criteria with an AI SDK decision model. Each criterion is
 * one choice question, keyed by its name, in one `experimental_decide` call,
 * and the answers come back as one outcome per criterion in the order given.
 * Decision models don't generate text, so outcomes have no explanation; label
 * probabilities, the provider's confidence (when it reports one) and the
 * resolved model ID go in each result's metadata.
 *
 * `experimental_decide` throws when the model refuses any question, dropping
 * the answers to the others. The refused criteria become `refusal` failures
 * and the remaining criteria are asked again without them, so a refusal costs
 * one extra request instead of every sibling's result.
 */
export async function decideClassifications({
  model,
  criteria,
  prompt,
  telemetry,
}: {
  model: DecisionModel;
  criteria: readonly ClassificationCriterion[];
  prompt: WithPrompt;
  telemetry?: TelemetryConfig;
}): Promise<ClassificationOutcome[]> {
  const outcomesByName = new Map<string, ClassificationOutcome>();
  let pendingCriteria = criteria;
  while (pendingCriteria.length > 0) {
    const outcomes = await decidePendingCriteria({
      model,
      criteria: pendingCriteria,
      prompt,
      telemetry,
    });
    for (const outcome of outcomes) {
      outcomesByName.set(outcome.name, outcome);
    }
    pendingCriteria = pendingCriteria.filter(
      (criterion) => !outcomesByName.has(criterion.name)
    );
  }
  return criteria.map((criterion) => {
    const outcome = outcomesByName.get(criterion.name);
    if (outcome === undefined) {
      throw new Error(`No outcome for criterion '${criterion.name}'.`);
    }
    return outcome;
  });
}

/**
 * Ask every criterion in one decision call. On a refusal, return failures for
 * the refused criteria only, leaving the rest to be asked again; when the
 * refusal names none of the criteria asked, every one of them is refused.
 */
async function decidePendingCriteria({
  model,
  criteria,
  prompt,
  telemetry,
}: {
  model: DecisionModel;
  criteria: readonly ClassificationCriterion[];
  prompt: WithPrompt;
  telemetry?: TelemetryConfig;
}): Promise<ClassificationOutcome[]> {
  let result;
  try {
    result = await experimental_decide({
      model,
      state: promptToDecisionState(prompt),
      questions: Object.fromEntries(
        criteria.map((criterion) => [
          criterion.name,
          {
            type: "choice" as const,
            instructions: criterion.instruction,
            criteria: { ...criterion.labels },
          },
        ])
      ),
      telemetry: getTelemetryOptions({
        functionId: "decideClassifications",
        telemetry,
      }),
    });
  } catch (error) {
    if (!Experimental_DecisionRefusalError.isInstance(error)) {
      throw error;
    }
    const refusedQuestionIds = new Set(error.questionIds);
    const refusedCriteria = criteria.filter((criterion) =>
      refusedQuestionIds.has(criterion.name)
    );
    return (refusedCriteria.length > 0 ? refusedCriteria : criteria).map(
      (criterion): ClassificationOutcome => ({
        name: criterion.name,
        status: "failed",
        failure: {
          kind: "refusal",
          reason: `The decision model refused to answer criterion '${criterion.name}'.`,
        },
        metadata: { modelId: error.modelId },
      })
    );
  }
  const { answers, providerMetadata, response } = result;
  return criteria.map((criterion): ClassificationOutcome => {
    const answer = answers[criterion.name];
    if (answer === undefined) {
      throw new Error(
        `The decision model returned no answer for criterion '${criterion.name}'.`
      );
    }
    const confidence = getDecisionConfidence({
      providerMetadata,
      questionId: criterion.name,
    });
    return {
      name: criterion.name,
      status: "classified",
      result: {
        label: answer.choice,
        metadata: {
          probabilities: answer.probabilities,
          ...(confidence !== undefined ? { confidence } : {}),
          modelId: response.modelId,
        },
      },
    };
  });
}
