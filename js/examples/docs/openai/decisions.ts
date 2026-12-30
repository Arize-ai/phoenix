import OpenAI from "openai";

import { provider } from "./instrumentation.js";

const openai = new OpenAI();

try {
  const decision = await openai.decisions.create({
    model: "gpt-6-luna",
    input: "I was charged twice for my order.",
    questions: [
      {
        type: "choice",
        name: "department",
        instructions: "Which department should handle this complaint?",
        choices: [
          { value: "billing", description: "Payments, invoices, and refunds." },
          { value: "technical", description: "Problems using the product." },
          { value: "shipping", description: "Delivery and tracking." },
        ],
      },
    ],
  });
  console.log(decision.answers);
} finally {
  await provider.shutdown();
}
