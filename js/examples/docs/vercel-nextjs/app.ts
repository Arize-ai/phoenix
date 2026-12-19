// Next.js calls register() at startup. This script calls it by hand, so the
// instrumentation runs without a Next.js app.
import { openai } from "@ai-sdk/openai";
import { ProxyTracerProvider, trace } from "@opentelemetry/api";
import { generateText } from "ai";

import { register } from "./instrumentation.js";

register();

try {
  const result = await generateText({
    model: openai("gpt-4o"),
    prompt: "Write a short story about a cat.",
  });
  console.log(result.text);
} finally {
  // registerOTel returns nothing, so shut down the global provider it set.
  const globalProvider = trace.getTracerProvider();
  const tracerProvider =
    globalProvider instanceof ProxyTracerProvider
      ? globalProvider.getDelegate()
      : globalProvider;
  if ("shutdown" in tracerProvider && typeof tracerProvider.shutdown === "function") {
    await tracerProvider.shutdown();
  }
}
