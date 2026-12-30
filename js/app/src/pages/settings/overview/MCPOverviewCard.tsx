import type { OverviewSummary } from "./OverviewCard";
import { OFF_SUMMARY } from "./OverviewCard";
import { SettingsTabOverviewCard } from "./SettingsTabOverviewCard";

const ON_SUMMARY: OverviewSummary = { value: "On", isWord: true };

/**
 * Whether the MCP server is on. It doesn't count connected clients, because
 * the ones that use an API key can't be told apart from other API requests.
 */
export function MCPOverviewCard() {
  const { mcpServerEnabled } = window.Config;
  return (
    <SettingsTabOverviewCard
      tabId="mcp"
      linkLabel={mcpServerEnabled ? "Connect" : "View"}
      renderSummary={(render) =>
        render(mcpServerEnabled ? ON_SUMMARY : OFF_SUMMARY)
      }
    />
  );
}
