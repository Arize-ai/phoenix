import type { ReactNode } from "react";

import { Icons } from "@phoenix/components";
import { PxiGlyphOutline } from "@phoenix/components/agent";
import { McpSVG } from "@phoenix/components/project/IntegrationIcons";
import {
  canViewSandboxes,
  isAdminOrAuthDisabled,
  isAuthenticatedAdmin,
  type ViewerAccess,
} from "@phoenix/utils/viewerPermissionUtils";

// Icons follow the associations established elsewhere in the app (side nav,
// session tabs): Database for datasets, MessagesSquare for prompts, Edit2 for
// annotations, and the PXI glyph for the assistant.
export const SETTINGS_TABS = [
  { id: "general", label: "General", icon: <Icons.Settings /> },
  { id: "data", label: "Usage & Retention", icon: <Icons.HardDrive /> },
  { id: "users", label: "Users", icon: <Icons.Person /> },
  { id: "api-keys", label: "API Keys", icon: <Icons.Key /> },
  { id: "providers", label: "AI Providers", icon: <Icons.Sparkle /> },
  { id: "sandboxes", label: "Sandboxes", icon: <Icons.Console /> },
  { id: "models", label: "Models", icon: <Icons.Cube /> },
  { id: "secrets", label: "Secrets", icon: <Icons.Lock /> },
  { id: "datasets", label: "Datasets", icon: <Icons.Database /> },
  { id: "annotations", label: "Annotations", icon: <Icons.Edit2 /> },
  { id: "prompts", label: "Prompts", icon: <Icons.MessagesSquare /> },
  { id: "agents", label: "Assistant", icon: <PxiGlyphOutline /> },
  { id: "mcp", label: "MCP", icon: <McpSVG /> },
] as const satisfies readonly { id: string; label: string; icon: ReactNode }[];

export type SettingsTabId = (typeof SETTINGS_TABS)[number]["id"];

export function isSettingsTabId(
  value: string | undefined
): value is SettingsTabId {
  return SETTINGS_TABS.some((tab) => tab.id === value);
}

export type SettingsTabVisibility = Record<SettingsTabId, boolean>;

/**
 * Which settings tabs a viewer can open. A route loader can call this before
 * the viewer context exists; components read `useSettingsTabVisibility`.
 * @param params.viewerAccess - the viewer's role and the sign-in requirement
 * @param params.isAssistantDisabled - whether the deployment turns the
 * assistant off
 */
export function getSettingsTabVisibility({
  viewerAccess,
  isAssistantDisabled,
}: {
  viewerAccess: ViewerAccess;
  isAssistantDisabled: boolean;
}): SettingsTabVisibility {
  const isSignedInAdmin = isAuthenticatedAdmin(viewerAccess);
  return {
    general: true,
    data: true,
    users: isSignedInAdmin,
    "api-keys": isSignedInAdmin,
    providers: true,
    sandboxes: canViewSandboxes(viewerAccess),
    models: true,
    secrets: isAdminOrAuthDisabled(viewerAccess),
    datasets: true,
    annotations: true,
    prompts: true,
    agents: !isAssistantDisabled,
    mcp: true,
  };
}
