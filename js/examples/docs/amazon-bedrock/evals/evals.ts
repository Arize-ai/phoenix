// docs:start evals
import { bedrock } from "@ai-sdk/amazon-bedrock";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";

const evaluator = createFaithfulnessEvaluator({
  model: bedrock("us.anthropic.claude-sonnet-4-6"),
});
// docs:end evals

// docs:start evaluate
const result = await evaluator.evaluate({
  input: "Why is the ocean salty?",
  output: "Rivers carry dissolved minerals from rocks into the sea.",
  context: "Rain weathers rocks; rivers carry the dissolved salts to the ocean.",
});
console.log(result.label, result.explanation);
// docs:end evaluate
