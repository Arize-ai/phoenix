import type { ReactNode } from "react";

import type { CodingAgentInstallerName } from "@phoenix/components/project/integrationSnippets";
import type { ProgrammingLanguage } from "@phoenix/types/code";
import { assertUnreachable } from "@phoenix/typeUtils";

export type EnvVar = { name: string; value: string };

type BaseIntegrationConfig = {
  githubHref?: string;
};

/**
 * Language config with install packages and implementation code snippets.
 */
type SnippetLanguageConfig = BaseIntegrationConfig & {
  packages: readonly string[];
  getImplementationCode: (params: { projectName: string }) => string;
  docsHref?: string;
  envVars?: readonly EnvVar[];
};

/**
 * Language config that links to external documentation only (no code snippets).
 */
type DocsOnlyIntegrationConfig = BaseIntegrationConfig & {
  docsHref: string;
};

/**
 * Per-language configuration for an onboarding integration.
 * Either provides code snippets (packages + implementation) or links to docs.
 */
export type IntegrationLanguageConfig =
  | SnippetLanguageConfig
  | DocsOnlyIntegrationConfig;

/**
 * Type guard to check if a language config has code snippets.
 */
export function hasSnippets(
  config: IntegrationLanguageConfig
): config is SnippetLanguageConfig {
  return "packages" in config && "getImplementationCode" in config;
}

export type OnboardingTab = ProgrammingLanguage | "Platform";

export type IntegrationCategory =
  | "coding-agents"
  | "agent-frameworks"
  | "model-providers"
  | "gateways";

type BaseOnboardingIntegration = {
  id: string;
  name: string;
  icon: ReactNode;
};

/**
 * An application integration. Each tab key (Python, TypeScript, or Platform)
 * maps to either code snippets or a docs-only configuration.
 */
export type AppOnboardingIntegration = BaseOnboardingIntegration & {
  kind: "app";
  category?: Exclude<IntegrationCategory, "coding-agents">;
  configs: Partial<Record<OnboardingTab, IntegrationLanguageConfig>>;
};

export function getOnboardingTabs(
  integration: AppOnboardingIntegration
): OnboardingTab[] {
  return Object.keys(integration.configs) as OnboardingTab[];
}

/**
 * What to do after the install so the first trace arrives.
 */
type CodingAgentFinishStep = {
  description: ReactNode;
  command?: string;
};

/**
 * A coding agent traced through the coding-harness-tracing installer.
 */
export type CodingAgentOnboardingIntegration = BaseOnboardingIntegration & {
  kind: "coding-agent";
  installerName: CodingAgentInstallerName;
  /**
   * The project the installer sends traces to, named after the coding agent.
   */
  projectName: string;
  /**
   * The coding agent's directory under `tracing/` in coding-harness-tracing.
   */
  docsDirectory: string;
  finishStep: CodingAgentFinishStep;
};

/**
 * An integration that can be selected on the onboarding page.
 */
export type OnboardingIntegration =
  | AppOnboardingIntegration
  | CodingAgentOnboardingIntegration;

function getIntegrationCategory(
  integration: OnboardingIntegration
): IntegrationCategory | undefined {
  switch (integration.kind) {
    case "app":
      return integration.category;
    case "coding-agent":
      return "coding-agents";
    default:
      return assertUnreachable(integration);
  }
}

export function isInIntegrationCategory({
  integration,
  category,
}: {
  integration: OnboardingIntegration;
  category: IntegrationCategory | "all";
}): boolean {
  return category === "all" || getIntegrationCategory(integration) === category;
}

/**
 * Lists the integrations in a category whose name matches the search query.
 * The selected integration stays listed while searching, so its steps below
 * the list keep a selected button.
 */
export function filterOnboardingIntegrations({
  integrations,
  category,
  searchQuery,
  selectedIntegrationId,
}: {
  integrations: readonly OnboardingIntegration[];
  category: IntegrationCategory | "all";
  searchQuery: string;
  selectedIntegrationId: string;
}): OnboardingIntegration[] {
  const query = searchQuery.toLowerCase();
  return integrations.filter((integration) => {
    const isSearchMatch =
      integration.id === selectedIntegrationId ||
      integration.name.toLowerCase().includes(query);
    return isInIntegrationCategory({ integration, category }) && isSearchMatch;
  });
}

/**
 * How many integrations the All list shows before Show more.
 */
export const DEFAULT_COLLAPSED_INTEGRATION_COUNT = 15;

/**
 * Decides what changes when the category filter changes. The selected
 * integration is replaced by the category's first one when the category
 * doesn't hold it, and the All list expands when the selected integration is
 * past the collapsed count, so the selection stays visible.
 * @param params.integrations - every onboarding integration, in display order
 * @param params.selectedIntegration - the integration selected now
 * @param params.nextCategory - the category being switched to
 * @param params.collapsedCount - how many integrations All shows collapsed
 */
export function getCategoryChange({
  integrations,
  selectedIntegration,
  nextCategory,
  collapsedCount = DEFAULT_COLLAPSED_INTEGRATION_COUNT,
}: {
  integrations: readonly OnboardingIntegration[];
  selectedIntegration: OnboardingIntegration;
  nextCategory: IntegrationCategory | "all";
  collapsedCount?: number;
}): {
  integrationToSelect: OnboardingIntegration | null;
  shouldExpand: boolean;
} {
  const selectedIndex = integrations.findIndex(
    (integration) => integration.id === selectedIntegration.id
  );
  const shouldExpand =
    nextCategory === "all" && selectedIndex >= collapsedCount;
  if (
    isInIntegrationCategory({
      integration: selectedIntegration,
      category: nextCategory,
    })
  ) {
    return { integrationToSelect: null, shouldExpand };
  }
  const firstIntegrationInCategory =
    integrations.find((integration) =>
      isInIntegrationCategory({ integration, category: nextCategory })
    ) ?? null;
  return { integrationToSelect: firstIntegrationInCategory, shouldExpand };
}

/**
 * The project an integration's traces go to. A coding agent with a start
 * command sends to the onboarded project through `PHOENIX_PROJECT`; one
 * without keeps the project the installer saved for it.
 * @param params.integration - the selected integration
 * @param params.projectName - the project being onboarded
 */
export function getTracesProjectName({
  integration,
  projectName,
}: {
  integration: OnboardingIntegration;
  projectName: string;
}): string {
  switch (integration.kind) {
    case "app":
      return projectName;
    case "coding-agent":
      return integration.finishStep.command != null
        ? projectName
        : integration.projectName;
    default:
      return assertUnreachable(integration);
  }
}

/**
 * The path that opens a project by name, as the project redirect route
 * resolves it.
 */
export function getProjectRedirectPath(projectName: string): string {
  return `/redirects/projects/${encodeURIComponent(projectName)}`;
}
