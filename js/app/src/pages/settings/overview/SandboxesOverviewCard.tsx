import { graphql } from "react-relay";

import { CircleStack } from "@phoenix/components";
import { SandboxProviderIcon } from "@phoenix/components/sandbox/SandboxProviderIcon";
import { useViewerCanManageSandboxes } from "@phoenix/contexts";
import { formatInt } from "@phoenix/utils/numberFormatUtils";

import type { SandboxesOverviewCardQuery } from "./__generated__/SandboxesOverviewCardQuery.graphql";
import { listAvailableSandboxes } from "./availableSandboxes";
import type { RenderOverviewSummary } from "./OverviewCard";
import { NONE_SUMMARY } from "./OverviewCard";
import { SettingsTabOverviewCard } from "./SettingsTabOverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

export const sandboxesOverviewCardGql = graphql`
  query SandboxesOverviewCardQuery {
    sandboxProviders {
      backendType
      enabled
    }
    sandboxBackends {
      backendType
      displayName
      status
    }
  }
`;

type SandboxesOverviewCardProps = {
  queryRef: OverviewQueryRef<SandboxesOverviewCardQuery>;
};

function SandboxesSummary({
  queryRef,
  children,
}: SandboxesOverviewCardProps & {
  children: RenderOverviewSummary;
}) {
  const data = useOverviewQuery<SandboxesOverviewCardQuery>({
    query: sandboxesOverviewCardGql,
    queryRef,
  });
  const availableSandboxes = listAvailableSandboxes({
    providers: data.sandboxProviders,
    backends: data.sandboxBackends,
  });
  if (availableSandboxes.length === 0) {
    return children(NONE_SUMMARY);
  }
  return children({
    value: formatInt(availableSandboxes.length),
    visual: (
      <CircleStack
        items={availableSandboxes.map(({ backendType, displayName }) => ({
          id: backendType,
          label: displayName,
          visual: <SandboxProviderIcon backendType={backendType} />,
        }))}
      />
    ),
  });
}

/**
 * The sandboxes that can run code now.
 */
export function SandboxesOverviewCard({
  queryRef,
}: SandboxesOverviewCardProps) {
  const canManageSandboxes = useViewerCanManageSandboxes();
  return (
    <SettingsTabOverviewCard
      tabId="sandboxes"
      linkLabel={canManageSandboxes ? "Manage" : "View"}
      renderSummary={(render) => (
        <SandboxesSummary queryRef={queryRef}>{render}</SandboxesSummary>
      )}
    />
  );
}
