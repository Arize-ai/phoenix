// docs:start azure
import { azure } from "@ai-sdk/azure";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";

const evaluator = createFaithfulnessEvaluator({
  model: azure("gpt-4o"), // the deployment name
});
// docs:end azure

const result = await evaluator.evaluate({
  input: "Why is the sky blue?",
  output: "Air scatters blue light more than red light.",
  context: "Rayleigh scattering by air molecules is strongest for short wavelengths.",
});
console.log(result.label, result.explanation);
