import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { AgentUIMessage } from "@phoenix/agent/chat/types";
import type { McpAppData } from "@phoenix/agent/mcp/mcpAppParts";

import { AssistantMessage } from "../ChatMessage";

vi.mock("../ToolPart", () => ({
  ToolPart: ({ part }: { part: { toolCallId: string } }) => (
    <div data-testid="tool-part">{part.toolCallId}</div>
  ),
}));

vi.mock("../mcpApps/LazyMcpAppFrame", () => ({
  LazyMcpAppFrame: ({
    sessionId,
    mcpAppData,
  }: {
    sessionId: string;
    mcpAppData: McpAppData;
  }) => (
    <div data-testid="mcp-app-frame">
      {sessionId} {mcpAppData.resourceUri}
    </div>
  ),
}));

const TOOL_CALL_ID = "call-1";
const MCP_APP_DATA: McpAppData = {
  resourceUri: "ui://github/issue-write",
  toolInput: { title: "A bug" },
  result: { content: [] },
  serverId: "github",
};

const MESSAGE_WITH_APP = {
  id: "assistant-1",
  role: "assistant",
  parts: [
    {
      type: "tool-issue_write",
      toolCallId: TOOL_CALL_ID,
      state: "output-available",
      input: MCP_APP_DATA.toolInput,
      output: "created",
    },
    { type: "data-mcp-apps", id: TOOL_CALL_ID, data: MCP_APP_DATA },
  ],
} as unknown as AgentUIMessage;

describe("AssistantMessage", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => {
      root.unmount();
    });
    container.remove();
  });

  function renderMessage({ sessionId }: { sessionId?: string }) {
    act(() => {
      root.render(
        <AssistantMessage
          message={MESSAGE_WITH_APP}
          sessionId={sessionId}
          showActions={false}
        />
      );
    });
  }

  it("renders a tool call's MCP App under the call, for the session it belongs to", () => {
    renderMessage({ sessionId: "session-1" });

    const toolPart = container.querySelector(
      '[data-testid="tool-part"]'
    ) as HTMLElement;
    const appFrame = container.querySelector(
      '[data-testid="mcp-app-frame"]'
    ) as HTMLElement;
    expect(appFrame.textContent).toBe(`session-1 ${MCP_APP_DATA.resourceUri}`);
    expect(toolPart.nextElementSibling).toBe(appFrame);
  });

  it("leaves the app out of a message with no session to relay its requests through", () => {
    renderMessage({});

    expect(container.querySelector('[data-testid="tool-part"]')).not.toBeNull();
    expect(container.querySelector('[data-testid="mcp-app-frame"]')).toBeNull();
  });
});
