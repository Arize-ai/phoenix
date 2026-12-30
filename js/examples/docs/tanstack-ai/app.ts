import { openInferenceMiddleware } from "@arizeai/openinference-tanstack-ai";
import { chat, maxIterations, streamToText, toolDefinition } from "@tanstack/ai";
import { openaiText } from "@tanstack/ai-openai";
import { z } from "zod";

import { provider } from "./instrumentation.js";

const weatherTool = toolDefinition({
  name: "getWeather",
  description: "Get the weather for a city",
  inputSchema: z.object({ city: z.string() }),
  outputSchema: z.object({
    forecast: z.string(),
    temperatureF: z.number(),
  }),
}).server(async ({ city }) => {
  return {
    forecast: city === "Boston" ? "sunny" : "cloudy",
    temperatureF: city === "Boston" ? 70 : 65,
  };
});

try {
  // openaiText reads OPENAI_API_KEY from the environment.
  const stream = chat({
    threadId: "phoenix-docs-example",
    adapter: openaiText("gpt-4o-mini"),
    messages: [{ role: "user", content: "What is the weather in Boston? Use the tool." }],
    tools: [weatherTool],
    agentLoopStrategy: maxIterations(3),
    middleware: [openInferenceMiddleware()],
  });
  console.log(await streamToText(stream));
} finally {
  await provider.shutdown();
}
