import { SETTINGS_TABS, type SettingsTabId } from "../settingsTabs";
import type { OverviewCardProps } from "./OverviewCard";
import { OverviewCard } from "./OverviewCard";

/**
 * The overview card of a settings tab, with the tab's own name and icon.
 */
export function SettingsTabOverviewCard({
  tabId,
  ...cardProps
}: { tabId: SettingsTabId } & Pick<
  OverviewCardProps,
  "linkLabel" | "renderSummary"
>) {
  const tab = SETTINGS_TABS.find(({ id }) => id === tabId);
  return (
    <OverviewCard
      name={tab?.label ?? tabId}
      icon={tab?.icon}
      to={`/settings/${tabId}`}
      {...cardProps}
    />
  );
}
