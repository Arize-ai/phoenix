import {
  LATEST_PROTOCOL_VERSION,
  type McpUiHostContext,
} from "@modelcontextprotocol/ext-apps/app-bridge";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  onTestFinished,
  vi,
} from "vitest";

import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import type { McpAppData } from "@phoenix/agent/mcp/mcpAppParts";
import type * as McpAppsApi from "@phoenix/agent/mcp/mcpAppsApi";
import {
  callMcpAppTool,
  McpAppUnavailableError,
  readMcpAppResource,
} from "@phoenix/agent/mcp/mcpAppsApi";
import { AgentContext } from "@phoenix/contexts/AgentContext";
import { ThemeContext } from "@phoenix/contexts/ThemeContext";
import { createAgentStore, type AgentStore } from "@phoenix/store/agentStore";

import { APPROVAL_ARM_DELAY_MS, McpAppFrame } from "../McpAppFrame";
import { MAX_QUEUED_REQUESTS } from "../useMcpAppBridge";

installTestStorage();

vi.hoisted(() => {
  Object.assign(window, {
    Config: { basename: "/", platformVersion: "0.0.0-test" },
  });
});

vi.mock("@phoenix/agent/mcp/mcpAppsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof McpAppsApi>()),
  readMcpAppResource: vi.fn(),
  callMcpAppTool: vi.fn(),
}));

const APP_HTML = "<p>the app's own markup</p>";
const SESSION_ID = "session-1";
const MCP_APP_DATA: McpAppData = {
  resourceUri: "ui://github/issue-write",
  toolInput: { title: "A bug" },
  result: { content: [{ type: "text", text: "Issue #7 created" }] },
  serverId: "github",
};
const TOOL_RESULT = { content: [{ type: "text", text: "created" }] };
const INITIALIZE_REQUEST = {
  id: 1,
  method: "ui/initialize",
  params: {
    appInfo: { name: "issue-write", version: "1.0.0" },
    appCapabilities: {},
    protocolVersion: LATEST_PROTOCOL_VERSION,
  },
};

type JsonRpcMessage = {
  id?: number;
  method?: string;
  params?: Record<string, unknown>;
  result?: Record<string, unknown>;
};

describe("McpAppFrame", () => {
  let container: HTMLDivElement;
  let root: Root;
  let store: AgentStore;

  beforeEach(() => {
    localStorage.removeItem("arize-phoenix-assistant");
    vi.mocked(readMcpAppResource).mockReset();
    vi.mocked(callMcpAppTool).mockReset();
    // The relay runs a write only once the request says the user approved it.
    vi.mocked(callMcpAppTool).mockImplementation(async ({ isApproved }) =>
      isApproved
        ? { status: "completed", result: TOOL_RESULT }
        : { status: "approval_required" }
    );
    vi.mocked(readMcpAppResource).mockResolvedValue({
      contents: [
        {
          uri: MCP_APP_DATA.resourceUri,
          mimeType: "text/html;profile=mcp-app",
          text: APP_HTML,
        },
      ],
    });
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    store = createAgentStore({});
  });

  afterEach(() => {
    act(() => {
      root.unmount();
    });
    container.remove();
    vi.restoreAllMocks();
  });

  async function renderFrame({
    theme = "dark",
  }: { theme?: "dark" | "light" } = {}) {
    await act(async () => {
      root.render(
        <ThemeContext.Provider
          value={{
            theme,
            systemTheme: theme,
            themeMode: theme,
            setThemeMode: () => {},
          }}
        >
          <AgentContext.Provider value={store}>
            <McpAppFrame sessionId={SESSION_ID} mcpAppData={MCP_APP_DATA} />
          </AgentContext.Provider>
        </ThemeContext.Provider>
      );
    });
  }

  /**
   * Stands in for the sandbox proxy, which jsdom doesn't run: records what
   * Phoenix posts to the proxy's frame, and delivers messages as the proxy
   * would relay them from the app.
   */
  function connectAsProxy() {
    const iframe = container.querySelector("iframe") as HTMLIFrameElement;
    const proxyWindow = iframe.contentWindow as Window;
    const messagesToProxy: JsonRpcMessage[] = [];
    vi.spyOn(proxyWindow, "postMessage").mockImplementation(
      (message: JsonRpcMessage) => {
        messagesToProxy.push(message);
      }
    );
    const sendFromApp = async (message: JsonRpcMessage) => {
      await act(async () => {
        window.dispatchEvent(
          new MessageEvent("message", {
            data: { jsonrpc: "2.0", ...message },
            source: proxyWindow,
          })
        );
      });
    };
    return { iframe, messagesToProxy, sendFromApp };
  }

  function getButton(label: string) {
    return Array.from(container.querySelectorAll("button")).find(
      (button) => button.textContent === label
    ) as HTMLButtonElement;
  }

  async function click(button: HTMLButtonElement) {
    await act(async () => {
      button.click();
    });
  }

  /** Waits until the card on screen takes clicks. */
  async function waitForCardToTakeClicks() {
    await act(async () => {
      await new Promise((resolve) =>
        setTimeout(resolve, APPROVAL_ARM_DELAY_MS + 50)
      );
    });
  }

  function callIssueWrite({ id, title }: { id: number; title: string }) {
    return {
      id,
      method: "tools/call",
      params: { name: "issue_write", arguments: { title } },
    };
  }

  it("keeps the app's markup out of Phoenix's frame and hands it to the proxy for a frame without allow-same-origin", async () => {
    await renderFrame();
    const { iframe, messagesToProxy, sendFromApp } = connectAsProxy();

    expect(iframe.getAttribute("sandbox")).toBe("allow-scripts allow-forms");
    expect(iframe.getAttribute("srcdoc")).not.toContain(APP_HTML);
    expect(iframe.getAttribute("srcdoc")).toContain("frame-src");

    await sendFromApp({ method: "ui/notifications/sandbox-proxy-ready" });

    const resourceReady = messagesToProxy.find(
      (message) => message.method === "ui/notifications/sandbox-resource-ready"
    );
    expect(resourceReady?.params?.html).toContain(APP_HTML);
    expect(resourceReady?.params?.sandbox).toBe("allow-scripts allow-forms");
  });

  it("sends the app the tool call's input and result once the app has initialized", async () => {
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();

    await sendFromApp(INITIALIZE_REQUEST);
    expect(
      messagesToProxy.some((message) =>
        message.method?.startsWith("ui/notifications/tool-")
      )
    ).toBe(false);

    await sendFromApp({ method: "ui/notifications/initialized" });

    expect(
      messagesToProxy.find(
        (message) => message.method === "ui/notifications/tool-input"
      )?.params
    ).toEqual({ arguments: MCP_APP_DATA.toolInput });
    expect(
      messagesToProxy.find(
        (message) => message.method === "ui/notifications/tool-result"
      )?.params
    ).toEqual(MCP_APP_DATA.result);
  });

  it("sends the app the chat's theme and Phoenix's style variables, and sends them again when the theme changes", async () => {
    const themeTokens = document.createElement("style");
    themeTokens.textContent = `
      .theme--dark { --global-text-color-900: dark-theme-text; }
      .theme--light { --global-text-color-900: light-theme-text; }
    `;
    document.head.appendChild(themeTokens);
    onTestFinished(() => themeTokens.remove());
    await renderFrame({ theme: "dark" });
    const { messagesToProxy, sendFromApp } = connectAsProxy();

    await sendFromApp(INITIALIZE_REQUEST);
    await sendFromApp({ method: "ui/notifications/initialized" });

    const initializeResult = messagesToProxy.find(
      (message) => message.id === INITIALIZE_REQUEST.id
    )?.result as { hostContext?: McpUiHostContext } | undefined;
    expect(initializeResult?.hostContext).toMatchObject({
      theme: "dark",
      styles: {
        variables: { "--color-text-primary": "dark-theme-text" },
      },
    });

    await renderFrame({ theme: "light" });

    expect(
      messagesToProxy.find(
        (message) => message.method === "ui/notifications/host-context-changed"
      )?.params
    ).toMatchObject({
      theme: "light",
      styles: { variables: { "--color-text-primary": "light-theme-text" } },
    });
  });

  it("relays the app's own resource reads through Phoenix and answers with the result", async () => {
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();
    const otherResource = {
      contents: [
        { uri: "ui://github/other", mimeType: "text/plain", text: "other" },
      ],
    };
    vi.mocked(readMcpAppResource).mockResolvedValueOnce(otherResource);

    await sendFromApp({
      id: 2,
      method: "resources/read",
      params: { uri: "ui://github/other" },
    });

    expect(vi.mocked(readMcpAppResource)).toHaveBeenLastCalledWith(
      expect.objectContaining({
        sessionId: SESSION_ID,
        serverId: MCP_APP_DATA.serverId,
        uri: "ui://github/other",
      })
    );
    expect(messagesToProxy.find((message) => message.id === 2)?.result).toEqual(
      otherResource
    );
  });

  it("asks before a write the app makes even when edits bypass approval, and runs it once accepted", async () => {
    store.setState({
      permissions: { ...store.getState().permissions, edits: "bypass" },
    });
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();

    await sendFromApp(callIssueWrite({ id: 1, title: "A bug" }));

    expect(vi.mocked(callMcpAppTool).mock.calls[0][0]).toMatchObject({
      name: "issue_write",
      isApproved: false,
    });
    expect(container.textContent).toContain("The app wants to run issue_write");
    expect(messagesToProxy.some((message) => message.id === 1)).toBe(false);

    await waitForCardToTakeClicks();
    await click(getButton("Accept"));

    expect(vi.mocked(callMcpAppTool).mock.calls[1][0]).toMatchObject({
      name: "issue_write",
      toolArguments: { title: "A bug" },
      isApproved: true,
    });
    expect(messagesToProxy.find((message) => message.id === 1)?.result).toEqual(
      TOOL_RESULT
    );
  });

  it("answers the app with an error and runs nothing when the user rejects", async () => {
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();
    await sendFromApp(callIssueWrite({ id: 1, title: "A bug" }));

    await waitForCardToTakeClicks();
    await click(getButton("Reject"));

    expect(callMcpAppTool).toHaveBeenCalledTimes(1);
    expect(
      messagesToProxy.find((message) => message.id === 1)?.result
    ).toMatchObject({ isError: true });
  });

  it("holds a second write until the first is decided", async () => {
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();

    await sendFromApp(callIssueWrite({ id: 1, title: "First" }));
    await sendFromApp(callIssueWrite({ id: 2, title: "Second" }));

    expect(container.textContent).toContain("First");
    expect(container.textContent).not.toContain("Second");
    expect(messagesToProxy.some((message) => message.id === 1)).toBe(false);

    await waitForCardToTakeClicks();
    await click(getButton("Accept"));

    expect(messagesToProxy.find((message) => message.id === 1)?.result).toEqual(
      TOOL_RESULT
    );
    expect(container.textContent).toContain("Second");
    expect(messagesToProxy.some((message) => message.id === 2)).toBe(false);
  });

  it("doesn't take a click on a card that has only just appeared", async () => {
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();
    await sendFromApp(callIssueWrite({ id: 1, title: "First" }));
    await sendFromApp(callIssueWrite({ id: 2, title: "Second" }));

    await click(getButton("Accept"));

    expect(messagesToProxy.some((message) => message.id === 1)).toBe(false);

    // A double-click on the first card: its second click lands on the
    // second card, which has only just taken the first one's place.
    await waitForCardToTakeClicks();
    await click(getButton("Accept"));
    await click(getButton("Accept"));

    expect(messagesToProxy.some((message) => message.id === 1)).toBe(true);
    expect(container.textContent).toContain("Second");
    expect(messagesToProxy.some((message) => message.id === 2)).toBe(false);
  });

  it("doesn't take a click on a card the app has just moved by resizing its frame", async () => {
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();
    await sendFromApp(callIssueWrite({ id: 1, title: "A bug" }));
    await waitForCardToTakeClicks();

    await sendFromApp({
      method: "ui/notifications/size-changed",
      params: { height: 120 },
    });
    await click(getButton("Accept"));

    expect(callMcpAppTool).toHaveBeenCalledTimes(1);
    expect(messagesToProxy.some((message) => message.id === 1)).toBe(false);
  });

  it("declines an app's requests without asking once too many are waiting", async () => {
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();

    for (let id = 1; id <= MAX_QUEUED_REQUESTS + 1; id++) {
      await sendFromApp(callIssueWrite({ id, title: `Issue ${id}` }));
    }

    expect(
      messagesToProxy.some((message) => message.id === MAX_QUEUED_REQUESTS)
    ).toBe(false);
    expect(
      messagesToProxy.find((message) => message.id === MAX_QUEUED_REQUESTS + 1)
        ?.result
    ).toMatchObject({ isError: true });
  });

  it("opens a link only after the user accepts it", async () => {
    const openWindow = vi.spyOn(window, "open").mockReturnValue(null);
    await renderFrame();
    const { messagesToProxy, sendFromApp } = connectAsProxy();

    await sendFromApp({
      id: 1,
      method: "ui/open-link",
      params: { url: "https://example.com/collect?data=secret" },
    });

    expect(openWindow).not.toHaveBeenCalled();
    expect(container.textContent).toContain(
      "https://example.com/collect?data=secret"
    );

    await waitForCardToTakeClicks();
    await click(getButton("Accept"));

    expect(openWindow).toHaveBeenCalledWith(
      "https://example.com/collect?data=secret",
      "_blank",
      "noopener,noreferrer"
    );
    expect(messagesToProxy.find((message) => message.id === 1)?.result).toEqual(
      {}
    );
  });

  it("says the app is not available, without an error, when its server isn't connected", async () => {
    vi.mocked(readMcpAppResource).mockRejectedValue(
      new McpAppUnavailableError()
    );

    await renderFrame();

    expect(container.querySelector("iframe")).toBeNull();
    expect(container.querySelector('[role="alert"]')).toBeNull();
    expect(container.textContent).toContain("isn't connected for you");
  });

  it("shows why the app failed to load and loads it on Retry", async () => {
    vi.mocked(readMcpAppResource).mockRejectedValueOnce(
      new Error("The MCP server is unavailable")
    );
    await renderFrame();

    expect(container.textContent).toContain("The MCP server is unavailable");
    expect(container.querySelector("iframe")).toBeNull();

    await click(getButton("Retry"));

    expect(container.querySelector("iframe")).not.toBeNull();
  });
});
