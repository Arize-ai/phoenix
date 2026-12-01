/**
 * Runs criteria classification through the real `@ai-sdk/openai` decision
 * model against a mocked `fetch`, so the questions asserted here are the ones
 * the OpenAI Decisions API receives and refusals go through the AI SDK's own
 * `experimental_decide` handling.
 */
import { createOpenAI } from "@ai-sdk/openai";
import { describe, expect, it } from "vitest";

import { createClassificationEvaluator } from "../../src";

type JsonObject = Record<string, unknown>;
type DecisionAnswer = { type: string; name: string } & JsonObject;

const ANSWERS: Record<string, DecisionAnswer> = {
  sentiment: {
    type: "choice",
    name: "sentiment",
    choice: "positive",
    confidence: 0.9,
    probabilities: [
      { value: "positive", probability: 0.95 },
      { value: "negative", probability: 0.05 },
    ],
  },
  toxicity: {
    type: "choice",
    name: "toxicity",
    choice: "non_toxic",
    probabilities: [
      { value: "toxic", probability: 0.1 },
      { value: "non_toxic", probability: 0.9 },
    ],
  },
};

/**
 * A decision model that answers each question it is asked with `ANSWERS`,
 * except the ones named in `refusedQuestions`, which it refuses.
 */
function createDecisionModel({
  refusedQuestions = [],
}: {
  refusedQuestions?: readonly string[];
} = {}) {
  const requestBodies: JsonObject[] = [];
  const fetch: typeof globalThis.fetch = async (_input, init) => {
    const body = JSON.parse(String(init?.body)) as JsonObject;
    requestBodies.push(body);
    const questions = body.questions as { name: string }[];
    return new Response(
      JSON.stringify({
        model: "gpt-6-luna",
        answers: questions.map(({ name }) =>
          refusedQuestions.includes(name)
            ? { type: "refusal", name }
            : ANSWERS[name]
        ),
        usage: { input_tokens: 10, output_tokens: 0, total_tokens: 10 },
      }),
      { status: 200, headers: { "content-type": "application/json" } }
    );
  };
  const openai = createOpenAI({ apiKey: "test-key", fetch });
  return { model: openai.decisionModel("gpt-6-luna"), requestBodies };
}

function createTextEvaluator(
  model: ReturnType<typeof createDecisionModel>["model"]
) {
  return createClassificationEvaluator<{ text: string }>({
    name: "text-quality",
    model,
    promptTemplate: "<text>{{text}}</text>",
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
        labels: { toxic: "insulting or hateful", non_toxic: null },
        scoreMap: { toxic: 1, non_toxic: 0 },
      },
    ],
    telemetry: { isEnabled: false },
  });
}

describe("criteria classification with @ai-sdk/openai decision models", () => {
  it("asks every criterion as one question in a single request", async () => {
    const { model, requestBodies } = createDecisionModel();

    const results = await createTextEvaluator(model).evaluate({
      text: "I love it",
    });

    expect(requestBodies).toHaveLength(1);
    expect(requestBodies[0]?.questions).toEqual([
      {
        type: "choice",
        name: "sentiment",
        instructions: "What is the overall sentiment of the text?",
        choices: [{ value: "positive" }, { value: "negative" }],
      },
      {
        type: "choice",
        name: "toxicity",
        instructions: "Is the text toxic?",
        choices: [
          { value: "toxic", description: "insulting or hateful" },
          { value: "non_toxic" },
        ],
      },
    ]);
    expect(results).toEqual([
      {
        name: "sentiment",
        label: "positive",
        score: 1,
        metadata: {
          probabilities: { positive: 0.95, negative: 0.05 },
          confidence: 0.9,
          modelId: "gpt-6-luna",
        },
      },
      {
        name: "toxicity",
        label: "non_toxic",
        score: 0,
        metadata: {
          probabilities: { toxic: 0.1, non_toxic: 0.9 },
          modelId: "gpt-6-luna",
        },
      },
    ]);
  });

  it("fails only the refused criterion and asks the others again", async () => {
    const { model, requestBodies } = createDecisionModel({
      refusedQuestions: ["toxicity"],
    });

    const results = await createTextEvaluator(model).evaluate({
      text: "I love it",
    });

    expect(requestBodies).toHaveLength(2);
    expect(
      (requestBodies[1]?.questions as { name: string }[]).map(
        ({ name }) => name
      )
    ).toEqual(["sentiment"]);
    expect(results[0]).toMatchObject({
      name: "sentiment",
      label: "positive",
      score: 1,
    });
    expect(results[1]).toEqual({
      name: "toxicity",
      explanation:
        "The decision model refused to answer criterion 'toxicity'.",
      metadata: { modelId: "gpt-6-luna" },
      failure: {
        kind: "refusal",
        reason: "The decision model refused to answer criterion 'toxicity'.",
      },
    });
  });

  it("fails every criterion when the model refuses them all", async () => {
    const { model, requestBodies } = createDecisionModel({
      refusedQuestions: ["sentiment", "toxicity"],
    });

    const results = await createTextEvaluator(model).evaluate({
      text: "I love it",
    });

    expect(requestBodies).toHaveLength(1);
    expect(results.map((result) => result.failure?.kind)).toEqual([
      "refusal",
      "refusal",
    ]);
  });
});
