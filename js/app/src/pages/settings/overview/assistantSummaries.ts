import type { ProviderCredentialStatus } from "@phoenix/components/generative/modelProviderUtils";
import { getProviderCredentialState } from "@phoenix/components/generative/modelSearch";
import type {
  AgentServerConfig,
  AgentTraceRecordingSettings,
} from "@phoenix/store/agentStore";
import { formatInt } from "@phoenix/utils/numberFormatUtils";

export type AssistantTool = "web-search" | "subagents" | "github";

/**
 * Lists the optional tools the assistant can use now. GitHub tools count only
 * when there is a token for them, either the viewer's own or the shared one.
 */
export function listAvailableAssistantTools({
  isWebSearchOn,
  isSubagentsOn,
  agentsConfig,
  hasPersonalGitHubToken,
}: {
  isWebSearchOn: boolean;
  isSubagentsOn: boolean;
  agentsConfig: Pick<
    AgentServerConfig,
    "githubEnabled" | "githubWorkspaceTokenConfigured"
  >;
  hasPersonalGitHubToken: boolean;
}): AssistantTool[] {
  const hasGitHubToken =
    hasPersonalGitHubToken || agentsConfig.githubWorkspaceTokenConfigured;
  const tools: AssistantTool[] = [];
  if (isWebSearchOn) {
    tools.push("web-search");
  }
  if (isSubagentsOn) {
    tools.push("subagents");
  }
  if (agentsConfig.githubEnabled && hasGitHubToken) {
    tools.push("github");
  }
  return tools;
}

/**
 * Says why the assistant can't use its default model's provider, or null when
 * it can. The assistant authenticates with credentials on the server only, so
 * a key saved in this browser doesn't count.
 * @param params.builtInProvider - the model's built-in provider, or undefined
 * when the server doesn't offer it
 * @param params.customProviderId - the model's custom provider, or null when
 * its provider is built in
 * @param params.savedCustomProviderIds - the custom providers that still exist
 */
export function getAssistantModelProblem({
  builtInProvider,
  customProviderId,
  savedCustomProviderIds,
}: {
  builtInProvider: ProviderCredentialStatus | undefined;
  customProviderId: string | null;
  savedCustomProviderIds: readonly string[];
}): "no key" | "unavailable" | null {
  if (customProviderId !== null) {
    return savedCustomProviderIds.includes(customProviderId)
      ? null
      : "unavailable";
  }
  if (!builtInProvider?.dependenciesInstalled) {
    return "unavailable";
  }
  return getProviderCredentialState(builtInProvider) === "no-key"
    ? "no key"
    : null;
}

/**
 * Says where the assistant's traces go. Without a collector nothing is
 * exported, even when the deployment forces tracing on.
 */
export function getTraceRecordingText({
  recording,
  isRemoteCollectorConfigured,
}: {
  recording: AgentTraceRecordingSettings;
  isRemoteCollectorConfigured: boolean;
}): "Off" | "Saved" | "Exported" | "Saved & exported" {
  const isExported =
    recording.exportRemoteTraces && isRemoteCollectorConfigured;
  if (recording.ingestTraces) {
    return isExported ? "Saved & exported" : "Saved";
  }
  return isExported ? "Exported" : "Off";
}

function formatCount({
  count,
  noun,
}: {
  count: number;
  noun: "chat" | "day";
}): string {
  return `${formatInt(count)} ${noun}${count === 1 ? "" : "s"}`;
}

/**
 * Says how long chats are kept, worded like a trace retention rule.
 */
export function getChatRetentionSummary({
  sessionRetentionMaxIdleDays: maxIdleDays,
  sessionRetentionMaxCountPerUser: maxCountPerUser,
}: Pick<
  AgentServerConfig,
  "sessionRetentionMaxIdleDays" | "sessionRetentionMaxCountPerUser"
>): { value: string; qualifier?: string } {
  if (maxIdleDays === null) {
    return maxCountPerUser === null
      ? { value: "Infinite" }
      : {
          value: formatCount({ count: maxCountPerUser, noun: "chat" }),
          qualifier: "per user",
        };
  }
  return {
    value: formatCount({ count: maxIdleDays, noun: "day" }),
    qualifier:
      maxCountPerUser === null
        ? undefined
        : `or ${formatCount({ count: maxCountPerUser, noun: "chat" })} per user`,
  };
}
