import OpenAI from "openai";

import { provider } from "./instrumentation.js";

// The client reads OPENAI_API_KEY from the environment.
const openai = new OpenAI();

try {
  const response = await openai.chat.completions.create({
    model: "gpt-4o",
    messages: [{ role: "user", content: "Write a haiku." }],
  });
  console.log(response.choices[0].message.content);
} finally {
  await provider.shutdown();
}
