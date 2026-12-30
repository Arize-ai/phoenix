import { css } from "@emotion/react";
import { Suspense } from "react";
import type { Key } from "react-aria-components";
import { Collection } from "react-aria-components";
import { Navigate, Outlet, useMatch, useNavigate } from "react-router";

import { Icon, Tab, TabList, TabPanel, Tabs } from "@phoenix/components";
import { useMediaQuery } from "@phoenix/hooks";

import { SettingsCardSkeleton } from "./SettingsCardSkeleton";
import { isSettingsTabId, SETTINGS_TABS } from "./settingsTabs";
import { useSettingsTabVisibility } from "./useSettingsTabVisibility";

/**
 * Below this width the vertical tab rail would squeeze the settings content
 * (tables, cards) too much, so the tabs fall back to a horizontal,
 * scrollable bar above the content.
 */
const VERTICAL_TABS_MEDIA_QUERY = "(min-width: 900px)";

const settingsPageCSS = css`
  overflow: hidden;
  height: 100%;
`;

const tabLabelCSS = css`
  display: inline-flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
`;

const settingsTabListCSS = css`
  &[data-orientation="vertical"] {
    flex: none;
    width: var(--global-dimension-size-2400);
    box-sizing: border-box;
    // The rail scrolls on its own if the tab list ever outgrows the
    // viewport; it never scrolls along with the content.
    overflow-y: auto;
    padding: var(--global-dimension-size-200) var(--global-dimension-size-100);
  }
  &[data-orientation="horizontal"] {
    margin: 0 var(--global-dimension-size-200);
  }
`;

// The panel is the scroll container and stretches to the viewport edge so
// its scrollbar sits at the edge of the screen, not in the middle of the
// page. Padding lives inside the scroll area, and the content is capped and
// left-aligned against the rail.
const settingsTabPanelCSS = css`
  overflow-y: auto;
  padding: var(--global-dimension-size-200) var(--global-dimension-size-300)
    var(--global-dimension-size-300);
  & > * {
    max-width: 1200px;
    // The panel is a flex column; without this, content taller than the
    // viewport flex-shrinks to the panel height and clips itself.
    flex: none;
  }
`;

export function SettingsPage() {
  const navigate = useNavigate();
  const isLargeScreen = useMediaQuery(VERTICAL_TABS_MEDIA_QUERY);
  // Matches nested routes (e.g. /settings/users/:userId) so the tab stays
  // selected while a child route like the user details drawer is open.
  const tab = useMatch("/settings/:tab/*")?.params.tab;
  const onChangeTab = (tab: Key) => {
    if (typeof tab === "string") {
      navigate(`/settings/${tab}`, { replace: true });
    }
  };
  const tabVisibility = useSettingsTabVisibility();
  const tabs = SETTINGS_TABS.filter((tab) => tabVisibility[tab.id]);
  if (!isSettingsTabId(tab) || !tabs.some((item) => item.id === tab)) {
    return <Navigate to="/settings/general" replace />;
  }
  return (
    <main css={settingsPageCSS}>
      <Tabs
        selectedKey={tab}
        onSelectionChange={onChangeTab}
        orientation={isLargeScreen ? "vertical" : "horizontal"}
      >
        <TabList items={tabs} css={settingsTabListCSS} aria-label="Settings">
          {(item) => (
            <Tab id={item.id}>
              <span css={tabLabelCSS}>
                <Icon svg={item.icon} aria-hidden />
                {item.label}
              </span>
            </Tab>
          )}
        </TabList>
        <Collection items={tabs}>
          {(item) => (
            <TabPanel id={item.id} css={settingsTabPanelCSS}>
              <Suspense fallback={<SettingsCardSkeleton />}>
                <Outlet />
              </Suspense>
            </TabPanel>
          )}
        </Collection>
      </Tabs>
    </main>
  );
}
