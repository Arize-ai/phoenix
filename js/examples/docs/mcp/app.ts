import { fileURLToPath } from "node:url";

import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import {
  getDefaultEnvironment,
  StdioClientTransport,
} from "@modelcontextprotocol/sdk/client/stdio.js";
import { trace } from "@opentelemetry/api";

import { provider } from "./instrumentation.js";

// The server process inherits only a few environment variables by default,
// so pass the Phoenix settings on to it.
const serverEnvironment = getDefaultEnvironment();
for (const name of [
  "PHOENIX_COLLECTOR_ENDPOINT",
  "PHOENIX_API_KEY",
  "PHOENIX_PROJECT_NAME",
]) {
  const value = process.env[name];
  if (value !== undefined) {
    serverEnvironment[name] = value;
  }
}

const transport = new StdioClientTransport({
  command: process.execPath,
  args: [
    ...process.execArgv,
    fileURLToPath(new URL("./server.ts", import.meta.url)),
  ],
  env: serverEnvironment,
});

const client = new Client(
  {
    name: "example-client",
    version: "1.0.0",
  },
  {
    capabilities: {},
  }
);

// The MCP instrumentation records no spans of its own. Start a span on the
// client side, so the server's spans join its trace.
const tracer = trace.getTracer("mcp-client");

try {
  await client.connect(transport);
  const result = await tracer.startActiveSpan("ask_weather", async (span) => {
    span.setAttribute("openinference.span.kind", "CHAIN");
    const toolResult = await client.callTool({
      name: "get_weather",
      arguments: { location: "San Francisco" },
    });
    span.end();
    return toolResult;
  });
  console.log(result);
  await client.close();
} finally {
  await provider.shutdown();
}
