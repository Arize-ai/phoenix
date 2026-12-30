import { createClassificationEvaluator } from "@arizeai/phoenix-evals";
import type { Experimental_DecisionModel } from "ai";

type DecisionModelV4 = Extract<
  Experimental_DecisionModel,
  { doDecide: unknown }
>;
type DecideOptions = Parameters<DecisionModelV4["doDecide"]>[0];
type DecideResult = Awaited<ReturnType<DecisionModelV4["doDecide"]>>;

/**
 * A mock AI SDK decision model that answers every question it is asked with
 * the label `choiceByQuestion[questionId]`. `isDecisionModel` recognises it by
 * its `doDecide` method, which is what makes an evaluator built on it report
 * the `DECISION` kind.
 */
export function createMockDecisionModel(
  choiceByQuestion: Record<string, string>
): DecisionModelV4 {
  return {
    specificationVersion: "v4",
    provider: "mock",
    modelId: "mock-decision-model",
    supportedQuestionTypes: ["choice"],
    doDecide: async (options: DecideOptions): Promise<DecideResult> => ({
      answers: Object.fromEntries(
        Object.keys(options.questions).map((questionId) => [
          questionId,
          { type: "choice" as const, choice: choiceByQuestion[questionId]! },
        ])
      ),
      warnings: [],
    }),
  };
}

/**
 * A criteria classification evaluator judging `sentiment` and `toxicity`,
 * backed by a decision model. Mirrors `createCriteriaEvaluator` but uses a
 * decision-model judge, so the evaluator reports the `DECISION` kind.
 */
export function createDecisionCriteriaEvaluator() {
  return createClassificationEvaluator({
    name: "text-quality",
    model: createMockDecisionModel({
      sentiment: "positive",
      toxicity: "non_toxic",
    }),
    promptTemplate: "<text>{{output}}</text>",
    choices: [
      {
        name: "sentiment",
        instruction: "What is the overall sentiment of the text?",
        labels: { positive: null, negative: null },
        scoreMap: { positive: 1, negative: 0 },
      },
      {
        name: "toxicity",
        instruction: "Is the text toxic?",
        labels: { toxic: null, non_toxic: null },
        scoreMap: { toxic: 1, non_toxic: 0 },
      },
    ],
  });
}

/**
 * A single-label classification evaluator backed by a decision model, so the
 * evaluator reports the `DECISION` kind.
 */
export function createDecisionClassificationEvaluator() {
  return createClassificationEvaluator({
    name: "sentiment",
    model: createMockDecisionModel({ sentiment: "positive" }),
    promptTemplate: "<text>{{output}}</text>",
    choices: { positive: 1, negative: 0 },
  });
}
