import { openai } from "@ai-sdk/openai";
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  expectTypeOf,
  it,
  vi,
} from "vitest";

import { createLanguageDetectionEvaluator } from "../../src/llm/createLanguageDetectionEvaluator";
import * as generateClassificationModule from "../../src/llm/generateClassification";

describe("createLanguageDetectionEvaluator", () => {
  beforeEach(() => vi.stubEnv("OPENAI_API_KEY", "sk-dummy-test-key"));
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  const model = openai("gpt-4o-mini");

  it("uses the default prompt, choices, and neutral direction", async () => {
    const generate = vi
      .spyOn(generateClassificationModule, "generateClassification")
      .mockResolvedValue({
        label: "english",
        explanation: "The session is English throughout.",
      });
    const evaluator = createLanguageDetectionEvaluator({ model });

    const result = await evaluator.evaluate({
      session: "User: My deploy failed.\nAssistant: Raise the memory limit.",
    });

    expect(generate).toHaveBeenCalledWith(
      expect.objectContaining({
        labels: [
          "english",
          "mandarin_chinese",
          "hindi",
          "spanish",
          "french",
          "arabic",
          "portuguese",
          "russian",
          "japanese",
          "german",
          "korean",
          "italian",
          "indonesian",
          "bengali",
          "turkish",
          "mixed",
          "other",
        ],
        prompt: expect.arrayContaining([
          expect.objectContaining({
            content: expect.stringContaining("primary natural language"),
          }),
        ]),
      })
    );
    expect(result.label).toBe("english");
    expect(result.score).toBeUndefined();
    expect(result.explanation).toBe("The session is English throughout.");
    expect(evaluator.optimizationDirection).toBe("NEUTRAL");
  });

  it("advertises the required variables", () => {
    const evaluator = createLanguageDetectionEvaluator({ model });
    expect(evaluator.promptTemplateVariables).toEqual(["session"]);
  });

  it("allows overriding the prompt and choices", async () => {
    vi.spyOn(
      generateClassificationModule,
      "generateClassification"
    ).mockResolvedValue({ label: "yes", explanation: "Custom result" });
    const evaluator = createLanguageDetectionEvaluator({
      model,
      promptTemplate: "Session: {{session}}",
      choices: { yes: 1, no: 0 },
    });

    const result = await evaluator.evaluate({
      session: "User: Hola.\nAssistant: Buenos días.",
    });
    expect(result.label).toBe("yes");
    expect(result.score).toBe(1);
  });

  it("carries the choices type through to .choices", () => {
    const defaultEval = createLanguageDetectionEvaluator({ model });
    expectTypeOf(defaultEval.choices).toEqualTypeOf<readonly string[]>();
    // A label list has .map; this is the shape the default produces.
    expectTypeOf(defaultEval.choices.map).toBeFunction();

    const arrayEval = createLanguageDetectionEvaluator({
      model,
      choices: ["english", "other"],
    });
    expectTypeOf(arrayEval.choices).toEqualTypeOf<string[]>();

    const scoreMapEval = createLanguageDetectionEvaluator({
      model,
      choices: { yes: 1, no: 0 },
    });
    expectTypeOf(scoreMapEval.choices).toEqualTypeOf<{
      yes: number;
      no: number;
    }>();
    // Regression guard for the bug this fix closes: a score map is not an array,
    // so .choices must not expose array members like `map` at the type level.
    expectTypeOf(scoreMapEval.choices).not.toHaveProperty("map");
  });
});
