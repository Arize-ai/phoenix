import type { AgentUIMessagePart } from "@phoenix/agent/chat/types";
import type { components } from "@phoenix/api/__generated__/v1";

/**
 * The `data-mcp-apps` payload for one call to a tool with an MCP App, from a
 * server Phoenix can relay the app's requests to.
 */
export type McpAppData = components["schemas"]["McpAppData"] & {
  serverId: string;
};

/**
 * Index a message's MCP App records by the tool call they belong to. The
 * server streams one `data-mcp-apps` part per call, with the tool call ID as
 * the part's `id`. A record without a `serverId` is left out, since no server
 * can relay its app's requests.
 */
export function getMcpAppDataByToolCallId(
  parts: AgentUIMessagePart[]
): Map<string, McpAppData> {
  const mcpAppDataByToolCallId = new Map<string, McpAppData>();
  for (const part of parts) {
    if (part.type !== "data-mcp-apps" || part.id === undefined) {
      continue;
    }
    const { serverId } = part.data;
    if (serverId) {
      mcpAppDataByToolCallId.set(part.id, { ...part.data, serverId });
    }
  }
  return mcpAppDataByToolCallId;
}
