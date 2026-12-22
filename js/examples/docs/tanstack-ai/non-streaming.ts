import { openInferenceMiddleware } from "@arizeai/openinference-tanstack-ai";
import { chat } from "@tanstack/ai";
import { openaiText } from "@tanstack/ai-openai";

import { provider } from "./instrumentation.js";

try {
  // docs:start non-streaming
  const text = await chat({
    threadId: "phoenix-docs-example",
    adapter: openaiText("gpt-4o-mini"),
    stream: false,
    systemPrompts: ["You are a concise technical explainer."],
    messages: [{ role: "user", content: "Explain OpenInference in one sentence." }],
    middleware: [openInferenceMiddleware()],
  });
  // docs:end non-streaming
  console.log(text);
} finally {
  await provider.shutdown();
}
