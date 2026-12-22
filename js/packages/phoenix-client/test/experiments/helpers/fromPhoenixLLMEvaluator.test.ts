import { createClassificationEvaluator } from "@arizeai/phoenix-evals";
import { MockLanguageModelV3 } from "ai/test";
import { describe, expect, it } from "vitest";

import { fromPhoenixLLMEvaluator } from "../../../src/experiments/helpers/fromPhoenixLLMEvaluator";
import { createDecisionClassificationEvaluator } from "../decisionEvaluatorFixture";

function createLLMClassificationEvaluator() {
  return createClassificationEvaluator({
    name: "sentiment",
    model: new MockLanguageModelV3({
      doGenerate: async () => {
        throw new Error("not called");
      },
    }),
    promptTemplate: "<text>{{output}}</text>",
    choices: { positive: 1, negative: 0 },
  });
}

describe("fromPhoenixLLMEvaluator", () => {
  it("carries the LLM kind from a language-model evaluator", () => {
    const adapted = fromPhoenixLLMEvaluator(createLLMClassificationEvaluator());
    expect(adapted.kind).toBe("LLM");
  });

  it("carries the DECISION kind from a decision-model evaluator", () => {
    const adapted = fromPhoenixLLMEvaluator(
      createDecisionClassificationEvaluator()
    );
    expect(adapted.kind).toBe("DECISION");
  });
});
