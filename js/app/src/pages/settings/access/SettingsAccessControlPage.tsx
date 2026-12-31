import { css } from "@emotion/react";
import { Suspense } from "react";
import type { Key } from "react-aria-components";
import { Outlet, useMatch, useNavigate } from "react-router";

import {
  Flex,
  Heading,
  Tab,
  TabList,
  TabPanel,
  Tabs,
  Text,
} from "@phoenix/components";

import { SettingsCardSkeleton } from "../SettingsCardSkeleton";

const pageCSS = css`
  max-width: 1200px;
`;

const tabPanelCSS = css`
  padding-top: var(--global-dimension-size-200);
`;

const ACCESS_CONTROL_TABS = [
  { id: "users", label: "Users" },
  { id: "groups", label: "Groups" },
  { id: "policies", label: "Policies" },
] as const;

type AccessControlTabId = (typeof ACCESS_CONTROL_TABS)[number]["id"];

function isAccessControlTabId(
  value: string | undefined
): value is AccessControlTabId {
  return ACCESS_CONTROL_TABS.some((tab) => tab.id === value);
}

/**
 * Shell of the access control page: the Users, Groups and Policies tabs, each a
 * nested route under /settings/access.
 */
export function SettingsAccessControlPage() {
  const tabParam = useMatch("/settings/access/:tab/*")?.params.tab;
  const navigate = useNavigate();
  const selectedTab = isAccessControlTabId(tabParam) ? tabParam : "users";
  const onSelectionChange = (key: Key) => {
    if (
      typeof key !== "string" ||
      !isAccessControlTabId(key) ||
      key === selectedTab
    ) {
      return;
    }
    navigate(`/settings/access/${key}`);
  };
  return (
    <div css={pageCSS}>
      <Flex direction="column" gap="size-200">
        <Flex direction="column" gap="size-50">
          <Heading level={2} weight="heavy">
            Access control
          </Heading>
          <Text size="S" color="text-700">
            Who can see and change each project. Policies only add access. If no
            policy matches, the project is hidden.
          </Text>
        </Flex>
        <Tabs selectedKey={selectedTab} onSelectionChange={onSelectionChange}>
          <TabList aria-label="Access control">
            {ACCESS_CONTROL_TABS.map((tab) => (
              <Tab key={tab.id} id={tab.id}>
                {tab.label}
              </Tab>
            ))}
          </TabList>
          <TabPanel id={selectedTab} css={tabPanelCSS}>
            <Suspense fallback={<SettingsCardSkeleton />}>
              <Outlet />
            </Suspense>
          </TabPanel>
        </Tabs>
      </Flex>
    </div>
  );
}
