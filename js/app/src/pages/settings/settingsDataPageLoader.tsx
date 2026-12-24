import { graphql, loadQuery } from "react-relay";
import type { LoaderFunctionArgs } from "react-router";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { settingsDataPageLoaderQuery } from "./__generated__/settingsDataPageLoaderQuery.graphql";
import { fetchCanViewUsage } from "./usage/fetchCanViewUsage";
import {
  getUsageQueryVariables,
  getUsageTimeRangeNumDays,
  getUsageTimeRanges,
  parseUsageTimeRangeKey,
  USAGE_TIME_RANGE_SEARCH_PARAM,
} from "./usage/usageTimeRange";

export const settingsDataPageLoaderGql = graphql`
  query settingsDataPageLoaderQuery(
    $timeRange: TimeRange!
    $spanCountTimeRange: TimeRange!
    $timeBinConfig: TimeBinConfig!
    $canViewUsage: Boolean!
  ) {
    ... @include(if: $canViewUsage) {
      ...SpanVolumeCard_query
        @arguments(
          timeRange: $spanCountTimeRange
          timeBinConfig: $timeBinConfig
        )
      ...UsageStats_query
        @arguments(
          spanCountTimeRange: $spanCountTimeRange
          timeBinConfig: $timeBinConfig
        )
      ...DatabaseTablesCard_query
      ...UsageByProjectCard_query @arguments(timeRange: $timeRange)
    }
    ...RetentionPoliciesTable_policies
  }
`;

/**
 * Loads the Usage & Retention page's query without delaying navigation.
 * Returns a promise of the query reference and of whether the viewer may read
 * usage, which the page suspends on. The query requests usage only for a
 * viewer who may read it.
 */
export function settingsDataPageLoader({ request }: LoaderFunctionArgs) {
  const timeRangeKey = parseUsageTimeRangeKey(
    new URL(request.url).searchParams.get(USAGE_TIME_RANGE_SEARCH_PARAM)
  );
  const timeRanges = getUsageTimeRanges({
    numDays: getUsageTimeRangeNumDays(timeRangeKey),
  });
  const usageQueryVariables = getUsageQueryVariables({ timeRanges });
  const pageQuery = fetchCanViewUsage().then((canViewUsage) => ({
    canViewUsage,
    queryRef: loadQuery<settingsDataPageLoaderQuery>(
      RelayEnvironment,
      settingsDataPageLoaderGql,
      { ...usageQueryVariables, canViewUsage }
    ),
  }));
  return { pageQuery, timeRangeKey, timeRanges };
}

export type SettingsDataLoaderType = ReturnType<typeof settingsDataPageLoader>;
