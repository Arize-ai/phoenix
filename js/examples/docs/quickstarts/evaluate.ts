// Evaluate Your Agent: a dataset, an LLM judge, and two experiments.

// docs:start main
import { openai } from "@ai-sdk/openai";
import { generateText } from "ai";
import { createClient } from "@arizeai/phoenix-client";
import { createDataset } from "@arizeai/phoenix-client/datasets";
import { asExperimentEvaluator, runExperiment } from "@arizeai/phoenix-client/experiments";
import { createClassificationEvaluator } from "@arizeai/phoenix-evals/llm/createClassificationEvaluator";

const client = createClient(); // reads PHOENIX_ENDPOINT, default http://localhost:6006
const model = openai("gpt-5-mini");

const dataset = await createDataset({
  client,
  name: "support-agent-policy-questions",
  description: "Customer questions with the answers the store's policy requires.",
  examples: [
    {
      input: { question: "How do I return a jacket that doesn't fit?" },
      output: {
        expected_answer:
          "Start a return within 30 days of delivery; the jacket must be unworn with the tags attached. The return label costs $5.95, deducted from the refund.",
      },
    },
    {
      input: { question: "I was charged twice for order #51877. Can you refund the second charge?" },
      output: {
        expected_answer:
          "The second charge is a temporary card authorization, not a charge. It drops off within 3 business days, so no refund is needed.",
      },
    },
    {
      input: { question: "Do you ship to Canada, and will I pay customs fees?" },
      output: {
        expected_answer:
          "Yes. Shipping to Canada is a flat $12, and duties and taxes are collected at checkout, so nothing is due on delivery.",
      },
    },
  ],
});

const judge = createClassificationEvaluator({
  name: "correctness",
  model,
  choices: { true: 1, false: 0 },
  promptTemplate: `Compare the provided answer to the reference answer.
Label true if it states the same policy: same time limits, fees, and conditions, in any wording.
Label false if it contradicts the reference, hedges, or leaves out a fee, limit, or condition.

Reference answer: {{reference}}
Provided answer: {{output}}`,
});

const correctness = asExperimentEvaluator({
  name: "correctness",
  kind: "LLM",
  evaluate: ({ output, expected }) =>
    judge.evaluate({
      reference: (expected as { expected_answer: string }).expected_answer,
      output: String(output),
    }),
});

async function run({
  systemPrompt,
  experimentName,
}: {
  systemPrompt: string;
  experimentName: string;
}) {
  await runExperiment({
    client,
    dataset,
    experimentName,
    evaluators: [correctness],
    task: async (example) => {
      const { question } = example.input as { question: string };
      const { text } = await generateText({ model, system: systemPrompt, prompt: question });
      return text;
    },
  });
}

const BASELINE = "You are a customer support agent for an online store. Answer the customer's question.";
const WITH_POLICY = `${BASELINE}

Store policy:
- Returns: within 30 days of delivery, unworn with tags attached. The return label costs $5.95, deducted from the refund.
- A second charge for the same order is a temporary card authorization. It drops off within 3 business days; no refund is needed.
- Shipping to Canada: a flat $12. Duties and taxes are collected at checkout, so nothing is due on delivery.`;

await run({ systemPrompt: BASELINE, experimentName: "baseline" });
await run({ systemPrompt: WITH_POLICY, experimentName: "with-policy" });
// docs:end main
