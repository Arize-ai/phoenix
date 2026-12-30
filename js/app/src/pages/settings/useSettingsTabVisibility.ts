import { useViewerAccess } from "@phoenix/contexts";

import {
  getSettingsTabVisibility,
  type SettingsTabVisibility,
} from "./settingsTabs";

/**
 * Which settings tabs the current viewer can open.
 */
export function useSettingsTabVisibility(): SettingsTabVisibility {
  return getSettingsTabVisibility({
    viewerAccess: useViewerAccess(),
    isAssistantDisabled: window.Config.agentAssistantDisabled,
  });
}
