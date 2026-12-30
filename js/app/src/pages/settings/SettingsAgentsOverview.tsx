import type { ReactNode } from "react";

import { CircleStack, Icons } from "@phoenix/components";
import { getEditPermissionLabel } from "@phoenix/components/agent/AgentEditPermissionMenu";
import { useViewerCanModify } from "@phoenix/contexts";
import { useAgentContext } from "@phoenix/contexts/AgentContext";
import {
  getEffectiveAttachUserId,
  getEffectiveTraceRecordingSettings,
  GITHUB_PAT_CREDENTIAL_KEY,
} from "@phoenix/store/agentStore";
import { formatInt } from "@phoenix/utils/numberFormatUtils";

import {
  type AssistantTool,
  getChatRetentionSummary,
  getTraceRecordingText,
  listAvailableAssistantTools,
} from "./overview/assistantSummaries";
import type { OverviewSummary } from "./overview/OverviewCard";
import {
  NONE_SUMMARY,
  OFF_SUMMARY,
  OverviewCard,
} from "./overview/OverviewCard";
import { OverviewCardSection } from "./overview/OverviewCardSection";
import {
  isServerAgentRuntimeEnabled,
  SETTINGS_AGENTS_TABS,
  type SettingsAgentsTabId,
  settingsAgentsTabPath,
} from "./SettingsAgentsShared";

const ASSISTANT_TOOL_META: Record<
  AssistantTool,
  { label: string; icon: ReactNode }
> = {
  "web-search": { label: "Web search", icon: <Icons.Globe /> },
  subagents: { label: "Subagents", icon: <Icons.Subagent /> },
  github: { label: "GitHub", icon: <Icons.GitHub /> },
};

function AssistantTabCard({
  tabId,
  icon,
  linkLabel = "Manage",
  summary,
}: {
  tabId: SettingsAgentsTabId;
  icon: ReactNode;
  linkLabel?: "Manage" | "View";
  summary: OverviewSummary;
}) {
  const name =
    SETTINGS_AGENTS_TABS.find((tab) => tab.id === tabId)?.label ?? tabId;
  return (
    <OverviewCard
      name={name}
      icon={icon}
      to={settingsAgentsTabPath(tabId)}
      linkLabel={linkLabel}
      renderSummary={(render) => render(summary)}
    />
  );
}

function ToolsCard() {
  const agentsConfig = useAgentContext((state) => state.agentsConfig);
  const capabilities = useAgentContext((state) => state.capabilities);
  const hasPersonalGitHubToken = useAgentContext((state) =>
    Boolean(state.integrationCredentials[GITHUB_PAT_CREDENTIAL_KEY])
  );
  const tools = listAvailableAssistantTools({
    isWebSearchOn: agentsConfig.webAccessEnabled && capabilities["web.access"],
    isSubagentsOn:
      isServerAgentRuntimeEnabled() && capabilities["subagents.enabled"],
    agentsConfig,
    hasPersonalGitHubToken,
  });
  return (
    <AssistantTabCard
      tabId="tools"
      icon={<Icons.Wrench />}
      summary={
        tools.length === 0
          ? NONE_SUMMARY
          : {
              value: formatInt(tools.length),
              visual: (
                <CircleStack
                  items={tools.map((tool) => ({
                    id: tool,
                    label: ASSISTANT_TOOL_META[tool].label,
                    visual: ASSISTANT_TOOL_META[tool].icon,
                  }))}
                />
              ),
            }
      }
    />
  );
}

function PermissionsCard() {
  const isAssistantEnabled = useAgentContext(
    (state) => state.agentsConfig.assistantEnabled
  );
  const editPermissionMode = useAgentContext(
    (state) => state.permissions.edits
  );
  return (
    <AssistantTabCard
      tabId="permissions"
      icon={<Icons.Shield />}
      summary={
        isAssistantEnabled
          ? {
              value: getEditPermissionLabel(editPermissionMode),
              isWord: true,
              qualifier: "for edits",
            }
          : OFF_SUMMARY
      }
    />
  );
}

function TracingCard() {
  const agentsConfig = useAgentContext((state) => state.agentsConfig);
  const observability = useAgentContext((state) => state.observability);
  const recordingText = getTraceRecordingText({
    recording: getEffectiveTraceRecordingSettings({
      agentsConfig,
      observability,
    }),
    isRemoteCollectorConfigured: Boolean(agentsConfig.collectorEndpoint),
  });
  const isEmailAttached = getEffectiveAttachUserId({
    agentsConfig,
    observability,
  });
  const emailQualifier = isEmailAttached ? "with email" : undefined;
  const summary: OverviewSummary =
    recordingText === "Off"
      ? OFF_SUMMARY
      : { value: recordingText, isWord: true, qualifier: emailQualifier };
  return (
    <AssistantTabCard
      tabId="tracing"
      icon={<Icons.Trace />}
      summary={summary}
    />
  );
}

function ChatsCard() {
  const agentsConfig = useAgentContext((state) => state.agentsConfig);
  const canModify = useViewerCanModify();
  return (
    <AssistantTabCard
      tabId="chats"
      icon={<Icons.Database />}
      linkLabel={canModify ? "Manage" : "View"}
      summary={getChatRetentionSummary(agentsConfig)}
    />
  );
}

/**
 * Overview grid on the General tab: one card per assistant settings tab with
 * that tab's current state, in the same cards as Settings > General.
 */
export function SettingsAgentsOverview() {
  return (
    <OverviewCardSection
      title="Overview"
      numMediumColumns={2}
      cards={[
        { id: "tools", card: <ToolsCard /> },
        { id: "permissions", card: <PermissionsCard /> },
        { id: "tracing", card: <TracingCard /> },
        { id: "chats", card: <ChatsCard /> },
      ]}
    />
  );
}
