import { css } from "@emotion/react";
import type {
  CallToolResult,
  ReadResourceResult,
} from "@modelcontextprotocol/client";
import {
  AppBridge,
  PostMessageTransport,
  type McpUiHostCapabilities,
  type McpUiHostContext,
  type McpUiHostStyles,
} from "@modelcontextprotocol/ext-apps/app-bridge";
import {
  useEffect,
  useEffectEvent,
  useLayoutEffect,
  useRef,
  useState,
} from "react";

import { buildChatRequestCredentials } from "@phoenix/agent/chat/buildAgentChatRequestBody";
import {
  buildMcpAppSrcDoc,
  getMcpAppDocument,
  isOpenableMcpAppLink,
} from "@phoenix/agent/mcp/mcpAppDocument";
import { getMcpAppStyleVariables } from "@phoenix/agent/mcp/mcpAppHostStyles";
import type { McpAppData } from "@phoenix/agent/mcp/mcpAppParts";
import {
  callMcpAppTool,
  readMcpAppResource,
} from "@phoenix/agent/mcp/mcpAppsApi";
import { Alert } from "@phoenix/components";
import { Loading } from "@phoenix/components/core";
import { useAgentContext } from "@phoenix/contexts/AgentContext";
import { useTheme } from "@phoenix/contexts/ThemeContext";

import { ApprovalCard, payloadToApprovalSummaryRows } from "../ApprovalCard";
import { toolPartCSS } from "../ToolPart";

const HOST_INFO = { name: "Phoenix", version: "1.0.0" };

const HOST_CAPABILITIES: McpUiHostCapabilities = {
  openLinks: {},
  serverTools: {},
  serverResources: {},
};

const DEFAULT_FRAME_HEIGHT_PX = 320;
const MIN_FRAME_HEIGHT_PX = 80;
const MAX_FRAME_HEIGHT_PX = 800;

/**
 * No `allow-same-origin`: the page runs in an opaque origin, so it can't read
 * Phoenix's cookies, storage or DOM, and reaches Phoenix only over the bridge.
 * `allow-forms` lets the page handle submit events; the CSP's
 * `form-action 'none'` still stops a form from navigating anywhere.
 */
const IFRAME_SANDBOX = "allow-scripts allow-forms";

const mcpAppFrameCSS = css`
  .mcp-app-frame__iframe {
    display: block;
    width: 100%;
    border: none;
    background-color: transparent;
  }

  .mcp-app-frame__status,
  .mcp-app-frame__approval {
    padding: var(--global-dimension-size-150);
  }

  .mcp-app-frame__approval {
    border-top: 1px solid var(--tool-call-border-color);
  }
`;

type PendingApproval = {
  toolName: string;
  toolArguments: Record<string, unknown>;
  resolve: (isApproved: boolean) => void;
};

function clampFrameHeight(height: number): number {
  return Math.min(
    MAX_FRAME_HEIGHT_PX,
    Math.max(MIN_FRAME_HEIGHT_PX, Math.ceil(height))
  );
}

function buildDeclinedToolResult(toolName: string): CallToolResult {
  return {
    content: [{ type: "text", text: `The user declined to run ${toolName}.` }],
    isError: true,
  };
}

/**
 * Renders the MCP App (SEP-1865) a tool call declared, in a sandboxed iframe
 * next to the call. The page's HTML, resource reads and tool calls are
 * relayed through Phoenix, which holds the MCP server's credentials; the page
 * itself is untrusted and never gets them.
 */
export function McpAppFrame({
  sessionId,
  mcpAppData,
}: {
  sessionId: string;
  mcpAppData: McpAppData;
}) {
  const { theme } = useTheme();
  const agentsConfig = useAgentContext((state) => state.agentsConfig);
  const integrationCredentials = useAgentContext(
    (state) => state.integrationCredentials
  );
  const editPermission = useAgentContext((state) => state.permissions.edits);
  const [srcDoc, setSrcDoc] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [frameHeight, setFrameHeight] = useState(DEFAULT_FRAME_HEIGHT_PX);
  const [pendingApproval, setPendingApproval] =
    useState<PendingApproval | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const bridgeRef = useRef<AppBridge | null>(null);
  const credentials = buildChatRequestCredentials({
    agentsConfig,
    integrationCredentials,
  });
  const { resourceUri, serverId } = mcpAppData;

  const fetchDocument = useEffectEvent(() =>
    readMcpAppResource({
      sessionId,
      serverId,
      uri: resourceUri,
      credentials,
    })
  );

  useEffect(() => {
    let isCancelled = false;
    fetchDocument()
      .then((readResult) => {
        if (isCancelled) {
          return;
        }
        const document = getMcpAppDocument(readResult);
        if (document === null) {
          setLoadError("The app's resource has no HTML page");
          return;
        }
        setSrcDoc(buildMcpAppSrcDoc({ document }));
      })
      .catch((error: unknown) => {
        if (!isCancelled) {
          setLoadError(
            error instanceof Error ? error.message : "Failed to load the app"
          );
        }
      });
    return () => {
      isCancelled = true;
    };
  }, [sessionId, serverId, resourceUri]);

  const requestApproval = ({
    toolName,
    toolArguments,
  }: {
    toolName: string;
    toolArguments: Record<string, unknown>;
  }): Promise<boolean> =>
    new Promise((resolve) => {
      setPendingApproval((previousApproval) => {
        previousApproval?.resolve(false);
        return { toolName, toolArguments, resolve };
      });
    });

  const relayToolCall = useEffectEvent(
    async ({
      toolName,
      toolArguments,
    }: {
      toolName: string;
      toolArguments: Record<string, unknown>;
    }): Promise<CallToolResult> => {
      const callTool = (isApproved: boolean) =>
        callMcpAppTool({
          sessionId,
          serverId,
          name: toolName,
          toolArguments,
          isApproved,
          credentials,
        });
      const response = await callTool(editPermission === "bypass");
      if (response.status === "completed") {
        return response.result as CallToolResult;
      }
      const isApproved = await requestApproval({ toolName, toolArguments });
      if (!isApproved) {
        return buildDeclinedToolResult(toolName);
      }
      const approvedResponse = await callTool(true);
      if (approvedResponse.status !== "completed") {
        throw new Error(`Phoenix did not run ${toolName}`);
      }
      return approvedResponse.result as CallToolResult;
    }
  );

  const relayResourceRead = useEffectEvent(
    async (uri: string): Promise<ReadResourceResult> =>
      (await readMcpAppResource({
        sessionId,
        serverId,
        uri,
        credentials,
      })) as ReadResourceResult
  );

  const sendToolCallToApp = useEffectEvent(async (bridge: AppBridge) => {
    await bridge.sendToolInput({ arguments: mcpAppData.toolInput });
    await bridge.sendToolResult(mcpAppData.result as CallToolResult);
  });

  const getHostStyles = (): McpUiHostStyles | undefined => {
    const container = containerRef.current;
    if (!container) {
      return undefined;
    }
    const computedStyle = getComputedStyle(container);
    return {
      variables: getMcpAppStyleVariables({
        getTokenValue: (token) => computedStyle.getPropertyValue(token),
      }),
    };
  };

  // The bridge replaces its whole context on each update, so every update
  // sends every field.
  const getHostContext = useEffectEvent(
    (): McpUiHostContext => ({
      theme,
      styles: getHostStyles(),
      platform: "web",
      displayMode: "inline",
      availableDisplayModes: ["inline"],
      containerDimensions: { maxHeight: MAX_FRAME_HEIGHT_PX },
    })
  );

  // A layout effect, so the bridge listens before the iframe's page can run
  // and send `ui/initialize`.
  useLayoutEffect(() => {
    const contentWindow = iframeRef.current?.contentWindow;
    if (srcDoc === null || !contentWindow) {
      return undefined;
    }
    const bridge = new AppBridge(null, HOST_INFO, HOST_CAPABILITIES, {
      hostContext: getHostContext(),
    });
    bridge.oninitialized = () => {
      void sendToolCallToApp(bridge);
    };
    bridge.onsizechange = ({ height }) => {
      if (height !== undefined) {
        setFrameHeight(clampFrameHeight(height));
      }
    };
    bridge.oncalltool = ({ name, arguments: toolArguments }) =>
      relayToolCall({ toolName: name, toolArguments: toolArguments ?? {} });
    bridge.onreadresource = ({ uri }) => relayResourceRead(uri);
    bridge.onopenlink = async ({ url }) => {
      if (!isOpenableMcpAppLink(url)) {
        return { isError: true };
      }
      window.open(url, "_blank", "noopener,noreferrer");
      return {};
    };
    bridgeRef.current = bridge;
    bridge
      .connect(new PostMessageTransport(contentWindow, contentWindow))
      .catch(() => {
        setLoadError("Failed to connect to the app");
      });
    return () => {
      bridgeRef.current = null;
      void bridge.close();
    };
  }, [srcDoc]);

  useEffect(() => {
    bridgeRef.current?.setHostContext(getHostContext());
  }, [theme]);

  const resolvePendingApproval = (isApproved: boolean) => {
    pendingApproval?.resolve(isApproved);
    setPendingApproval(null);
  };

  return (
    // The theme class makes this container resolve the current theme's
    // tokens as soon as it renders: the body's class only changes in an
    // effect that runs after this component's, so the styles read for the
    // app would otherwise lag one theme behind.
    <div
      ref={containerRef}
      css={[toolPartCSS, mcpAppFrameCSS]}
      className={`tool-part mcp-app-frame theme--${theme}`}
    >
      {loadError !== null ? (
        <div className="mcp-app-frame__status">
          <Alert variant="danger">{loadError}</Alert>
        </div>
      ) : srcDoc === null ? (
        <div className="mcp-app-frame__status">
          <Loading message="Loading app" size="S" />
        </div>
      ) : (
        <iframe
          ref={iframeRef}
          className="mcp-app-frame__iframe"
          title={`App for ${resourceUri}`}
          sandbox={IFRAME_SANDBOX}
          srcDoc={srcDoc}
          style={{ height: frameHeight }}
          referrerPolicy="no-referrer"
        />
      )}
      {pendingApproval !== null ? (
        <div className="mcp-app-frame__approval">
          <ApprovalCard
            preview={{
              title: `The app wants to run ${pendingApproval.toolName}`,
              body: {
                kind: "summary",
                rows: payloadToApprovalSummaryRows(
                  pendingApproval.toolArguments
                ),
              },
            }}
            onAccept={() => resolvePendingApproval(true)}
            onReject={() => resolvePendingApproval(false)}
          />
        </div>
      ) : null}
    </div>
  );
}
