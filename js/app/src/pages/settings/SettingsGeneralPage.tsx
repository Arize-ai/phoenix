import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { useLoaderData } from "react-router";
import invariant from "tiny-invariant";

import { Card, CopyField, CopyInput, Label, Text } from "@phoenix/components";
import { PlatformVersionStatus } from "@phoenix/components/nav";
import { BASE_URL, VERSION } from "@phoenix/config";
import { useViewerAccess } from "@phoenix/contexts/ViewerContext";
import { canViewUsage } from "@phoenix/utils/viewerPermissionUtils";

import { AIProvidersOverviewCard } from "./overview/AIProvidersOverviewCard";
import { APIKeysOverviewCard } from "./overview/APIKeysOverviewCard";
import { AssistantOverviewCard } from "./overview/AssistantOverviewCard";
import { DatabaseOverviewCard } from "./overview/DatabaseOverviewCard";
import { DefaultRetentionOverviewCard } from "./overview/DefaultRetentionOverviewCard";
import { MCPOverviewCard } from "./overview/MCPOverviewCard";
import { OverviewCardSection } from "./overview/OverviewCardSection";
import { SandboxesOverviewCard } from "./overview/SandboxesOverviewCard";
import { SpansOverviewCard } from "./overview/SpansOverviewCard";
import { UsersOverviewCard } from "./overview/UsersOverviewCard";
import type { settingsGeneralPageLoaderType } from "./settingsGeneralPageLoader";
import { GENERAL_USAGE_NUM_DAYS } from "./settingsGeneralPageLoader";
import { SETTINGS_TABS, type SettingsTabId } from "./settingsTabs";
import { useSettingsTabVisibility } from "./useSettingsTabVisibility";

const pageCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
  width: 100%;
`;

const platformFormCSS = css`
  display: grid;
  // The columns can shrink below the width of their content, which keeps a
  // long hostname from widening the card past the viewport.
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: var(--global-dimension-size-200);
  padding: var(--global-dimension-size-200);

  @media (max-width: 700px) {
    grid-template-columns: minmax(0, 1fr);
  }

  .platform-form__status {
    grid-column: 1 / -1;
  }

  .platform-form__status:empty {
    display: none;
  }
`;

export function SettingsGeneralPage() {
  const loaderData = useLoaderData<settingsGeneralPageLoaderType>();
  invariant(loaderData, "loaderData is required");
  const { queryRefs, startTime } = loaderData;
  const viewerAccess = useViewerAccess();
  const tabVisibility = useSettingsTabVisibility();
  const configurationCards: Partial<Record<SettingsTabId, ReactNode>> = {
    users: <UsersOverviewCard queryRef={queryRefs.users} />,
    "api-keys": <APIKeysOverviewCard queryRef={queryRefs.apiKeys} />,
    providers: <AIProvidersOverviewCard queryRef={queryRefs.providers} />,
    sandboxes: <SandboxesOverviewCard queryRef={queryRefs.sandboxes} />,
    agents: <AssistantOverviewCard queryRef={queryRefs.assistant} />,
    mcp: <MCPOverviewCard />,
  };
  return (
    <div css={pageCSS}>
      <Card title="Platform">
        <form css={platformFormCSS}>
          <CopyField value={BASE_URL}>
            <Label>Hostname</Label>
            <CopyInput />
            <Text slot="description">Connect to Phoenix over HTTP</Text>
          </CopyField>
          <CopyField value={VERSION}>
            <Label>Platform Version</Label>
            <CopyInput />
            <Text slot="description">The version of the Phoenix server</Text>
          </CopyField>
          <div className="platform-form__status">
            <PlatformVersionStatus />
          </div>
        </form>
      </Card>
      {canViewUsage(viewerAccess) ? (
        <OverviewCardSection
          title="Usage"
          numMediumColumns={3}
          cards={[
            {
              id: "database",
              card: <DatabaseOverviewCard queryRef={queryRefs.database} />,
            },
            {
              id: "spans",
              card: (
                <SpansOverviewCard
                  queryRef={queryRefs.spans}
                  numDays={GENERAL_USAGE_NUM_DAYS}
                  startTime={startTime}
                />
              ),
            },
            {
              id: "default-retention",
              card: (
                <DefaultRetentionOverviewCard
                  queryRef={queryRefs.defaultRetention}
                />
              ),
            },
          ]}
        />
      ) : null}
      <OverviewCardSection
        title="Configuration"
        numMediumColumns={2}
        // The cards follow the order of the tabs.
        cards={SETTINGS_TABS.flatMap(({ id }) => {
          const card = configurationCards[id];
          return card && tabVisibility[id] ? [{ id, card }] : [];
        })}
      />
    </div>
  );
}
