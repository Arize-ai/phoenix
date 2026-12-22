// docs:start evals
import { mistral } from "@ai-sdk/mistral";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";

const evaluator = createFaithfulnessEvaluator({
  model: mistral("mistral-large-latest"),
});
// docs:end evals

// docs:start evaluate
const result = await evaluator.evaluate({
  input: "What is the capital of France?",
  output: "Paris is the capital of France.",
  context: "Paris is the capital and largest city of France.",
});
console.log(result.label, result.explanation);
// docs:end evaluate
