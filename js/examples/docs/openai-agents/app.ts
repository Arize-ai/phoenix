import { Agent, run } from "@openai/agents";

import { provider } from "./instrumentation.js";

// The Agents SDK reads OPENAI_API_KEY from the environment.
const agent = new Agent({
  name: "Assistant",
  instructions: "You are a helpful assistant.",
});

try {
  const result = await run(
    agent,
    "Explain the theory of relativity in simple terms."
  );
  console.log(result.finalOutput);
} finally {
  await provider.shutdown();
}
