import { createClassificationEvaluator } from "@arizeai/phoenix-evals";
import { MockLanguageModelV3 } from "ai/test";
import { describe, expect, it } from "vitest";

import { getEvaluationRunners } from "../../src/experiments/evaluationRunners";
import type { EvaluatorParams } from "../../src/types/experiments";
import { createCriteriaEvaluator } from "./criteriaEvaluatorFixture";
import { createDecisionCriteriaEvaluator } from "./decisionEvaluatorFixture";

/**
 * A label-list classification evaluator: its `choices` is an array of plain
 * string labels, the shape that built-in evaluators like language detection
 * produce. It must be treated as a single-result evaluator, not as criteria.
 */
function createLabelListEvaluator() {
  return createClassificationEvaluator({
    name: "language",
    model: new MockLanguageModelV3({
      doGenerate: async () => ({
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
        content: [
          {
            type: "text",
            text: `{"label": "english", "explanation": "all english"}`,
          },
        ],
        warnings: [],
      }),
    }),
    promptTemplate: "Classify: {{output}}",
    choices: ["english", "spanish", "other"],
  });
}

describe("getEvaluationRunners", () => {
  it("treats a label-list classification evaluator as a single-result evaluator, not criteria", async () => {
    const runners = getEvaluationRunners([createLabelListEvaluator()]);

    expect(runners).toHaveLength(1);
    const [runner] = runners;
    expect(runner?.kind).toBe("LLM");
    // One evaluation under the evaluator's own name — not one per label, which
    // would make the names the labels (or, with the old guard, 17 `undefined`).
    expect(runner?.evaluationNames).toEqual(["language"]);

    const params: EvaluatorParams = { input: {}, output: "Hello there" };
    // The criteria path would call `.map` on a single result and throw here.
    const results = await runner?.evaluate(params);

    expect(results).toEqual([
      {
        name: "language",
        result: expect.objectContaining({ label: "english" }),
        error: null,
      },
    ]);
  });

  it("still records one evaluation per criterion for a criteria classification evaluator", () => {
    const runners = getEvaluationRunners([createCriteriaEvaluator({})]);

    expect(runners).toHaveLength(1);
    expect(runners[0]?.evaluationNames).toEqual(["sentiment", "toxicity"]);
  });

  it("records one evaluation per criterion with the DECISION kind for a decision-model criteria evaluator", async () => {
    const runners = getEvaluationRunners([createDecisionCriteriaEvaluator()]);

    expect(runners).toHaveLength(1);
    const [runner] = runners;
    expect(runner?.kind).toBe("DECISION");
    expect(runner?.evaluationNames).toEqual(["sentiment", "toxicity"]);

    const params: EvaluatorParams = { input: {}, output: "Hello there" };
    const results = await runner?.evaluate(params);

    expect(results?.map((evaluation) => evaluation.name)).toEqual([
      "sentiment",
      "toxicity",
    ]);
  });
});
