import type { AgentUIMessagePart } from "@phoenix/agent/chat/types";
import type { components } from "@phoenix/api/__generated__/v1";

/** The `data-mcp-apps` payload for one call to a tool with an MCP App. */
export type McpAppData = components["schemas"]["McpAppData"];

/**
 * Index a message's MCP App records by the tool call they belong to. The
 * server streams one `data-mcp-apps` part per call, with the tool call ID as
 * the part's `id`.
 */
export function getMcpAppDataByToolCallId(
  parts: AgentUIMessagePart[]
): Map<string, McpAppData> {
  const mcpAppDataByToolCallId = new Map<string, McpAppData>();
  for (const part of parts) {
    if (part.type === "data-mcp-apps" && part.id !== undefined) {
      mcpAppDataByToolCallId.set(part.id, part.data);
    }
  }
  return mcpAppDataByToolCallId;
}
