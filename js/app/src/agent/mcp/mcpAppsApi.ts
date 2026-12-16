import type { ChatRequestCredential } from "@phoenix/agent/chat/buildAgentChatRequestBody";
import type { components } from "@phoenix/api/__generated__/v1";
import { authApiFetch } from "@phoenix/api/authApiFetch";
import { getRestErrorDetail } from "@phoenix/utils/errorUtils";

/** The relay's answer to an app's `tools/call`. */
export type McpAppToolCallResponse =
  components["schemas"]["McpAppCallToolResponseBody"]["data"];

/**
 * Phoenix can't relay an app's requests for this user: the app's MCP server
 * isn't connected for them, or they may not use it.
 */
export class McpAppUnavailableError extends Error {
  constructor() {
    super("The app's MCP server isn't available");
    this.name = "McpAppUnavailableError";
  }
}

const UNAVAILABLE_STATUS_CODES = new Set([403, 404]);

/**
 * Read a `ui://` resource for an MCP App through Phoenix, which holds the
 * MCP server's credentials.
 * @param params.sessionId - the agent session the app belongs to
 * @param params.serverId - the app's `serverId`
 * @param params.uri - the `ui://` URI to read
 * @param params.credentials - client-held integration credentials
 * @throws {McpAppUnavailableError} when Phoenix can't reach the app's server
 *   for this user
 */
export async function readMcpAppResource({
  sessionId,
  serverId,
  uri,
  credentials,
}: {
  sessionId: string;
  serverId: string;
  uri: string;
  credentials: ChatRequestCredential[];
}): Promise<Record<string, unknown>> {
  const { data, error, response } = await authApiFetch.POST(
    "/v1/agent_sessions/{session_id}/mcp_apps/read_resource",
    {
      params: { path: { session_id: sessionId } },
      body: { serverId, uri, credentials },
    }
  );
  if (UNAVAILABLE_STATUS_CODES.has(response.status)) {
    throw new McpAppUnavailableError();
  }
  if (error !== undefined || data === undefined) {
    throw new Error(getRestErrorDetail(error) || "Failed to load the app");
  }
  return data.data;
}

/**
 * Relay an MCP App's `tools/call` through Phoenix.
 * @param params.sessionId - the agent session the app belongs to
 * @param params.serverId - the app's `serverId`
 * @param params.name - the tool the app called
 * @param params.toolArguments - the arguments the app passed
 * @param params.isApproved - whether the user approved this call
 * @param params.credentials - client-held integration credentials
 */
export async function callMcpAppTool({
  sessionId,
  serverId,
  name,
  toolArguments,
  isApproved,
  credentials,
}: {
  sessionId: string;
  serverId: string;
  name: string;
  toolArguments: Record<string, unknown>;
  isApproved: boolean;
  credentials: ChatRequestCredential[];
}): Promise<McpAppToolCallResponse> {
  const { data, error } = await authApiFetch.POST(
    "/v1/agent_sessions/{session_id}/mcp_apps/call_tool",
    {
      params: { path: { session_id: sessionId } },
      body: {
        serverId,
        name,
        arguments: toolArguments,
        isApproved,
        credentials,
      },
    }
  );
  if (error !== undefined || data === undefined) {
    throw new Error(getRestErrorDetail(error) || `Failed to call ${name}`);
  }
  return data.data;
}
