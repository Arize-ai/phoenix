import { useEffect, useEffectEvent, useState } from "react";

import type { ChatRequestCredential } from "@phoenix/agent/chat/buildAgentChatRequestBody";
import {
  getMcpAppDocument,
  type McpAppDocument,
} from "@phoenix/agent/mcp/mcpAppDocument";
import {
  McpAppUnavailableError,
  readMcpAppResource,
} from "@phoenix/agent/mcp/mcpAppsApi";

/** Where loading an app's page stands. */
export type McpAppDocumentState =
  | { status: "loading" }
  | { status: "ready"; document: McpAppDocument }
  /** Phoenix can't reach the app's MCP server for this user. */
  | { status: "unavailable" }
  | { status: "error"; message: string };

/**
 * Loads an app's page through Phoenix's relay when the component mounts.
 * @param params.sessionId - the agent session the app belongs to
 * @param params.serverId - the app's `serverId`
 * @param params.resourceUri - the app's `ui://` URI
 * @param params.credentials - client-held integration credentials
 * @returns the load state, and `reload` to try again after a failure
 */
export function useMcpAppDocument({
  sessionId,
  serverId,
  resourceUri,
  credentials,
}: {
  sessionId: string;
  serverId: string;
  resourceUri: string;
  credentials: ChatRequestCredential[];
}): { state: McpAppDocumentState; reload: () => void } {
  const [state, setState] = useState<McpAppDocumentState>({
    status: "loading",
  });

  const loadDocument = async (): Promise<McpAppDocumentState> => {
    try {
      const document = getMcpAppDocument(
        await readMcpAppResource({
          sessionId,
          serverId,
          uri: resourceUri,
          credentials,
        })
      );
      return document === null
        ? { status: "error", message: "The app's resource has no app page" }
        : { status: "ready", document };
    } catch (error) {
      if (error instanceof McpAppUnavailableError) {
        return { status: "unavailable" };
      }
      return {
        status: "error",
        message:
          error instanceof Error ? error.message : "Failed to load the app",
      };
    }
  };
  const loadInitialDocument = useEffectEvent(loadDocument);

  useEffect(() => {
    let isCancelled = false;
    void loadInitialDocument().then((loadedState) => {
      if (!isCancelled) {
        setState(loadedState);
      }
    });
    return () => {
      isCancelled = true;
    };
  }, [sessionId, serverId, resourceUri]);

  const reload = () => {
    setState({ status: "loading" });
    void loadDocument().then(setState);
  };

  return { state, reload };
}
