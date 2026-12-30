import { MCPInstrumentation } from "@arizeai/openinference-instrumentation-mcp";
import { register } from "@arizeai/phoenix-otel";
import * as MCPClientStdioModule from "@modelcontextprotocol/sdk/client/stdio.js";
import * as MCPServerStdioModule from "@modelcontextprotocol/sdk/server/stdio.js";

// Reads PHOENIX_COLLECTOR_ENDPOINT and PHOENIX_API_KEY from the environment.
// The server process exits when its client disconnects, so export each span
// as soon as it ends.
export const provider = register({
  projectName: process.env.PHOENIX_PROJECT_NAME ?? "mcp-app",
  batch: false,
});

// The MCP SDK has no traditional module structure, so instrument its
// transports by hand.
const instrumentation = new MCPInstrumentation();
instrumentation.manuallyInstrument({
  clientStdioModule: MCPClientStdioModule,
  serverStdioModule: MCPServerStdioModule,
});
