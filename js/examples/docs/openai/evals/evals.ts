// docs:start evals
import { openai } from "@ai-sdk/openai";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";

const evaluator = createFaithfulnessEvaluator({
  model: openai("gpt-4o"),
});
// docs:end evals

// docs:start evaluate
const result = await evaluator.evaluate({
  input: "Why is the sky blue?",
  output: "Air scatters blue light more than red light.",
  context: "Rayleigh scattering by air molecules is strongest for short wavelengths.",
});
console.log(result.label, result.explanation);
// docs:end evaluate
