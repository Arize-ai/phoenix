import { describe, expect, it } from "vitest";

import {
  filterOnboardingIntegrations,
  getCategoryChange,
  getTracesProjectName,
  type OnboardingIntegration,
} from "../integrationDefinitions";

const TRACE_YOUR_APP: OnboardingIntegration = {
  kind: "app",
  id: "phoenix-otel",
  name: "Trace your app",
  icon: null,
  configs: {},
};

const CLAUDE_CODE: OnboardingIntegration = {
  kind: "coding-agent",
  id: "claude-code",
  name: "Claude Code",
  icon: null,
  installerName: "claude",
  projectName: "claude-code",
  docsDirectory: "claude_code",
  finishStep: { description: "Start a session." },
};

const LANGCHAIN: OnboardingIntegration = {
  kind: "app",
  id: "langchain",
  category: "agent-frameworks",
  name: "LangChain",
  icon: null,
  configs: {},
};

const LANGGRAPH: OnboardingIntegration = {
  kind: "app",
  id: "langgraph",
  category: "agent-frameworks",
  name: "LangGraph",
  icon: null,
  configs: {},
};

const INTEGRATIONS = [TRACE_YOUR_APP, CLAUDE_CODE, LANGCHAIN, LANGGRAPH];

function listFilteredIds({
  category,
  searchQuery,
  selectedIntegrationId,
}: {
  category: Parameters<typeof filterOnboardingIntegrations>[0]["category"];
  searchQuery: string;
  selectedIntegrationId: string;
}): string[] {
  return filterOnboardingIntegrations({
    integrations: INTEGRATIONS,
    category,
    searchQuery,
    selectedIntegrationId,
  }).map((integration) => integration.id);
}

describe("filterOnboardingIntegrations", () => {
  it("lists every integration, with or without a category, under all", () => {
    expect(
      listFilteredIds({
        category: "all",
        searchQuery: "",
        selectedIntegrationId: "phoenix-otel",
      })
    ).toEqual(["phoenix-otel", "claude-code", "langchain", "langgraph"]);
  });

  it("lists only the integrations in the selected category", () => {
    expect(
      listFilteredIds({
        category: "coding-agents",
        searchQuery: "",
        selectedIntegrationId: "claude-code",
      })
    ).toEqual(["claude-code"]);
    expect(
      listFilteredIds({
        category: "agent-frameworks",
        searchQuery: "",
        selectedIntegrationId: "langchain",
      })
    ).toEqual(["langchain", "langgraph"]);
  });

  it("narrows the selected category by search, keeping the selected integration", () => {
    expect(
      listFilteredIds({
        category: "agent-frameworks",
        searchQuery: "GRAPH",
        selectedIntegrationId: "langchain",
      })
    ).toEqual(["langchain", "langgraph"]);
    expect(
      listFilteredIds({
        category: "agent-frameworks",
        searchQuery: "graph",
        selectedIntegrationId: "phoenix-otel",
      })
    ).toEqual(["langgraph"]);
  });
});

describe("getCategoryChange", () => {
  it("keeps the selection when the category holds it", () => {
    expect(
      getCategoryChange({
        integrations: INTEGRATIONS,
        selectedIntegration: LANGGRAPH,
        nextCategory: "agent-frameworks",
      })
    ).toEqual({ integrationToSelect: null, shouldExpand: false });
  });

  it("selects the category's first integration when the category doesn't hold the selection", () => {
    expect(
      getCategoryChange({
        integrations: INTEGRATIONS,
        selectedIntegration: TRACE_YOUR_APP,
        nextCategory: "coding-agents",
      })
    ).toEqual({ integrationToSelect: CLAUDE_CODE, shouldExpand: false });
  });

  it("expands All only when the selection is past the collapsed count", () => {
    expect(
      getCategoryChange({
        integrations: INTEGRATIONS,
        selectedIntegration: LANGGRAPH,
        nextCategory: "all",
        collapsedCount: 3,
      })
    ).toEqual({ integrationToSelect: null, shouldExpand: true });
    expect(
      getCategoryChange({
        integrations: INTEGRATIONS,
        selectedIntegration: LANGCHAIN,
        nextCategory: "all",
        collapsedCount: 3,
      })
    ).toEqual({ integrationToSelect: null, shouldExpand: false });
  });
});

describe("getTracesProjectName", () => {
  it("sends app integrations to the onboarded project", () => {
    expect(
      getTracesProjectName({ integration: LANGCHAIN, projectName: "default" })
    ).toBe("default");
  });

  it("sends a coding agent with a start command to the onboarded project", () => {
    expect(
      getTracesProjectName({
        integration: {
          ...CLAUDE_CODE,
          finishStep: { description: "Start a session.", command: "claude" },
        },
        projectName: "default",
      })
    ).toBe("default");
  });

  it("keeps a coding agent without a start command on its own project", () => {
    expect(
      getTracesProjectName({ integration: CLAUDE_CODE, projectName: "default" })
    ).toBe("claude-code");
  });
});
