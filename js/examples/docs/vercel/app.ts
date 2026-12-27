import { openai } from "@ai-sdk/openai";
import { generateText } from "ai";

import { provider } from "./instrumentation.js";

try {
  const result = await generateText({
    model: openai("gpt-4o"),
    prompt: "Write a short story about a cat.",
    // Optional per-call metadata:
    telemetry: { functionId: "story-agent" },
  });
  console.log(result.text);
} finally {
  await provider.shutdown();
}
