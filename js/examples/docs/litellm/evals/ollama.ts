// docs:start ollama
import { createOpenAICompatible } from "@ai-sdk/openai-compatible";
import { createFaithfulnessEvaluator } from "@arizeai/phoenix-evals";

const ollama = createOpenAICompatible({
  name: "ollama",
  baseURL: `${process.env.OLLAMA_API_BASE ?? "http://localhost:11434"}/v1`,
  supportsStructuredOutputs: true,
});

const evaluator = createFaithfulnessEvaluator({
  model: ollama(process.env.OLLAMA_MODEL ?? "llama3"),
});
// docs:end ollama

const result = await evaluator.evaluate({
  input: "What's the capital of China?",
  output: "The capital of China is Beijing.",
  context: "Beijing is the capital of the People's Republic of China.",
});
console.log(result.label, result.explanation);
