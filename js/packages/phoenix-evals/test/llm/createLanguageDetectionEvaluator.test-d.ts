import { openai } from "@ai-sdk/openai";
import { expectTypeOf } from "vitest";

import { createLanguageDetectionEvaluator } from "../../src/llm/createLanguageDetectionEvaluator";

// Type-level tests. These are checked by `tsc` (via tsconfig.typecheck.json),
// not run by vitest. They guard that the evaluator carries the choices type
// through to `.choices`, so a regression is a compile error, not a silent pass.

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

// Regression guard for the bug this fix closes: a score map is not an array, so
// `.map` must not exist at the type level. If `.choices` regresses to an array
// (or `any`), `.map` becomes valid, the expected error disappears, and tsc
// fails on the now-unused @ts-expect-error directive.
// @ts-expect-error - choices is a score map, so it has no array `map` method
void scoreMapEval.choices.map;
