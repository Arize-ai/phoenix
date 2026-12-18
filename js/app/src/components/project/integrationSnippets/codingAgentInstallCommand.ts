import { assertUnreachable } from "@phoenix/typeUtils";

const INSTALLER_BASE_URL =
  "https://raw.githubusercontent.com/Arize-ai/coding-harness-tracing/main";

/**
 * The names the coding-harness-tracing installer accepts for each coding agent.
 */
export type CodingAgentInstallerName =
  | "claude"
  | "codex"
  | "cursor"
  | "copilot"
  | "gemini"
  | "antigravity"
  | "kiro"
  | "opencode"
  | "devin"
  | "omp";

export type OperatingSystem = "macos-linux" | "windows";

/**
 * Which content the installed hooks record on each span. Each flag sets one
 * `ARIZE_LOG_*` variable.
 */
export type ContentCapture = {
  /** Sets `ARIZE_LOG_PROMPTS`. */
  shouldLogPrompts: boolean;
  /** Sets `ARIZE_LOG_TOOL_DETAILS`: the inputs of each tool call. */
  shouldLogToolDetails: boolean;
  /** Sets `ARIZE_LOG_TOOL_CONTENT`: the outputs of each tool call. */
  shouldLogToolContent: boolean;
};

function getInstallerEnvVars({
  endpoint,
  apiKey,
  contentCapture,
}: {
  endpoint: string;
  apiKey: string | null;
  contentCapture: ContentCapture;
}): [name: string, value: string][] {
  const apiKeyEnvVars: [string, string][] =
    apiKey != null ? [["PHOENIX_API_KEY", apiKey]] : [];
  return [
    ["ARIZE_BACKEND", "phoenix"],
    ["PHOENIX_ENDPOINT", endpoint],
    ...apiKeyEnvVars,
    ["ARIZE_LOG_PROMPTS", String(contentCapture.shouldLogPrompts)],
    ["ARIZE_LOG_TOOL_DETAILS", String(contentCapture.shouldLogToolDetails)],
    ["ARIZE_LOG_TOOL_CONTENT", String(contentCapture.shouldLogToolContent)],
  ];
}

/**
 * Builds the command that installs coding agent tracing with the
 * coding-harness-tracing installer, without prompts.
 * @param params.operatingSystem - the shell the command is for
 * @param params.installerName - the coding agent, as the installer names it
 * @param params.endpoint - the Phoenix base URL the traces are sent to
 * @param params.apiKey - the Phoenix API key, or null when none is needed
 * @param params.contentCapture - which content the hooks record
 */
export function getCodingAgentInstallCommand({
  operatingSystem,
  installerName,
  endpoint,
  apiKey,
  contentCapture,
}: {
  operatingSystem: OperatingSystem;
  installerName: CodingAgentInstallerName;
  endpoint: string;
  apiKey: string | null;
  contentCapture: ContentCapture;
}): string {
  const envVars = getInstallerEnvVars({ endpoint, apiKey, contentCapture });
  switch (operatingSystem) {
    case "macos-linux":
      return [
        `curl -sSL ${INSTALLER_BASE_URL}/install.sh | \\`,
        ...envVars.map(([name, value]) => `  ${name}='${value}' \\`),
        `  bash -s -- ${installerName} --non-interactive`,
      ].join("\n");
    case "windows":
      return [
        ...envVars.map(([name, value]) => `$env:${name} = "${value}"`),
        `iwr -useb ${INSTALLER_BASE_URL}/install.bat -OutFile $env:TEMP\\install.bat`,
        `& $env:TEMP\\install.bat ${installerName} --non-interactive`,
      ].join("\n");
    default:
      return assertUnreachable(operatingSystem);
  }
}
