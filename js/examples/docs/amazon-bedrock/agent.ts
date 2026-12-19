import {
  BedrockAgentRuntimeClient,
  InvokeAgentCommand,
} from "@aws-sdk/client-bedrock-agent-runtime";

import { provider } from "./agent-instrumentation.js";

const client = new BedrockAgentRuntimeClient({
  region: process.env.AWS_REGION ?? "us-east-1",
});

try {
  const command = new InvokeAgentCommand({
    agentId: process.env.BEDROCK_AGENT_ID,
    agentAliasId: process.env.BEDROCK_AGENT_ALIAS_ID,
    sessionId: `session-${Date.now()}`,
    inputText: "What's the weather like today?",
    enableTrace: true,
  });

  const response = await client.send(command);

  // The agent streams its answer; read every chunk so the trace is complete.
  if (response.completion) {
    for await (const event of response.completion) {
      if (event.chunk?.bytes) {
        console.log(new TextDecoder().decode(event.chunk.bytes));
      }
    }
  }
} finally {
  await provider.shutdown();
}
