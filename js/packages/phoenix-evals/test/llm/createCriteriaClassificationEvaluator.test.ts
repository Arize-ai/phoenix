/**
 * Runs criteria classification evaluators through the real `@ai-sdk/openai`
 * language model against a mocked `fetch`, so the schema asserted here is
 * the one OpenAI receives and the replies go through the AI SDK's own
 * structured-output validation.
 */
import { createOpenAI } from "@ai-sdk/openai";
import { describe, expect, expectTypeOf, it } from "vitest";

import {
  type ClassificationEvaluator,
  type CriteriaClassificationEvaluator,
  type Criterion,
  type CriterionResult,
  type LLMEvaluator,
  createClassificationEvaluator,
} from "../../src";

type JsonObject = Record<string, unknown>;

function createLanguageModel(reply: JsonObject | string) {
  const requestBodies: JsonObject[] = [];
  const fetch: typeof globalThis.fetch = async (_input, init) => {
    requestBodies.push(JSON.parse(String(init?.body)) as JsonObject);
    const text = typeof reply === "string" ? reply : JSON.stringify(reply);
    return new Response(
      JSON.stringify({
        id: "resp_1",
        object: "response",
        created_at: 1,
        status: "completed",
        model: "gpt-6-luna",
        output: [
          {
            type: "message",
            id: "msg_1",
            status: "completed",
            role: "assistant",
            content: [{ type: "output_text", text, annotations: [] }],
          },
        ],
        usage: {
          input_tokens: 10,
          output_tokens: 10,
          total_tokens: 20,
          input_tokens_details: { cached_tokens: 0 },
          output_tokens_details: { reasoning_tokens: 0 },
        },
      }),
      { status: 200, headers: { "content-type": "application/json" } }
    );
  };
  const openai = createOpenAI({ apiKey: "test-key", fetch });
  return { model: openai("gpt-6-luna"), requestBodies };
}

const SENTIMENT: Criterion = {
  name: "sentiment",
  instruction: "What is the overall sentiment of the text?",
  labels: { positive: null, negative: null },
  scoreMap: { positive: 1, negative: 0 },
};

const TOXICITY: Criterion = {
  name: "toxicity",
  instruction: "Is the text toxic?",
  labels: { toxic: "insulting or hateful", non_toxic: null },
  scoreMap: { toxic: 1, non_toxic: 0 },
  optimizationDirection: "MINIMIZE",
};

function createTextEvaluator(
  model: ReturnType<typeof createLanguageModel>["model"]
) {
  return createClassificationEvaluator<{ text: string }>({
    name: "text-quality",
    model,
    promptTemplate: "<text>{{text}}</text>",
    choices: [SENTIMENT, TOXICITY],
    optimizationDirection: "MAXIMIZE",
    telemetry: { isEnabled: false },
  });
}

function getResponseSchema(requestBody: JsonObject | undefined): JsonObject {
  const text = requestBody?.text as { format?: { schema?: JsonObject } };
  return text.format?.schema ?? {};
}

describe("createClassificationEvaluator with a list of criteria", () => {
  it("answers every criterion in one request whose labels are constrained", async () => {
    const { model, requestBodies } = createLanguageModel({
      sentiment: { explanation: "upbeat", label: "positive" },
      toxicity: { explanation: "no insults", label: "non_toxic" },
    });

    await createTextEvaluator(model).evaluate({ text: "I love it" });

    expect(requestBodies).toHaveLength(1);
    const schema = getResponseSchema(requestBodies[0]);
    expect(schema.required).toEqual(["sentiment", "toxicity"]);
    const properties = schema.properties as Record<string, JsonObject>;
    expect(properties.sentiment).toMatchObject({
      description: SENTIMENT.instruction,
      properties: { label: { type: "string", enum: ["positive", "negative"] } },
    });
    expect(properties.toxicity).toMatchObject({
      description: TOXICITY.instruction,
      properties: {
        label: {
          anyOf: [
            { const: "toxic", description: "insulting or hateful" },
            { const: "non_toxic" },
          ],
        },
      },
    });
  });

  it("returns one scored result per criterion with its optimization direction", async () => {
    const { model } = createLanguageModel({
      sentiment: { explanation: "upbeat", label: "positive" },
      toxicity: { explanation: "no insults", label: "non_toxic" },
    });

    const results = await createTextEvaluator(model).evaluate({
      text: "I love it",
    });

    expect(results).toEqual([
      {
        name: "sentiment",
        label: "positive",
        score: 1,
        explanation: "upbeat",
        optimizationDirection: "MAXIMIZE",
      },
      {
        name: "toxicity",
        label: "non_toxic",
        score: 0,
        explanation: "no insults",
        optimizationDirection: "MINIMIZE",
      },
    ]);
  });

  it("returns a label without a score for a criterion that has no score map", async () => {
    const { model } = createLanguageModel({
      topic: { explanation: "about billing", label: "billing" },
    });
    const evaluator = createClassificationEvaluator({
      name: "routing",
      model,
      promptTemplate: "{{text}}",
      choices: [
        {
          name: "topic",
          instruction: "What is the topic?",
          labels: { billing: null, other: null },
        },
      ],
      telemetry: { isEnabled: false },
    });

    const [result] = await evaluator.evaluate({ text: "My invoice is wrong" });

    expect(result).toMatchObject({ name: "topic", label: "billing" });
    expect(result?.score).toBeUndefined();
    expect(result?.failure).toBeUndefined();
  });

  it("isolates a criterion answered with an unknown label by a provider that doesn't enforce the schema", async () => {
    const { model } = createLanguageModel({
      sentiment: { explanation: "upbeat", label: "positive" },
      toxicity: { explanation: "unsure", label: "maybe" },
    });

    const results = await createTextEvaluator(model).evaluate({
      text: "I love it",
    });

    expect(results[0]).toMatchObject({
      name: "sentiment",
      label: "positive",
      score: 1,
    });
    expect(results[1]).toEqual({
      name: "toxicity",
      explanation:
        "The model answered criterion 'toxicity' with 'maybe', which is not one of its labels: toxic, non_toxic.",
      metadata: { failure_kind: "invalid_label" },
      optimizationDirection: "MINIMIZE",
      failure: {
        kind: "invalid_label",
        reason:
          "The model answered criterion 'toxicity' with 'maybe', which is not one of its labels: toxic, non_toxic.",
      },
    });
  });

  it("isolates a criterion the model left out", async () => {
    const { model } = createLanguageModel({
      sentiment: { explanation: "upbeat", label: "positive" },
    });

    const results = await createTextEvaluator(model).evaluate({
      text: "I love it",
    });

    expect(results[0]).toMatchObject({ name: "sentiment", score: 1 });
    expect(results[1]).toMatchObject({
      name: "toxicity",
      metadata: { failure_kind: "error" },
      failure: { kind: "error" },
    });
    expect(results[1]?.score).toBeUndefined();
  });

  it("rejects when the model's output is not a JSON object", async () => {
    const { model } = createLanguageModel("not json");

    await expect(
      createTextEvaluator(model).evaluate({ text: "I love it" })
    ).rejects.toThrow(/No object generated/);
  });

  it("applies a bound input mapping", async () => {
    const { model, requestBodies } = createLanguageModel({
      sentiment: { explanation: "upbeat", label: "positive" },
      toxicity: { explanation: "no insults", label: "non_toxic" },
    });
    const evaluator = createTextEvaluator(model).bindInputMapping({
      text: "review.body",
    });

    await evaluator.evaluate({
      review: { body: "Great support team" },
    } as unknown as { text: string });

    expect(JSON.stringify(requestBodies[0]?.input)).toContain(
      "<text>Great support team</text>"
    );
  });

  it.each([
    { description: "no criteria", choices: [] },
    {
      description: "duplicate names",
      choices: [SENTIMENT, { ...TOXICITY, name: "sentiment" }],
    },
    {
      description: "an empty instruction",
      choices: [{ ...SENTIMENT, instruction: "" }],
    },
    { description: "no labels", choices: [{ ...SENTIMENT, labels: {} }] },
    {
      description: "a score for an unknown label",
      choices: [{ ...SENTIMENT, scoreMap: { positive: 1, neutral: 0.5 } }],
    },
  ])("rejects criteria with $description", ({ choices }) => {
    const { model } = createLanguageModel({});

    expect(() =>
      createClassificationEvaluator({
        name: "invalid",
        model,
        promptTemplate: "{{text}}",
        choices,
      })
    ).toThrow();
  });

  it("types the evaluator by the shape of its choices", () => {
    const { model } = createLanguageModel({});
    const criteriaEvaluator = createTextEvaluator(model);
    const singleEvaluator = createClassificationEvaluator<{ text: string }>({
      name: "toxicity",
      model,
      promptTemplate: "{{text}}",
      choices: { toxic: 1, non_toxic: 0 },
    });

    expectTypeOf(criteriaEvaluator).toEqualTypeOf<
      CriteriaClassificationEvaluator<{ text: string }>
    >();
    expectTypeOf(criteriaEvaluator.evaluate).returns.resolves.toEqualTypeOf<
      CriterionResult[]
    >();
    expectTypeOf(singleEvaluator).toEqualTypeOf<
      ClassificationEvaluator<{ text: string }>
    >();
    expectTypeOf(criteriaEvaluator).not.toExtend<
      LLMEvaluator<{ text: string }>
    >();
  });
});
