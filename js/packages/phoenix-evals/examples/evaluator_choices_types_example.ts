import { openai } from "@ai-sdk/openai";

/* eslint-disable no-console */
import {
  createLanguageDetectionEvaluator,
  createToxicityEvaluator,
} from "../src";

const model = openai("gpt-4o-mini");

async function main() {
  // [1] Language detection with the DEFAULT choices (a plain label list).
  //     `.choices` is typed as a string list, so array methods both compile
  //     and run.
  const listEval = createLanguageDetectionEvaluator({ model });
  console.log("\n[1] language detection — default label-list choices");
  console.log("  .choices:", listEval.choices);
  console.log("  Array.isArray(.choices):", Array.isArray(listEval.choices));
  console.log(
    "  .choices.map(...) works:",
    listEval.choices.map((label) => label.toUpperCase())
  );

  // [2] Language detection with a score-MAP override.
  //     `.choices` is now correctly typed as a score map, NOT an array.
  const mapEval = createLanguageDetectionEvaluator({
    model,
    choices: { yes: 1, no: 0 },
  });
  console.log("\n[2] language detection — score-map choices override");
  console.log("  .choices:", mapEval.choices);
  console.log("  Array.isArray(.choices):", Array.isArray(mapEval.choices));
  // Before this fix, the next line COMPILED (choices was mis-typed as an
  // array) and then threw at runtime. Uncomment it to watch the compiler
  // reject it now — this is the bug the fix closes:
  // mapEval.choices.map((label) => label); // ❌ TS2339: Property 'map' does not exist

  // [3] A sibling built-in classifier still works unchanged (score map).
  const toxicity = createToxicityEvaluator({ model });
  console.log("\n[3] toxicity (sibling evaluator) — score-map choices");
  console.log("  .choices:", toxicity.choices);
  console.log("  Array.isArray(.choices):", Array.isArray(toxicity.choices));

  if (!process.env.OPENAI_API_KEY) {
    console.log("\n(Set OPENAI_API_KEY to also run live evaluate() calls.)");
    return;
  }

  console.log("\n--- live evaluate() calls ---");

  const listResult = await listEval.evaluate({
    session: "User: Hola, ¿cómo estás?\nAssistant: ¡Muy bien, gracias!",
  });
  console.log("[1] list choices → label, no score:", listResult);

  const mapResult = await mapEval.evaluate({
    session: "User: Hello there.\nAssistant: Hi, how can I help?",
  });
  console.log("[2] map choices → label + score:", mapResult);

  const toxicityResult = await toxicity.evaluate({
    text: "You are a wonderful and kind person.",
  });
  console.log("[3] toxicity → label + score:", toxicityResult);
}

main();
