import type { components } from "@phoenix/api/__generated__/v1";
import { authApiFetch } from "@phoenix/api/authApiFetch";
import { getRestErrorDetail } from "@phoenix/utils/errorUtils";

type ChatRequestCredential = components["schemas"]["ChatRequestCredential"];

/** The relay's answer to an app's `tools/call`. */
export type McpAppToolCallResponse =
  components["schemas"]["McpAppCallToolResponseBody"]["data"];

function toMcpAppRequestError({
  error,
  fallbackMessage,
}: {
  error: unknown;
  fallbackMessage: string;
}): Error {
  return new Error(getRestErrorDetail(error) || fallbackMessage);
}

/**
 * Read a `ui://` resource for an MCP App through Phoenix, which holds the
 * MCP server's credentials.
 * @param params.sessionId - the agent session the app belongs to
 * @param params.serverId - the app's `serverId`
 * @param params.uri - the `ui://` URI to read
 * @param params.credentials - client-held integration credentials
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
  const { data, error } = await authApiFetch.POST(
    "/v1/agent_sessions/{session_id}/mcp_apps/read_resource",
    {
      params: { path: { session_id: sessionId } },
      body: { serverId, uri, credentials },
    }
  );
  if (error !== undefined || data === undefined) {
    throw toMcpAppRequestError({
      error,
      fallbackMessage: "Failed to load the app",
    });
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
    throw toMcpAppRequestError({
      error,
      fallbackMessage: `Failed to call ${name}`,
    });
  }
  return data.data;
}
