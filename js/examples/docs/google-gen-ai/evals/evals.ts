// docs:start evals
import { google } from "@ai-sdk/google";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";

const evaluator = createFaithfulnessEvaluator({
  model: google("gemini-2.5-flash"),
});
const result = await evaluator.evaluate({
  input: "What is the capital of France?",
  output: "Paris is the capital of France.",
  context: "Paris is the capital and largest city of France.",
});
console.log(result.label, result.explanation);
// docs:end evals
