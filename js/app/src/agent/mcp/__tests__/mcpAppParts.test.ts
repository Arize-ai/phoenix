import { describe, expect, it } from "vitest";

import type { AgentUIMessagePart } from "@phoenix/agent/chat/types";

import { getMcpAppDataByToolCallId } from "../mcpAppParts";

const APP_DATA = {
  resourceUri: "ui://github/issue-write",
  toolInput: { owner: "Arize-ai" },
  result: { content: [] },
};

describe("getMcpAppDataByToolCallId", () => {
  it("indexes app records by tool call and skips records without a server", () => {
    const parts: AgentUIMessagePart[] = [
      { type: "text", text: "Here are the issues." },
      {
        type: "data-mcp-apps",
        id: "call-1",
        data: { ...APP_DATA, serverId: "github" },
      },
      { type: "data-mcp-apps", id: "call-2", data: APP_DATA },
      { type: "data-mcp-apps", data: { ...APP_DATA, serverId: "github" } },
    ];

    const mcpAppDataByToolCallId = getMcpAppDataByToolCallId(parts);

    expect([...mcpAppDataByToolCallId.entries()]).toEqual([
      ["call-1", { ...APP_DATA, serverId: "github" }],
    ]);
  });
});
