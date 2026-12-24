import { openai } from "@ai-sdk/openai";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";
// docs:start parameters
import { defaultSettingsMiddleware, wrapLanguageModel } from "ai";

const model = wrapLanguageModel({
  model: openai("gpt-4o"),
  middleware: defaultSettingsMiddleware({
    settings: { temperature: 0 },
  }),
});
// docs:end parameters

const evaluator = createFaithfulnessEvaluator({ model });
const result = await evaluator.evaluate({
  input: "Why is the sky blue?",
  output: "Air scatters blue light more than red light.",
  context: "Rayleigh scattering by air molecules is strongest for short wavelengths.",
});
console.log(result.label, result.explanation);
