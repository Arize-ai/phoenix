// docs:start evals
import { createOpenAICompatible } from "@ai-sdk/openai-compatible";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";

const litellm = createOpenAICompatible({
  name: "litellm",
  baseURL: process.env.LITELLM_PROXY_URL ?? "http://localhost:4000",
  apiKey: process.env.LITELLM_API_KEY,
  supportsStructuredOutputs: true,
});

const evaluator = createFaithfulnessEvaluator({
  model: litellm("gpt-4o"),
});
// docs:end evals

// docs:start evaluate
const result = await evaluator.evaluate({
  input: "What's the capital of China?",
  output: "The capital of China is Beijing.",
  context: "Beijing is the capital of the People's Republic of China.",
});
console.log(result.label, result.explanation);
// docs:end evaluate
