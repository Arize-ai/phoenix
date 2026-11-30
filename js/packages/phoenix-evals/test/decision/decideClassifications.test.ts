/**
 * Unit tests for how {@link decideClassifications} handles the whole-call errors
 * `experimental_decide` throws. The function is driven with a mocked
 * `experimental_decide` that rejects with the real error types the SDK raises:
 * `Experimental_DecisionRefusalError` on a refusal, and any other error
 * otherwise. Decision failures are whole-call, so there is no per-criterion
 * isolation to test here.
 */
import { Experimental_DecisionRefusalError } from "ai";
import type * as AiModule from "ai";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { decideClassifications } from "../../src/decision/decideClassifications";
import type { ClassificationCriterion } from "../../src/types/evals";
import type { DecisionModel } from "../../src/utils/isDecisionModel";

const { decideMock } = vi.hoisted(() => ({ decideMock: vi.fn() }));

vi.mock("ai", async (importActual) => {
  const actual = await importActual<typeof AiModule>();
  return { ...actual, experimental_decide: decideMock };
});

const CRITERIA: ClassificationCriterion[] = [
  {
    name: "sentiment",
    labels: { positive: null, negative: null },
    instruction: "Is the sentiment positive or negative?",
  },
  {
    name: "toxicity",
    labels: { toxic: null, non_toxic: null },
    instruction: "Is the text toxic?",
  },
];

const model = {} as DecisionModel;
const prompt = { prompt: "Classify this text." };

beforeEach(() => {
  decideMock.mockReset();
});

describe("decideClassifications fault isolation", () => {
  it("maps a refusal to a refusal failure for every criterion", async () => {
    decideMock.mockRejectedValue(
      new Experimental_DecisionRefusalError({
        questionIds: ["sentiment", "toxicity"],
        provider: "openai",
        modelId: "gpt-6-luna",
      })
    );

    const outcomes = await decideClassifications({
      model,
      criteria: CRITERIA,
      prompt,
      telemetry: { isEnabled: false },
    });

    expect(outcomes).toEqual([
      { name: "sentiment", kind: "refusal", reason: expect.any(String) },
      { name: "toxicity", kind: "refusal", reason: expect.any(String) },
    ]);
  });

  it("re-throws errors that are not refusals", async () => {
    decideMock.mockRejectedValue(new Error("network down"));

    await expect(
      decideClassifications({
        model,
        criteria: CRITERIA,
        prompt,
        telemetry: { isEnabled: false },
      })
    ).rejects.toThrow(/network down/);
  });
});
