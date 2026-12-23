import { graphql, loadQuery } from "react-relay";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { settingsGeneralPageLoaderQuery } from "./__generated__/settingsGeneralPageLoaderQuery.graphql";
import { fetchCanViewUsage } from "./usage/fetchCanViewUsage";
import {
  getUsageQueryVariables,
  getUsageTimeRanges,
} from "./usage/usageTimeRange";

/**
 * The number of days the General tab's usage summary covers.
 */
export const GENERAL_USAGE_NUM_DAYS = 30;

export const settingsGeneralPageLoaderGQL = graphql`
  query settingsGeneralPageLoaderQuery(
    $timeRange: TimeRange!
    $timeBinConfig: TimeBinConfig!
  ) {
    ...UsageStats_query
      @arguments(spanCountTimeRange: $timeRange, timeBinConfig: $timeBinConfig)
  }
`;

/**
 * Loads the General tab's usage summary without delaying navigation.
 * Returns a promise of the query reference, which the page suspends on. For a
 * viewer who may not read usage, the promise resolves to null and no usage is
 * requested.
 */
export function settingsGeneralPageLoader() {
  const timeRanges = getUsageTimeRanges({ numDays: GENERAL_USAGE_NUM_DAYS });
  const { timeRange, timeBinConfig } = getUsageQueryVariables({ timeRanges });
  const usageQueryRef = fetchCanViewUsage().then((canViewUsage) =>
    canViewUsage
      ? loadQuery<settingsGeneralPageLoaderQuery>(
          RelayEnvironment,
          settingsGeneralPageLoaderGQL,
          { timeRange, timeBinConfig }
        )
      : null
  );
  return { usageQueryRef, timeRanges };
}

export type settingsGeneralPageLoaderType = ReturnType<
  typeof settingsGeneralPageLoader
>;
