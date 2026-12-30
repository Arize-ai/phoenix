import { openai } from "@ai-sdk/openai";
import { Mastra } from "@mastra/core";
import { Agent } from "@mastra/core/agent";
import { createTool } from "@mastra/core/tools";
import { z } from "zod";

import { observability } from "./observability.js";

const weatherTool = createTool({
  id: "weatherTool",
  description: "Get current weather for a location",
  inputSchema: z.object({
    location: z.string().describe("The city and country"),
  }),
  execute: async ({ location }) => {
    // Simulate weather API call
    return {
      location,
      temperature: "22°C",
      condition: "Sunny",
      humidity: "60%",
    };
  },
});

const weatherAgent = new Agent({
  id: "weather-agent",
  name: "Weather Assistant",
  instructions:
    "You help users get weather information. Use the weather tool to get current conditions.",
  model: openai("gpt-4o-mini"),
  tools: { weatherTool },
});

const mastra = new Mastra({
  agents: { weatherAgent },
  observability,
});

try {
  const agent = mastra.getAgentById("weather-agent");
  const result = await agent.generate("What is the weather in Paris?");
  console.log(result.text);
} finally {
  await mastra.shutdown();
}
