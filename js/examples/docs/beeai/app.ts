import { OpenAIChatModel } from "beeai-framework/adapters/openai/backend/chat";
import { ToolCallingAgent } from "beeai-framework/agents/toolCalling/agent";
import { TokenMemory } from "beeai-framework/memory/tokenMemory";

import { provider } from "./instrumentation.js";

const llm = new OpenAIChatModel("gpt-5.5");

const agent = new ToolCallingAgent({
  llm,
  memory: new TokenMemory(),
  tools: [],
});

try {
  const response = await agent.run({
    prompt: "Why is the ocean salty? Answer in two sentences.",
  });
  console.log(response.result.text);
} finally {
  await provider.shutdown();
}
