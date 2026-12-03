import { openai } from "@ai-sdk/openai";
import { expectTypeOf } from "vitest";

import { createLanguageDetectionEvaluator } from "../../src/llm/createLanguageDetectionEvaluator";

// Type-level tests, checked by `tsc` (via tsconfig.typecheck.json), not run by
// vitest. They assert that the evaluator carries the choices type through to
// `.choices`.

const model = openai("gpt-4o-mini");

// Default choices: a plain label list.
const defaultEval = createLanguageDetectionEvaluator({ model });
expectTypeOf(defaultEval.choices).toEqualTypeOf<readonly string[]>();

// Explicit label-list override stays a string array.
const arrayEval = createLanguageDetectionEvaluator({
  model,
  choices: ["english", "other"],
});
expectTypeOf(arrayEval.choices).toEqualTypeOf<string[]>();

// Score-map override is typed as a score map, not an array.
const scoreMapEval = createLanguageDetectionEvaluator({
  model,
  choices: { yes: 1, no: 0 },
});
expectTypeOf(scoreMapEval.choices).toEqualTypeOf<{ yes: number; no: number }>();

// A score map is not an array, so `.map` must not exist at the type level. If
// `.choices` were typed as an array (or `any`), `.map` would be valid and the
// @ts-expect-error below would itself be flagged as unused.
// @ts-expect-error - choices is a score map, so it has no array `map` method
void scoreMapEval.choices.map;
