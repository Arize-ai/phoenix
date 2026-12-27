import { createAgent, tool } from "langchain";
import * as z from "zod";

import { provider } from "./instrumentation.js";

const getWeather = tool(({ city }) => `It's always sunny in ${city}!`, {
  name: "get_weather",
  description: "Get the weather for a given city",
  schema: z.object({
    city: z.string(),
  }),
});

const agent = createAgent({
  model: "claude-sonnet-5-5",
  tools: [getWeather],
});

try {
  console.log(
    await agent.invoke({
      messages: [{ role: "user", content: "What's the weather in Tokyo?" }],
    })
  );
} finally {
  await provider.shutdown();
}
