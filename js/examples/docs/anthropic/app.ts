import Anthropic from "@anthropic-ai/sdk";

import { provider } from "./instrumentation.js";

const anthropic = new Anthropic({
  apiKey: process.env.ANTHROPIC_API_KEY,
  openTelemetry: false,
});

try {
  const message = await anthropic.messages.create({
    model: "claude-sonnet-4-6",
    max_tokens: 1024,
    messages: [{ role: "user", content: "Write a haiku about recursion." }],
  });
  console.log(message.content);
} finally {
  await provider.shutdown();
}
