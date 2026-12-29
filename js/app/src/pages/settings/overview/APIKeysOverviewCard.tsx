import { graphql } from "react-relay";

import { formatInt } from "@phoenix/utils/numberFormatUtils";

import type { APIKeysOverviewCardQuery } from "./__generated__/APIKeysOverviewCardQuery.graphql";
import type { RenderOverviewSummary } from "./OverviewCard";
import { SettingsTabOverviewCard } from "./SettingsTabOverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

export const apiKeysOverviewCardGql = graphql`
  query APIKeysOverviewCardQuery {
    systemApiKeys {
      id
    }
    userApiKeys {
      id
    }
  }
`;

function formatNumKeys({
  numKeys,
  owner,
}: {
  numKeys: number;
  owner: "system" | "user";
}): string {
  return `${formatInt(numKeys)} ${owner} ${numKeys === 1 ? "key" : "keys"}`;
}

type APIKeysOverviewCardProps = {
  queryRef: OverviewQueryRef<APIKeysOverviewCardQuery>;
};

function APIKeysSummary({
  queryRef,
  children,
}: APIKeysOverviewCardProps & {
  children: RenderOverviewSummary;
}) {
  const { systemApiKeys, userApiKeys } =
    useOverviewQuery<APIKeysOverviewCardQuery>({
      query: apiKeysOverviewCardGql,
      queryRef,
    });
  const hasSystemKeys = systemApiKeys.length > 0;
  return children({
    value: hasSystemKeys
      ? formatNumKeys({ numKeys: systemApiKeys.length, owner: "system" })
      : "No system keys",
    isWord: true,
    isDimmed: !hasSystemKeys,
    qualifier: formatNumKeys({ numKeys: userApiKeys.length, owner: "user" }),
    nextStep: hasSystemKeys ? undefined : "Create",
  });
}

/**
 * The number of system API keys, and of the keys that users made for
 * themselves. Only admins see the card, since only they can count either.
 */
export function APIKeysOverviewCard({ queryRef }: APIKeysOverviewCardProps) {
  return (
    <SettingsTabOverviewCard
      tabId="api-keys"
      linkLabel="Manage"
      renderSummary={(render) => (
        <APIKeysSummary queryRef={queryRef}>{render}</APIKeysSummary>
      )}
    />
  );
}
