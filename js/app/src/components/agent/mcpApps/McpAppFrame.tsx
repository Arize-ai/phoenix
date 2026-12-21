import { css } from "@emotion/react";
import type {
  McpUiHostContext,
  McpUiHostStyles,
} from "@modelcontextprotocol/ext-apps/app-bridge";
import { useEffect, useEffectEvent, useRef, useState } from "react";

import {
  buildChatRequestCredentials,
  type ChatRequestCredential,
} from "@phoenix/agent/chat/buildAgentChatRequestBody";
import {
  buildMcpAppSandboxProxySrcDoc,
  MCP_APP_FRAME_SANDBOX,
  type McpAppDocument,
} from "@phoenix/agent/mcp/mcpAppDocument";
import { getMcpAppStyleVariables } from "@phoenix/agent/mcp/mcpAppHostStyles";
import type { McpAppData } from "@phoenix/agent/mcp/mcpAppParts";
import { Alert, Button, Text } from "@phoenix/components";
import { Loading } from "@phoenix/components/core";
import { useAgentContext } from "@phoenix/contexts/AgentContext";
import { useTheme } from "@phoenix/contexts/ThemeContext";
import { useDeferredVisibility } from "@phoenix/hooks/useDeferredVisibility";
import { assertUnreachable } from "@phoenix/typeUtils";

import {
  ApprovalCard,
  payloadToApprovalSummaryRows,
  type ApprovalPreview,
} from "../ApprovalCard";
import { toolPartCSS } from "../ToolPart";
import {
  MAX_FRAME_HEIGHT_PX,
  useMcpAppBridge,
  type McpAppPendingRequest,
} from "./useMcpAppBridge";
import { useMcpAppDocument } from "./useMcpAppDocument";

/**
 * How long a request's card is shown before it takes a click. The app decides
 * when a card appears and how tall its frame is, so without the wait it could
 * put **Accept** under a click the user meant for something else: the second
 * click of a double-click, or a click on the app itself.
 */
export const APPROVAL_ARM_DELAY_MS = 500;

/** How far below the chat's visible area an app starts to load. */
const LOAD_MARGIN = "400px";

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

function getApprovalPreview(request: McpAppPendingRequest): ApprovalPreview {
  switch (request.kind) {
    case "tool-call":
      return {
        title: `The app wants to run ${request.toolName}`,
        body: {
          kind: "summary",
          rows: payloadToApprovalSummaryRows(request.toolArguments),
        },
      };
    case "open-link":
      return {
        title: "The app wants to open a link in a new tab",
        body: { kind: "text", text: request.url },
      };
    default:
      return assertUnreachable(request);
  }
}

/**
 * The card for one request an app made. It takes clicks only once it has
 * been on screen for `APPROVAL_ARM_DELAY_MS`; the caller remounts it, with a
 * new `key`, whenever its request or its place on the page changes.
 */
function PendingRequestCard({
  request,
  onSettle,
}: {
  request: McpAppPendingRequest;
  onSettle: (isAccepted: boolean) => void;
}) {
  const [isArmed, setIsArmed] = useState(false);
  useEffect(() => {
    const timeoutId = setTimeout(() => setIsArmed(true), APPROVAL_ARM_DELAY_MS);
    return () => clearTimeout(timeoutId);
  }, []);
  return (
    <ApprovalCard
      preview={getApprovalPreview(request)}
      onAccept={() => onSettle(true)}
      onReject={() => onSettle(false)}
      isDisabled={!isArmed}
    />
  );
}

/**
 * The app itself: the sandbox proxy's iframe, and under it the request that
 * waits for the user's decision, if any.
 */
function McpAppView({
  sessionId,
  mcpAppData,
  appDocument,
  credentials,
}: {
  sessionId: string;
  mcpAppData: McpAppData;
  appDocument: McpAppDocument;
  credentials: ChatRequestCredential[];
}) {
  const { theme } = useTheme();
  // The frames keep the color scheme the app loaded with: changing it would
  // reload the app and lose its state. A later theme change reaches the app
  // through its host context instead.
  const [colorScheme] = useState(theme);
  const containerRef = useRef<HTMLDivElement>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);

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
  const getHostContext = (): McpUiHostContext => ({
    theme,
    styles: getHostStyles(),
    platform: "web",
    displayMode: "inline",
    availableDisplayModes: ["inline"],
    containerDimensions: { maxHeight: MAX_FRAME_HEIGHT_PX },
  });

  const {
    frameHeight,
    connectionError,
    pendingRequest,
    settlePendingRequest,
    sendHostContext,
  } = useMcpAppBridge({
    iframeRef,
    sessionId,
    mcpAppData,
    appDocument,
    colorScheme,
    credentials,
    getHostContext,
  });

  const sendThemeToApp = useEffectEvent(sendHostContext);
  useEffect(() => {
    sendThemeToApp();
  }, [theme]);

  return (
    // The theme class makes this container resolve the current theme's
    // tokens as soon as it renders: the body's class only changes in an
    // effect that runs after this component's, so the styles read for the
    // app would otherwise lag one theme behind.
    <div ref={containerRef} className={`theme--${theme}`}>
      {connectionError !== null ? (
        <div className="mcp-app-frame__status">
          <Alert variant="danger">{connectionError}</Alert>
        </div>
      ) : (
        <iframe
          ref={iframeRef}
          className="mcp-app-frame__iframe"
          title={`App for ${mcpAppData.resourceUri}`}
          sandbox={MCP_APP_FRAME_SANDBOX}
          srcDoc={buildMcpAppSandboxProxySrcDoc({
            colorScheme,
          })}
          style={{ height: frameHeight, colorScheme }}
          referrerPolicy="no-referrer"
        />
      )}
      {pendingRequest !== null ? (
        <div className="mcp-app-frame__approval">
          <PendingRequestCard
            // The frame's height sets where the card sits, and the app sets
            // the frame's height.
            key={`${pendingRequest.id}:${frameHeight}`}
            request={pendingRequest.request}
            onSettle={settlePendingRequest}
          />
        </div>
      ) : null}
    </div>
  );
}

/** Loads the app's page, and shows the app or why it can't be shown. */
function McpAppLoader({
  sessionId,
  mcpAppData,
}: {
  sessionId: string;
  mcpAppData: McpAppData;
}) {
  const agentsConfig = useAgentContext((state) => state.agentsConfig);
  const integrationCredentials = useAgentContext(
    (state) => state.integrationCredentials
  );
  const credentials = buildChatRequestCredentials({
    agentsConfig,
    integrationCredentials,
  });
  const { state, reload } = useMcpAppDocument({
    sessionId,
    serverId: mcpAppData.serverId,
    resourceUri: mcpAppData.resourceUri,
    credentials,
  });
  switch (state.status) {
    case "loading":
      return (
        <div className="mcp-app-frame__status">
          <Loading message="Loading app" size="S" />
        </div>
      );
    case "unavailable":
      return (
        <div className="mcp-app-frame__status">
          <Text color="text-500" size="S">
            This tool has an app, but its MCP server isn&apos;t connected for
            you.
          </Text>
        </div>
      );
    case "error":
      return (
        <div className="mcp-app-frame__status">
          <Alert
            variant="danger"
            extra={
              <Button size="S" onPress={reload}>
                Retry
              </Button>
            }
          >
            {state.message}
          </Alert>
        </div>
      );
    case "ready":
      return (
        <McpAppView
          sessionId={sessionId}
          mcpAppData={mcpAppData}
          appDocument={state.document}
          credentials={credentials}
        />
      );
    default:
      return assertUnreachable(state);
  }
}

/**
 * Renders the MCP App (SEP-1865) a tool call declared, next to the call. The
 * page is untrusted: it runs in a sandboxed iframe inside a sandbox proxy
 * frame, and its HTML, resource reads and tool calls are relayed through
 * Phoenix, which holds the MCP server's credentials and never hands them
 * over. The app loads once it first scrolls near the visible chat, so a long
 * transcript doesn't load every app at once.
 */
export function McpAppFrame({
  sessionId,
  mcpAppData,
}: {
  sessionId: string;
  mcpAppData: McpAppData;
}) {
  const { ref, hasBeenVisible } = useDeferredVisibility<HTMLDivElement>({
    once: true,
    rootMargin: LOAD_MARGIN,
    scrollMargin: LOAD_MARGIN,
  });
  return (
    <div
      ref={ref}
      css={[toolPartCSS, mcpAppFrameCSS]}
      className="tool-part mcp-app-frame"
    >
      {hasBeenVisible ? (
        <McpAppLoader sessionId={sessionId} mcpAppData={mcpAppData} />
      ) : (
        <div className="mcp-app-frame__status">
          <Loading message="Loading app" size="S" />
        </div>
      )}
    </div>
  );
}
