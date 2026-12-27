import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import { trace } from "@opentelemetry/api";

import "./instrumentation.js";

const server = new Server(
  {
    name: "example-server",
    version: "1.0.0",
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  if (request.params.name === "get_weather") {
    const location = request.params.arguments?.location;
    return trace
      .getTracer("mcp-server")
      .startActiveSpan("get_weather", (span) => {
        span.setAttribute("openinference.span.kind", "TOOL");
        span.setAttribute("tool.name", "get_weather");
        span.end();
        return {
          content: [
            {
              type: "text",
              text: `Weather in ${location}: Sunny, 72°F`,
            },
          ],
        };
      });
  }
  throw new Error(`Unknown tool: ${request.params.name}`);
});

server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: "get_weather",
        description: "Get the weather for a location",
        inputSchema: {
          type: "object",
          properties: {
            location: { type: "string" },
          },
          required: ["location"],
        },
      },
    ],
  };
});

await server.connect(new StdioServerTransport());
