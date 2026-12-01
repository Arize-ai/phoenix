import { createClassificationEvaluator } from "@arizeai/phoenix-evals";
import { MockLanguageModelV3 } from "ai/test";

type CriteriaReply = Record<string, { explanation: string; label: string }>;

/**
 * A criteria classification evaluator judging `sentiment` and `toxicity`,
 * backed by a mock language model that replies with `reply`, or throws
 * `error` when one is given. A label outside a criterion's labels makes that
 * criterion fail on its own.
 */
export function createCriteriaEvaluator({
  reply = SENTIMENT_ONLY_REPLY,
  error,
}: {
  reply?: CriteriaReply;
  error?: Error;
}) {
  return createClassificationEvaluator({
    name: "text-quality",
    model: new MockLanguageModelV3({
      doGenerate: async () => {
        if (error !== undefined) {
          throw error;
        }
        return {
          finishReason: { unified: "stop", raw: undefined },
          usage: {
            inputTokens: {
              total: 10,
              noCache: 10,
              cacheRead: undefined,
              cacheWrite: undefined,
            },
            outputTokens: { total: 20, text: 20, reasoning: undefined },
          },
          content: [{ type: "text", text: JSON.stringify(reply) }],
          warnings: [],
        };
      },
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

export const SENTIMENT_ONLY_REPLY: CriteriaReply = {
  sentiment: { explanation: "friendly greeting", label: "positive" },
  toxicity: { explanation: "unsure", label: "maybe" },
};

export const TOXICITY_INVALID_LABEL_REASON =
  "The model answered criterion 'toxicity' with 'maybe', which is not one of its labels: toxic, non_toxic.";
