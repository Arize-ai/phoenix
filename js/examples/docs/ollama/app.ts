import OpenAI from "openai";

import { provider } from "./instrumentation.js";

// The SDK requires an API key value, which a local Ollama server ignores.
const client = new OpenAI({
  baseURL: process.env.OLLAMA_BASE_URL ?? "http://127.0.0.1:11434/v1/",
  apiKey: "ollama",
});

try {
  const response = await client.chat.completions.create({
    model: "llama3.2:1b",
    messages: [{ role: "user", content: "Explain why local language models are useful." }],
  });
  console.log(response.choices[0].message.content);
} finally {
  await provider.shutdown();
}
