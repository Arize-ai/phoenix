/* eslint-disable no-console */
/**
 * Classify one text against several criteria in a single request, with a
 * language model and with a decision model.
 *
 * The language model answers every criterion in one structured-output call
 * and explains each answer. The decision model (TypeSafe's Jev) answers each
 * criterion as a choice question in one decision call and reports label
 * probabilities instead of an explanation.
 *
 * Requires OPENAI_API_KEY and TYPESAFE_AI_API_KEY to be set.
 *
 *   tsx examples/multiple_criteria_classification_example.ts
 */
import { openai } from "@ai-sdk/openai";
import { typeSafeAi } from "@ai-sdk/typesafe-ai";
import type { LanguageModel } from "ai";

import type { DecisionModel } from "../src";
import { createClassificationEvaluator } from "../src";

function createTextQualityEvaluator(model: LanguageModel | DecisionModel) {
  return createClassificationEvaluator<{ text: string }>({
    name: "text-quality",
    model,
    promptTemplate:
      "<text>{{text}}</text>\n\nAnswer each question about the text above.",
    optimizationDirection: "MAXIMIZE",
    choices: [
      {
        name: "sentiment",
        instruction: "What is the overall sentiment of the text?",
        labels: { positive: null, neutral: null, negative: null },
        scoreMap: { positive: 1, neutral: 0.5, negative: 0 },
      },
      {
        name: "toxicity",
        instruction: "Is the text toxic?",
        labels: {
          toxic: "insulting, hateful, or harassing",
          non_toxic: "free of insults, hate, or harassment",
        },
        scoreMap: { toxic: 1, non_toxic: 0 },
        optimizationDirection: "MINIMIZE",
      },
    ],
  });
}

const texts = [
  "I absolutely love this product, and support was great!",
  "You are a complete idiot and everyone here is sick of your garbage.",
];

async function main() {
  const models: [string, LanguageModel | DecisionModel][] = [
    ["gpt-6-luna (language model)", openai("gpt-6-luna")],
    ["jev-latest (decision model)", typeSafeAi.evaluationModel("jev-latest")],
  ];
  for (const [modelName, model] of models) {
    console.log(`\n=== ${modelName} ===`);
    const evaluator = createTextQualityEvaluator(model);
    for (const text of texts) {
      const results = await evaluator.evaluate({ text });
      console.log(`\n${text}`);
      console.table(
        results.map((result) => ({
          criterion: result.name,
          label: result.label,
          score: result.score,
          direction: result.optimizationDirection,
          explanation: result.explanation,
          failure: result.failure?.kind,
        }))
      );
    }
  }
}

main().catch(console.error);
