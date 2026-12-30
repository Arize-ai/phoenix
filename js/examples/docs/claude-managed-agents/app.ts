// Importing instrumentation first registers the tracer provider
// before the Claude SDK makes its first request.
import { provider } from "./instrumentation.js";

import Anthropic from "@anthropic-ai/sdk";
import { traceChain } from "@arizeai/openinference-core";

// The client reads ANTHROPIC_API_KEY from the environment.
const client = new Anthropic();

const REQUEST =
  "Use bash to compute the first 10 Fibonacci numbers. " +
  "Reply with only the numbers, comma-separated.";

try {
  const environment = await client.beta.environments.create({
    name: "phoenix-tracing-example",
    config: { type: "cloud", networking: { type: "limited" } },
  });

  const agent = await client.beta.agents.create({
    name: "Fibonacci Agent",
    model: "claude-opus-5-5",
    system: "You are a concise assistant. Use bash to compute answers.",
    tools: [
      {
        type: "agent_toolset_20260401",
        default_config: { permission_policy: { type: "always_allow" } },
        configs: [
          { name: "web_fetch", enabled: false },
          { name: "web_search", enabled: false },
        ],
      },
    ],
  });

  const runAgent = traceChain(
    async (request: string): Promise<string> => {
      const session = await client.beta.sessions.create({
        agent: { type: "agent", id: agent.id, version: agent.version },
        environment_id: environment.id,
      });
      const replies: string[] = [];

      // Open the stream before sending the message so no events are missed.
      const stream = await client.beta.sessions.events.stream(session.id);
      await client.beta.sessions.events.send(session.id, {
        events: [
          { type: "user.message", content: [{ type: "text", text: request }] },
        ],
      });

      loop: for await (const event of stream) {
        switch (event.type) {
          case "agent.message":
            for (const block of event.content) {
              if (block.type === "text") replies.push(block.text);
            }
            break;
          case "session.status_idle":
            if (event.stop_reason.type !== "requires_action") break loop;
            break;
          case "session.status_terminated":
            break loop;
        }
      }

      return replies.join("\n");
    },
    { name: "fibonacci-agent" },
  );

  console.log(await runAgent(REQUEST));
} finally {
  await provider.shutdown();
}
