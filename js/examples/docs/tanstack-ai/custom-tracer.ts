import { chat, streamToText } from "@tanstack/ai";
import { openaiText } from "@tanstack/ai-openai";

import { provider } from "./instrumentation.js";

// docs:start custom-tracer
import { openInferenceMiddleware } from "@arizeai/openinference-tanstack-ai";
import { trace } from "@arizeai/phoenix-otel";

const tracer = trace.getTracer("tanstack-ai-request");

const middleware = openInferenceMiddleware({ tracer });
// docs:end custom-tracer

try {
  const stream = chat({
    threadId: "phoenix-docs-example",
    adapter: openaiText("gpt-4o-mini"),
    messages: [{ role: "user", content: "What is OpenInference?" }],
    middleware: [middleware],
  });
  console.log(await streamToText(stream));
} finally {
  await provider.shutdown();
}
