import type {
  CallToolResult,
  ReadResourceResult,
} from "@modelcontextprotocol/client";
import {
  AppBridge,
  PostMessageTransport,
  type McpUiHostCapabilities,
  type McpUiHostContext,
  type McpUiOpenLinkResult,
} from "@modelcontextprotocol/ext-apps/app-bridge";
import {
  useEffect,
  useEffectEvent,
  useLayoutEffect,
  useRef,
  useState,
  type RefObject,
} from "react";

import type { ChatRequestCredential } from "@phoenix/agent/chat/buildAgentChatRequestBody";
import {
  buildMcpAppSrcDoc,
  isOpenableMcpAppLink,
  MCP_APP_FRAME_SANDBOX,
  type McpAppColorScheme,
  type McpAppDocument,
} from "@phoenix/agent/mcp/mcpAppDocument";
import type { McpAppData } from "@phoenix/agent/mcp/mcpAppParts";
import {
  callMcpAppTool,
  readMcpAppResource,
} from "@phoenix/agent/mcp/mcpAppsApi";

const HOST_NAME = "Phoenix";

const DEFAULT_FRAME_HEIGHT_PX = 320;
const MIN_FRAME_HEIGHT_PX = 80;
export const MAX_FRAME_HEIGHT_PX = 800;

/**
 * How long a closing frame's app gets to answer `ui/resource-teardown`. The
 * frame is usually gone before the app can answer, so the wait is short.
 */
const TEARDOWN_TIMEOUT_MS = 500;

/**
 * Something an app asked for that waits for the user's decision: a call to a
 * tool that needs approval, or a link to open.
 */
export type McpAppPendingRequest =
  | {
      kind: "tool-call";
      toolName: string;
      toolArguments: Record<string, unknown>;
    }
  | { kind: "open-link"; url: string };

/** The request at the head of the queue, which the user is asked about. */
export type McpAppRequestAwaitingDecision = {
  /** Tells this request from the one asked about before it. */
  id: number;
  request: McpAppPendingRequest;
};

type QueuedRequest = McpAppRequestAwaitingDecision & {
  settle: (isAccepted: boolean) => void;
};

/**
 * How many of an app's requests may wait for the user at once. Past this the
 * app's requests are declined without asking, so a page can't bury the chat
 * in approval cards.
 */
export const MAX_QUEUED_REQUESTS = 5;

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
 * Hosts one MCP App (SEP-1865) in the sandbox proxy frame `iframeRef` points
 * at: gives the proxy the app page, answers the app's requests through
 * Phoenix's relay, and queues the requests that need the user's decision.
 *
 * The app is untrusted, so every call to a tool that needs approval waits for
 * the user, whatever the session's edit permission, and so does every link.
 * @param params.iframeRef - the sandbox proxy's iframe
 * @param params.sessionId - the agent session the app belongs to
 * @param params.mcpAppData - the app's `data-mcp-apps` record
 * @param params.appDocument - the app page and its declared CSP
 * @param params.colorScheme - the color scheme the app's frames are created with
 * @param params.credentials - client-held integration credentials
 * @param params.getHostContext - reads the context the app renders with
 */
export function useMcpAppBridge({
  iframeRef,
  sessionId,
  mcpAppData,
  appDocument,
  colorScheme,
  credentials,
  getHostContext,
}: {
  iframeRef: RefObject<HTMLIFrameElement | null>;
  sessionId: string;
  mcpAppData: McpAppData;
  appDocument: McpAppDocument;
  colorScheme: McpAppColorScheme;
  credentials: ChatRequestCredential[];
  getHostContext: () => McpUiHostContext;
}) {
  const { serverId } = mcpAppData;
  const [frameHeight, setFrameHeight] = useState(DEFAULT_FRAME_HEIGHT_PX);
  const [connectionError, setConnectionError] = useState<string | null>(null);
  // The queue lives in a ref, so unmounting can settle what is still waiting;
  // the state mirrors its head for rendering.
  const queuedRequestsRef = useRef<QueuedRequest[]>([]);
  const nextRequestIdRef = useRef(0);
  const [pendingRequest, setPendingRequest] =
    useState<McpAppRequestAwaitingDecision | null>(null);
  const bridgeRef = useRef<AppBridge | null>(null);

  const requestDecision = (request: McpAppPendingRequest): Promise<boolean> =>
    new Promise((settle) => {
      if (queuedRequestsRef.current.length >= MAX_QUEUED_REQUESTS) {
        settle(false);
        return;
      }
      const id = nextRequestIdRef.current;
      nextRequestIdRef.current = id + 1;
      queuedRequestsRef.current = [
        ...queuedRequestsRef.current,
        { id, request, settle },
      ];
      setPendingRequest(queuedRequestsRef.current[0]);
    });

  const settlePendingRequest = (isAccepted: boolean) => {
    const [queuedRequest, ...remainingRequests] = queuedRequestsRef.current;
    if (queuedRequest === undefined) {
      return;
    }
    queuedRequestsRef.current = remainingRequests;
    setPendingRequest(remainingRequests[0] ?? null);
    if (isAccepted && queuedRequest.request.kind === "open-link") {
      // Opened here, in the click handler, so the browser allows the new tab.
      window.open(queuedRequest.request.url, "_blank", "noopener,noreferrer");
    }
    queuedRequest.settle(isAccepted);
  };

  useEffect(
    () => () => {
      const queuedRequests = queuedRequestsRef.current;
      queuedRequestsRef.current = [];
      for (const queuedRequest of queuedRequests) {
        queuedRequest.settle(false);
      }
    },
    []
  );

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
      const response = await callTool(false);
      if (response.status === "completed") {
        return response.result as CallToolResult;
      }
      const isApproved = await requestDecision({
        kind: "tool-call",
        toolName,
        toolArguments,
      });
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

  const openLink = useEffectEvent(
    async (url: string): Promise<McpUiOpenLinkResult> => {
      if (!isOpenableMcpAppLink(url)) {
        return { isError: true };
      }
      const isAccepted = await requestDecision({ kind: "open-link", url });
      return isAccepted ? {} : { isError: true };
    }
  );

  const sendToolCallToApp = useEffectEvent(async (bridge: AppBridge) => {
    await bridge.sendToolInput({ arguments: mcpAppData.toolInput });
    await bridge.sendToolResult(mcpAppData.result as CallToolResult);
  });

  const readHostContext = useEffectEvent(getHostContext);

  // A layout effect, so the bridge listens before the proxy's script can run
  // and report that it is ready.
  useLayoutEffect(() => {
    const proxyWindow = iframeRef.current?.contentWindow;
    if (!proxyWindow) {
      return undefined;
    }
    const hostCapabilities: McpUiHostCapabilities = {
      openLinks: {},
      serverTools: {},
      serverResources: {},
      sandbox: { csp: appDocument.csp },
    };
    const hostInfo = {
      name: HOST_NAME,
      version: window.Config.platformVersion,
    };
    const bridge = new AppBridge(null, hostInfo, hostCapabilities, {
      hostContext: readHostContext(),
    });
    let isAppInitialized = false;
    bridge.addEventListener("sandboxready", () => {
      void bridge.sendSandboxResourceReady({
        html: buildMcpAppSrcDoc({ document: appDocument, colorScheme }),
        sandbox: MCP_APP_FRAME_SANDBOX,
        csp: appDocument.csp,
      });
    });
    bridge.addEventListener("initialized", () => {
      isAppInitialized = true;
      void sendToolCallToApp(bridge);
    });
    bridge.addEventListener("sizechange", ({ height }) => {
      if (height !== undefined) {
        setFrameHeight(clampFrameHeight(height));
      }
    });
    bridge.oncalltool = ({ name, arguments: toolArguments }) =>
      relayToolCall({ toolName: name, toolArguments: toolArguments ?? {} });
    bridge.onreadresource = ({ uri }) => relayResourceRead(uri);
    bridge.onopenlink = ({ url }) => openLink(url);
    bridgeRef.current = bridge;
    bridge
      .connect(new PostMessageTransport(proxyWindow, proxyWindow))
      .catch(() => {
        setConnectionError("Failed to connect to the app");
      });
    return () => {
      bridgeRef.current = null;
      if (!isAppInitialized) {
        void bridge.close();
        return;
      }
      // The spec has the host tell the app before its frame goes away. The
      // cleanup can't wait, so the app gets the request only when its frame
      // outlives this render.
      bridge
        .teardownResource({}, { timeout: TEARDOWN_TIMEOUT_MS })
        .catch(() => undefined)
        .finally(() => {
          void bridge.close();
        });
    };
  }, [iframeRef, appDocument, colorScheme]);

  const sendHostContext = () => {
    bridgeRef.current?.setHostContext(getHostContext());
  };

  return {
    frameHeight,
    connectionError,
    pendingRequest,
    settlePendingRequest,
    sendHostContext,
  };
}
