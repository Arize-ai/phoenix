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
    $spanCountTimeRange: TimeRange!
    $timeBinConfig: TimeBinConfig!
  ) {
    ...UsageSummaryCard_query
      @arguments(timeRange: $spanCountTimeRange, timeBinConfig: $timeBinConfig)
  }
`;

/**
 * Starts loading the usage summary for viewers who may read usage. Nothing is
 * awaited, so the router commits the navigation at once. The query reference
 * is a promise for the page to suspend on. It resolves to null, with no usage
 * request, for other viewers.
 */
export function settingsGeneralPageLoader() {
  const timeRanges = getUsageTimeRanges({ numDays: GENERAL_USAGE_NUM_DAYS });
  const { timeRange, timeBinConfig } = getUsageQueryVariables({ timeRanges });
  const usageQueryRef = fetchCanViewUsage().then((canViewUsage) =>
    canViewUsage
      ? loadQuery<settingsGeneralPageLoaderQuery>(
          RelayEnvironment,
          settingsGeneralPageLoaderGQL,
          { spanCountTimeRange: timeRange, timeBinConfig }
        )
      : null
  );
  return { usageQueryRef, timeRanges };
}

export type settingsGeneralPageLoaderType = ReturnType<
  typeof settingsGeneralPageLoader
>;
