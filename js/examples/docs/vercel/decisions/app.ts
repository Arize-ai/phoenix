import { openai } from "@ai-sdk/openai";
import { experimental_decide } from "ai";

import { provider } from "./instrumentation.js";

try {
  const { answers } = await experimental_decide({
    model: openai.decisionModel("gpt-6-luna"),
    state: "Customer message: My invoice shows a charge I don't recognize.",
    questions: {
      department: {
        type: "choice",
        instructions: "Which team should handle this message?",
        criteria: {
          billing: "Charges, refunds, and invoices",
          technical: "Bugs, outages, and setup problems",
          sales: "Pricing, plans, and upgrades",
        },
      },
    },
  });
  console.log(answers.department.choice, answers.department.probabilities);
} finally {
  await provider.shutdown();
}
