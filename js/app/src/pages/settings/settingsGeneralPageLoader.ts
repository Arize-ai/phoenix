import type { GraphQLTaggedNode } from "react-relay";
import { loadQuery } from "react-relay";
import type { OperationType } from "relay-runtime";

import RelayEnvironment from "@phoenix/RelayEnvironment";
import {
  canViewUsage,
  type ViewerAccess,
} from "@phoenix/utils/viewerPermissionUtils";

import { fetchViewerAccess } from "./fetchViewerAccess";
import type { AIProvidersOverviewCardQuery } from "./overview/__generated__/AIProvidersOverviewCardQuery.graphql";
import type { APIKeysOverviewCardQuery } from "./overview/__generated__/APIKeysOverviewCardQuery.graphql";
import type { AssistantOverviewCardQuery } from "./overview/__generated__/AssistantOverviewCardQuery.graphql";
import type { DatabaseOverviewCardQuery } from "./overview/__generated__/DatabaseOverviewCardQuery.graphql";
import type { DefaultRetentionOverviewCardQuery } from "./overview/__generated__/DefaultRetentionOverviewCardQuery.graphql";
import type { SandboxesOverviewCardQuery } from "./overview/__generated__/SandboxesOverviewCardQuery.graphql";
import type { SpansOverviewCardQuery } from "./overview/__generated__/SpansOverviewCardQuery.graphql";
import type { UsersOverviewCardQuery } from "./overview/__generated__/UsersOverviewCardQuery.graphql";
import { aiProvidersOverviewCardGql } from "./overview/AIProvidersOverviewCard";
import { apiKeysOverviewCardGql } from "./overview/APIKeysOverviewCard";
import { assistantOverviewCardGql } from "./overview/AssistantOverviewCard";
import { databaseOverviewCardGql } from "./overview/DatabaseOverviewCard";
import { defaultRetentionOverviewCardGql } from "./overview/DefaultRetentionOverviewCard";
import { sandboxesOverviewCardGql } from "./overview/SandboxesOverviewCard";
import { spansOverviewCardGql } from "./overview/SpansOverviewCard";
import type { OverviewQueryRef } from "./overview/useOverviewQuery";
import { usersOverviewCardGql } from "./overview/UsersOverviewCard";
import {
  getSettingsTabVisibility,
  type SettingsTabVisibility,
} from "./settingsTabs";
import {
  getUsageQueryVariables,
  getUsageTimeRanges,
} from "./usage/usageTimeRange";

/**
 * The number of days the General tab's span count covers.
 */
export const GENERAL_USAGE_NUM_DAYS = 30;

type OverviewAccess = {
  viewerAccess: ViewerAccess;
  tabVisibility: SettingsTabVisibility;
};

async function fetchOverviewAccess(): Promise<OverviewAccess> {
  const viewerAccess = await fetchViewerAccess();
  return {
    viewerAccess,
    tabVisibility: getSettingsTabVisibility({
      viewerAccess,
      isAssistantDisabled: window.Config.agentAssistantDisabled,
    }),
  };
}

/**
 * Starts the query of each card on the General tab without delaying
 * navigation. Each card gets a promise of its own query reference, which it
 * suspends on. A card the viewer cannot see gets null, and no request is sent
 * for it.
 */
export function settingsGeneralPageLoader() {
  const timeRanges = getUsageTimeRanges({ numDays: GENERAL_USAGE_NUM_DAYS });
  const { timeRange, timeBinConfig } = getUsageQueryVariables({ timeRanges });
  const overviewAccess = fetchOverviewAccess();

  /**
   * Shows what the store has while it asks the server again, so a card is
   * current after a change in its section.
   */
  const loadCardQuery = <TQuery extends OperationType>({
    query,
    isVisible,
    variables = {},
  }: {
    query: GraphQLTaggedNode;
    isVisible: (access: OverviewAccess) => boolean;
    variables?: TQuery["variables"];
  }): OverviewQueryRef<TQuery> => {
    const queryRef = overviewAccess.then((access) =>
      isVisible(access)
        ? loadQuery<TQuery>(RelayEnvironment, query, variables, {
            fetchPolicy: "store-and-network",
          })
        : null
    );
    // Nothing reads the promise of a hidden card, so its failure would count
    // as an unhandled rejection. A visible card still gets the error.
    queryRef.catch(() => {});
    return queryRef;
  };

  const isUsageVisible = ({ viewerAccess }: OverviewAccess) =>
    canViewUsage(viewerAccess);

  return {
    startTime: timeRanges.current.start,
    queryRefs: {
      database: loadCardQuery<DatabaseOverviewCardQuery>({
        query: databaseOverviewCardGql,
        isVisible: isUsageVisible,
      }),
      spans: loadCardQuery<SpansOverviewCardQuery>({
        query: spansOverviewCardGql,
        isVisible: isUsageVisible,
        variables: { timeRange, timeBinConfig },
      }),
      defaultRetention: loadCardQuery<DefaultRetentionOverviewCardQuery>({
        query: defaultRetentionOverviewCardGql,
        isVisible: isUsageVisible,
      }),
      providers: loadCardQuery<AIProvidersOverviewCardQuery>({
        query: aiProvidersOverviewCardGql,
        isVisible: ({ tabVisibility }) => tabVisibility.providers,
      }),
      assistant: loadCardQuery<AssistantOverviewCardQuery>({
        query: assistantOverviewCardGql,
        isVisible: ({ tabVisibility }) => tabVisibility.agents,
      }),
      sandboxes: loadCardQuery<SandboxesOverviewCardQuery>({
        query: sandboxesOverviewCardGql,
        isVisible: ({ tabVisibility }) => tabVisibility.sandboxes,
      }),
      users: loadCardQuery<UsersOverviewCardQuery>({
        query: usersOverviewCardGql,
        isVisible: ({ tabVisibility }) => tabVisibility.users,
      }),
      apiKeys: loadCardQuery<APIKeysOverviewCardQuery>({
        query: apiKeysOverviewCardGql,
        isVisible: ({ tabVisibility }) => tabVisibility["api-keys"],
      }),
    },
  };
}

export type settingsGeneralPageLoaderType = ReturnType<
  typeof settingsGeneralPageLoader
>;
