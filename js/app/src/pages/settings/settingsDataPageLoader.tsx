import { graphql, loadQuery } from "react-relay";
import type { LoaderFunctionArgs } from "react-router";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { settingsDataPageLoaderQuery } from "./__generated__/settingsDataPageLoaderQuery.graphql";
import {
  getUsageQueryVariables,
  getUsageTimeRangeNumDays,
  getUsageTimeRanges,
  parseUsageTimeRangeKey,
  USAGE_TIME_RANGE_SEARCH_PARAM,
} from "./usage/usageTimeRange";

/**
 * A project counts as active when it received a trace within this long.
 */
const ACTIVE_PROJECT_WINDOW_MS = 60 * 60 * 1000;

export const settingsDataPageLoaderGql = graphql`
  query settingsDataPageLoaderQuery(
    $timeRange: TimeRange!
    $spanCountTimeRange: TimeRange!
    $timeBinConfig: TimeBinConfig!
  ) {
    ...SpanVolumeCard_query
      @arguments(timeRange: $spanCountTimeRange, timeBinConfig: $timeBinConfig)
    ...ProjectsStatCard_query
    ...DatabaseStatCard_query
    ...DatabaseTablesCard_query
    ...RemovedByRetentionStatCard_query @arguments(timeRange: $timeRange)
    ...UsageByProjectCard_query @arguments(timeRange: $timeRange)
    ...RetentionPoliciesTable_policies
  }
`;

export function settingsDataPageLoader({ request }: LoaderFunctionArgs) {
  const timeRangeKey = parseUsageTimeRangeKey(
    new URL(request.url).searchParams.get(USAGE_TIME_RANGE_SEARCH_PARAM)
  );
  const timeRanges = getUsageTimeRanges({
    numDays: getUsageTimeRangeNumDays(timeRangeKey),
  });
  const queryRef = loadQuery<settingsDataPageLoaderQuery>(
    RelayEnvironment,
    settingsDataPageLoaderGql,
    getUsageQueryVariables({ timeRanges })
  );
  const activeSince = new Date(Date.now() - ACTIVE_PROJECT_WINDOW_MS);
  return { queryRef, timeRangeKey, timeRanges, activeSince };
}

export type SettingsDataLoaderType = ReturnType<typeof settingsDataPageLoader>;
